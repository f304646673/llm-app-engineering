import json
from dataclasses import dataclass
from typing import List, Optional, Protocol, Sequence

from app.console import print_context, print_process
from app.feedback import FinalResponseChecker
from app.context import ContextBuilder
from app.output import OutputValidationError, SupportResponse, parse_response


class EvaluationProtocolError(ValueError):
    """表示 evaluator 响应不符合结构化评估协议。"""


class CompletionClient(Protocol):
    """定义提供文本补全的模型客户端接口。"""

    def complete(self, messages: Sequence[dict]) -> str:
        """根据消息返回模型文本。

        Args:
            messages: 按发送顺序排列的模型消息。

        Returns:
            模型生成的文本。
        """


@dataclass(frozen=True)
class EvaluationResult:
    """保存通过状态及 evaluator 提出的具体问题。"""

    passed: bool
    findings: List[str]

    @classmethod
    def parse(cls, raw_response: str) -> "EvaluationResult":
        """严格解析评估 JSON 并检查状态与意见的一致性。

        Args:
            raw_response: evaluator 返回的 JSON 文本。

        Returns:
            通过 schema 校验的评估结果。

        Raises:
            EvaluationProtocolError: JSON、字段、类型或 findings 不合法时抛出。
        """
        if not isinstance(raw_response, str):
            raise EvaluationProtocolError("evaluation response must be text")
        try:
            payload = json.loads(raw_response)
        except json.JSONDecodeError as error:
            raise EvaluationProtocolError("evaluation response must be valid JSON") from error
        if not isinstance(payload, dict) or set(payload) != {"passed", "findings"}:
            raise EvaluationProtocolError("evaluation response has an invalid structure")
        if not isinstance(payload["passed"], bool):
            raise EvaluationProtocolError("passed must be a boolean")
        findings = payload["findings"]
        if not isinstance(findings, list) or any(
            not isinstance(item, str) or not item.strip() for item in findings
        ):
            raise EvaluationProtocolError("findings must be an array of non-empty strings")
        normalized = [item.strip() for item in findings]
        if payload["passed"] and normalized:
            raise EvaluationProtocolError("passed evaluation cannot contain findings")
        if not payload["passed"] and not normalized:
            raise EvaluationProtocolError("failed evaluation requires at least one finding")
        return cls(payload["passed"], normalized)


@dataclass(frozen=True)
class EvaluationRecord:
    """记录某一版草稿及其独立评估结果。"""

    iteration: int
    draft: SupportResponse
    evaluation: EvaluationResult


@dataclass(frozen=True)
class RefinementResult:
    """保存评估循环的状态、最终草稿和完整评估轨迹。"""

    status: str
    response: Optional[SupportResponse]
    evaluations: List[EvaluationRecord]
    revision_count: int


class Evaluator:
    """在独立模型调用中依据固定 rubric 检查草稿。"""

    _INSTRUCTIONS = (
        "You are an independent response evaluator. Do not rewrite the draft. "
        "Check whether it answers the task, covers every explicit requirement, "
        "and stays within the supplied evidence. Return only JSON with exactly "
        'boolean "passed" and string-array "findings". Use passed=true and an '
        "empty findings array only when all checks pass. Otherwise provide at "
        "least one specific, actionable finding."
    )

    def __init__(self, client: CompletionClient):
        """保存与答复生成分离的 evaluator 客户端。

        Args:
            client: 负责评估请求的模型客户端。
        """
        self.client = client

    def evaluate(
        self, task: str, draft: SupportResponse, evidence: str
    ) -> EvaluationResult:
        """请求 evaluator 检查任务、草稿和证据并解析结构化意见。

        Args:
            task: 用户原始目标。
            draft: 当前通过结构校验的客服答复。
            evidence: 规划 Agent 收集的工具观察。

        Returns:
            独立 evaluator 的通过状态和 findings。
        """
        messages = ContextBuilder(self._INSTRUCTIONS).build_messages(
            json.dumps(
                {
                    "task": task,
                    "draft": {
                        "category": draft.category,
                        "summary": draft.summary,
                        "sources": draft.sources,
                    },
                    "evidence": evidence,
                },
                ensure_ascii=False,
                sort_keys=True,
            )
        )
        secret = self._secret()
        print_context(1, messages, secret)
        print_process("独立 evaluator 开始检查当前答复", secret)
        result = EvaluationResult.parse(self.client.complete(messages))
        print_process(
            f"独立 evaluator 结果 passed={result.passed} findings={result.findings}",
            secret,
        )
        return result

    def _secret(self) -> str:
        """读取客户端配置中的凭据供流程日志遮盖。"""
        secret = getattr(getattr(self.client, "settings", None), "api_key", "")
        return secret if isinstance(secret, str) else ""


