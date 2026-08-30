
import os
import asyncio
import json
from typing import Optional, List, Dict, Any
from dotenv import load_dotenv
from azure.ai.projects.models import PromptAgentDefinition, MCPTool

load_dotenv()


class AzureAIFoundryAgentsClient:
    """Azure AI Foundry Agents SDK client — v2.x"""

    def __init__(self):
        self.project_endpoint = os.getenv("AZURE_AI_FOUNDRY_ENDPOINT")
        self.model_deployment = os.getenv("AZURE_AI_MODEL_DEPLOYMENT", "gpt-4.1-mini")
        self.client = None
        self.agents_client = None
        self.openai_client = None          # NEW in v2.x: required for all agent execution
        self.created_agents = []           # Track {name, version} dicts for cleanup

        if not self.project_endpoint:
            raise ValueError(
                "Azure AI Foundry endpoint not configured. "
                "Please set AZURE_AI_FOUNDRY_ENDPOINT in .env file"
            )

        self._initialize_client()

    def _initialize_client(self):
        """Initialize the Azure AI client with DefaultAzureCredential"""
        try:
            from azure.ai.projects import AIProjectClient
            from azure.identity import DefaultAzureCredential

            credential = DefaultAzureCredential()
            self.client = AIProjectClient(
                endpoint=self.project_endpoint,
                credential=credential
            )
            self.agents_client = self.client.agents

            # v2.x: get an authenticated OpenAI client — used for all conversations/responses
            self.openai_client = self.client.get_openai_client()

            print("Azure AI Foundry Agents SDK (v2.x) initialized successfully!")

        except ImportError as e:
            raise ImportError(
                f"Azure AI Foundry SDK not installed: {e}\n"
                "Run: pip install azure-ai-projects"  # azure-ai-agents is no longer separate
            )
        except Exception as e:
            raise Exception(
                f"Azure AI Foundry initialization failed: {e}\n"
                "Make sure you're logged in with 'az login'"
            )

    async def create_agent(self, name: str, instructions: str, tools: List = None) -> Dict:
        """
        Create an agent using Azure AI Foundry Agents SDK v2.x.
        v1.x: agents_client.create_agent(config_dict)
        v2.x: agents_client.create_version(agent_name, definition=PromptAgentDefinition(...))
        """
        try:
            from azure.ai.projects.models import PromptAgentDefinition

            agent = self.agents_client.create_version(
                agent_name=name,
                definition=PromptAgentDefinition(
                    model=self.model_deployment,
                    instructions=instructions,
                    tools=tools or [],
                ),
            )
            # Store name + version (both needed for delete_version)
            self.created_agents.append({"name": agent.name, "version": agent.version})
            return {"id": agent.id, "name": agent.name, "version": agent.version}

        except Exception as e:
            raise Exception(f"Agent creation failed: {str(e)}")

    async def create_thread(self) -> Dict:
        """
        Create a conversation (replaces thread concept in v2.x).
        v1.x: agents_client.threads.create()
        v2.x: openai_client.conversations.create(items=[])
        """
        try:
            conversation = self.openai_client.conversations.create(items=[])
            return {"id": conversation.id}
        except Exception as e:
            raise Exception(f"Conversation creation failed: {str(e)}")

    async def run_agent(self, agent_name: str, conversation_id: str, message: str) -> str:
        """
        Run agent with message in conversation — v2.x.
        Replaces the entire threads/runs/messages/polling pattern from v1.x.

        v1.x required:
          messages.create() → runs.create() → polling loop → messages.list()
          + separate submit_tool_outputs() + second polling loop

        v2.x: add message → responses.create() → inspect response.output for function calls
        """
        try:
            from openai.types.responses.response_input_param import FunctionCallOutput

            # Step 1: Add user message to the conversation
            self.openai_client.conversations.items.create(
                conversation_id=conversation_id,
                items=[{"type": "message", "role": "user", "content": message}],
            )

            # Step 2: Run the agent — no polling needed, response is synchronous
            response = self.openai_client.responses.create(
                conversation=conversation_id,
                extra_body={"agent_reference": {"name": agent_name, "type": "agent_reference"}},
            )

            # Step 3: Handle function calls in a loop (up to 5 iterations)
            for _ in range(5):
                function_outputs = []
                for item in response.output:
                    if item.type == "function_call":
                        result = await self._execute_function_call(
                            item.name, json.loads(item.arguments)
                        )
                        function_outputs.append(
                            FunctionCallOutput(
                                type="function_call_output",
                                call_id=item.call_id,
                                output=result,
                            )
                        )

                if not function_outputs:
                    # No function calls pending — response is complete
                    return response.output_text or "No response generated."

                # Submit function outputs and continue
                # v1.x: runs.submit_tool_outputs(...) + second polling loop
                # v2.x: responses.create(input=outputs, previous_response_id=response.id)
                response = self.openai_client.responses.create(
                    input=function_outputs,
                    previous_response_id=response.id,
                    extra_body={"agent_reference": {"name": agent_name, "type": "agent_reference"}},
                )

            return response.output_text or "No response generated."

        except Exception as e:
            raise Exception(f"Agent run failed: {str(e)}")

    async def _execute_function_call(self, function_name: str, arguments: Dict) -> str:
        """Execute a function call and return the result (unchanged from v1.x)"""
        try:
            if function_name == "lookup_faq":
                topic = arguments.get("topic", "")
                faq_db = {
                    "warranty": "Our products come with a 1-year warranty covering manufacturing defects.",
                    "return": "You can return any item within 30 days with a receipt.",
                    "shipping": "Standard shipping takes 3-5 business days. Express is 1-2 days."
                }
                return faq_db.get(topic, f"No information found for topic: {topic}")

            elif function_name == "check_order_status":
                order_id = arguments.get("order_id", "")
                orders_db = {
                    "12345": "Shipped, expected delivery in 2 days.",
                    "67890": "Processing, estimated ship date tomorrow."
                }
                return orders_db.get(order_id, f"Order {order_id} not found in our system.")

            elif function_name == "get_current_promotions":
                category = arguments.get("category", "all")
                promotions = {
                    "electronics": "10% off all electronics until end of month!",
                    "clothing": "Buy 2 get 1 free on all clothing items.",
                    "home": "15% off home decor and furniture.",
                    "all": "Current promotions: 10% off electronics, Buy 2 get 1 free clothing, 15% off home items."
                }
                return promotions.get(category, promotions["all"])

            else:
                return f"Unknown function: {function_name}"

        except Exception as e:
            return f"Error executing function {function_name}: {str(e)}"

    async def cleanup_agents(self):
        """
        Delete all created agents.
        v1.x: agents_client.delete_agent(agent_id)
        v2.x: agents_client.delete_version(agent_name=..., agent_version=...)
        """
        if not self.created_agents:
            print("No agents to clean up")
            return

        print(f"Cleaning up {len(self.created_agents)} created agents...")
        cleanup_count = 0

        for agent_info in self.created_agents:
            try:
                self.agents_client.delete_version(
                    agent_name=agent_info["name"],
                    agent_version=agent_info["version"]
                )
                cleanup_count += 1
                print(f"Deleted agent: {agent_info['name']} (version: {agent_info['version']})")
            except Exception as e:
                print(f"Failed to delete agent {agent_info['name']}: {str(e)}")

        print(f"Cleanup completed: {cleanup_count}/{len(self.created_agents)} agents deleted")
        self.created_agents.clear()


