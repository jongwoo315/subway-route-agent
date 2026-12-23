"""LLM이 부른 도구를 실행한다. 도구 이름·설명·인자 형식은 `prompts`에 있다."""

import json
from functools import cached_property
from itertools import pairwise

from subway_route_agent.models import Node, Row
from subway_route_agent.network.data import load_rows
from subway_route_agent.network.graph import (
    BRANCH_HEADS,
    ONE_WAY,
    SubwayGraph,
    count_line_changes,
    resolve_alias,
)

LINES = range(1, 9)
LINE_ERROR = "1~8호선만 있다"
CANDIDATE_LIMIT = 10  # 없는 역일 때 돌려주는 역 후보 수
# 인자 이름 → 타입. path와 max_transfers는 형식이 달라 따로 검사한다
ARGUMENT_TYPES = {
    "name": str, "station": str, "from_station": str, "to_station": str, "origin": str,
    "dest": str, "line": int, "from_line": int, "to_line": int,
}


class SubwayTools:
    """도구 구성 하나. LLM에 줄 도구 정의를 갖고 있고, LLM이 부른 도구를 실행한다.

    도구 메서드의 이름은 LLM이 부르는 도구 이름과 같다. 도구 메서드는 실패해도 예외를 던지지
    않고 `{"error": 이유}`를 돌려준다. LLM이 이유를 읽고 다시 부르게 하려는 것이다.
    """

    def __init__(self, definitions: list[dict]):
        """도구 구성을 정한다.

        Args:
            definitions: LLM에 줄 도구 정의. 여기 없는 도구는 불러도 실행하지 않는다.
        """
        self.definitions = definitions

    @cached_property
    def rows(self) -> list[Row]:
        """역간 소요시간 CSV 행. 처음 쓸 때 한 번 읽는다."""
        return load_rows()

    @cached_property
    def graph(self) -> SubwayGraph:
        """지하철 그래프. 처음 쓸 때 한 번 만든다."""
        return SubwayGraph.from_rows(self.rows)

    def call_tool(self, name: str, arguments: str) -> str:
        """LLM이 부른 도구를 실행한다.

        Args:
            name: 도구 이름. 이 구성에 없으면 다른 구성의 도구라도 모르는 도구다.
            arguments: LLM이 쓴 JSON 인자.

        Returns:
            결과 JSON 문자열. 이름이나 인자가 틀리면 `{"error": 이유}`.
        """
        return json.dumps(self._execute(name, arguments), ensure_ascii=False)

    def line_stations(self, line: int) -> dict:
        """호선 하나의 구간을 본선과 지선으로 나눠 돌려준다.

        Args:
            line: 호선 번호.

        Returns:
            `{"line": 호선, "main": [본선 구간], "branches": [지선]}`. 구간은 CSV 순서다.
            없는 호선이면 `{"error": 이유}`.
        """
        if line not in LINES:
            return {"error": LINE_ERROR}
        main_segments: list[dict] = []
        branches: list[dict] = []
        segments = main_segments  # 지금 읽는 행이 들어갈 목록
        previous: Node | None = None
        for row in self.rows:
            if row.line != line:
                continue
            node = Node(resolve_alias(row.station), line)
            branch_station = BRANCH_HEADS.get((line, row.station))
            if branch_station:
                previous = Node(branch_station, line)
                segments = []
                branches.append({"from_station": branch_station, "segments": segments})
            if previous is not None and row.seconds > 0:
                segments.append({
                    "from": previous.station, "to": node.station, "seconds": row.seconds,
                    "one_way": node in ONE_WAY or previous in ONE_WAY,
                })
            previous = node
        return {"line": line, "main": main_segments, "branches": branches}

    def travel_seconds(self, line: int, from_station: str, to_station: str) -> dict:
        """한 호선 안에서 갈아타지 않고 두 역 사이를 가는 시간을 잰다.

        Args:
            line: 호선 번호.
            from_station: 출발역.
            to_station: 도착역.

        Returns:
            `{"seconds": 초}`. 그 호선에 없는 역이면 `{"error": 이유}`.
        """
        if line not in LINES:
            return {"error": LINE_ERROR}
        for station in (from_station, to_station):
            if Node(resolve_alias(station), line) not in self.graph.edges:
                return {"error": f"{station}은 {line}호선에 없다"}
        path = self.graph.find_path_on_line(
            Node(resolve_alias(from_station), line), Node(resolve_alias(to_station), line)
        )
        if path is None:
            return {"error": f"{from_station}에서 {to_station}까지 {line}호선만으로 갈 수 없다"}
        return {"seconds": self.graph.calculate_path_seconds(path)}

    def transfer_seconds(self, station: str, from_line: int, to_line: int) -> dict:
        """한 역에서 갈아타는 시간을 찾는다.

        Args:
            station: 갈아타는 역.
            from_line: 내리는 호선.
            to_line: 타는 호선.

        Returns:
            `{"seconds": 초}`. 갈아탈 수 없으면 `{"error": 이유}`.
        """
        start = Node(resolve_alias(station), from_line)
        goal = Node(resolve_alias(station), to_line)
        for node in (start, goal):
            if node not in self.graph.edges:
                return {"error": f"{station}은 {node.line}호선에 없다"}
        seconds = self.graph.find_edge_seconds(start, goal)
        if seconds is None:
            return {"error": f"{station}에서 {from_line}호선과 {to_line}호선을 갈아탈 수 없다"}
        return {"seconds": seconds}

    def route_seconds(self, path: list[dict]) -> dict:
        """LLM이 고른 경로의 전체 소요 시간을 잰다. 채점과 같은 방법으로 빠진 역을 채운다.

        Args:
            path: `{"station": 역, "line": 호선}` 목록. 같은 호선 안의 중간 역은 빠져도 된다.

        Returns:
            `{"seconds": 환승을 포함한 초, "transfers": 환승 횟수}`. 채운 경로는 돌려주지 않는다.
            이을 수 없으면 `{"error": 이유}`.
        """
        if not path:
            return {"error": "경로가 비어 있다"}
        nodes: list[Node] = []
        for step in path:
            station, line = step["station"], step["line"]
            found = self.find_station(station)
            if not found["found"]:
                return _build_unknown_station_error(station, found["candidates"])
            if line not in found["lines"]:
                return {"error": f"{station}은 {line}호선에 없다", "lines": found["lines"]}
            nodes.append(Node(found["station"], line))
        for position, (current, following) in enumerate(pairwise(nodes), start=1):
            if self.graph.fill_skipped_stations([current, following]) is None:
                return {"error": _describe_broken_pair(position, current, following)}
        filled_path = self.graph.fill_skipped_stations(nodes)
        seconds = self.graph.calculate_path_seconds(filled_path.nodes) if filled_path else None
        if filled_path is None or seconds is None:
            return {"error": "경로를 이을 수 없다"}
        return {"seconds": seconds, "transfers": count_line_changes(filled_path.nodes)}

    def shortest_route(self, origin: str, dest: str, max_transfers: int | None) -> dict:
        """두 역 사이의 가장 빠른 경로를 찾는다. 정답을 구하는 메서드를 그대로 부른다.

        Args:
            origin: 출발역.
            dest: 도착역.
            max_transfers: 환승 횟수 상한. None이면 제한이 없다.

        Returns:
            `{"path": [{"station", "line"}], "seconds": 초, "transfers": 환승 횟수}`.
            상한을 지키는 길이 없으면 `{"no_route": True}`, 없는 역이면 `{"error": 이유}`.
        """
        for station in (origin, dest):
            found = self.find_station(station)
            if not found["found"]:
                return _build_unknown_station_error(station, found["candidates"])
        route = self.graph.find_shortest_route(
            resolve_alias(origin), resolve_alias(dest), max_transfers
        )
        if route is None:
            return {"no_route": True}
        return {
            "path": [{"station": node.station, "line": node.line} for node in route.nodes],
            "seconds": route.seconds,
            "transfers": route.transfers,
        }

    def find_station(self, name: str) -> dict:
        """역 이름으로 그 역을 지나는 호선을 찾는다.

        Args:
            name: 역 이름.

        Returns:
            `{"found": True, "station": 그래프에서 쓰는 이름, "lines": [호선]}`. 없는 이름이면
            `{"found": False, "candidates": [그 글자가 든 역]}`.
        """
        station = resolve_alias(name)
        lines = sorted(node.line for node in self.graph.edges if node.station == station)
        if lines:
            return {"found": True, "station": station, "lines": lines}
        candidates = sorted(known for known in self.graph.stations if name in known)
        return {"found": False, "candidates": candidates[:CANDIDATE_LIMIT]}

    def _execute(self, name: str, arguments: str) -> dict:
        """이름과 인자를 검사한 뒤 이름이 같은 메서드를 부른다."""
        definition = next((tool for tool in self.definitions if tool["name"] == name), None)
        if definition is None:
            return {"error": f"모르는 도구: {name}"}
        try:
            parsed_arguments = json.loads(arguments)
        except json.JSONDecodeError:
            return {"error": "인자가 JSON이 아니다"}
        required = definition["parameters"]["required"]
        if not isinstance(parsed_arguments, dict) or set(parsed_arguments) != set(required):
            return {"error": f"인자는 {', '.join(required)}이어야 한다"}
        for key, value in parsed_arguments.items():
            if not _is_valid_argument(key, value):
                return {"error": f"{key}의 형식이 다르다"}
        return getattr(self, name)(**parsed_arguments)


