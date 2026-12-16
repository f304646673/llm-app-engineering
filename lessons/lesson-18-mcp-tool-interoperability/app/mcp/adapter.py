from typing import Dict, Iterable, List

from app.mcp.client import MCPClient, MCPProtocolError
from app.tools.catalog import ToolDescriptor
from app.tools.registry import ToolExecutionError


class MCPToolAdapter:
    """将 MCP Server 的工具清单和调用映射到 Lesson 17 内部接口。"""

    def __init__(self, client: MCPClient):
        """初始化 MCP 客户端适配器。

        Args:
            client: 已初始化或待初始化的 MCP 客户端。
        """
        self.client = client
        self._descriptors = None

    def initialize(self) -> Dict[str, object]:
        """初始化底层 MCP 连接。

        Returns:
            MCP Server 的初始化信息。
        """
        return self.client.initialize()

    def list_tools(self) -> List[ToolDescriptor]:
        """读取 Server 工具清单并映射为本地目录描述。

        Returns:
            可由 Lesson 17 ToolCatalog 搜索的描述列表。

        Raises:
            ToolExecutionError: MCP 工具 schema 缺少必需名称或描述时抛出。
        """
        descriptors = []
        for item in self.client.list_tools():
            name = item.get("name")
            description = item.get("description", "")
            schema = item.get("inputSchema", {})
            properties = schema.get("properties", {}) if isinstance(schema, dict) else {}
            required = schema.get("required", []) if isinstance(schema, dict) else []
            if not isinstance(name, str) or not name or not isinstance(description, str):
                raise ToolExecutionError("MCP tool requires a name and description")
            if not isinstance(properties, dict) or len(properties) != 1:
                raise ToolExecutionError(f"MCP tool {name} must have one input property")
            argument_name = next(iter(properties))
            if not isinstance(argument_name, str) or required != [argument_name]:
                raise ToolExecutionError(f"MCP tool {name} must require its single input")
            trigger_terms = set(name.replace("_", " ").casefold().split())
            trigger_terms.update(description.casefold().replace(".", " ").split())
            descriptors.append(
                ToolDescriptor(name, description, argument_name, trigger_terms)
            )
        self._descriptors = descriptors
        return list(descriptors)

    def descriptions(self, tool_names: Iterable[str]) -> str:
        """返回已从 Server 发现的候选工具说明。

        Args:
            tool_names: 本轮任务选中的 MCP 工具名称。

        Returns:
            模型上下文使用的候选工具说明文本。

        Raises:
            ToolExecutionError: 请求的工具未由 Server 提供时抛出。
        """
        available = self._descriptors if self._descriptors is not None else self.list_tools()
        descriptors = {tool.name: tool for tool in available}
        names = list(tool_names)
        if set(names) - set(descriptors):
            raise ToolExecutionError("candidate tools must come from MCP tools/list")
        return "\n".join(
            f"Available tool: {name}({descriptors[name].argument_name}: string). "
            f"{descriptors[name].description}"
            for name in names
        )

    def execute(self, name: str, arguments: Dict[str, object]) -> Dict[str, object]:
        """通过 MCP tools/call 执行已发现工具。

        Args:
            name: MCP Server 工具名。
            arguments: 当前任务工具参数。

        Returns:
            Server 返回的结构化工具结果。
        """
        try:
            return self.client.call_tool(name, arguments)
        except MCPProtocolError as error:
            raise ToolExecutionError(str(error)) from error