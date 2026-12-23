"""답하는 쪽 하나의 리포트와, 두 리포트가 같이 쓰는 표시 형식."""

from dataclasses import dataclass, field
from itertools import pairwise

from subway_route_agent.constants import LIMIT_REACHED
from subway_route_agent.models import Result, Route, TransferCounts
from subway_route_agent.network.graph import TRANSFER_SECONDS

COLUMNS = [
    "질문", "정답 경로", "정답 시간", "답 있음", "맞음", "채운 역", "지어낸 역",
    "지어낸 소요 시간", "조건 어김", "도구 호출", "응답 시간(ms)", "토큰",
]


@dataclass
class AnswererReport:
    """답하는 쪽 하나가 질문 셋을 한 번 돈 결과를 마크다운으로 쓴다."""

    answerer: str
    data_name: str
    results: list[Result]
    model: str | None = None  # LLM을 쓰지 않으면 None
    notes: list[str] = field(default_factory=list)  # 머리에 덧붙일 줄
    transfer_counts: TransferCounts | None = None

    def render(self) -> str:
        """리포트 전체를 만든다.

        Returns:
            머리 줄과 질문마다 한 줄인 표.
        """
        rows = [self._build_row(result) for result in self.results]
        return "\n".join([*self._build_head(), "", *format_table(COLUMNS, rows)]) + "\n"

    def _build_head(self) -> list[str]:
        """제목과 요약 줄."""
        total = len(self.results)
        stats = RoundStats(self.results)
        correct_percent = round(100 * stats.correct_count / total) if total else 0
        with_truth = [result for result in self.results if result.truth is not None]
        hand_checked = sum(result.hand_checked for result in with_truth)
        return [
            "# 리포트",
            "",
            f"- 답하는 쪽: {format_answerer(self.answerer, self.model)}",
            *(f"- {note}" for note in self.notes),
            *format_data_sources(self.data_name, self.transfer_counts),
            f"- 정답률 {stats.correct_count}/{total} ({correct_percent}%)",
            f"- 파싱 실패 {stats.parse_failure_count}/{total}",
            f"- 직접 계산으로 확인한 정답: {hand_checked}/{len(with_truth)}",
        ]

    @staticmethod
    def _build_row(result: Result) -> list[str]:
        """질문 하나의 표 칸. COLUMNS 순서다."""
        grade = result.grade
        return [
            result.qid,
            format_path(result.truth),
            format_seconds(result.truth.seconds if result.truth else None),
            format_ox(grade.answered),
            format_ox(grade.correct),
            str(grade.filled),
            str(grade.invented_stations),
            str(grade.invented_time),
            ", ".join(grade.violations) or "없음",
            str(result.answer.tool_calls),
            f"{result.elapsed_ms:.2f}",
            str(result.answer.tokens),
        ]


class RoundStats:
    """답하는 쪽 하나가 질문 셋을 한 번 돈 결과를 센다."""

    def __init__(self, results: list[Result]):
        """셀 결과를 받는다.

        Args:
            results: 질문마다의 결과.
        """
        self.results = results

    @property
    def correct_count(self) -> int:
        """맞은 답 수."""
        return sum(result.grade.correct for result in self.results)

    @property
    def correct_without_filling_count(self) -> int:
        """지나는 역을 다 써서 맞은 답 수. 길 없음으로 맞힌 답은 채울 것이 없어 뺀다."""
        return sum(
            result.grade.correct and not result.answer.no_route and result.grade.filled == 0
            for result in self.results
        )

    @property
    def said_truth_seconds_count(self) -> int:
        """답이 말한 시간이 정답 시간과 같은 질문 수. 정답 없음 질문은 세지 않는다."""
        return sum(
            result.truth is not None and result.answer.seconds == result.truth.seconds
            for result in self.results
        )

    @property
    def parse_failure_count(self) -> int:
        """파싱 실패 수."""
        return sum(result.answer.parse_error is not None for result in self.results)

    @property
    def limit_reached_count(self) -> int:
        """도구 호출 상한에 닿은 질문 수."""
        return sum(result.answer.parse_error == LIMIT_REACHED for result in self.results)

    @property
    def invented_station_count(self) -> int:
        """지어낸 역 수."""
        return sum(result.grade.invented_stations for result in self.results)

    @property
    def invented_time_count(self) -> int:
        """소요 시간을 지어낸 질문 수."""
        return sum(bool(result.grade.invented_time) for result in self.results)

    @property
    def tool_calls_per_question(self) -> float:
        """질문당 도구 호출 수."""
        return self.tool_call_count / max(len(self.results), 1)

    @property
    def elapsed_seconds_per_question(self) -> float:
        """질문당 응답 시간(초)."""
        return self.elapsed_seconds / max(len(self.results), 1)

    @property
    def tool_call_count(self) -> int:
        """도구 호출 수."""
        return sum(result.answer.tool_calls for result in self.results)

    @property
    def token_count(self) -> int:
        """입력 + 출력 토큰 수."""
        return sum(result.answer.tokens for result in self.results)

    @property
    def elapsed_seconds(self) -> float:
        """응답 시간 합(초)."""
        return sum(result.elapsed_ms for result in self.results) / 1000