# Initialize global client
foundry_client = AzureAIFoundryAgentsClient()


# ----- Function Tools for Agents (v2.x FunctionTool format) -----
# v1.x used raw dicts: {"type": "function", "function": {...}}
# v2.x uses FunctionTool class from azure.ai.projects.models
from azure.ai.projects.models import FunctionTool

FAQ_TOOL = FunctionTool(
    name="lookup_faq",
    description="Look up frequently asked questions about warranty, returns, and shipping",
    parameters={
        "type": "object",
        "properties": {
            "topic": {
                "type": "string",
                "enum": ["warranty", "return", "shipping"],
                "description": "The FAQ topic to look up"
            }
        },
        "required": ["topic"]
        ,
        "additionalProperties": False   # required when strict=True
    },
    strict=True
)

ORDER_STATUS_TOOL = FunctionTool(
    name="check_order_status",
    description="Check the status of a customer order",
    parameters={
        "type": "object",
        "properties": {
            "order_id": {
                "type": "string",
                "description": "The order ID to check"
            }
        },
        "required": ["order_id"]
        ,
        "additionalProperties": False   # required when strict=True
    },
    strict=True
)

PROMOTIONS_TOOL = FunctionTool(
    name="get_current_promotions",
    description="Get information about current sales and promotions",
    parameters={
        "type": "object",
        "properties": {
            "category": {
                "type": "string",
                "description": "Product category to check for promotions (optional)",
                "enum": ["electronics", "clothing", "home", "all"]
            }
        }
    }
    # strict not set — category is optional, strict mode requires all params in "required"
)

