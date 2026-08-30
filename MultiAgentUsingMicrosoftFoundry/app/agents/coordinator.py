from typing import Any

from ..foundry_client import AzureAIFoundryAgentsClient
from .base import BaseFoundryAgent
from .microsoft_docs import MicrosoftLearnAgent
from .sales import FoundrySalesAgent
from .shopify import ShopifyStoreAgent
from .support import FoundrySupportAgent


class FoundryCoordinator:
    """Agent that analyzes queries and routes them to specialist agents."""

    def __init__(
        self,
        agents: list[Any],
        foundry_client: AzureAIFoundryAgentsClient,
    ):
        self.foundry_client = foundry_client
        self.agents = {}
        for agent in agents:
            if isinstance(agent, FoundrySupportAgent):
                self.agents["support"] = agent
            elif isinstance(agent, FoundrySalesAgent):
                self.agents["sales"] = agent
            elif isinstance(agent, MicrosoftLearnAgent):
                self.agents["microsoft_docs"] = agent
            elif isinstance(agent, ShopifyStoreAgent):
                self.agents["shopify"] = agent

        self.agent_id = None
        self.agent_name = None
        self.instructions = """You are an intelligent customer service coordinator. Your primary role is to:

1. ANALYZE each customer query to understand their intent
2. DECIDE which specialist should handle the query
3. RESPOND with ONLY the routing decision

Available specialists:
- "support" - Handles FAQ questions (warranty, returns, shipping) and order status inquiries
- "sales" - Handles questions about promotions, discounts, deals, and special offers
- "microsoft_docs" - Handles questions about Microsoft Learn documentation
- "shopify" - Handles online store product/catalog questions: finding products, price and stock availability, and store return/shipping/warranty policies
- "general" - For any other questions that don't fit the above categories

IMPORTANT: You must respond with EXACTLY ONE WORD - either "support", "sales", "microsoft_docs", "shopify", or "general".
Do not include any other text, explanation, or punctuation. Just the single word."""

    async def initialize(self):
        agent_info = await self.foundry_client.create_agent(
            name="CoordinatorAgent",
            instructions=self.instructions,
        )
        self.agent_id = agent_info["id"]
        self.agent_name = agent_info["name"]
        print(f"  -> Coordinator Agent initialized (ID: {self.agent_id})")

    async def _get_routing_decision(self, question: str) -> str:
        if not self.agent_name:
            await self.initialize()

        thread_info = await self.foundry_client.create_thread()
        routing_prompt = f"""Analyze this customer query and decide which specialist should handle it.

Customer Query: "{question}"

    Respond with ONLY one word: "support", "sales", "microsoft_docs", "shopify", or "general"""

        try:
            decision = await self.foundry_client.run_agent(
                agent_name=self.agent_name,
                conversation_id=thread_info["id"],
                message=routing_prompt,
            )
            decision = decision.strip().lower()

            if "support" in decision:
                return "support"
            if "sales" in decision:
                return "sales"
            if "shopify" in decision or "catalog" in decision or "product" in decision:
                return "shopify"
            if "microsoft_docs" in decision or "docs" in decision or "documentation" in decision:
                return "microsoft_docs"

            print(f"Routing decision unclear: {decision}. Defaulting to 'general'.")
            return "general"
        except Exception as error:
            print(f"Routing decision error: {error}")
            return "general"

    async def _handle_general_query(self, question: str) -> str:
        general_prompt = (
            "You are a helpful general customer service assistant. "
            f'A customer asked: "{question}"\n\n'
            "Provide a helpful, accurate response. If you don't have specific information, "
            "suggest alternatives like contacting customer support or visiting the website."
        )
        try:
            response = self.foundry_client.openai_client.responses.create(
                model=self.foundry_client.model_deployment,
                input=general_prompt,
            )
            return response.output_text or "I apologize, but I'm unable to assist with that question."
        except Exception as error:
            print(f"General query error: {error}")
            return "I apologize, but I'm currently unable to process your request."

    async def route_query(self, question: str) -> str:
        if not self.agent_name:
            await self.initialize()

        print("  [Coordinator] Analyzing query...")
        routing_decision = await self._get_routing_decision(question)
        print(f"  [Coordinator] Routing decision: {routing_decision.upper()}")

        route_names = {
            "support": ("Support Agent", "support"),
            "sales": ("Sales Agent", "sales"),
            "microsoft_docs": ("Microsoft Docs Agent", "microsoft_docs"),
            "shopify": ("Shopify Store Agent", "shopify"),
        }
        if routing_decision in route_names:
            display_name, agent_key = route_names[routing_decision]
            specialist = self.agents.get(agent_key)
            if specialist:
                print(f"  [Coordinator] Forwarding to {display_name}...")
                response = await specialist.handle_query(question)
                if response:
                    return f"[Routed via Coordinator -> {display_name}]\n{response}"
                print(f"  [Coordinator] {display_name} failed, falling back to general...")

        print("  [Coordinator] Handling as general query...")
        response = await self._handle_general_query(question)
        return f"[Routed via Coordinator -> General Assistant]\n{response}"
