import json
from typing import Optional, Sequence

from app.console import print_process
from app.model import ModelClient
from app.skills.catalog import SkillDescriptor


class SkillSelectionError(ValueError):
    """表示模型返回的 Skill 选择格式无效或名称不在本地目录中。"""


class SkillSelector:
    """根据任务和轻量 Skill 目录请求模型选择一个本地 Skill。"""

    _INSTRUCTIONS = (
        "Choose the single most relevant Skill from the provided catalog, or choose none. "
        'Return only a JSON object with exactly one key: {"skill": "name"} or {"skill": null}. '
        "Use only an exact name from the catalog. Do not include instructions, arguments, or explanation."
    )

    def select(
        self,
        client: ModelClient,
        task: str,
        skills: Sequence[SkillDescriptor],
    ) -> Optional[SkillDescriptor]:
        """请求模型从目录中选择与当前任务相关的 Skill。

        Args:
            client: 复用父课模型客户端的完成接口。
            task: 用户当前任务文本。
            skills: 仅包含名称和描述的本地 Skill 目录。

        Returns:
            被选中的 Skill 描述；模型选择 `null` 或目录为空时返回 None。

        Raises:
            ValueError: 任务为空或目录名称重复时抛出。
            SkillSelectionError: 模型回复不是严格协议或选择未知名称时抛出。
        """
        task = task.strip() if isinstance(task, str) else ""
        if not task:
            raise ValueError("task must not be empty")
        if not skills:
            print_process("没有可发现的 Skill；继续使用基础规划流程")
            return None

        descriptors = {skill.name: skill for skill in skills}
        if len(descriptors) != len(skills):
            raise ValueError("Skill names must be unique")
        catalog = [
            {"name": skill.name, "description": skill.description}
            for skill in skills
        ]
        messages = [
            {"role": "system", "content": self._INSTRUCTIONS},
            {
                "role": "user",
                "content": json.dumps(
                    {"task": task, "skills": catalog}, ensure_ascii=False
                ),
            },
        ]
        print_process(f"请求模型从 {len(skills)} 个 Skill 描述中选择适用能力")
        raw_response = client.complete(messages)
        selected_name = self._parse_response(raw_response)
        if selected_name is None:
            print_process("模型未选择 Skill；继续使用基础规划流程")
            return None
        if selected_name not in descriptors:
            raise SkillSelectionError(f"Model selected an unknown Skill: {selected_name}")
        selected = descriptors[selected_name]
        print_process(f"模型选择 Skill={selected.name}；现在才加载其操作说明和引用资料")
        return selected

    @staticmethod
    def _parse_response(raw_response: str) -> Optional[str]:
        """严格解析模型给出的 Skill 名称或空选择。

        Args:
            raw_response: 模型返回的 JSON 文本。

        Returns:
            被选择的名称或 None。

        Raises:
            SkillSelectionError: JSON、字段集合或字段值不符合选择协议时抛出。
        """
        try:
            payload = json.loads(raw_response)
        except (TypeError, json.JSONDecodeError) as error:
            raise SkillSelectionError("Skill selection must be a JSON object") from error
        if not isinstance(payload, dict) or set(payload) != {"skill"}:
            raise SkillSelectionError("Skill selection must contain exactly the skill field")
        selected_name = payload["skill"]
        if selected_name is not None and (
            not isinstance(selected_name, str) or not selected_name.strip()
        ):
            raise SkillSelectionError("skill must be a non-empty name or null")
        return selected_name