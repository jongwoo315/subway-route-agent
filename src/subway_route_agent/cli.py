"""명령 `subway-eval`: 답하는 쪽에게 질문 셋을 묻고 채점해 리포트를 쓴다."""

import argparse
import json
import os
import sys
import time
from pathlib import Path

import openai

from subway_route_agent.answering.answerers import ANSWERERS
from subway_route_agent.answering.prompts import TOOL_SETS
from subway_route_agent.constants import DATA, MODEL, QUESTIONS, REPORT_DIR, TOOL_CALL_LIMIT
from subway_route_agent.evaluation.compare_report import CompareReport
from subway_route_agent.evaluation.grade import Grader
from subway_route_agent.evaluation.report import AnswererReport
from subway_route_agent.models import Question, Result
from subway_route_agent.network.data import load_rows, load_transfers
from subway_route_agent.network.graph import SubwayGraph, resolve_alias

LLM_ANSWERERS = ("llm", *TOOL_SETS)


class Evaluation:
    """명령 한 번의 실행. 질문을 묻고, 채점하고, 리포트를 쓴다."""

    def __init__(
        self, answerer_names: list[str], repeat: int, out: Path | None, raw: Path | None
    ):
        """실행 조건을 받고 데이터와 질문 셋을 읽는다.

        Args:
            answerer_names: 답하는 쪽 이름. 둘 이상이면 비교 리포트도 쓴다.
            repeat: 답하는 쪽마다 질문 셋을 되풀이하는 횟수.
            out: 리포트 경로. 답하는 쪽이 둘 이상이면 비교 리포트 경로다. None이면 기본 경로.
            raw: LLM 원문을 쓸 경로. None이면 쓰지 않는다.
        """
        self.answerer_names = answerer_names
        self.repeat = repeat
        self.out = out
        self.raw = raw
        transfers = load_transfers()
        self.graph = SubwayGraph.from_rows(load_rows(), transfers)
        self.transfer_counts = self.graph.count_transfers(transfers)
        self.grader = Grader(self.graph)
        records = json.loads(QUESTIONS.read_text(encoding="utf-8"))
        self.questions = [Question.from_dict(record) for record in records]

    def find_missing_stations(self) -> list[tuple[str, str]]:
        """질문의 출발·도착역 중 그래프에 없는 역을 찾는다.

        Returns:
            (질문 id, 역 이름) 목록.
        """
        known_stations = self.graph.stations
        missing = []
        for question in self.questions:
            for station in (question.origin, question.dest):
                if resolve_alias(station) not in known_stations:
                    missing.append((question.id, station))
        return missing

    def ask_answerers(self) -> dict[str, list[list[Result]]]:
        """답하는 쪽마다 질문 셋을 `repeat`번 묻고 채점한다.

        Returns:
            답하는 쪽 → 회차 → 질문마다의 결과.

        Raises:
            openai.APIError: LLM 호출이 실패했을 때. 이미 받은 답의 원문은 파일에 남긴다.
        """
        rounds_by_answerer: dict[str, list[list[Result]]] = {}
        for name in self.answerer_names:
            rounds_by_answerer[name] = []
            for round_number in range(1, self.repeat + 1):
                rounds_by_answerer[name].append(self._ask_round(name, round_number))
        return rounds_by_answerer

    def write_reports(self, rounds_by_answerer: dict[str, list[list[Result]]]) -> None:
        """답하는 쪽마다 리포트를 쓰고, 둘 이상이면 비교 리포트도 쓴다. 화면에도 찍는다.

        Args:
            rounds_by_answerer: `ask_answerers`가 돌려준 결과.
        """
        models = {name: MODEL if name in LLM_ANSWERERS else None for name in self.answerer_names}
        for name, rounds in rounds_by_answerer.items():
            report = AnswererReport(
                name, DATA.name, rounds[-1], models[name], self._build_notes(name),
                self.transfer_counts,
            )
            out = None if self._has_many_answerers else self.out
            _write_report(out or REPORT_DIR / f"{name}.md", report.render())
        if self._has_many_answerers:
            compare_report = CompareReport(
                DATA.name, rounds_by_answerer, models, self.graph, self.transfer_counts
            )
            _write_report(self.out or REPORT_DIR / "compare.md", compare_report.render())

    @property
    def _has_many_answerers(self) -> bool:
        """답하는 쪽이 둘 이상이라 비교 리포트를 쓰는 실행인지."""
        return len(self.answerer_names) > 1

    def _ask_round(self, name: str, round_number: int) -> list[Result]:
        """답하는 쪽 하나에게 질문 셋을 한 번 묻고, 원문을 파일에 쓴다."""
        results: list[Result] = []
        for question in self.questions:
            try:
                results.append(self._ask_question(name, question))
            except openai.APIError as error:
                print(f"API 오류({name} {question.id}, {round_number}회차): {error}",
                      file=sys.stderr)
                self._write_raw(name, round_number, results)
                raise
        self._write_raw(name, round_number, results)
        return results

    def _ask_question(self, name: str, question: Question) -> Result:
        """질문 하나를 묻고 채점한다. 답하는 쪽은 질문 문장만 받는다."""
        truth = self.grader.find_truth(question)
        started_at = time.perf_counter()
        answer = ANSWERERS[name](question.text)
        elapsed_ms = (time.perf_counter() - started_at) * 1000
        grade = self.grader.grade(question, answer, truth)
        is_hand_checked = question.hand_seconds is not None
        return Result(question.id, truth, answer, grade, elapsed_ms, is_hand_checked)

    def _write_raw(self, name: str, round_number: int, results: list[Result]) -> None:
        """질문별 LLM 원문과 도구 호출 기록을 JSON으로 쓴다. `--raw`가 없으면 쓰지 않는다."""
        if self.raw is None:
            return
        records = {
            result.qid: {
                "raw": result.answer.raw,
                "tokens": result.answer.tokens,
                "parse_error": result.answer.parse_error,
                "tool_log": result.answer.tool_log,
            }
            for result in results
        }
        path = self._build_raw_path(self.raw, name, round_number)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")

    def _build_raw_path(self, raw: Path, name: str, round_number: int) -> Path:
        """답하는 쪽이 둘 이상이면 이름을, 회차가 둘 이상이면 이름과 회차를 파일명에 붙인다."""
        if self.repeat > 1:
            return raw.with_name(f"{raw.stem}-{name}-{round_number}{raw.suffix}")
        if self._has_many_answerers:
            return raw.with_name(f"{raw.stem}-{name}{raw.suffix}")
        return raw

    def _build_notes(self, name: str) -> list[str]:
        """리포트 머리에 덧붙일 줄: 도구 구성과 회차 안내."""
        notes = []
        if name in TOOL_SETS:
            tool_names = ", ".join(tool["name"] for tool in TOOL_SETS[name])
            notes.append(f"도구: {tool_names} (호출 상한 {TOOL_CALL_LIMIT})")
        if self.repeat > 1:
            notes.append(f"{self.repeat}회 중 마지막 회차 결과다")
        return notes


