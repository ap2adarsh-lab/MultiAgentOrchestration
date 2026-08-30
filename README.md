# MultiAgentOrchestration

A hands-on reference for **multi-agent orchestration on the Microsoft Agent Framework
(Azure AI Foundry Agents SDK, v2.x)**, built around a retail customer-service use case.

A single **coordinator agent** uses an LLM to classify each customer query and route it
to the right specialist agent. Specialists answer using either local function tools or
remote **MCP servers** (Shopify Storefront and Microsoft Learn), and anything that
doesn't fit — or any specialist that returns nothing — falls back to a direct model call.

## What this project demonstrates

- **LLM-based routing** – a coordinator that turns a free-text query into one route.
- **Specialist agents** – focused agents, each with their own instructions and tools.
- **Function tools** – local Python handlers (`lookup_faq`, `check_order_status`, `get_current_promotions`) backed by in-memory demo data.
- **MCP integration** – agents calling remote MCP servers as tools:
  - Shopify Storefront MCP (`https://<store>/api/mcp`) – live catalog, product details, store policies (active demo path).
  - Microsoft Learn MCP (`https://learn.microsoft.com/api/mcp`) – documentation lookup (kept as a backup route).
- **Resilient orchestration** – validated routes, safe fallback to a general assistant, and a hardened coordinator variant.

## Architecture

Two Mermaid diagrams under [`MultiAgentUsingMicrosoftFoundry/architecture/`](MultiAgentUsingMicrosoftFoundry/architecture/):

| Diagram | Shows |
| --- | --- |
| [`user_query_flow.mmd`](MultiAgentUsingMicrosoftFoundry/architecture/user_query_flow.mmd) | Per-query path: routing decision, specialist + tool calls, empty/error fallback to General, final response. |
| [`multi_agent_flow.mmd`](MultiAgentUsingMicrosoftFoundry/architecture/multi_agent_flow.mmd) | System view: demo runner → Foundry client → agent definitions, the tool layer, and the data sources behind each tool. |

Per-query routing flow (from `user_query_flow.mmd`):

```mermaid
flowchart TD
    User[User Query] --> Coordinator[CoordinatorAgent.route_query]
    Coordinator -->|LLM returns one route word| Router{Which specialist?}

    Router -->|support| Support[SupportAgent]
    Router -->|sales| Sales[SalesAgent]
    Router -->|microsoft_docs| Docs[MicrosoftDocsAgent - backup]
    Router -->|shopify| Shop[ShopifyStoreAgent]
    Router -->|general / unclear| General[General Assistant<br/>direct model call]

    Support --> FAQ[lookup_faq]
    Support --> Order[check_order_status]
    Sales --> Promo[get_current_promotions]
    Docs --> MCP[Microsoft Learn MCP]
    Shop --> ShopSearch[search_catalog]
    Shop --> ShopDetails[get_product_details]
    Shop --> ShopPolicy[search_shop_policies_and_faqs]

    FAQ --> SupportResp[Support Answer]
    Order --> SupportResp
    Promo --> SalesResp[Sales Answer]
    MCP --> DocsResp[Docs Answer]
    ShopSearch --> ShopResp[Shopify Answer]
    ShopDetails --> ShopResp
    ShopPolicy --> ShopResp
    General --> GeneralResp[General Answer]

    SupportResp -->|empty / error| General
    SalesResp -->|empty / error| General
    DocsResp -->|empty / error| General
    ShopResp -->|empty / error| General

    SupportResp --> Final[Final Response<br/>prefixed 'Routed via Coordinator -> ...']
    SalesResp --> Final
    DocsResp --> Final
    ShopResp --> Final
    GeneralResp --> Final
```

## Agents & tools

| Agent | Route | Tools | Handles |
| --- | --- | --- | --- |
| `CoordinatorAgent` | — | LLM classification | Picks exactly one route per query |
| `SupportAgent` | `support` | `lookup_faq`, `check_order_status` | Warranty, returns, shipping, order status |
| `SalesAgent` | `sales` | `get_current_promotions` | Promotions, discounts, deals |
| `ShopifyStoreAgent` | `shopify` | Shopify Storefront MCP | Product search, price/stock, store policies |
| `MicrosoftDocsAgent` | `microsoft_docs` | Microsoft Learn MCP | Docs lookup (backup path) |
| General Assistant | `general` / fallback | Direct model call | Everything else, or any empty/failed specialist reply |

