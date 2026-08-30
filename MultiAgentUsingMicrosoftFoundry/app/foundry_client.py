import json
from typing import Any, Dict, List

from .config import Settings, load_settings


class AzureAIFoundryAgentsClient:
    """Shared Azure AI Foundry client for agent creation and execution."""

    def __init__(self, settings: Settings | None = None):
        self.settings = settings or load_settings()
        self.project_endpoint = self.settings.project_endpoint
        self.model_deployment = self.settings.model_deployment
        self.client = None
        self.agents_client = None
        self.openai_client = None
        self.created_agents: List[Dict[str, str]] = []
        self._initialize_client()

    def _initialize_client(self):
        try:
            from azure.ai.projects import AIProjectClient
            from azure.identity import DefaultAzureCredential

            credential = DefaultAzureCredential()
            self.client = AIProjectClient(
                endpoint=self.project_endpoint,
                credential=credential,
            )
            self.agents_client = self.client.agents
            self.openai_client = self.client.get_openai_client()
            print("Azure AI Foundry Agents SDK (v2.x) initialized successfully!")
        except ImportError as error:
            raise ImportError(
                f"Azure AI Foundry SDK not installed: {error}\n"
                "Run: pip install azure-ai-projects"
            ) from error
        except Exception as error:
            raise Exception(
                f"Azure AI Foundry initialization failed: {error}\n"
                "Make sure you're logged in with 'az login'"
            ) from error

    async def create_agent(
        self, name: str, instructions: str, tools: List[Any] | None = None
    ) -> Dict[str, str]:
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
            self.created_agents.append({"name": agent.name, "version": agent.version})
            return {"id": agent.id, "name": agent.name, "version": agent.version}
        except Exception as error:
            raise Exception(f"Agent creation failed: {error}") from error

    async def create_thread(self) -> Dict[str, str]:
        try:
            conversation = self.openai_client.conversations.create(items=[])
            return {"id": conversation.id}
        except Exception as error:
            raise Exception(f"Conversation creation failed: {error}") from error

    async def run_agent(
        self, agent_name: str, conversation_id: str, message: str
    ) -> str:
        try:
            from openai.types.responses.response_input_param import FunctionCallOutput

            self.openai_client.conversations.items.create(
                conversation_id=conversation_id,
                items=[{"type": "message", "role": "user", "content": message}],
            )
            response = self.openai_client.responses.create(
                conversation=conversation_id,
                extra_body={
                    "agent_reference": {"name": agent_name, "type": "agent_reference"}
                },
            )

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
                    return response.output_text or "No response generated."

                response = self.openai_client.responses.create(
                    input=function_outputs,
                    previous_response_id=response.id,
                    extra_body={
                        "agent_reference": {"name": agent_name, "type": "agent_reference"}
                    },
                )

            return response.output_text or "No response generated."
        except Exception as error:
            raise Exception(f"Agent run failed: {error}") from error

    async def _execute_function_call(
        self, function_name: str, arguments: Dict[str, Any]
    ) -> str:
        try:
            if function_name == "lookup_faq":
                topic = arguments.get("topic", "")
                faq_db = {
                    "warranty": "Our products come with a 1-year warranty covering manufacturing defects.",
                    "return": "You can return any item within 30 days with a receipt.",
                    "shipping": "Standard shipping takes 3-5 business days. Express is 1-2 days.",
                }
                return faq_db.get(topic, f"No information found for topic: {topic}")

            if function_name == "check_order_status":
                order_id = arguments.get("order_id", "")
                orders_db = {
                    "12345": "Shipped, expected delivery in 2 days.",
                    "67890": "Processing, estimated ship date tomorrow.",
                }
                return orders_db.get(order_id, f"Order {order_id} not found in our system.")

            if function_name == "get_current_promotions":
                category = arguments.get("category", "all")
                promotions = {
                    "electronics": "10% off all electronics until end of month!",
                    "clothing": "Buy 2 get 1 free on all clothing items.",
                    "home": "15% off home decor and furniture.",
                    "all": "Current promotions: 10% off electronics, Buy 2 get 1 free clothing, 15% off home items.",
                }
                return promotions.get(category, promotions["all"])

            return f"Unknown function: {function_name}"
        except Exception as error:
            return f"Error executing function {function_name}: {error}"

    async def cleanup_agents(self):
        if not self.created_agents:
            print("No agents to clean up")
            return

        print(f"Cleaning up {len(self.created_agents)} created agents...")
        cleanup_count = 0
        for agent_info in self.created_agents:
            try:
                self.agents_client.delete_version(
                    agent_name=agent_info["name"],
                    agent_version=agent_info["version"],
                )
                cleanup_count += 1
                print(
                    f"Deleted agent: {agent_info['name']} "
                    f"(version: {agent_info['version']})"
                )
            except Exception as error:
                print(f"Failed to delete agent {agent_info['name']}: {error}")

        print(f"Cleanup completed: {cleanup_count}/{len(self.created_agents)} agents deleted")
        self.created_agents.clear()
