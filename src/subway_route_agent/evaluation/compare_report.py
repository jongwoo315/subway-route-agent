"""답하는 쪽 여럿의 결과를 나란히 놓는 비교 리포트."""

import statistics
from dataclasses import dataclass
from itertools import combinations

from subway_route_agent.answering.prompts import TOOL_SETS
from subway_route_agent.evaluation.report import (
    RoundStats,
    format_answerer,
    format_data_sources,
    format_ox,
    format_seconds,
    format_table,
)
from subway_route_agent.models import Result, TransferCounts
from subway_route_agent.network.graph import SubwayGraph

COMPARE_DIFF = (
    "LLM + 도구 지시문에만 도구 안내 한 문장과 「환승 시간은 역과 호선마다 다르다. "
    "경로는 직접 고른다」 문장이 있다"
)
SEARCH_DIFF = (
    "llm-tools-search 지시문에는 「경로는 직접 고른다」가 없다. "
    "도구가 가장 빠른 경로를 고르기 때문이다"
)
COARSE_NOTE = "크게 묶은 도구는 한 호선의 역 목록을 볼 수 없다"
# 옛 함수 이름이 남아 있다. 지금은 SubwayGraph.find_shortest_route다. 지난 리포트와 글자를 맞춘다
SEARCH_NOTE = "경로 탐색 도구는 정답과 같은 다익스트라(`route.shortest`)를 부른다"
# 경로를 LLM이 고르는 두 도구 구성. 지시문이 도구 안내 한 문장만 다르다
ROUTE_CHOOSING_ANSWERERS = ["llm-tools", "llm-tools-coarse"]
COMPARE_COLUMNS = ["맞음", "채운 역", "답 경로 소요 시간", "답이 말한 시간"]
REPEAT_COLUMNS = ["맞은 횟수", "도구 호출"]


@dataclass(frozen=True)
class Metric:
    """회차별 지표 표의 열 하나."""

    column: str
    stat_name: str  # 값을 읽을 RoundStats 속성 이름
    cell_format: str = "{value}"  # total은 질문 수다
    difference_label: str | None = None  # 평균 차이 줄의 이름. None이면 그 줄을 쓰지 않는다

    def calculate_value(self, results: list[Result]) -> float:
        """한 회차의 값을 계산한다.

        Args:
            results: 한 회차의 결과.

        Returns:
            지표 값.
        """
        return getattr(RoundStats(results), self.stat_name)

    def format_cell(self, value: float, total: int) -> str:
        """값을 표 칸으로 쓴다.

        Args:
            value: 지표 값.
            total: 질문 수.

        Returns:
            표 칸.
        """
        return self.cell_format.format(value=value, total=total)


# 회차별 지표 표의 열 순서다. 평균 차이 줄도 이 순서로 쓴다
METRICS = [
    Metric("정답률", "correct_count", "{value}/{total}", "정답률(맞은 질문 수)"),
    Metric("지어낸 역", "invented_station_count"),
    Metric("지어낸 소요 시간", "invented_time_count"),
    Metric("질문당 도구 호출", "tool_calls_per_question", "{value:.1f}", "질문당 도구 호출"),
    Metric("질문당 응답 시간(초)", "elapsed_seconds_per_question", "{value:.1f}",
           "질문당 응답 시간(초)"),
    Metric("파싱 실패", "parse_failure_count"),
    Metric("토큰", "token_count", difference_label="토큰"),
    Metric("도구 호출 상한에 닿은 질문", "limit_reached_count"),
]


