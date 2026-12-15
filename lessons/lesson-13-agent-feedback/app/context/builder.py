import logging
from typing import Dict, List

logger = logging.getLogger(__name__)


class ContextBuilder:
    """将应用指令、背景信息和用户输入组装为模型消息。"""

    def __init__(self, instructions: str, background: str = ""):
        """初始化上下文构造器。

        Args:
            instructions: 必需的应用级指令。
            background: 可选的任务背景信息。

        Raises:
            ValueError: 指令为空或仅包含空白字符时抛出。
        """
        self.instructions = instructions.strip()
        self.background = background.strip()
        if not self.instructions:
            raise ValueError("instructions must not be empty")

    def build_messages(self, user_input: str) -> List[Dict[str, str]]:
        """生成包含 system 和 user 角色的模型消息列表。

        Args:
            user_input: 当前用户输入。

        Returns:
            依次包含 system 消息和 user 消息的列表。

        Raises:
            ValueError: 用户输入为空或仅包含空白字符时抛出。
        """
        user_input = user_input.strip()
        if not user_input:
            raise ValueError("user_input must not be empty")

        system_parts = [self.instructions]
        if self.background:
            system_parts.append(f"Background:\n{self.background}")

        messages = [
            {"role": "system", "content": "\n\n".join(system_parts)},
            {"role": "user", "content": user_input},
        ]
        logger.info(
            "上下文组装完成 instructions_chars=%d background_chars=%d user_input=%s total_chars=%d",
            len(self.instructions),
            len(self.background),
            user_input,
            sum(len(message["content"]) for message in messages),
        )
        return messages