## Project structure

```
MultiAgentUsingMicrosoftFoundry/
├─ demo.py                  # Entry point: builds agents, runs sample customer queries
├─ requirements.txt
├─ .env                     # Azure + Shopify configuration (not committed)
├─ architecture/            # Mermaid (.mmd) diagrams
└─ app/
   ├─ config.py             # Env-driven Settings
   ├─ foundry_client.py     # Azure AI Foundry wrapper: agents, threads, runs, tool calls
   ├─ agents/
   │  ├─ coordinator.py         # FoundryCoordinator – reference router
   │  ├─ coordinator_prod.py    # ProductionFoundryCoordinator – hardened router (used by demo.py)
   │  ├─ support.py / sales.py / shopify.py / microsoft_docs.py
   │  └─ base.py                # Shared agent init + query handling
   └─ tools/
      ├─ function_tools.py  # Local function tools + in-memory demo data
      └─ mcp_tools.py       # Shopify Storefront MCP (active) + Microsoft Learn MCP (backup)
```

> `demo.py` runs `ProductionFoundryCoordinator`: same routes and behaviour as the
> reference `FoundryCoordinator`, plus concurrency-safe init, input validation, and
> structured logging.

## Prerequisites

- Python 3.10+
- An **Azure AI Foundry** project with a deployed chat model (default: `gpt-4.1-mini`)
- Azure CLI signed in: `az login` (auth uses `DefaultAzureCredential`)
- *(Optional)* A Foundry project connection named `my-mcp-connection` for the Microsoft Learn MCP route

## Setup

```bash
cd MultiAgentUsingMicrosoftFoundry
python -m venv .venv
.venv\Scripts\activate         # Windows;  source .venv/bin/activate on macOS/Linux
pip install -r requirements.txt
```

Create `.env` in `MultiAgentUsingMicrosoftFoundry/`:

```dotenv
AZURE_AI_FOUNDRY_ENDPOINT=https://<your-project>.services.ai.azure.com/api/projects/<project>
AZURE_AI_MODEL_DEPLOYMENT=gpt-4.1-mini
SHOPIFY_STORE_DOMAIN=www.allbirds.com   # any storefront exposing /api/mcp
```

| Variable | Required | Default |
| --- | --- | --- |
| `AZURE_AI_FOUNDRY_ENDPOINT` | Yes | — |
| `AZURE_AI_MODEL_DEPLOYMENT` | No | `gpt-4.1-mini` |
| `SHOPIFY_STORE_DOMAIN` | No | `your-store.myshopify.com` |

## Run the demo

```bash
cd MultiAgentUsingMicrosoftFoundry
python demo.py
```

The demo initializes every agent, sends a set of sample queries (support, sales,
shopify, and general), prints each routing decision and answer, then offers to delete
the agents it created in the Foundry project.

## Notes

- The Shopify Storefront MCP path is the active demo; the Microsoft Learn MCP route is
  wired up but its sample query is commented out in `demo.py` by default.
- Function-tool data (FAQ, orders, promotions) is in-memory sample data for the demo.

## From demo to production

This repo is a learning demo. To run it as a real service, the main gaps to close are:

- **Data layer** – replace the in-memory FAQ/orders/promotions with real sources
  (database, order-management system, CMS) behind the same tool interfaces, with
  caching and timeouts on outbound calls.
- **Service layer** – put a backend API (e.g. FastAPI) in front of the coordinator and
  a separate frontend (chat UI); expose `route_query` as an authenticated endpoint
  rather than a script.
- **Agent lifecycle** – provision agents once at startup or via infrastructure-as-code
  and reference them by name/version, instead of creating them on every run.
- **Conversation state** – persist threads per user/session so conversations have memory.
- **Config & secrets** – load settings from a secret store (e.g. Key Vault) and use a
  managed identity instead of a local `.env` and `az login`.
- **Resilience** – add retries, circuit breakers, and rate limiting around MCP/model
  calls; keep the general-assistant fallback as the safety net.
- **Observability** – ship the existing structured logs plus tracing and metrics
  (OpenTelemetry) to monitor routing accuracy, latency, and cost.
- **Quality gates** – a routing eval set (query → expected route) run in CI, plus input
  validation and PII handling on user text.
- **Deployment** – containerize, run behind autoscaling, and wire up CI/CD.
