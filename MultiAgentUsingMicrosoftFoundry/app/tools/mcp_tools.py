from azure.ai.projects.models import MCPTool

from ..config import load_settings

# ---------------------------------------------------------------------------
# BACKUP: Microsoft Learn MCP server
# Still wired into MicrosoftLearnAgent (app/agents/microsoft_docs.py), but the
# Shopify Storefront agent is the primary demo path now; the MS Learn route is
# kept as a fallback. demo.py leaves its sample query commented out by default.
# ---------------------------------------------------------------------------
MCP_SERVER_URL = "https://learn.microsoft.com/api/mcp"
MCP_SERVER_LABEL = "mslearn"
MCP_CONNECTION_NAME = "my-mcp-connection"

MCP_TOOL = MCPTool(
    server_label=MCP_SERVER_LABEL,
    server_url=MCP_SERVER_URL,
    require_approval="never",
    project_connection_id=MCP_CONNECTION_NAME,
)


# ---------------------------------------------------------------------------
# ACTIVE: Shopify Storefront MCP server
# Most Shopify storefronts expose a public, unauthenticated MCP endpoint at
# https://<store-domain>/api/mcp . Tools exposed:
#   - search_catalog               (product search)
#   - get_product_details          (variants, price, availability)
#   - search_shop_policies_and_faqs (returns / shipping / warranty policy text)
#   - get_cart / update_cart
# Set SHOPIFY_STORE_DOMAIN in .env to point at a real store. Verify a candidate
# with:  curl -sX POST https://<domain>/api/mcp -H "Content-Type: application/json"
#          -H "Accept: application/json, text/event-stream"
#          --data '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
# Known-working public stores: www.allbirds.com, www.kith.com, www.brooklinen.com
# ---------------------------------------------------------------------------
_settings = load_settings()

SHOPIFY_MCP_SERVER_LABEL = "shopify_storefront"
SHOPIFY_MCP_SERVER_URL = f"https://{_settings.shopify_store_domain}/api/mcp"

SHOPIFY_MCP_TOOL = MCPTool(
    server_label=SHOPIFY_MCP_SERVER_LABEL,
    server_url=SHOPIFY_MCP_SERVER_URL,
    require_approval="never",
)
