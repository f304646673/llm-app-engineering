import json
import re
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Dict, List, Tuple


class SkillCatalogError(ValueError):
    """表示 Skill 元数据、包内容或引用资源不符合本课契约。"""


@dataclass(frozen=True)
class SkillDescriptor:
    """保存发现阶段可见的 Skill 名称、描述和包位置。"""

    name: str
    description: str
    package_path: Path
    references: Tuple[str, ...]


@dataclass(frozen=True)
class LoadedSkill:
    """保存被选中 Skill 的操作说明和已加载参考资料。"""

    descriptor: SkillDescriptor
    instructions: str
    references: Dict[str, str]


class SkillCatalog:
    """发现本地 Skill 元数据，并只加载调用方选中的 Skill 包。"""

    _NAME_PATTERN = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*\Z")

    def __init__(self, root: Path):
        """初始化本地 Skill 根目录。

        Args:
            root: 每个直接子目录对应一个 Skill 包的目录。
        """
        self.root = Path(root)

    def discover(self) -> List[SkillDescriptor]:
        """按名称顺序发现 Skill，只读取每个包的 JSON frontmatter。

        Returns:
            可供模型选择的名称、描述和资源声明列表。

        Raises:
            SkillCatalogError: 根目录、包入口、frontmatter 或名称无效时抛出。
        """
        if not self.root.is_dir():
            raise SkillCatalogError(f"Skill directory does not exist: {self.root}")
        try:
            package_paths = sorted(
                (path for path in self.root.iterdir() if path.is_dir()),
                key=lambda path: path.name,
            )
        except OSError as error:
            raise SkillCatalogError(f"Could not read Skill directory: {self.root}") from error

        descriptors = []
        for package_path in package_paths:
            if package_path.is_symlink():
                raise SkillCatalogError(f"Skill package must not be a symbolic link: {package_path}")
            skill_path = package_path / "SKILL.md"
            if not skill_path.is_file():
                raise SkillCatalogError(f"Skill package is missing SKILL.md: {package_path}")
            metadata, _ = self._read_frontmatter(skill_path, include_body=False)
            descriptor = self._parse_metadata(metadata, package_path)
            descriptors.append(descriptor)
        return descriptors

    def load(self, descriptor: SkillDescriptor) -> LoadedSkill:
        """读取选中 Skill 的正文和 frontmatter 明确声明的参考资料。

        Args:
            descriptor: 由本目录的 `discover()` 返回的 Skill 描述。

        Returns:
            包含操作说明和所选参考资料的 Skill 包。

        Raises:
            SkillCatalogError: 描述不属于本目录、包在发现后被修改或资源无效时抛出。
        """
        try:
            root_path = self.root.resolve(strict=True)
            package_path = descriptor.package_path.resolve(strict=True)
            package_path.relative_to(root_path)
        except (OSError, ValueError) as error:
            raise SkillCatalogError("Skill package is outside the configured directory") from error

        skill_path = package_path / "SKILL.md"
        metadata, body = self._read_frontmatter(skill_path, include_body=True)
        current_descriptor = self._parse_metadata(metadata, package_path)
        if current_descriptor != descriptor:
            raise SkillCatalogError(
                f"Skill metadata changed after discovery: {descriptor.name}"
            )
        instructions = body.strip()
        if not instructions:
            raise SkillCatalogError(f"Skill instructions are empty: {skill_path}")

        loaded_references = {}
        for reference in descriptor.references:
            reference_path = self._resolve_reference(package_path, reference)
            try:
                loaded_references[reference] = reference_path.read_text(encoding="utf-8").strip()
            except (OSError, UnicodeDecodeError) as error:
                raise SkillCatalogError(
                    f"Could not read Skill reference {reference!r} for {descriptor.name}"
                ) from error
            if not loaded_references[reference]:
                raise SkillCatalogError(f"Skill reference is empty: {reference}")
        return LoadedSkill(descriptor, instructions, loaded_references)

    def _parse_metadata(self, metadata: object, package_path: Path) -> SkillDescriptor:
        """校验 Skill frontmatter 并构造发现阶段数据。

        Args:
            metadata: JSON parser 返回的 frontmatter 值。
            package_path: Skill 包目录。

        Returns:
            通过契约校验的 Skill 描述。

        Raises:
            SkillCatalogError: 字段、名称或引用列表无效时抛出。
        """
        if not isinstance(metadata, dict):
            raise SkillCatalogError(f"Skill frontmatter must be a JSON object: {package_path}")
        allowed_keys = {"name", "description", "references"}
        required_keys = {"name", "description"}
        if not required_keys.issubset(metadata) or not set(metadata).issubset(allowed_keys):
            raise SkillCatalogError(
                f"Skill frontmatter requires name/description and allows only references: {package_path}"
            )
        name = metadata["name"]
        description = metadata["description"]
        references = metadata.get("references", [])
        if not isinstance(name, str) or not self._NAME_PATTERN.fullmatch(name):
            raise SkillCatalogError(f"Skill name must be a lowercase slug: {package_path}")
        if name != package_path.name:
            raise SkillCatalogError(
                f"Skill name {name!r} must match package directory {package_path.name!r}"
            )
        if not isinstance(description, str) or not description.strip():
            raise SkillCatalogError(f"Skill description must be non-empty: {package_path}")
        if not isinstance(references, list):
            raise SkillCatalogError(f"Skill references must be a list: {package_path}")
        normalized_references = []
        for reference in references:
            normalized_references.append(self._validate_reference_name(reference, package_path))
        if len(set(normalized_references)) != len(normalized_references):
            raise SkillCatalogError(f"Skill references must be unique: {package_path}")
        return SkillDescriptor(
            name=name,
            description=description.strip(),
            package_path=package_path,
            references=tuple(normalized_references),
        )

    @staticmethod
    def _validate_reference_name(reference: object, package_path: Path) -> str:
        """校验 frontmatter 中声明的包内 Markdown 路径。

        Args:
            reference: frontmatter 的单个资源路径。
            package_path: Skill 包目录，用于生成诊断信息。

        Returns:
            规范化前后相同的相对 POSIX 路径。

        Raises:
            SkillCatalogError: 路径为空、绝对、越界或不是 Markdown 时抛出。
        """
        if not isinstance(reference, str) or not reference.strip():
            raise SkillCatalogError(f"Skill reference must be a non-empty path: {package_path}")
        if "\\" in reference or ":" in reference.split("/", maxsplit=1)[0]:
            raise SkillCatalogError(f"Skill reference must be a relative POSIX path: {reference}")
        relative_path = PurePosixPath(reference)
        if (
            relative_path.is_absolute()
            or any(part in ("", ".", "..") for part in reference.split("/"))
            or relative_path.suffix.lower() != ".md"
        ):
            raise SkillCatalogError(f"Skill reference must be an in-package Markdown path: {reference}")
        return reference

    @staticmethod
    def _resolve_reference(package_path: Path, reference: str) -> Path:
        """解析资源路径并确认符号链接解析后仍位于包目录中。

        Args:
            package_path: 已解析的 Skill 包目录。
            reference: frontmatter 中声明的相对路径。

        Returns:
            存在且位于 Skill 包内的参考文件路径。

        Raises:
            SkillCatalogError: 资源不存在、不是文件或解析到包外时抛出。
        """
        try:
            resolved = (package_path / Path(*PurePosixPath(reference).parts)).resolve(strict=True)
            resolved.relative_to(package_path)
        except (OSError, ValueError) as error:
            raise SkillCatalogError(f"Skill reference is missing or outside its package: {reference}") from error
        if not resolved.is_file():
            raise SkillCatalogError(f"Skill reference is not a file: {reference}")
        return resolved

    @staticmethod
    def _read_frontmatter(path: Path, include_body: bool) -> Tuple[object, str]:
        """使用标准库解析 JSON 语法的 YAML frontmatter。

        Args:
            path: `SKILL.md` 文件路径。
            include_body: 为 False 时在 frontmatter 结束处停止读取正文。

        Returns:
            frontmatter JSON 值及可选的 Markdown 正文。

        Raises:
            SkillCatalogError: 文件、分隔符或 JSON frontmatter 无效时抛出。
        """
        try:
            with path.open(encoding="utf-8") as skill_file:
                if skill_file.readline().rstrip("\r\n") != "---":
                    raise SkillCatalogError(f"Skill frontmatter must start with ---: {path}")
                metadata_lines = []
                for line in skill_file:
                    if line.rstrip("\r\n") == "---":
                        try:
                            metadata = json.loads("".join(metadata_lines))
                        except json.JSONDecodeError as error:
                            raise SkillCatalogError(
                                f"Skill frontmatter must be a JSON object: {path}"
                            ) from error
                        body = skill_file.read() if include_body else ""
                        return metadata, body
                    metadata_lines.append(line)
        except (OSError, UnicodeDecodeError) as error:
            raise SkillCatalogError(f"Could not read Skill file: {path}") from error
        raise SkillCatalogError(f"Skill frontmatter is missing its closing ---: {path}")


def render_skill(skill: LoadedSkill) -> str:
    """将已加载 Skill 的说明与引用整理为可检查的模型背景。

    Args:
        skill: 本次任务选中的 Skill 包。

    Returns:
        包含 Skill 名称、描述、正文和引用内容的背景文本。
    """
    sections = [
        f"Selected Skill: {skill.descriptor.name}",
        f"Description: {skill.descriptor.description}",
        "Skill instructions:",
        skill.instructions,
    ]
    for reference, content in skill.references.items():
        sections.extend((f"Reference: {reference}", content))
    return "\n\n".join(sections)