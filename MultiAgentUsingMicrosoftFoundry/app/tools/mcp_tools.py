from azure.ai.projects.models import MCPTool


MCP_SERVER_URL = "https://learn.microsoft.com/api/mcp"
MCP_SERVER_LABEL = "mslearn"
MCP_CONNECTION_NAME = "my-mcp-connection"

MCP_TOOL = MCPTool(
    server_label=MCP_SERVER_LABEL,
    server_url=MCP_SERVER_URL,
    require_approval="never",
    project_connection_id=MCP_CONNECTION_NAME,
)
