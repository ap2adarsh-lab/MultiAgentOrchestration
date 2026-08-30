import asyncio

from app.agents import (
    FoundrySalesAgent,
    FoundrySupportAgent,
    MicrosoftLearnAgent,
    ProductionFoundryCoordinator,
    ShopifyStoreAgent,
)
from app.foundry_client import AzureAIFoundryAgentsClient


async def main():
    print("=" * 70)
    print("Azure AI Foundry Agents - AI-Powered Coordinator Routing Demo (SDK v2.x)")
    print("=" * 70)

    try:
        print("\nInitializing agents with Azure AI Foundry...")
        foundry_client = AzureAIFoundryAgentsClient()

        support_agent = FoundrySupportAgent("SupportAgent", foundry_client)
        sales_agent = FoundrySalesAgent("SalesAgent", foundry_client)
        docs_agent = MicrosoftLearnAgent("MicrosoftDocsAgent", foundry_client)
        shopify_agent = ShopifyStoreAgent("ShopifyStoreAgent", foundry_client)
        coordinator = ProductionFoundryCoordinator(
            [support_agent, sales_agent, docs_agent, shopify_agent], foundry_client
        )

        await support_agent.initialize()
        await sales_agent.initialize()
        await docs_agent.initialize()
        await shopify_agent.initialize()
        await coordinator.initialize()

        queries = [
                    "What's your return policy?",                   # Should route to Support
                    "What is the status of order 12345?",           # Should route to Support
                    "How long is the warranty on your products?",   # Should route to Support
                    "What are your current promotions?",            # Should route to Sales
                    "Do you have any discounts on electronics?",    # Should route to Sales
                    # "Where can I find the Microsoft Learn documentation for Azure Architecture?",  # Microsoft Docs (disabled; MS Learn MCP kept as backup)
                    "Do you have any wool running shoes, and what colors are in stock?",  # Should route to Shopify (Storefront MCP)
                    "What payment methods do you accept?",          # Should route to General
                    "What are your store hours and locations?"      # Should route to General
        ]
        
        input("Press Enter to start processing customer queries...")
        print(f"Processing {len(queries)} customer queries...\n")

        for index, query in enumerate(queries, 1):
            print(f"\n[Query {index}] Customer: \"{query}\"")
            response = await coordinator.route_query(query)
            print(f"\n[Response]\n{response}")
            await asyncio.sleep(1)

        cleanup_choice = input("Delete all created agents? (Y/N): ").strip().lower()
        if cleanup_choice == "yes" or cleanup_choice == "y":
            await foundry_client.cleanup_agents()
            print("All agents deleted successfully.")
        else:
            print("OK")
    except Exception as error:
        print(f"Error: {error}")
        print("Make sure you have run 'az login', configured .env, and deployed a model.")


if __name__ == "__main__":
    asyncio.run(main())
