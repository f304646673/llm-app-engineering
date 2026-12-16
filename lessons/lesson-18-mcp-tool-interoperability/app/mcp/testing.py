from typing import Dict, Mapping

from app.mcp.client import MCPClient
from app.mcp.adapter import MCPToolAdapter
from app.tools.registry import ToolRegistry


class InMemoryMCPServer:
    """通过 JSON-RPC 字典消息模拟支持工具发现和调用的 MCP Server。"""

    def __init__(self):
        """初始化可记录请求顺序的本地只读示例 Server。"""
        self.requests = []
        self.registry = ToolRegistry()
        self.tools = [
            self._tool("lookup_order", "Look up order status.", "order_id", "ORD-1001"),
            self._tool("lookup_shipment", "Look up shipment tracking.", "tracking_number", "TRK-1001"),
            self._tool("lookup_return_policy", "Look up return policy.", "topic", "standard"),
        ]

    @staticmethod
    def _tool(name: str, description: str, argument_name: str, example: str) -> Dict[str, object]:
        """构造具有单一必需字符串参数的 MCP 工具 schema。

        Args:
            name: Server 工具名。
            description: 工具用途说明。
            argument_name: 唯一参数名称。
            example: schema 中的示例参数值。

        Returns:
            符合 MCP tools/list 形状的工具对象。
        """
        return {
            "name": name,
            "description": description,
            "inputSchema": {
                "type": "object",
                "properties": {argument_name: {"type": "string", "examples": [example]}},
                "required": [argument_name],
            },
        }

    def handle(self, request: Mapping[str, object]) -> Dict[str, object]:
        """处理本课支持的 MCP JSON-RPC 方法。

        Args:
            request: MCPClient 发送的 JSON-RPC 请求对象。

        Returns:
            匹配请求 ID 的 JSON-RPC result 或 error 响应。
        """
        self.requests.append(dict(request))
        method = request.get("method")
        params = request.get("params", {})
        request_id = request.get("id")
        if method == "initialize":
            result = {
                "protocolVersion": params.get("protocolVersion"),
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "lesson-18-local-server", "version": "1.0"},
            }
        elif method == "tools/list":
            result = {"tools": self.tools}
        elif method == "tools/call":
            try:
                content = self.registry.execute(params.get("name"), params.get("arguments"))
            except ValueError as error:
                return {
                    "jsonrpc": "2.0",
                    "id": request_id,
                    "result": {"isError": True, "content": [{"type": "text", "text": str(error)}]},
                }
            result = {"content": [], "structuredContent": content, "isError": False}
        else:
            return {
                "jsonrpc": "2.0",
                "id": request_id,
                "error": {"code": -32601, "message": "Method not found"},
            }
        return {"jsonrpc": "2.0", "id": request_id, "result": result}


def create_local_adapter():
    """创建连接到当前进程内 MCP mock Server 的 adapter。

    Returns:
        包含 adapter 与可检查请求轨迹的 mock Server。
    """
    server = InMemoryMCPServer()
    adapter = MCPToolAdapter(MCPClient(server.handle))
    adapter.initialize()
    return adapter, server