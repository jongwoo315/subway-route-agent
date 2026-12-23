"""서울 지하철 1~8호선 그래프. CSV로 만들고, 그 위에서 길을 찾고 시간을 잰다."""

import heapq
from collections import defaultdict
from dataclasses import dataclass, replace
from itertools import pairwise, permutations

from subway_route_agent.models import (
    FilledPath,
    Node,
    Route,
    Row,
    TransferCounts,
    TransferDirection,
)
from subway_route_agent.network.data import load_transfers

# CSV는 지선을 표시 없이 이어 붙였다. 이 행은 바로 위 행이 아니라 값의 역에 붙는다
BRANCH_HEADS = {(2, "용답"): "성수", (2, "도림천"): "신도림", (5, "둔촌동"): "강동"}
# 6호선 응암순환은 CSV 행 순서(응암→역촌→…→구산→응암) 한 방향으로만 달린다.
# 이 역에 닿거나 이 역에서 떠나는 간선은 CSV 방향으로만 만든다
ONE_WAY = {Node(station, 6) for station in ("역촌", "불광", "독바위", "연신내", "구산")}
# 노선마다 이름이 다른 같은 역
ALIASES = {"총신대입구": "이수"}
# 데이터에 양방향 다 없는 환승에만 쓴다
TRANSFER_SECONDS = 180


