import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    project_endpoint: str
    model_deployment: str = "gpt-4.1-mini"
    shopify_store_domain: str = "your-store.myshopify.com"


def load_settings() -> Settings:
    project_endpoint = os.getenv("AZURE_AI_FOUNDRY_ENDPOINT")
    if not project_endpoint:
        raise ValueError(
            "Azure AI Foundry endpoint not configured. "
            "Please set AZURE_AI_FOUNDRY_ENDPOINT in .env file"
        )

    return Settings(
        project_endpoint=project_endpoint,
        model_deployment=os.getenv("AZURE_AI_MODEL_DEPLOYMENT", "gpt-4.1-mini"),
        shopify_store_domain=os.getenv(
            "SHOPIFY_STORE_DOMAIN", "your-store.myshopify.com"
        ),
    )
