import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from unittest.mock import patch

from app.config import ConfigurationError
from main import main


class MainTests(unittest.TestCase):
    """验证命令行 demo 与真实模型配置入口。"""

    def test_demo_shows_distinct_one_and_two_worker_plans(self):
        """验证离线 demo 展示订单单任务和物流依赖双任务两种轨迹。"""
        stdout = StringIO()
        with redirect_stdout(stdout):
            result = main(["--demo"])

        output = stdout.getvalue()
        self.assertEqual(result, 0)
        self.assertIn("Order status: one Worker", output)
        self.assertIn("Shipping status: dependent Workers", output)
        self.assertIn('"id": "shipment_lookup"', output)
        self.assertIn("TRK-1001", output)
        self.assertEqual(output.count("Coordinator status: completed"), 2)
        self.assertLess(
            output.index("动态 task plan 已通过校验"),
            output.index("动态委派 subtask=order_lookup"),
        )
        self.assertLess(
            output.index("handoff subtask=shipment_lookup"),
            output.index("Coordinator status: completed", output.index("Shipping status")),
        )

    def test_default_mode_reports_missing_model_configuration(self):
        """验证默认模式请求用户任务并要求 LLM 配置，不偷偷转入 demo。"""
        stderr = StringIO()
        with (
            patch("builtins.input", return_value="Find order status for ORD-1001"),
            patch("main.Settings.from_env", side_effect=ConfigurationError("LLM_API_KEY is not set")),
            redirect_stderr(stderr),
        ):
            result = main([])

        self.assertEqual(result, 2)
        self.assertIn("Configuration error: LLM_API_KEY is not set", stderr.getvalue())

    def test_unknown_cli_argument_prints_usage(self):
        """验证只接受明确的离线 demo 参数。"""
        stderr = StringIO()
        with redirect_stderr(stderr):
            result = main(["--unknown"])

        self.assertEqual(result, 2)
        self.assertIn("Usage: ./run.sh [--demo]", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()