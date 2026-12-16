from typing import Callable, Dict, Mapping


class MCPProtocolError(RuntimeError):
    """表示 MCP JSON-RPC 消息或响应不符合本课支持的协议子集。"""


class MCPClient:
    """通过注入的同步 transport 发送 MCP JSON-RPC 请求。"""

    PROTOCOL_VERSION = "2024-11-05"

    def __init__(self, transport: Callable[[Mapping[str, object]], Mapping[str, object]]):
        """初始化同步 JSON-RPC transport。

        Args:
            transport: 接收请求字典并返回响应字典的本地或远程适配器。
        """
        self._transport = transport
        self._next_id = 1
        self._initialized = False

    def initialize(self) -> Dict[str, object]:
        """执行 MCP initialize 并校验 Server 协议响应。

        Returns:
            Server initialize result。

        Raises:
            MCPProtocolError: Server 协议版本或能力字段无效时抛出。
        """
        result = self._request(
            "initialize",
            {
                "protocolVersion": self.PROTOCOL_VERSION,
                "capabilities": {},
                "clientInfo": {"name": "lesson-18-client", "version": "1.0"},
            },
        )
        if result.get("protocolVersion") != self.PROTOCOL_VERSION:
            raise MCPProtocolError("server returned an unsupported protocol version")
        if not isinstance(result.get("capabilities"), dict):
            raise MCPProtocolError("server capabilities must be an object")
        self._initialized = True
        return result

    def list_tools(self) -> list:
        """调用 tools/list 并返回 MCP 工具描述列表。

        Returns:
            MCP tools/list result 中的工具描述。

        Raises:
            MCPProtocolError: 未初始化或 Server 响应结构无效时抛出。
        """
        self._require_initialized()
        result = self._request("tools/list", {})
        tools = result.get("tools")
        if not isinstance(tools, list) or any(not isinstance(tool, dict) for tool in tools):
            raise MCPProtocolError("tools/list result must contain an array of objects")
        return tools

    def call_tool(self, name: str, arguments: Dict[str, object]) -> Dict[str, object]:
        """调用 tools/call 并提取结构化结果或 JSON 文本结果。

        Args:
            name: Server 提供的工具名称。
            arguments: 工具参数对象。

        Returns:
            工具结果字典。

        Raises:
            MCPProtocolError: 未初始化、Server 返回错误或结果不是对象时抛出。
        """
        self._require_initialized()
        result = self._request("tools/call", {"name": name, "arguments": arguments})
        if result.get("isError") is True:
            raise MCPProtocolError(f"MCP tool failed: {result.get('content', [])}")
        structured = result.get("structuredContent")
        if isinstance(structured, dict):
            return structured
        content = result.get("content")
        if isinstance(content, list) and content and isinstance(content[0], dict):
            text = content[0].get("text")
            if isinstance(text, str):
                import json

                try:
                    payload = json.loads(text)
                except json.JSONDecodeError as error:
                    raise MCPProtocolError("MCP tool text result must contain JSON") from error
                if isinstance(payload, dict):
                    return payload
        raise MCPProtocolError("MCP tool result must contain an object")

    def _request(self, method: str, params: Dict[str, object]) -> Dict[str, object]:
        """发送单条 JSON-RPC 请求并检查响应 ID 与错误字段。

        Args:
            method: JSON-RPC 方法名。
            params: 方法参数对象。

        Returns:
            JSON-RPC result 对象。

        Raises:
            MCPProtocolError: transport 失败或响应结构不符合约定时抛出。
        """
        request_id = self._next_id
        self._next_id += 1
        response = self._transport(
            {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}
        )
        if not isinstance(response, Mapping) or response.get("jsonrpc") != "2.0":
            raise MCPProtocolError("response must be a JSON-RPC 2.0 object")
        if response.get("id") != request_id:
            raise MCPProtocolError("response ID does not match request")
        if "error" in response:
            raise MCPProtocolError(f"JSON-RPC error: {response['error']}")
        result = response.get("result")
        if not isinstance(result, dict):
            raise MCPProtocolError("response result must be an object")
        return result

    def _require_initialized(self) -> None:
        """确保工具方法仅在 initialize 成功后调用。

        Raises:
            MCPProtocolError: 尚未初始化时抛出。
        """
        if not self._initialized:
            raise MCPProtocolError("MCP client is not initialized")