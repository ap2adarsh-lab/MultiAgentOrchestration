from azure.ai.projects.models import FunctionTool


FAQ_TOOL = FunctionTool(
    name="lookup_faq",
    description="Look up frequently asked questions about warranty, returns, and shipping",
    parameters={
        "type": "object",
        "properties": {
            "topic": {
                "type": "string",
                "enum": ["warranty", "return", "shipping"],
                "description": "The FAQ topic to look up",
            }
        },
        "required": ["topic"],
        "additionalProperties": False,
    },
    strict=True,
)

ORDER_STATUS_TOOL = FunctionTool(
    name="check_order_status",
    description="Check the status of a customer order",
    parameters={
        "type": "object",
        "properties": {
            "order_id": {
                "type": "string",
                "description": "The order ID to check",
            }
        },
        "required": ["order_id"],
        "additionalProperties": False,
    },
    strict=True,
)

PROMOTIONS_TOOL = FunctionTool(
    name="get_current_promotions",
    description="Get information about current sales and promotions",
    parameters={
        "type": "object",
        "properties": {
            "category": {
                "type": "string",
                "description": "Product category to check for promotions (optional)",
                "enum": ["electronics", "clothing", "home", "all"],
            }
        }
    },
)