# MCP server configuration
mcp_server_url = "https://learn.microsoft.com/api/mcp"
mcp_server_label = "mslearn"
MCP_CONNECTION_NAME = "my-mcp-connection"
# Initialize agent MCP tool
mcp_tool = MCPTool(
     server_label=mcp_server_label,
     server_url=mcp_server_url,
     require_approval="never",
     project_connection_id=MCP_CONNECTION_NAME,
)

# ----- Base Agent Class -----
class BaseFoundryAgent:
    """Base class for specialist agents to reduce code duplication"""

    def __init__(self, name: str, instructions: str, tools: List = None):
        self.name = name
        self.agent_id = None
        self.agent_name = None   # v2.x: agent name used for responses API (not agent_id)
        self.instructions = instructions
        self.tools = tools or []

    async def initialize(self):
        """Initialize the agent with Azure AI Foundry"""
        agent_info = await foundry_client.create_agent(
            name=self.name,
            instructions=self.instructions,
            tools=self.tools
        )
        self.agent_id = agent_info["id"]
        self.agent_name = agent_info["name"]   # Store name for v2.x run calls
        print(f"  -> {self.name} initialized (ID: {self.agent_id})")

    async def handle_query(self, question: str) -> Optional[str]:
        """Handle queries using Azure AI Foundry Agent"""
        if not self.agent_name:   # v2.x uses agent_name, not agent_id
            await self.initialize()

        try:
            # Create a new conversation for this query
            # v1.x called this create_thread(); the method name is kept the same for minimal changes
            thread_info = await foundry_client.create_thread()
            response = await foundry_client.run_agent(
                agent_name=self.agent_name,        # v2.x: name instead of id
                conversation_id=thread_info["id"], # v2.x: conversation_id instead of thread_id
                message=question
            )
            return response if response and response.strip() else None
        except Exception as e:
            print(f"{self.name} error: {e}")
            return None



# ----- Agent Classes using Azure AI Foundry Agents SDK -----
class FoundrySupportAgent(BaseFoundryAgent):
    def __init__(self, name: str):
        instructions = """You are a customer support specialist. Your role is to help customers with:
        1. General FAQ questions (warranty, returns, shipping)
        2. Order status inquiries
        
        Use the available tools to provide accurate information. Be helpful, professional, and empathetic.
        If you cannot help with something, politely explain your limitations and suggest contacting general support."""

        super().__init__(name, instructions, [FAQ_TOOL, ORDER_STATUS_TOOL])


class FoundrySalesAgent(BaseFoundryAgent):
    def __init__(self, name: str):
        instructions = """You are a sales specialist focused on promotions and discounts.
        Help customers find the best deals and understand our current offers.
        Use the available tools to provide accurate promotion information.
        Be enthusiastic and helpful while staying accurate about what's available."""

        super().__init__(name, instructions, [PROMOTIONS_TOOL])


class MicrosoftLearnAgent(BaseFoundryAgent):
    def __init__(self, name: str):
        instructions = """You are an AI agent with access to the Microsoft Learn MCP server.
        Your role is to help users find information in Microsoft's official documentation.
        Use the MCP tool to search and retrieve relevant documentation content.
        Provide clear, concise answers based on the official docs. If you cannot find an answer, politely explain that."""

        super().__init__(name, instructions, [mcp_tool])