class EvaluatorFeedbackLoop:
    """把独立评估意见交给生成器，并限制答复修订次数。"""

    _REVISION_INSTRUCTIONS = (
        "Revise the customer-support JSON using the evaluator findings. Return "
        "only an object with exactly category, summary, and sources. Preserve "
        "the supplied evidence and use only the executed tool names as sources."
    )

    def __init__(
        self,
        evaluator: Evaluator,
        revision_client: CompletionClient,
        max_revisions: int = 2,
        checker: Optional[FinalResponseChecker] = None,
    ):
        """初始化评估器、修订客户端和最终来源检查。

        Args:
            evaluator: 独立评估角色。
            revision_client: 根据反馈生成修订答复的客户端。
            max_revisions: 首稿之外允许的最大修订调用次数。
            checker: 可注入的确定性来源检查器。

        Raises:
            ValueError: 修订上限不是非负整数时抛出。
        """
        if not isinstance(max_revisions, int) or isinstance(max_revisions, bool) or max_revisions < 0:
            raise ValueError("max_revisions must be a non-negative integer")
        self.evaluator = evaluator
        self.revision_client = revision_client
        self.max_revisions = max_revisions
        self.checker = checker or FinalResponseChecker()

    def run(
        self,
        task: str,
        initial_draft: SupportResponse,
        evidence: str,
        executed_sources: Sequence[str],
    ) -> RefinementResult:
        """循环评估并有限修订，最终通过本地来源检查后才返回成功。

        Args:
            task: 原始用户目标。
            initial_draft: Lesson 07 规划流程生成并解析的首稿。
            evidence: 当前任务的工具观察文本。
            executed_sources: 实际成功执行的工具名称。

        Returns:
            completed 或 exhausted 状态及各轮评估记录。

        Raises:
            ValueError: 任务、草稿或证据输入无效时抛出。
            EvaluationProtocolError: evaluator 输出不符合协议时抛出。
            OutputValidationError: 修订草稿不符合结构化输出契约时抛出。
            FinalResponseValidationError: evaluator 通过但来源校验失败时抛出。
        """
        if not isinstance(task, str) or not task.strip():
            raise ValueError("task must be non-empty text")
        if not isinstance(initial_draft, SupportResponse):
            raise ValueError("initial_draft must be a SupportResponse")
        if not isinstance(evidence, str):
            raise ValueError("evidence must be text")

        draft = initial_draft
        revision_count = 0
        records = []
        revision_messages = ContextBuilder(self._REVISION_INSTRUCTIONS).build_messages(
            self._revision_input(task, draft, evidence, executed_sources)
        )
        while True:
            evaluation = self.evaluator.evaluate(task, draft, evidence)
            records.append(EvaluationRecord(len(records) + 1, draft, evaluation))
            if evaluation.passed:
                self.checker.check(draft, executed_sources)
                return RefinementResult("completed", draft, records, revision_count)
            if revision_count >= self.max_revisions:
                return RefinementResult("exhausted", None, records, revision_count)

            revision_count += 1
            print_process(
                f"将第 {revision_count} 条独立评估反馈交给生成器：{evaluation.findings}",
                self._secret(),
            )
            revision_messages.extend(
                [
                    {"role": "assistant", "content": json.dumps(self._draft_payload(draft))},
                    {
                        "role": "user",
                        "content": json.dumps(
                            {"evaluation_findings": evaluation.findings},
                            ensure_ascii=False,
                        ),
                    },
                ]
            )
            print_context(revision_count + 1, revision_messages, self._secret())
            revised_text = self.revision_client.complete(revision_messages)
            draft = parse_response(revised_text)
            print_process(f"生成器提交第 {revision_count} 版修订答复", self._secret())

    @staticmethod
    def _draft_payload(draft: SupportResponse) -> dict:
        """把客服答复转换为普通 JSON 字典。"""
        return {
            "category": draft.category,
            "summary": draft.summary,
            "sources": draft.sources,
        }

    @classmethod
    def _revision_input(
        cls,
        task: str,
        draft: SupportResponse,
        evidence: str,
        executed_sources: Sequence[str],
    ) -> str:
        """生成修订上下文中的原任务、首稿和证据。"""
        return json.dumps(
            {
                "task": task,
                "draft": cls._draft_payload(draft),
                "evidence": evidence,
                "executed_sources": list(executed_sources),
            },
            ensure_ascii=False,
            sort_keys=True,
        )

    def _secret(self) -> str:
        """读取修订客户端凭据供流程日志遮盖。"""
        secret = getattr(
            getattr(self.revision_client, "settings", None), "api_key", ""
        )
        return secret if isinstance(secret, str) else ""