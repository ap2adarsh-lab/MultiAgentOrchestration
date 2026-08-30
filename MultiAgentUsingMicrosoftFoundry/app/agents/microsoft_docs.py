from ..foundry_client import AzureAIFoundryAgentsClient
from ..tools import MCP_TOOL
from .base import BaseFoundryAgent


class MicrosoftLearnAgent(BaseFoundryAgent):
    def __init__(self, name: str, foundry_client: AzureAIFoundryAgentsClient):
        instructions = """You are an AI agent with access to the Microsoft Learn MCP server.
        Your role is to help users find information in Microsoft's official documentation.
        Use the MCP tool to search and retrieve relevant documentation content.
        Provide clear, concise answers based on the official docs. If you cannot find an answer, politely explain that."""
        super().__init__(name, instructions, foundry_client, [MCP_TOOL])
