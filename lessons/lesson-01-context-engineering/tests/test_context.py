import unittest

from app.context import ContextBuilder
from main import CUSTOMER_SUPPORT_INSTRUCTIONS


class ContextBuilderTests(unittest.TestCase):
    """验证上下文消息组装及空输入校验。"""

    def test_builds_system_context_and_user_message(self):
        """验证指令、背景和用户输入被放入正确角色消息。"""
        builder = ContextBuilder(
            instructions="You are a support assistant.",
            background="Support is open on weekdays.",
        )

        messages = builder.build_messages("When are you open?")

        self.assertEqual(messages[0]["role"], "system")
        self.assertIn("You are a support assistant.", messages[0]["content"])
        self.assertIn("Support is open on weekdays.", messages[0]["content"])
        self.assertEqual(
            messages[1], {"role": "user", "content": "When are you open?"}
        )

    def test_omits_empty_background(self):
        """验证未提供背景时 system 消息只包含应用指令。"""
        builder = ContextBuilder(instructions="Be concise.")

        messages = builder.build_messages("Hello")

        self.assertEqual(messages[0]["content"], "Be concise.")

    def test_rejects_empty_instructions_and_input(self):
        """验证空指令和空用户输入均抛出 ValueError。"""
        with self.assertRaisesRegex(ValueError, "instructions"):
            ContextBuilder("  ")

        builder = ContextBuilder("Be concise.")
        with self.assertRaisesRegex(ValueError, "user_input"):
            builder.build_messages("  ")

    def test_example_prompt_requires_long_chinese_responses(self):
        """验证客服示例的中文长回复要求进入 system 消息。"""
        builder = ContextBuilder(instructions=CUSTOMER_SUPPORT_INSTRUCTIONS)

        messages = builder.build_messages("When are you open?")

        self.assertEqual(messages[0]["role"], "system")
        self.assertIn("written in Chinese", messages[0]["content"])
        self.assertIn("more than 100 Chinese characters", messages[0]["content"])


if __name__ == "__main__":
    unittest.main()