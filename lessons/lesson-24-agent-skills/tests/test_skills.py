import json
import tempfile
import unittest
from pathlib import Path

from app.skills import SkillCatalog, SkillCatalogError, render_skill


def write_skill(root, directory_name, metadata, body):
    """在临时目录写入测试 Skill 包。

    Args:
        root: 临时 Skill 根目录。
        directory_name: Skill 子目录名。
        metadata: JSON frontmatter 对象。
        body: Skill Markdown 正文。
    """
    package = Path(root) / directory_name
    package.mkdir(parents=True)
    (package / "SKILL.md").write_text(
        f"---\n{json.dumps(metadata, ensure_ascii=False, indent=2)}\n---\n{body}\n",
        encoding="utf-8",
    )
    return package


class SkillCatalogTests(unittest.TestCase):
    """验证 Skill 元数据发现与选中后资源加载边界。"""

    def test_discovery_reads_metadata_without_requiring_unselected_resources(self):
        """验证目录只暴露元数据，未选中包的正文和缺失引用不阻塞发现。"""
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_skill(
                root,
                "alpha-skill",
                {
                    "name": "alpha-skill",
                    "description": "Use for alpha tasks.",
                    "references": ["references/not-loaded.md"],
                },
                "UNSELECTED PRIVATE INSTRUCTIONS",
            )
            write_skill(
                root,
                "beta-skill",
                {"name": "beta-skill", "description": "Use for beta tasks."},
                "BETA INSTRUCTIONS",
            )

            descriptors = SkillCatalog(root).discover()

        self.assertEqual([item.name for item in descriptors], ["alpha-skill", "beta-skill"])
        self.assertEqual(descriptors[0].references, ("references/not-loaded.md",))
        self.assertNotIn("UNSELECTED PRIVATE INSTRUCTIONS", repr(descriptors))

    def test_load_reads_only_selected_skill_body_and_declared_references(self):
        """验证加载器读取选中 Skill 的正文/资料而不触及其他包。"""
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            selected_path = write_skill(
                root,
                "shipping-status",
                {
                    "name": "shipping-status",
                    "description": "Use for shipment tracking.",
                    "references": ["references/status-guide.md"],
                },
                "Check the order, then query its shipment.",
            )
            (selected_path / "references").mkdir()
            (selected_path / "references/status-guide.md").write_text(
                "in_transit means the parcel is moving.", encoding="utf-8"
            )
            write_skill(
                root,
                "unselected-skill",
                {
                    "name": "unselected-skill",
                    "description": "Use for another task.",
                    "references": ["references/missing.md"],
                },
                "DO NOT LOAD THIS BODY",
            )
            catalog = SkillCatalog(root)
            descriptors = catalog.discover()
            selected = next(item for item in descriptors if item.name == "shipping-status")

            loaded = catalog.load(selected)
            rendered = render_skill(loaded)

        self.assertIn("Check the order", loaded.instructions)
        self.assertIn("in_transit means", loaded.references["references/status-guide.md"])
        self.assertIn("shipping-status", rendered)
        self.assertNotIn("DO NOT LOAD THIS BODY", rendered)

    def test_rejects_path_traversal_and_non_markdown_references(self):
        """验证 frontmatter 不接受包外路径或非 Markdown 资源。"""
        for reference in ("../secret.md", "/tmp/secret.md", "references/data.json"):
            with self.subTest(reference=reference):
                with tempfile.TemporaryDirectory() as temporary_directory:
                    root = Path(temporary_directory)
                    write_skill(
                        root,
                        "unsafe-skill",
                        {
                            "name": "unsafe-skill",
                            "description": "Unsafe test.",
                            "references": [reference],
                        },
                        "Instructions.",
                    )

                    with self.assertRaises(SkillCatalogError):
                        SkillCatalog(root).discover()

    def test_rejects_package_name_mismatch(self):
        """验证 Skill 名称必须匹配包目录名。"""
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_skill(
                root,
                "folder-name",
                {"name": "different-name", "description": "Mismatch."},
                "Body.",
            )
            with self.assertRaisesRegex(SkillCatalogError, "must match package directory"):
                SkillCatalog(root).discover()

    def test_rejects_missing_selected_reference_and_invalid_frontmatter(self):
        """验证被选资源缺失及非 JSON frontmatter 会明确失败。"""
        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            write_skill(
                root,
                "missing-reference",
                {
                    "name": "missing-reference",
                    "description": "Missing reference test.",
                    "references": ["references/missing.md"],
                },
                "Instructions.",
            )
            catalog = SkillCatalog(root)
            descriptor = catalog.discover()[0]
            with self.assertRaisesRegex(SkillCatalogError, "missing or outside"):
                catalog.load(descriptor)

        with tempfile.TemporaryDirectory() as temporary_directory:
            root = Path(temporary_directory)
            package = root / "invalid-skill"
            package.mkdir()
            (package / "SKILL.md").write_text(
                "---\nname: invalid-skill\ndescription: Not JSON\n---\nBody.\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(SkillCatalogError, "must be a JSON object"):
                SkillCatalog(root).discover()


if __name__ == "__main__":
    unittest.main()