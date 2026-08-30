# Agents

- `base.py`: shared agent initialization and query handling
- `support.py`: FAQ and order status specialist (`SupportAgent`)
- `sales.py`: promotions specialist (`SalesAgent`)
- `microsoft_docs.py`: Microsoft Learn MCP specialist (`MicrosoftDocsAgent`) — backup path
- `shopify.py`: Shopify Storefront MCP specialist (`ShopifyStoreAgent`) — catalog,
  product details, and store policy questions; the actively demoed specialist
- `coordinator.py`: `FoundryCoordinator` — reference LLM routing agent
  (`CoordinatorAgent`) and specialist dispatch (`support` / `sales` /
  `microsoft_docs` / `shopify` / `general`), with fallback to a direct model call
  on any empty or failed specialist response
- `coordinator_prod.py`: `ProductionFoundryCoordinator` — hardened, feature-equal
  variant used by `demo.py`. Same routes, fuzzy decision parsing, `[Routed via
  Coordinator]` prefix, and console progress output as `FoundryCoordinator`, plus
  concurrency-safe one-time init, input validation, off-loop model calls, and
  structured logging. Accepts either a list of specialist agents or a
  `{key: agent}` mapping.

Run the demo from the project root with:

```text
python demo.py
```