@dataclass
class SubwayGraph:
    """(역, 호선) 노드와 소요 시간 간선으로 된 그래프.

    간선은 두 가지다. 호선이 같으면 역 사이를 달리는 간선, 역이 같으면 갈아타는 간선이다.

    Attributes:
        edges: 노드 → [(이웃 노드, 거기까지 걸리는 초)].
    """

    edges: dict[Node, list[tuple[Node, int]]]

    @classmethod
    def from_rows(
        cls, rows: list[Row], transfers: dict[TransferDirection, int] | None = None
    ) -> "SubwayGraph":
        """CSV 행으로 그래프를 만든다.

        Args:
            rows: 역간 소요시간 CSV 행. 행 순서가 역이 이어지는 순서다.
            transfers: 갈아타는 방향 → 초. None이면 환승역 CSV를 읽고, {}면 전부 180초다.

        Returns:
            만든 그래프.
        """
        graph = cls({})
        graph._add_ride_edges(rows)
        graph._add_transfer_edges(load_transfers() if transfers is None else transfers)
        return graph

    @property
    def stations(self) -> set[str]:
        """그래프에 있는 역 이름 전부."""
        return {node.station for node in self.edges}

    def find_shortest_route(
        self, origin: str, dest: str, max_transfers: int | None = None
    ) -> Route | None:
        """두 역 사이의 가장 빠른 경로를 다익스트라로 구한다.

        상태를 (노드, 환승 횟수)로 늘려서, 환승 상한이 있어도 가장 빠른 경로가 나온다.

        Args:
            origin: 출발역. 그래프에 있는 이름이어야 한다.
            dest: 도착역. 그래프에 있는 이름이어야 한다.
            max_transfers: 환승 횟수 상한. None이면 제한이 없다.

        Returns:
            가장 빠른 경로. 상한을 지키는 길이 없거나 없는 역이면 None.
        """
        # 상한이 없어도 최단 경로의 환승은 노드 수를 못 넘는다. 도착역이 없을 때 큐가 끝나게 한다
        transfer_cap = len(self.edges) if max_transfers is None else max_transfers
        queue = [(0, 0, node, (node,)) for node in self.edges if node.station == origin]
        heapq.heapify(queue)
        visited: set[tuple[Node, int]] = set()
        while queue:
            seconds, transfers, node, path = heapq.heappop(queue)
            if node.station == dest:
                return Route(list(path), seconds, transfers)
            if (node, transfers) in visited:
                continue
            visited.add((node, transfers))
            for neighbor, edge_seconds in self.edges[node]:
                next_transfers = transfers + (neighbor.line != node.line)
                if next_transfers <= transfer_cap:
                    heapq.heappush(
                        queue,
                        (seconds + edge_seconds, next_transfers, neighbor, path + (neighbor,)),
                    )
        return None

    def fill_skipped_stations(self, path: list[Node]) -> FilledPath | None:
        """답 경로에서 이웃하지 않게 붙은 두 노드 사이의 빠진 역을 채운다.

        Args:
            path: 답 경로. 비어 있으면 안 된다.

        Returns:
            채운 경로. 채울 수 없는 곳이 하나라도 있으면 None.
        """
        filled_nodes = [path[0]]
        filled_count = 0
        for current, following in pairwise(path):
            segment = self._find_segment(current, following)
            if segment is None:
                return None
            filled_nodes.extend(segment[1:])
            filled_count += len(segment) - 2
        return FilledPath(filled_nodes, filled_count)

    def find_path_on_line(self, start: Node, goal: Node) -> list[Node] | None:
        """한 호선 안에서 갈아타지 않고 가는 가장 빠른 길을 구한다.

        Args:
            start: 출발 노드.
            goal: 도착 노드. start와 같은 호선이어야 한다.

        Returns:
            start부터 goal까지의 노드. 순환선은 빠른 쪽이다. 갈 수 없으면 None.
        """
        best_seconds = {start: 0}
        previous: dict[Node, Node] = {}
        queue = [(0, start)]
        while queue:
            seconds, node = heapq.heappop(queue)
            if node == goal:
                path = [node]
                while path[-1] != start:
                    path.append(previous[path[-1]])
                return path[::-1]
            if seconds > best_seconds[node]:
                continue
            for neighbor, edge_seconds in self.edges.get(node, []):
                arrival = seconds + edge_seconds
                is_transfer = neighbor.line != start.line
                if not is_transfer and arrival < best_seconds.get(neighbor, float("inf")):
                    best_seconds[neighbor] = arrival
                    previous[neighbor] = node
                    heapq.heappush(queue, (arrival, neighbor))
        return None

    def calculate_path_seconds(self, path: list[Node]) -> int | None:
        """경로를 따라갈 때 걸리는 시간을 더한다.

        Args:
            path: 이웃한 노드가 차례로 놓인 경로.

        Returns:
            초. 이웃하지 않은 두 노드가 붙어 있으면 None.
        """
        total = 0
        for current, following in pairwise(path):
            edge_seconds = self.find_edge_seconds(current, following)
            if edge_seconds is None:
                return None
            total += edge_seconds
        return total

    def find_edge_seconds(self, start: Node, goal: Node) -> int | None:
        """이웃한 두 노드 사이의 시간을 찾는다.

        Args:
            start: 출발 노드.
            goal: 도착 노드.

        Returns:
            초. 두 노드가 이웃하지 않으면 None.
        """
        for neighbor, edge_seconds in self.edges.get(start, []):
            if neighbor == goal:
                return edge_seconds
        return None

    def count_transfers(self, transfers: dict[TransferDirection, int]) -> TransferCounts:
        """갈아타는 간선이 환승 데이터의 어느 값을 썼는지 센다.

        Args:
            transfers: 갈아타는 방향 → 초. 역 이름은 CSV에 적힌 그대로다.

        Returns:
            방향 수, 환승역 수, 그래프에 안 쓰인 데이터 방향.
        """
        data_seconds = _rename_to_graph_stations(transfers)
        counts = TransferCounts()
        transfer_stations: set[str] = set()
        default_stations: set[str] = set()  # 180초가 남은 환승역
        mismatch_stations: set[str] = set()  # 데이터와 값이 다른 환승역
        for node, neighbors in self.edges.items():
            for neighbor, edge_seconds in neighbors:
                if neighbor.station != node.station or neighbor.line == node.line:
                    continue
                direction = TransferDirection(node.station, node.line, neighbor.line)
                own_seconds = data_seconds.get(direction)
                expected_seconds = _find_transfer_seconds(data_seconds, direction)
                transfer_stations.add(node.station)
                counts.directions += 1
                if expected_seconds is None:
                    counts.default.append(direction)
                    default_stations.add(node.station)
                elif edge_seconds != expected_seconds:
                    counts.mismatch.append(direction)
                    mismatch_stations.add(node.station)
                elif own_seconds is not None:
                    counts.direct += 1
                else:
                    counts.reverse += 1
        counts.default_stations = sorted(default_stations)
        counts.data_stations = len(transfer_stations - default_stations - mismatch_stations)
        counts.unused_directions = [
            direction for direction in transfers if not self._has_transfer_edge(direction)
        ]
        return counts

    def _add_ride_edges(self, rows: list[Row]) -> None:
        """CSV에서 이웃한 행을 역 사이를 달리는 간선으로 넣는다."""
        previous: Node | None = None
        for row in rows:
            node = Node(resolve_alias(row.station), row.line)
            self.edges.setdefault(node, [])  # 이웃이 없어도 노드는 만든다
            branch_station = BRANCH_HEADS.get((row.line, row.station))
            if branch_station:
                previous = Node(branch_station, row.line)
            if previous is not None and previous.line == row.line and row.seconds > 0:
                self._add_edge(previous, node, row.seconds)
                if node not in ONE_WAY and previous not in ONE_WAY:
                    self._add_edge(node, previous, row.seconds)
            previous = node

    def _add_transfer_edges(self, transfers: dict[TransferDirection, int]) -> None:
        """이름이 같은 역의 노드끼리 갈아타는 간선을 넣는다."""
        data_seconds = _rename_to_graph_stations(transfers)
        nodes_by_station: defaultdict[str, list[Node]] = defaultdict(list)
        for node in self.edges:
            nodes_by_station[node.station].append(node)
        for station, nodes in nodes_by_station.items():
            for start, goal in permutations(nodes, 2):
                direction = TransferDirection(station, start.line, goal.line)
                seconds = _find_transfer_seconds(data_seconds, direction)
                self._add_edge(start, goal, TRANSFER_SECONDS if seconds is None else seconds)

    def _add_edge(self, start: Node, goal: Node, seconds: int) -> None:
        """start에서 goal로 가는 간선 하나를 넣는다."""
        self.edges.setdefault(start, []).append((goal, seconds))

    def _find_segment(self, start: Node, goal: Node) -> list[Node] | None:
        """답 경로에 붙어 있는 두 노드 사이의 길을 찾는다. 이을 수 없으면 None이다.

        이웃하면 그대로 둔다. 같은 호선이면 그 호선만 타고 잇는다. 호선이 다르면 갈아타는 역을
        한 번만 쓴 것으로 보고, 도착역까지 앞 호선으로 간 다음 갈아탄다.
        """
        if self.find_edge_seconds(start, goal) is not None:
            return [start, goal]
        if start not in self.edges or goal not in self.edges or start == goal:
            return None
        if start.line == goal.line:
            return self.find_path_on_line(start, goal)
        transfer_node = Node(goal.station, start.line)
        if transfer_node not in self.edges:
            return None
        path_to_transfer = self.find_path_on_line(start, transfer_node)
        return None if path_to_transfer is None else [*path_to_transfer, goal]

    def _has_transfer_edge(self, direction: TransferDirection) -> bool:
        """환승 데이터의 방향에 맞는 갈아타는 간선이 그래프에 있는지 본다."""
        station = resolve_alias(direction.station)
        return (
            direction.from_line != direction.to_line
            and Node(station, direction.from_line) in self.edges
            and Node(station, direction.to_line) in self.edges
        )