def _is_valid_argument(key: str, value) -> bool:
    """도구 인자 하나의 타입이 맞는지 본다."""
    if key == "path":
        return isinstance(value, list) and all(_is_valid_step(step) for step in value)
    if key == "max_transfers":
        return value is None or _is_integer(value)
    if ARGUMENT_TYPES[key] is int:
        return _is_integer(value)
    return isinstance(value, str)


def _is_valid_step(step) -> bool:
    """경로의 한 칸이 `{"station": 문자열, "line": 정수}`인지 본다."""
    return (
        isinstance(step, dict)
        and set(step) == {"station", "line"}
        and isinstance(step["station"], str)
        and _is_integer(step["line"])
    )


def _is_integer(value) -> bool:
    """정수인지 본다. 파이썬에서 bool은 int의 하위 타입이라 따로 뺀다."""
    return isinstance(value, int) and not isinstance(value, bool)


def _build_unknown_station_error(station: str, candidates: list[str]) -> dict:
    """데이터에 없는 역이라는 오류와 이름이 비슷한 역 후보를 만든다."""
    return {"error": f"{station}은 데이터에 없다", "candidates": candidates}


def _describe_broken_pair(position: int, current: Node, following: Node) -> str:
    """경로에서 position번째 역과 그다음 역을 이을 수 없는 이유를 쓴다."""
    if current.line != following.line:
        return (
            f"{position}번째 {current.station}({current.line}호선)과 "
            f"{position + 1}번째 {following.station}({following.line}호선)을 이을 수 없다. "
            "호선이 바뀌는 곳에는 갈아타는 역을 두 번 쓴다"
        )
    if current == following:
        return (
            f"{position}번째와 {position + 1}번째가 같은 역이다"
            f"({current.station} {current.line}호선). "
            "같은 역을 같은 호선으로 연달아 두 번 쓰지 않는다"
        )
    return (
        f"{position}번째 {current.station}과 {position + 1}번째 {following.station}은 "
        f"{current.line}호선에서 이 방향으로 이어지지 않는다"
    )
