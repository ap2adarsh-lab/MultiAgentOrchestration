from ..foundry_client import AzureAIFoundryAgentsClient
from ..tools import FAQ_TOOL, ORDER_STATUS_TOOL
from .base import BaseFoundryAgent


class FoundrySupportAgent(BaseFoundryAgent):
    def __init__(self, name: str, foundry_client: AzureAIFoundryAgentsClient):
        instructions = """You are a customer support specialist. Your role is to help customers with:
        1. General FAQ questions (warranty, returns, shipping)
        2. Order status inquiries

        Use the available tools to provide accurate information. Be helpful, professional, and empathetic.
        If you cannot help with something, politely explain your limitations and suggest contacting general support."""
        super().__init__(name, instructions, foundry_client, [FAQ_TOOL, ORDER_STATUS_TOOL])
