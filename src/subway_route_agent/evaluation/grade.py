"""정답을 구하고 답을 채점한다."""

from subway_route_agent.models import Answer, FilledPath, Grade, Question, Route
from subway_route_agent.network.graph import SubwayGraph, count_line_changes, resolve_alias

TIME_TOLERANCE_SECONDS = 60  # 답이 말한 시간이 실제와 이보다 더 다르면 지어낸 것이다


class Grader:
    """지하철 그래프를 기준으로 질문의 정답을 구하고 답을 채점한다."""

    def __init__(self, graph: SubwayGraph):
        """채점 기준이 되는 그래프를 정한다.

        Args:
            graph: 지하철 그래프.
        """
        self.graph = graph

    def find_truth(self, question: Question) -> Route | None:
        """질문의 정답을 구한다.

        Args:
            question: 질문.

        Returns:
            환승 상한을 지키는 가장 빠른 경로. 길이 없거나 그 경로로도 도착 시한을 못 맞추면
            정답 없음(None)이다.
        """
        route = self.graph.find_shortest_route(
            resolve_alias(question.origin), resolve_alias(question.dest), question.max_transfers
        )
        if route and question.misses_deadline(route.seconds):
            return None
        return route

    def grade(self, question: Question, answer: Answer, truth: Route | None) -> Grade:
        """답 하나를 채점한다. 답 경로에서 빠진 중간 역은 채운 뒤에 본다.

        Args:
            question: 질문.
            answer: 답하는 쪽의 답.
            truth: `find_truth`가 구한 정답.

        Returns:
            채점 결과. 조건을 어기지 않고 소요 시간이 정답과 같으면 맞은 답이다.
        """
        if answer.no_route:  # 길이 없다고 답했다. 정답 없음 질문이면 맞고, 아니면 틀리다
            return Grade(answered=True, correct=truth is None)
        if not answer.path:
            return Grade(answered=False, correct=False)
        checked_path = (
            self.graph.fill_skipped_stations(answer.path) or FilledPath(answer.path, 0)
        )
        actual_seconds = self.graph.calculate_path_seconds(checked_path.nodes)
        violations = self._find_violations(question, checked_path, actual_seconds)
        return Grade(
            answered=True,
            correct=not violations and truth is not None and actual_seconds == truth.seconds,
            invented_stations=self._count_invented_stations(answer),
            invented_time=int(_is_invented_time(answer.seconds, actual_seconds)),
            filled=checked_path.filled_count,
            violations=violations,
        )

    def _find_violations(
        self, question: Question, path: FilledPath, actual_seconds: int | None
    ) -> list[str]:
        """경로가 어긴 조건의 이름을 모은다. actual_seconds가 None이면 끊긴 경로다."""
        violations = []
        if path.nodes[0].station != question.origin:
            violations.append("출발역 다름")
        if path.nodes[-1].station != question.dest:
            violations.append("도착역 다름")
        if actual_seconds is None:
            violations.append("경로 끊김")
        max_transfers = question.max_transfers
        if max_transfers is not None and count_line_changes(path.nodes) > max_transfers:
            violations.append("환승 초과")
        if actual_seconds is not None and question.misses_deadline(actual_seconds):
            violations.append("시한 초과")
        return violations

    def _count_invented_stations(self, answer: Answer) -> int:
        """답 경로의 역 중 그래프에 없는 역을 센다."""
        known_stations = self.graph.stations
        return sum(node.station not in known_stations for node in answer.path)


def _is_invented_time(said_seconds: int | None, actual_seconds: int | None) -> bool:
    """답이 말한 시간이 답 경로의 실제 시간과 허용 범위보다 더 다른지 본다."""
    if said_seconds is None or actual_seconds is None:
        return False
    return abs(said_seconds - actual_seconds) > TIME_TOLERANCE_SECONDS
