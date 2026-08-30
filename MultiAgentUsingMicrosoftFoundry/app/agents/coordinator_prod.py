from __future__ import annotations

import asyncio
import logging
from collections.abc import Mapping
from typing import Literal

from ..foundry_client import AzureAIFoundryAgentsClient
from .base import BaseFoundryAgent

logger = logging.getLogger(__name__)

RoutingKey = Literal["support", "sales", "microsoft_docs", "general"]
SPECIALIST_KEYS = frozenset({"support", "sales", "microsoft_docs"})


class ProductionFoundryCoordinator:
    """Route requests to injected specialists with validated, resilient orchestration."""

    def __init__(
        self,
        specialists: Mapping[str, BaseFoundryAgent],
        foundry_client: AzureAIFoundryAgentsClient,
        *,
        coordinator_name: str = "CoordinatorAgent",
    ):
        unknown_keys = set(specialists) - SPECIALIST_KEYS
        if unknown_keys:
            raise ValueError(
                f"Unsupported specialist keys: {sorted(unknown_keys)}. "
                f"Expected: {sorted(SPECIALIST_KEYS)}"
            )

        self.foundry_client = foundry_client
        self.specialists = dict(specialists)
        self.coordinator_name = coordinator_name
        self.agent_id: str | None = None
        self.agent_name: str | None = None
        self._initialize_lock = asyncio.Lock()
        self.instructions = """You are a request router for a customer service system.

Classify the customer's request into exactly one of these values:
- support: warranty, returns, shipping, or order status
- sales: promotions, discounts, deals, or special offers
- microsoft_docs: Microsoft Learn documentation questions
- general: anything else

Return only the exact route value. Do not add punctuation, explanation, or formatting."""

    async def initialize(self) -> None:
        """Create the coordinator agent once, even when requests start concurrently."""
        if self.agent_name:
            return

        async with self._initialize_lock:
            if self.agent_name:
                return
            agent_info = await self.foundry_client.create_agent(
                name=self.coordinator_name,
                instructions=self.instructions,
            )
            self.agent_id = agent_info["id"]
            self.agent_name = agent_info["name"]
            logger.info("Coordinator agent initialized: %s", self.agent_id)

    @staticmethod
    def _parse_route(decision: str) -> RoutingKey:
        """Accept only a complete route token; malformed output becomes general."""
        normalized = decision.strip().lower()
        if normalized in SPECIALIST_KEYS:
            return normalized  # type: ignore[return-value]
        return "general"

    async def _get_routing_decision(self, question: str) -> RoutingKey:
        await self.initialize()
        assert self.agent_name is not None

        try:
            conversation = await self.foundry_client.create_thread()
            prompt = (
                "Classify this customer request.\n\n"
                f"Customer request: {question}\n\n"
                "Return exactly one of: support, sales, microsoft_docs, general."
            )
            decision = await self.foundry_client.run_agent(
                agent_name=self.agent_name,
                conversation_id=conversation["id"],
                message=prompt,
            )
            route = self._parse_route(decision)
            if route == "general" and decision.strip().lower() != "general":
                logger.warning("Invalid coordinator route %r; using general", decision)
            return route
        except Exception:
            logger.exception("Coordinator routing failed; using general")
            return "general"

    async def _handle_general_query(self, question: str) -> str:
        prompt = (
            "You are a helpful general customer service assistant. "
            f"A customer asked: {question}\n\n"
            "Provide an accurate, useful response. If information is unavailable, "
            "recommend contacting customer support or visiting the website."
        )
        try:
            response = await asyncio.to_thread(
                self.foundry_client.openai_client.responses.create,
                model=self.foundry_client.model_deployment,
                input=prompt,
            )
            return response.output_text or "I am unable to assist with that question."
        except Exception:
            logger.exception("General response failed")
            return "I am currently unable to process your request."

    async def route_query(self, question: str) -> str:
        """Classify and handle one request, falling back safely on failures."""
        if not isinstance(question, str) or not question.strip():
            raise ValueError("question must be a non-empty string")

        route = await self._get_routing_decision(question)
        specialist = self.specialists.get(route) if route != "general" else None
        if specialist is not None:
            try:
                response = await specialist.handle_query(question)
                if response and response.strip():
                    return response
                logger.warning("Specialist %r returned no response", route)
            except Exception:
                logger.exception("Specialist %r failed", route)

        return await self._handle_general_query(question)