def format_answerer(name: str, model: str | None) -> str:
    """답하는 쪽 이름에 모델 이름을 붙인다.

    Args:
        name: 답하는 쪽 이름.
        model: 모델 이름. LLM을 쓰지 않으면 None.

    Returns:
        "llm (모델 gpt-5.4-mini)" 또는 이름 그대로.
    """
    return f"{name} (모델 {model})" if model else name


def format_data_sources(data_name: str, counts: TransferCounts | None) -> list[str]:
    """리포트 머리의 데이터 출처 줄을 만든다.

    Args:
        data_name: 역간 소요시간 CSV의 파일 이름.
        counts: 그 실행의 그래프에서 센 환승역 수. None이면 환승역 수 줄을 뺀다.

    Returns:
        역간 소요시간 출처, 환승 시간 출처, 환승역 수 줄.
    """
    lines = [
        f"- 데이터: {data_name} (서울 열린데이터광장 OA-12034, 2024-08-10 기준, 1~8호선)",
        "- 환승 시간: 서울교통공사 환승역 거리·소요시간 "
        "(data.go.kr 15044419, 2026-08-31 기준, 최단 환승거리 ÷ 초당 1.2m)",
    ]
    if counts is not None:
        default_stations = counts.default_stations
        station_names = f"({', '.join(default_stations)})" if default_stations else ""
        lines.append(
            f"- 데이터 환승 시간을 쓴 환승역 {counts.data_stations}개 · "
            f"{TRANSFER_SECONDS}초가 남은 환승역 {len(default_stations)}개{station_names} "
            f"(갈아타는 방향 {counts.directions}개 중 반대 방향 값 {counts.reverse}개). "
            "기다리는 시간은 0으로 본다"
        )
    return lines


def format_path(route: Route | None) -> str:
    """경로에서 출발역 · 갈아탄 역 · 도착역만 호선과 함께 쓴다.

    Args:
        route: 경로.

    Returns:
        "서울역(4) → 동대문역사문화공원(4→2) → 잠실(2)". 경로가 None이면 "없음".
    """
    if route is None:
        return "없음"
    first, last = route.nodes[0], route.nodes[-1]
    stops = [f"{first.station}({first.line})"]
    for current, following in pairwise(route.nodes):
        if current.line != following.line:
            stops.append(f"{current.station}({current.line}→{following.line})")
    stops.append(f"{last.station}({last.line})")
    return " → ".join(stops)


def format_seconds(seconds: int | None) -> str:
    """초를 분과 초로 쓴다.

    Args:
        seconds: 초.

    Returns:
        "29분 0초". None이면 "없음".
    """
    if seconds is None:
        return "없음"
    return f"{seconds // 60}분 {seconds % 60}초"


def format_ox(flag: bool) -> str:
    """참이면 O, 거짓이면 X를 쓴다.

    Args:
        flag: 표에 쓸 값.

    Returns:
        "O" 또는 "X".
    """
    return "O" if flag else "X"


def format_table(columns: list[str], rows: list[list[str]]) -> list[str]:
    """마크다운 표를 만든다.

    Args:
        columns: 열 이름.
        rows: 행마다 칸 목록.

    Returns:
        머리 줄, 구분 줄, 행마다 한 줄.
    """
    lines = [columns, ["---"] * len(columns), *rows]
    return ["| " + " | ".join(cells) + " |" for cells in lines]
