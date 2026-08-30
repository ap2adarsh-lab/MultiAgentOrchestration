from __future__ import annotations

import asyncio
import logging
from collections.abc import Iterable, Mapping
from typing import Literal

from ..foundry_client import AzureAIFoundryAgentsClient
from .base import BaseFoundryAgent
from .microsoft_docs import MicrosoftLearnAgent
from .sales import FoundrySalesAgent
from .shopify import ShopifyStoreAgent
from .support import FoundrySupportAgent

logger = logging.getLogger(__name__)

RoutingKey = Literal["support", "sales", "microsoft_docs", "shopify", "general"]
SPECIALIST_KEYS = frozenset({"support", "sales", "microsoft_docs", "shopify"})

# Display names used in progress output and the response prefix, matching the
# reference FoundryCoordinator so the demo experience is unchanged.
ROUTE_DISPLAY_NAMES: dict[str, str] = {
    "support": "Support Agent",
    "sales": "Sales Agent",
    "microsoft_docs": "Microsoft Docs Agent",
    "shopify": "Shopify Store Agent",
}

# Maps a specialist agent type to its routing key for list-based construction.
_AGENT_TYPE_TO_KEY: tuple[tuple[type, str], ...] = (
    (FoundrySupportAgent, "support"),
    (FoundrySalesAgent, "sales"),
    (MicrosoftLearnAgent, "microsoft_docs"),
    (ShopifyStoreAgent, "shopify"),
)


class ProductionFoundryCoordinator:
    """Route requests to injected specialists with validated, resilient orchestration.

    Feature parity with :class:`FoundryCoordinator` (support / sales / microsoft_docs
    / shopify / general routing, fuzzy decision parsing, ``[Routed via Coordinator]``
    response prefix, console progress output) plus production hardening: a
    concurrency-safe one-time init, input validation, off-loop model calls, and
    structured logging.
    """

    def __init__(
        self,
        specialists: Mapping[str, BaseFoundryAgent] | Iterable[BaseFoundryAgent],
        foundry_client: AzureAIFoundryAgentsClient,
        *,
        coordinator_name: str = "CoordinatorAgent",
    ):
        resolved = self._resolve_specialists(specialists)
        unknown_keys = set(resolved) - SPECIALIST_KEYS
        if unknown_keys:
            raise ValueError(
                f"Unsupported specialist keys: {sorted(unknown_keys)}. "
                f"Expected: {sorted(SPECIALIST_KEYS)}"
            )

        self.foundry_client = foundry_client
        self.specialists = resolved
        self.coordinator_name = coordinator_name
        self.agent_id: str | None = None
        self.agent_name: str | None = None
        self._initialize_lock = asyncio.Lock()
        self.instructions = """You are a request router for a customer service system.

Classify the customer's request into exactly one of these values:
- support: warranty, returns, shipping, or order status
- sales: promotions, discounts, deals, or special offers
- microsoft_docs: Microsoft Learn documentation questions
- shopify: online store product/catalog questions - finding products, price and
  stock availability, and store return/shipping/warranty policies
- general: anything else

Return only the exact route value. Do not add punctuation, explanation, or formatting."""

    @staticmethod
    def _resolve_specialists(
        specialists: Mapping[str, BaseFoundryAgent] | Iterable[BaseFoundryAgent],
    ) -> dict[str, BaseFoundryAgent]:
        """Accept either a pre-built ``{key: agent}`` mapping or a list of agent
        instances (classified by type, like the reference coordinator)."""
        if isinstance(specialists, Mapping):
            return dict(specialists)

        resolved: dict[str, BaseFoundryAgent] = {}
        for agent in specialists:
            for agent_type, key in _AGENT_TYPE_TO_KEY:
                if isinstance(agent, agent_type):
                    resolved[key] = agent
                    break
            else:
                logger.warning(
                    "Ignoring unrecognized specialist agent of type %s",
                    type(agent).__name__,
                )
        return resolved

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
            print(f"  -> Coordinator Agent initialized (ID: {self.agent_id})")

    @staticmethod
    def _parse_route(decision: str) -> RoutingKey:
        """Prefer an exact route token; fall back to keyword matching so equivalent
        model phrasings ("product", "documentation", ...) route the same as the
        reference coordinator. Anything unrecognized becomes general."""
        normalized = decision.strip().lower()
        if normalized in SPECIALIST_KEYS:
            return normalized  # type: ignore[return-value]

        if "support" in normalized:
            return "support"
        if "sales" in normalized:
            return "sales"
        if "shopify" in normalized or "catalog" in normalized or "product" in normalized:
            return "shopify"
        if (
            "microsoft_docs" in normalized
            or "docs" in normalized
            or "documentation" in normalized
        ):
            return "microsoft_docs"
        return "general"

    async def _get_routing_decision(self, question: str) -> RoutingKey:
        await self.initialize()
        assert self.agent_name is not None

        try:
            conversation = await self.foundry_client.create_thread()
            prompt = (
                "Classify this customer request.\n\n"
                f"Customer request: {question}\n\n"
                "Return exactly one of: support, sales, microsoft_docs, shopify, general."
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

        await self.initialize()

        print("  [Coordinator] Analyzing query...")
        route = await self._get_routing_decision(question)
        print(f"  [Coordinator] Routing decision: {route.upper()}")

        specialist = self.specialists.get(route) if route != "general" else None
        if specialist is not None:
            display_name = ROUTE_DISPLAY_NAMES.get(route, route)
            print(f"  [Coordinator] Forwarding to {display_name}...")
            try:
                response = await specialist.handle_query(question)
                if response and response.strip():
                    return f"[Routed via Coordinator -> {display_name}]\n{response}"
                logger.warning("Specialist %r returned no response", route)
            except Exception:
                logger.exception("Specialist %r failed", route)
            print(f"  [Coordinator] {display_name} failed, falling back to general...")

        print("  [Coordinator] Handling as general query...")
        response = await self._handle_general_query(question)
        return f"[Routed via Coordinator -> General Assistant]\n{response}"
