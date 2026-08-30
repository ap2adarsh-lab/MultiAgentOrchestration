from typing import Optional

from ..foundry_client import AzureAIFoundryAgentsClient


class BaseFoundryAgent:
    """Base class for specialist agents."""

    def __init__(
        self,
        name: str,
        instructions: str,
        foundry_client: AzureAIFoundryAgentsClient,
        tools: list | None = None,
    ):
        self.name = name
        self.foundry_client = foundry_client
        self.agent_id = None
        self.agent_name = None
        self.instructions = instructions
        self.tools = tools or []

    async def initialize(self):
        agent_info = await self.foundry_client.create_agent(
            name=self.name,
            instructions=self.instructions,
            tools=self.tools,
        )
        self.agent_id = agent_info["id"]
        self.agent_name = agent_info["name"]
        print(f"  -> {self.name} initialized (ID: {self.agent_id})")

    async def handle_query(self, question: str) -> Optional[str]:
        if not self.agent_name:
            await self.initialize()

        try:
            thread_info = await self.foundry_client.create_thread()
            response = await self.foundry_client.run_agent(
                agent_name=self.agent_name,
                conversation_id=thread_info["id"],
                message=question,
            )
            return response if response and response.strip() else None
        except Exception as error:
            print(f"{self.name} error: {error}")
            return None
