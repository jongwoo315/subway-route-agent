"""실제 키로 LLM + 도구를 질문 2개(q4, q10)에 돌려 응답을 tests/fixtures에 녹화한다.

실행: uv run python scripts/record_llm_tools.py
"""

import json
from types import SimpleNamespace

import openai

from subway_route_agent.answering.answerers import LlmToolsAnswerer
from subway_route_agent.answering.prompts import FINE_TOOLS, TOOLS_SYSTEM
from subway_route_agent.answering.tools import SubwayTools
from subway_route_agent.constants import QUESTIONS, ROOT

OUT = ROOT / "tests" / "fixtures" / "llm_tools_responses.json"
QUESTION_IDS = ("q4", "q10")


class RecordingClient:
    """OpenAI client 대신 넣는다. 요청을 그대로 넘기고 돌아온 응답을 dict로 쌓는다."""

    def __init__(self, client: openai.OpenAI):
        """요청을 넘길 client를 정한다.

        Args:
            client: 실제 OpenAI client.
        """
        self.records: list[dict] = []
        self.responses = SimpleNamespace(create=self._create)  # client.responses.create 자리
        self._client = client

    def _create(self, **request):
        """요청을 보내고 응답을 기록한다."""
        response = self._client.responses.create(**request)
        record = response.model_dump()
        record["output_text"] = response.output_text  # 속성이라 model_dump에 없다
        self.records.append(record)
        return response


def main() -> None:
    """질문마다 응답을 녹화해 fixture 파일을 새로 쓴다."""
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    client = openai.OpenAI()
    recorded = {}
    for question in questions:
        if question["id"] not in QUESTION_IDS:
            continue
        recording_client = RecordingClient(client)
        answerer = LlmToolsAnswerer(SubwayTools(FINE_TOOLS), TOOLS_SYSTEM, recording_client)
        answer = answerer.answer(question["text"])
        recorded[question["id"]] = {
            "responses": recording_client.records,
            "tool_calls": answer.tool_calls,
            "tokens": answer.tokens,
            "parse_error": answer.parse_error,
        }
        print(question["id"], "도구 호출", answer.tool_calls, "토큰", answer.tokens,
              answer.parse_error)
    OUT.write_text(json.dumps(recorded, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