def _rename_to_graph_stations(
    transfers: dict[TransferDirection, int],
) -> dict[TransferDirection, int]:
    """환승 데이터의 역 이름을 그래프에서 쓰는 이름으로 바꾼다."""
    return {
        replace(direction, station=resolve_alias(direction.station)): seconds
        for direction, seconds in transfers.items()
    }


def _find_transfer_seconds(
    data_seconds: dict[TransferDirection, int], direction: TransferDirection
) -> int | None:
    """그 방향의 데이터 값을 찾고, 없으면 반대 방향 값을 쓴다. 둘 다 없으면 None이다."""
    return data_seconds.get(direction, data_seconds.get(direction.to_opposite()))


def resolve_alias(station: str) -> str:
    """노선마다 이름이 다른 역을 그래프에서 쓰는 이름으로 바꾼다.

    Args:
        station: 역 이름.

    Returns:
        그래프에서 쓰는 이름. 별칭이 아니면 받은 이름 그대로다.
    """
    return ALIASES.get(station, station)


def count_line_changes(path: list[Node]) -> int:
    """경로에서 호선이 바뀌는 횟수를 센다.

    Args:
        path: 차례로 놓인 노드.

    Returns:
        환승 횟수.
    """
    return sum(current.line != following.line for current, following in pairwise(path))