class FoundryCoordinator:
    """
    AI-powered Coordinator Agent that uses LLM to analyze queries and route them
    to the appropriate specialist agent.
    """

    def __init__(self, agents: List[Any]):
        self.agents = {}
        for agent in agents:
            if isinstance(agent, FoundrySupportAgent):
                self.agents["support"] = agent
            elif isinstance(agent, FoundrySalesAgent):
                self.agents["sales"] = agent
            elif isinstance(agent, MicrosoftLearnAgent):
                self.agents["microsoft_docs"] = agent
        self.agent_id = None
        self.agent_name = None   # v2.x: track name for run calls
        self.instructions = """You are an intelligent customer service coordinator. Your primary role is to:

1. ANALYZE each customer query to understand their intent
2. DECIDE which specialist should handle the query
3. RESPOND with ONLY the routing decision

Available specialists:
- "support" - Handles FAQ questions (warranty, returns, shipping) and order status inquiries
- "sales" - Handles questions about promotions, discounts, deals, and special offers
- "microsoft_docs" - Handles questions about Microsoft Learn documentation
- "general" - For any other questions that don't fit the above categories

IMPORTANT: You must respond with EXACTLY ONE WORD - either "support", "sales", "microsoft_docs", or "general".
Do not include any other text, explanation, or punctuation. Just the single word."""

    async def initialize(self):
        """Initialize the coordinator agent with Azure AI Foundry"""
        agent_info = await foundry_client.create_agent(
            name="CoordinatorAgent",
            instructions=self.instructions
        )
        self.agent_id = agent_info["id"]
        self.agent_name = agent_info["name"]   # Store name for v2.x run calls
        print(f"  -> Coordinator Agent initialized (ID: {self.agent_id})")

    async def _get_routing_decision(self, question: str) -> str:
        """Use AI to determine which agent should handle the query"""
        if not self.agent_name:
            await self.initialize()

        thread_info = await foundry_client.create_thread()

        routing_prompt = f"""Analyze this customer query and decide which specialist should handle it.
        
Customer Query: "{question}"

Respond with ONLY one word: "support", "sales", "microsoft_docs", or "general"""

        try:
            decision = await foundry_client.run_agent(
                agent_name=self.agent_name,
                conversation_id=thread_info["id"],
                message=routing_prompt
            )

            decision = decision.strip().lower()

            if "support" in decision:
                return "support"
            elif "sales" in decision:
                return "sales"
            elif "microsoft_docs" in decision or "docs" in decision or "documentation" in decision:
                return "microsoft_docs"
            else:
                print(f"Routing decision unclear: {decision}. Defaulting to 'general'.")
                return "general"

        except Exception as e:
            print(f"Routing decision error: {e}")
            return "general"

    async def _handle_general_query(self, question: str) -> str:
        """Handle general queries that don't fit specialist agents"""
        # Use the model directly — NOT the coordinator agent, whose system instructions
        # say "respond with exactly one word" and would override any user-level prompt.
        general_prompt = (
            f"You are a helpful general customer service assistant. "
            f"A customer asked: \"{question}\"\n\n"
            f"Provide a helpful, accurate response. If you don't have specific information, "
            f"suggest alternatives like contacting customer support or visiting the website."
        )
        try:
            response = foundry_client.openai_client.responses.create(
                model=foundry_client.model_deployment,
                input=general_prompt,
            )
            return response.output_text or "I apologize, but I'm unable to assist with that question."
        except Exception as e:
            print(f"General query error: {e}")
            return "I apologize, but I'm currently unable to process your request."

    async def route_query(self, question: str) -> str:
        """
        Main routing method — Uses AI to decide routing, then forwards to appropriate agent.
        """
        if not self.agent_name:
            await self.initialize()

        print(f"  [Coordinator] Analyzing query...")
        routing_decision = await self._get_routing_decision(question)
        print(f"  [Coordinator] Routing decision: {routing_decision.upper()}")

        if routing_decision == "support":
            support_agent = self.agents.get("support")
            if support_agent:
                print(f"  [Coordinator] Forwarding to Support Agent...")
                response = await support_agent.handle_query(question)
                if response:
                    return f"[Routed via Coordinator -> Support Agent]\n{response}"
                print(f"  [Coordinator] Support Agent failed, falling back to general...")

        elif routing_decision == "sales":
            sales_agent = self.agents.get("sales")
            if sales_agent:
                print(f"  [Coordinator] Forwarding to Sales Agent...")
                response = await sales_agent.handle_query(question)
                if response:
                    return f"[Routed via Coordinator -> Sales Agent]\n{response}"
                print(f"  [Coordinator] Sales Agent failed, falling back to general...")
        elif routing_decision == "microsoft_docs":
            docs_agent = self.agents.get("microsoft_docs")
            if docs_agent:
                print(f"  [Coordinator] Forwarding to Microsoft Docs Agent...")
                response = await docs_agent.handle_query(question)
                if response:
                    return f"[Routed via Coordinator -> Microsoft Docs Agent]\n{response}"
                print(f"  [Coordinator] Microsoft Docs Agent failed, falling back to general...")

        print(f"  [Coordinator] Handling as general query...")
        response = await self._handle_general_query(question)
        return f"[Routed via Coordinator -> General Assistant]\n{response}"


