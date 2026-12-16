import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import patch

from app.config import Settings
from app.tools import ToolCatalog, ToolExecutionError, ToolRegistry
from main import main


class ToolCatalogTests(unittest.TestCase):
    """验证工具目录按任务发现不同候选并拒绝无关工具。"""

    def setUp(self):
        """初始化待测工具目录。"""
        self.catalog = ToolCatalog()

    def test_discovers_different_candidates_for_order_and_refund_tasks(self):
        """验证订单任务与退货政策任务发现不同候选工具。"""
        order_tools = self.catalog.discover("Check order shipping status")
        refund_tools = self.catalog.discover("Explain return refund policy")

        self.assertIn("lookup_order", [tool.name for tool in order_tools])
        self.assertNotIn("lookup_return_policy", [tool.name for tool in order_tools])
        self.assertEqual([tool.name for tool in refund_tools], ["lookup_return_policy"])

    def test_registry_rejects_unknown_tools_and_runs_registered_examples(self):
        """验证发现目录不绕过注册表白名单与参数校验。"""
        registry = ToolRegistry()
        with self.assertRaises(ToolExecutionError):
            registry.execute("unlisted", {})
        result = registry.execute("lookup_return_policy", {"topic": "standard"})
        self.assertIn("30 days", result["policy"])

    def test_cli_injects_only_task_relevant_tool_descriptions(self):
        """验证不同任务的发现结果实际改变首次模型请求上下文。"""
        client = unittest.mock.Mock()
        client.complete.return_value = json.dumps(
            {
                "type": "final",
                "category": "policy",
                "summary": "Unused items may be returned within 30 days.",
                "sources": [],
            }
        )
        stdout = StringIO()
        stderr = StringIO()
        with (
            patch(
                "main.Settings.from_env",
                return_value=Settings("test", "https://example.test/v1", "test-model"),
            ),
            patch("main.ModelClient", return_value=client),
            patch("builtins.input", return_value="Explain the return policy"),
            redirect_stdout(stdout),
            redirect_stderr(stderr),
        ):
            result = main()

        self.assertEqual(result, 0)
        first_messages = client.complete.call_args_list[0].args[0]
        system_message = first_messages[0]["content"]
        self.assertIn("lookup_return_policy", system_message)
        self.assertNotIn("lookup_order(order_id", system_message)
        self.assertIn("候选工具：['lookup_return_policy']", stdout.getvalue())
        self.assertEqual(stderr.getvalue(), "")

    def test_rejects_empty_discovery_query(self):
        """验证空任务不能被解释为任意工具发现请求。"""
        with self.assertRaises(ValueError):
            self.catalog.discover(" ")


if __name__ == "__main__":
    unittest.main()