@dataclass
class CompareReport:
    """답하는 쪽들의 결과를 질문마다 한 줄에 놓아 마크다운으로 쓴다.

    회차가 하나면 답하는 쪽마다 요약 한 줄을, 여럿이면 회차별 지표 표와 평균 차이를 쓴다.
    """

    data_name: str
    # 답하는 쪽 → 회차 → 질문마다의 결과. 모든 회차가 같은 질문 순서다
    rounds_by_answerer: dict[str, list[list[Result]]]
    models: dict[str, str | None]  # 답하는 쪽 → 모델 이름
    graph: SubwayGraph
    transfer_counts: TransferCounts | None = None

    def render(self) -> str:
        """리포트 전체를 만든다.

        Returns:
            머리 줄, 요약이나 회차별 지표, 질문마다 한 줄인 표.
        """
        lines = ["# 비교 리포트", "", *self._build_head()]
        if self.round_count == 1:
            lines += [self._summarize_answerer(name) for name in self.names]
            question_table = self._build_answer_table()
        else:
            lines += self._build_repeat_section()
            question_table = self._build_hit_table()
        return "\n".join([*lines, "", *question_table]) + "\n"

    @property
    def round_count(self) -> int:
        """회차 수."""
        return len(self.rounds_by_answerer[self.names[0]])

    @property
    def first_round(self) -> list[Result]:
        """첫 답하는 쪽의 첫 회차. 질문과 정답은 모든 회차가 같아서 여기서 읽는다."""
        return self.rounds_by_answerer[self.names[0]][0]

    @property
    def names(self) -> list[str]:
        """답하는 쪽 이름. 명령에 쓴 순서다."""
        return list(self.rounds_by_answerer)

    def _build_head(self) -> list[str]:
        """데이터 출처와, 돌린 도구 구성에 맞는 설명 줄."""
        lines = format_data_sources(self.data_name, self.transfer_counts)
        if any(name in self.names for name in ROUTE_CHOOSING_ANSWERERS):
            lines.append(f"- {COMPARE_DIFF}")
        if "llm-tools-search" in self.names:
            lines.append(f"- {SEARCH_DIFF}")
        tool_answerers = [name for name in TOOL_SETS if name in self.names]
        if len(tool_answerers) >= 2:
            lines.append(self._describe_tool_sets(tool_answerers))
        if "llm-tools-coarse" in self.names:
            lines.append(f"- {COARSE_NOTE}")
        if "llm-tools-search" in self.names:
            lines.append(f"- {SEARCH_NOTE}")
        return lines

    @staticmethod
    def _describe_tool_sets(tool_answerers: list[str]) -> str:
        """도구 구성마다 도구 이름을 적은 줄."""
        tool_sets = []
        for name in tool_answerers:
            tool_names = ", ".join(tool["name"] for tool in TOOL_SETS[name])
            tool_sets.append(f"{name} = {tool_names}")
        if tool_answerers == ROUTE_CHOOSING_ANSWERERS:
            difference = "두 지시문은 도구 안내 한 문장만 다르다"
        else:
            difference = "지시문은 도구 안내 문장이 구성마다 다르다"
        return f"- 도구 구성: {' / '.join(tool_sets)}. {difference}"

    def _summarize_answerer(self, name: str) -> str:
        """회차가 하나일 때 답하는 쪽 하나를 요약한 줄."""
        stats = RoundStats(self.rounds_by_answerer[name][0])
        total = len(self.first_round)
        return (
            f"- {format_answerer(name, self.models.get(name))}: "
            f"정답률 {stats.correct_count}/{total}, "
            f"채우지 않고도 맞은 질문 {stats.correct_without_filling_count}/{total}, "
            f"파싱 실패 {stats.parse_failure_count}/{total}, "
            f"도구 호출 {stats.tool_call_count}, "
            f"토큰 {stats.token_count}, "
            f"응답 시간 합 {stats.elapsed_seconds:.1f}초, "
            f"답이 말한 시간이 정답과 같은 질문 {stats.said_truth_seconds_count}/{total}, "
            f"도구 호출 상한에 닿은 질문 {stats.limit_reached_count}"
        )

    def _build_answer_table(self) -> list[str]:
        """회차가 하나일 때의 질문 표. 답하는 쪽마다 COMPARE_COLUMNS 네 칸이다."""
        rows = []
        for index, question_cells in enumerate(self._build_question_cells()):
            for name in self.names:
                result = self.rounds_by_answerer[name][0][index]
                question_cells += [
                    format_ox(result.grade.correct),
                    str(result.grade.filled),
                    self._format_answer_path_seconds(result),
                    format_seconds(result.answer.seconds),
                ]
            rows.append(question_cells)
        return format_table(self._build_question_columns(COMPARE_COLUMNS), rows)

    def _build_hit_table(self) -> list[str]:
        """회차가 여럿일 때의 질문 표. 답하는 쪽마다 REPEAT_COLUMNS 두 칸이다."""
        rows = []
        for index, question_cells in enumerate(self._build_question_cells()):
            for name in self.names:
                attempts = [results[index] for results in self.rounds_by_answerer[name]]
                question_cells += [
                    f"{RoundStats(attempts).correct_count}/{self.round_count}",
                    "/".join(str(attempt.answer.tool_calls) for attempt in attempts),
                ]
            rows.append(question_cells)
        return format_table(self._build_question_columns(REPEAT_COLUMNS), rows)

    def _build_question_columns(self, answerer_columns: list[str]) -> list[str]:
        """질문 표의 열 이름. 답하는 쪽 이름을 앞에 붙인다."""
        columns = ["질문", "정답 시간"]
        for name in self.names:
            columns += [f"{name} {column}" for column in answerer_columns]
        return columns

    def _build_question_cells(self) -> list[list[str]]:
        """질문마다 표의 맨 앞 두 칸(질문, 정답 시간)."""
        return [
            [result.qid, format_seconds(result.truth.seconds if result.truth else None)]
            for result in self.first_round
        ]

    def _format_answer_path_seconds(self, result: Result) -> str:
        """답 경로를 그래프로 잰 시간. 채점과 같은 방법으로 빠진 역을 채운 뒤 잰다."""
        if result.answer.no_route:
            return "길 없음"
        if not result.answer.path:
            return "답 없음"
        filled_path = self.graph.fill_skipped_stations(result.answer.path)
        nodes = filled_path.nodes if filled_path else result.answer.path
        actual_seconds = self.graph.calculate_path_seconds(nodes)
        return "끊김" if actual_seconds is None else format_seconds(actual_seconds)

    def _build_repeat_section(self) -> list[str]:
        """회차가 여럿일 때의 설명 줄, 회차별 지표 표, 평균 차이 줄."""
        lines = [
            f"- 같은 질문 {len(self.first_round)}개를 답하는 쪽마다 {self.round_count}번 돌렸다. "
            "범위는 지표마다 회차 중 최저~최고다"
        ]
        for name in self.names:
            if self.models.get(name):
                lines.append(f"- {format_answerer(name, self.models[name])}")
        lines += ["", *self._build_metric_table()]
        if len(self.names) >= 2:
            lines += ["", *self._build_difference_lines()]
        return lines

    def _build_metric_table(self) -> list[str]:
        """답하는 쪽 × 회차마다 한 줄, 답하는 쪽마다 최저~최고 한 줄인 표."""
        total = len(self.first_round)
        rows = []
        for name in self.names:
            rounds = self.rounds_by_answerer[name]
            for round_number, results in enumerate(rounds, start=1):
                cells = [metric.format_cell(metric.calculate_value(results), total)
                         for metric in METRICS]
                rows.append([name, str(round_number), *cells])
            ranges = [_format_range(metric, rounds, total) for metric in METRICS]
            rows.append([name, "범위", *ranges])
        columns = ["답하는 쪽", "회차", *(metric.column for metric in METRICS)]
        return format_table(columns, rows)

    def _build_difference_lines(self) -> list[str]:
        """답하는 쪽 둘씩 짝지어 지표마다 평균 차이를 한 줄씩 쓴다.

        짝은 (앞, 뒤) 순서의 모든 조합이다. 짝이 둘 이상이면 줄 앞에 두 이름을 쓴다.
        """
        has_many_pairs = len(self.names) > 2
        first_name = "앞 이름" if has_many_pairs else self.names[0]
        second_name = "뒤 이름" if has_many_pairs else self.names[1]
        lines = [
            f"- 평균 차이 d = {first_name} 평균 − {second_name} 평균, "
            "e = 2 × √(s₁²/n₁ + s₂²/n₂)(s는 회차별 값의 표준편차, n은 회차 수)"
        ]
        for first, second in combinations(self.names, 2):
            pair_label = f"{first} 대 {second} " if has_many_pairs else ""
            for metric in METRICS:
                if metric.difference_label:
                    difference = self._describe_difference(metric, first, second)
                    lines.append(f"- {pair_label}{metric.difference_label}: {difference}")
        return lines

    def _describe_difference(self, metric: Metric, first: str, second: str) -> str:
        """지표 하나의 평균 차이 d와, 그 표준오차의 2배 e를 쓴다."""
        first_rounds = self.rounds_by_answerer[first]
        second_rounds = self.rounds_by_answerer[second]
        first_values = [metric.calculate_value(results) for results in first_rounds]
        second_values = [metric.calculate_value(results) for results in second_rounds]
        difference = statistics.mean(first_values) - statistics.mean(second_values)
        double_error = 2 * (
            statistics.variance(first_values) / len(first_values)
            + statistics.variance(second_values) / len(second_values)
        ) ** 0.5
        is_beyond_error = difference != 0 and abs(difference) >= double_error
        return (
            f"{first} {_format_mean(first_values)}, {second} {_format_mean(second_values)}. "
            f"d = {difference:+.2f}, e = {double_error:.2f}, "
            f"|d| ≥ e: {'예' if is_beyond_error else '아니오'}"
        )


def _format_range(metric: Metric, rounds: list[list[Result]], total: int) -> str:
    """지표 하나의 회차 중 최저~최고."""
    values = [metric.calculate_value(results) for results in rounds]
    return f"{metric.format_cell(min(values), total)}~{metric.format_cell(max(values), total)}"


def _format_mean(values: list[float]) -> str:
    """회차별 값의 평균과 표준편차."""
    return f"평균 {statistics.mean(values):.2f}(표준편차 {statistics.stdev(values):.2f})"
