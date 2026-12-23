from typing import Dict, List


class ContextBuilder:
    """将应用指令、角色背景和当前 worker 输入组装为模型消息。"""

    def __init__(self, instructions: str, background: str = ""):
        """初始化角色上下文构造器。

        Args:
            instructions: 必需的 worker 角色指令。
            background: 可选的角色工具和数据约束。

        Raises:
            ValueError: 指令为空或仅包含空白字符时抛出。
        """
        self.instructions = instructions.strip()
        self.background = background.strip()
        if not self.instructions:
            raise ValueError("instructions must not be empty")

    def build_messages(self, user_input: str) -> List[Dict[str, str]]:
        """生成包含角色 system 消息和当前委派输入的消息列表。

        Args:
            user_input: 当前专责 worker 的 JSON 输入。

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
        return [
            {"role": "system", "content": "\n\n".join(system_parts)},
            {"role": "user", "content": user_input},
        ]