def _write_report(path: Path, text: str) -> None:
    """리포트를 파일에 쓰고 화면에도 찍는다."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    print(text, end="")


def _parse_options(argv: list[str] | None) -> argparse.Namespace:
    """명령줄 옵션을 읽는다."""
    parser = argparse.ArgumentParser(prog="subway-eval")
    parser.add_argument("--answerer", nargs="+", choices=sorted(ANSWERERS), default=["stub"])
    parser.add_argument("--out", type=Path, default=None,
                        help="답하는 쪽이 하나면 그 리포트, 둘 이상이면 비교 리포트 경로")
    parser.add_argument("--raw", type=Path, default=None,
                        help="질문별 LLM 원문을 JSON으로 쓴다. 둘 이상이면 <파일명>-<이름>.json, "
                             "--repeat이 2 이상이면 <파일명>-<이름>-<회차>.json")
    parser.add_argument("--repeat", type=_parse_repeat, default=1,
                        help="답하는 쪽마다 질문 셋을 이만큼 되풀이해 돈다(기본 1)")
    return parser.parse_args(argv)


def _parse_repeat(text: str) -> int:
    """`--repeat` 값을 1 이상의 정수로 읽는다."""
    repeat = int(text)
    if repeat < 1:
        raise argparse.ArgumentTypeError("1 이상이어야 한다")
    return repeat


def main(argv: list[str] | None = None) -> int:
    """명령 `subway-eval`의 진입점.

    Args:
        argv: 명령줄 인자. None이면 실제 명령줄에서 읽는다.

    Returns:
        종료 코드. 0은 리포트를 썼다, 1은 LLM 호출 실패, 2는 키나 역이 없어 시작하지 못했다.
    """
    options = _parse_options(argv)
    answerer_names = list(dict.fromkeys(options.answerer))  # 같은 이름은 한 번만 돈다
    needs_api_key = any(name in LLM_ANSWERERS for name in answerer_names)
    if needs_api_key and not os.environ.get("OPENAI_API_KEY"):
        print("OPENAI_API_KEY가 없다", file=sys.stderr)
        return 2

    evaluation = Evaluation(answerer_names, options.repeat, options.out, options.raw)
    missing_stations = evaluation.find_missing_stations()
    for question_id, station in missing_stations:
        print(f"질문 {question_id}: 그래프에 없는 역 — {station}", file=sys.stderr)
    if missing_stations:
        return 2

    try:
        rounds_by_answerer = evaluation.ask_answerers()
    except openai.APIError:  # 이유는 이미 찍었다. 리포트는 쓰지 않는다
        return 1
    evaluation.write_reports(rounds_by_answerer)
    return 0
