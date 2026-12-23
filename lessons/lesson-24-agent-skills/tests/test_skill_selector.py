import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from app.model import ModelClient
from app.skills import SkillCatalog, SkillSelectionError, SkillSelector


class SkillSelectorTests(unittest.TestCase):
    """验证模型只接收轻量目录并只能选择本地已发现 Skill。"""

    def setUp(self):
        """创建包含说明和引用资料的本地 Skill 目录。"""
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        root = Path(self.temporary_directory.name)
        package = root / "shipping-status"
        (package / "references").mkdir(parents=True)
        (package / "SKILL.md").write_text(
            "---\n"
            + json.dumps(
                {
                    "name": "shipping-status",
                    "description": "Check order and shipment status.",
                    "references": ["references/shipping.md"],
                }
            )
            + "\n---\nSECRET FULL SKILL INSTRUCTIONS\n",
            encoding="utf-8",
        )
        (package / "references/shipping.md").write_text(
            "SECRET SHIPPING REFERENCE", encoding="utf-8"
        )
        self.descriptors = SkillCatalog(root).discover()

    def test_selection_request_contains_only_task_and_skill_metadata(self):
        """验证模型选择请求包含任务/名称/描述，但不含正文或引用内容。"""
        client = Mock(spec=ModelClient)
        client.complete.return_value = '{"skill":"shipping-status"}'

        selected = SkillSelector().select(
            client, "Find shipping status for ORD-1001", self.descriptors
        )

        self.assertEqual(selected, self.descriptors[0])
        messages = client.complete.call_args.args[0]
        selection_input = messages[1]["content"]
        self.assertIn("shipping-status", selection_input)
        self.assertIn("Check order and shipment status.", selection_input)
        self.assertNotIn("SECRET FULL SKILL INSTRUCTIONS", str(messages))
        self.assertNotIn("SECRET SHIPPING REFERENCE", str(messages))

    def test_null_selection_skips_skill(self):
        """验证模型可以返回 null 以继续基础规划流程。"""
        client = Mock(spec=ModelClient)
        client.complete.return_value = '{"skill":null}'

        selected = SkillSelector().select(client, "A general question", self.descriptors)

        self.assertIsNone(selected)

    def test_empty_catalog_does_not_call_model(self):
        """验证无 Skill 时不产生无意义的模型选择请求。"""
        client = Mock(spec=ModelClient)

        selected = SkillSelector().select(client, "A general question", [])

        self.assertIsNone(selected)
        client.complete.assert_not_called()

    def test_rejects_unknown_name_and_malformed_responses(self):
        """验证模型不得编造目录外名称或返回额外结构。"""
        invalid_responses = (
            '{"skill":"invented-skill"}',
            '{"skill":"shipping-status","reason":"looks useful"}',
            '{"skill":"   "}',
            "not json",
        )
        for response in invalid_responses:
            with self.subTest(response=response):
                client = Mock(spec=ModelClient)
                client.complete.return_value = response
                with self.assertRaises(SkillSelectionError):
                    SkillSelector().select(client, "Track an order", self.descriptors)

    def test_rejects_empty_task(self):
        """验证选择器拒绝空任务文本。"""
        client = Mock(spec=ModelClient)

        with self.assertRaisesRegex(ValueError, "task must not be empty"):
            SkillSelector().select(client, "  ", self.descriptors)


if __name__ == "__main__":
    unittest.main()