# ----------------- Usage -----------------
async def main():
    """Main function demonstrating AI-powered Coordinator routing (SDK v2.x)"""
    print("=" * 70)
    print("Azure AI Foundry Agents - AI-Powered Coordinator Routing Demo (SDK v2.x)")
    print("=" * 70)
    print("\nIn this demo, ALL queries go through the Coordinator Agent first.")
    print("The Coordinator uses AI to analyze each query and decide routing.\n")

    try:
        print("Initializing agents with Azure AI Foundry...")
        print("-" * 50)

        # Initialize specialist agents
        support_agent = FoundrySupportAgent("SupportAgent")
        sales_agent = FoundrySalesAgent("SalesAgent")
        docs_agent = MicrosoftLearnAgent("MicrosoftDocsAgent")
        # Initialize AI-powered coordinator with specialist agents
        coordinator = FoundryCoordinator([support_agent, sales_agent, docs_agent])


        # Pre-initialize all agents to show the flow clearly
        await support_agent.initialize()
        await sales_agent.initialize()
        await docs_agent.initialize()
        await coordinator.initialize()

        print("-" * 50)
        print("\nAll agents initialized. Starting query processing...\n")

        # Test queries — showcasing AI-based routing
        queries = [
            "What's your return policy?",                   # Should route to Support
            "What is the status of order 12345?",           # Should route to Support
            "How long is the warranty on your products?",   # Should route to Support
            "What are your current promotions?",            # Should route to Sales
            "Do you have any discounts on electronics?",    # Should route to Sales
            "Where can I find the Microsoft Learn documentation for Azure Architecture?",  # Should route to Microsoft Docs
            "What payment methods do you accept?",          # Should route to General
            "What are your store hours and locations?"      # Should route to General
        ]

        print(f"Processing {len(queries)} customer queries...\n")
        print("=" * 70)

        for i, query in enumerate(queries, 1):
            print(f"\n[Query {i}] Customer: \"{query}\"")
            print("-" * 50)

            response = await coordinator.route_query(query)

            print(f"\n[Response]\n{response}")
            print("=" * 70)

            # Small delay for API rate limiting
            await asyncio.sleep(1)

        print("\n" + "=" * 70)
        print("Demo completed!")
        print("=" * 70)

        cleanup_choice = input("Delete all created agents? (yes/no): ").strip().lower()
        if cleanup_choice == "yes":
            await foundry_client.cleanup_agents()
            print("All agents deleted successfully.")
        else:
            print("OK")

    except Exception as e:
        print(f"Error: {e}")
        print("\nMake sure you have:")
        print("1. Run 'az login' to authenticate with Azure CLI")
        print("2. Created a .env file with AZURE_AI_FOUNDRY_ENDPOINT")
        print("3. Installed required dependencies: pip install azure-ai-projects azure-core azure-identity python-dotenv asyncio")
        print("4. Deployed a model in your Azure AI Foundry project")


if __name__ == "__main__":
    asyncio.run(main())