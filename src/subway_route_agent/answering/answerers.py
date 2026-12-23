"""답하는 쪽: 질문 문장을 받아 경로와 소요 시간을 답한다."""

import json
from collections.abc import Callable
from dataclasses import replace

import openai

from subway_route_agent.answering.prompts import (
    COARSE_SYSTEM,
    COARSE_TOOLS,
    FINE_TOOLS,
    SCHEMA,
    SEARCH_SYSTEM,
    SEARCH_TOOLS,
    SYSTEM,
    TOOLS_SYSTEM,
)
from subway_route_agent.answering.tools import SubwayTools
from subway_route_agent.constants import LIMIT_REACHED, MODEL, TOOL_CALL_LIMIT
from subway_route_agent.errors import AnswerParseError
from subway_route_agent.models import Answer, Node

TOOL_LOG_OUTPUT_LENGTH = 200  # 도구 호출 기록에 남기는 결과 글자 수


class LlmAnswerer:
    """LLM 혼자 답한다. 질문 문장과 지시문만 보낸다."""

    def __init__(self, system: str = SYSTEM, client=None):
        """지시문과 client를 정한다.

        Args:
            system: LLM에 줄 지시문.
            client: OpenAI client. None이면 첫 질문 때 만든다. 그래서 API 키 없이도 import된다.
        """
        self.system = system
        self._client = client

    @property
    def client(self):
        """OpenAI client."""
        if self._client is None:
            self._client = openai.OpenAI()
        return self._client

    def answer(self, question_text: str) -> Answer:
        """질문 하나에 답한다.

        Args:
            question_text: 질문 문장.

        Returns:
            LLM의 답. 답 형식으로 읽지 못했으면 `parse_error`에 이유가 있다.
        """
        response = self._send_request(question_text)
        return replace(self._read_answer(response), tokens=self._count_tokens(response))

    def _send_request(self, conversation: str | list, **options):
        """지시문과 답 형식을 붙여 LLM에 보낸다."""
        answer_format = {"type": "json_schema", "name": "route", "schema": SCHEMA, "strict": True}
        return self.client.responses.create(
            model=MODEL,
            instructions=self.system,
            input=conversation,
            text={"format": answer_format},
            **options,
        )

    @staticmethod
    def _read_answer(response) -> Answer:
        """응답 원문을 답으로 읽는다. 읽지 못하면 이유를 담은 답을 돌려준다."""
        raw = response.output_text
        status = getattr(response, "status", "completed")
        if status != "completed":  # 거절·토큰 한도로 끊긴 응답은 JSON 오류와 구분한다
            return Answer(parse_error=f"응답이 끝나지 않았다({status})", raw=raw)
        try:
            return parse_answer(raw)
        except AnswerParseError as error:
            return Answer(parse_error=str(error), raw=raw)

    @staticmethod
    def _count_tokens(response) -> int:
        """응답 하나에 쓴 입력 + 출력 토큰을 센다."""
        usage = response.usage
        return usage.input_tokens + usage.output_tokens if usage else 0


