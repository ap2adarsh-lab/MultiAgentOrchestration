from ..foundry_client import AzureAIFoundryAgentsClient
from ..tools import PROMOTIONS_TOOL
from .base import BaseFoundryAgent


class FoundrySalesAgent(BaseFoundryAgent):
    def __init__(self, name: str, foundry_client: AzureAIFoundryAgentsClient):
        instructions = """You are a sales specialist focused on promotions and discounts.
        Help customers find the best deals and understand our current offers.
        Use the available tools to provide accurate promotion information.
        Be enthusiastic and helpful while staying accurate about what's available."""
        super().__init__(name, instructions, foundry_client, [PROMOTIONS_TOOL])
