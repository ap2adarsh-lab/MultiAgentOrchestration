# Tools

- `function_tools.py`: FAQ, order status, and promotions function schemas
  (`lookup_faq`, `check_order_status`, `get_current_promotions`). The actual
  data is served from in-memory dicts in
  `foundry_client.AzureAIFoundryAgentsClient._execute_function_call`.
- `mcp_tools.py`: MCP server configuration
  - `SHOPIFY_MCP_TOOL` (active): Shopify Storefront MCP at
    `https://<SHOPIFY_STORE_DOMAIN>/api/mcp` — `search_catalog`,
    `get_product_details`, `search_shop_policies_and_faqs`, `get_cart`,
    `update_cart`. Used by `ShopifyStoreAgent`.
  - `MCP_TOOL` (backup): Microsoft Learn MCP at `https://learn.microsoft.com/api/mcp`.
    Still wired into `MicrosoftLearnAgent`, kept as a fallback path.