class LlmToolsAnswerer(LlmAnswerer):
    """LLM이 도구를 불러 가며 답한다."""

    def __init__(self, tools: SubwayTools, system: str, client=None):
        """도구 구성과 지시문을 정한다.

        Args:
            tools: LLM에 줄 도구 구성.
            system: 도구 구성에 맞는 지시문.
            client: OpenAI client. None이면 첫 질문 때 만든다.
        """
        super().__init__(system, client)
        self.tools = tools

    def answer(self, question_text: str) -> Answer:
        """도구 호출이 없는 응답이 올 때까지 도구 결과를 붙여 다시 묻는다.

        Args:
            question_text: 질문 문장.

        Returns:
            LLM의 답. 도구 호출 상한에 닿았으면 `parse_error`가 `LIMIT_REACHED`다.
        """
        conversation: list = [{"role": "user", "content": question_text}]
        tool_log: list[dict] = []
        tokens = 0
        while True:
            response = self._send_request(conversation, tools=self.tools.definitions)
            tokens += self._count_tokens(response)
            tool_calls = [item for item in response.output if item.type == "function_call"]
            if not tool_calls:
                answer = self._read_answer(response)
                break
            conversation.extend(response.output)
            if not self._execute_tool_calls(tool_calls, conversation, tool_log):
                answer = Answer(parse_error=LIMIT_REACHED, raw=response.output_text)
                break
        return replace(answer, tokens=tokens, tool_calls=len(tool_log), tool_log=tool_log)

    def _execute_tool_calls(
        self, tool_calls: list, conversation: list, tool_log: list[dict]
    ) -> bool:
        """도구를 차례로 실행해 결과를 대화와 기록에 붙인다. 상한에 닿으면 멈추고 False다."""
        for tool_call in tool_calls:
            if len(tool_log) >= TOOL_CALL_LIMIT:
                return False
            output = self.tools.call_tool(tool_call.name, tool_call.arguments)
            tool_log.append({
                "name": tool_call.name,
                "arguments": tool_call.arguments,
                "output": output[:TOOL_LOG_OUTPUT_LENGTH],
            })
            conversation.append({
                "type": "function_call_output",
                "call_id": tool_call.call_id,
                "output": output,
            })
        return True


def answer_with_stub(_question_text: str) -> Answer:
    """LLM 없이 모든 질문에 빈 답을 돌려준다. API 키 없이 흐름이 끝까지 도는지 볼 때 쓴다.

    Args:
        _question_text: 쓰지 않는다. 다른 답하는 쪽과 같은 방식으로 불리려고 받는다.

    Returns:
        빈 답.
    """
    return Answer()


def parse_answer(raw: str) -> Answer:
    """LLM 원문을 답으로 읽는다.

    Args:
        raw: LLM이 돌려준 JSON 문자열. `no_route`가 없으면 false로 본다(녹화 fixture가
            이 필드 없이 녹화됐다).

    Returns:
        경로, 소요 시간, 길 없음 여부, 원문이 든 답.

    Raises:
        AnswerParseError: 답 형식과 다를 때.
    """
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as error:
        raise AnswerParseError(f"JSON이 아니다: {error.msg}") from error
    if not isinstance(data, dict) or not isinstance(data.get("path"), list):
        raise AnswerParseError("path 목록이 없다")
    no_route = data.get("no_route", False)
    if not isinstance(no_route, bool):
        raise AnswerParseError("no_route가 true나 false가 아니다")
    if no_route and data["path"]:
        raise AnswerParseError("no_route가 true인데 path가 비어 있지 않다")
    if not data["path"] and not no_route:
        raise AnswerParseError("path가 비어 있다")
    path = [_parse_step(index, step) for index, step in enumerate(data["path"])]
    seconds = data.get("seconds")
    if seconds is not None and (not isinstance(seconds, int) or isinstance(seconds, bool)):
        raise AnswerParseError("seconds가 정수나 null이 아니다")
    return Answer(path=path, seconds=seconds, raw=raw, no_route=no_route)


def _parse_step(index: int, step) -> Node:
    """path의 한 칸을 노드로 읽는다."""
    station = step.get("station") if isinstance(step, dict) else None
    line = step.get("line") if isinstance(step, dict) else None
    if not isinstance(station, str) or not isinstance(line, int) or isinstance(line, bool):
        raise AnswerParseError(f"path[{index}]가 (station: str, line: int)가 아니다")
    return Node(station, line)


# 답하는 쪽 이름 → 질문 문장을 받는 함수. 질문의 조건 필드는 채점만 쓴다
ANSWERERS: dict[str, Callable[[str], Answer]] = {
    "stub": answer_with_stub,
    "llm": LlmAnswerer().answer,
    "llm-tools": LlmToolsAnswerer(SubwayTools(FINE_TOOLS), TOOLS_SYSTEM).answer,
    "llm-tools-coarse": LlmToolsAnswerer(SubwayTools(COARSE_TOOLS), COARSE_SYSTEM).answer,
    "llm-tools-search": LlmToolsAnswerer(SubwayTools(SEARCH_TOOLS), SEARCH_SYSTEM).answer,
}
