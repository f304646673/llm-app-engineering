import unittest

from app.mcp import MCPClient, MCPProtocolError, MCPToolAdapter
from app.mcp.testing import InMemoryMCPServer
from app.tools import ToolCatalog


class MCPClientTests(unittest.TestCase):
    """验证 MCP JSON-RPC 工具发现和调用协议子集。"""

    def test_initializes_lists_discovers_and_calls_in_protocol_order(self):
        """验证 initialize、tools/list 和 tools/call 顺序及结构化结果。"""
        server = InMemoryMCPServer()
        client = MCPClient(server.handle)
        adapter = MCPToolAdapter(client)

        adapter.initialize()
        descriptors = adapter.list_tools()
        candidates = ToolCatalog(descriptors).discover("Check order shipping status")
        result = adapter.execute("lookup_order", {"order_id": "ORD-1001"})

        self.assertEqual(
            [request["method"] for request in server.requests],
            ["initialize", "tools/list", "tools/call"],
        )
        self.assertEqual([request["id"] for request in server.requests], [1, 2, 3])
        self.assertEqual([tool.name for tool in candidates], ["lookup_order"])
        self.assertEqual(result["tracking_number"], "TRK-1001")
        self.assertEqual(server.requests[-1]["params"]["arguments"], {"order_id": "ORD-1001"})

    def test_rejects_tools_call_before_initialization(self):
        """验证未完成 initialize 时不能请求工具列表或调用工具。"""
        client = MCPClient(InMemoryMCPServer().handle)
        with self.assertRaisesRegex(MCPProtocolError, "not initialized"):
            client.list_tools()

    def test_rejects_json_rpc_error_and_mismatched_response_id(self):
        """验证 JSON-RPC 错误和响应 ID 不匹配均明确失败。"""
        error_client = MCPClient(
            lambda request: {
                "jsonrpc": "2.0",
                "id": request["id"],
                "error": {"code": -32601, "message": "Method not found"},
            }
        )
        with self.assertRaisesRegex(MCPProtocolError, "JSON-RPC error"):
            error_client.initialize()

        mismatch_client = MCPClient(
            lambda request: {"jsonrpc": "2.0", "id": 99, "result": {}}
        )
        with self.assertRaisesRegex(MCPProtocolError, "ID does not match"):
            mismatch_client.initialize()

    def test_rejects_server_tool_call_error(self):
        """验证 MCP tools/call 的 isError 响应映射为协议错误。"""
        server = InMemoryMCPServer()
        client = MCPClient(server.handle)
        client.initialize()

        with self.assertRaisesRegex(MCPProtocolError, "MCP tool failed"):
            client.call_tool("missing_tool", {})


if __name__ == "__main__":
    unittest.main()