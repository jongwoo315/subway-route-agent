from subway_route_agent.models import Node, Row, TransferDirection
from subway_route_agent.network.data import load_rows
from subway_route_agent.network.graph import TRANSFER_SECONDS, SubwayGraph


def _edges(g, node):
    return {n: w for n, w in g.edges[node]}


def test_branch_head_attaches_to_named_station():
    rows = [Row(5, "강동", 0), Row(5, "길동", 90), Row(5, "둔촌동", 110), Row(5, "올림픽공원", 100)]
    g = SubwayGraph.from_rows(rows)
    assert Node("길동", 5) not in _edges(g, Node("둔촌동", 5))
    assert _edges(g, Node("둔촌동", 5))[Node("강동", 5)] == 110


def test_alias_and_transfer():
    rows = [Row(4, "사당", 0), Row(4, "총신대입구", 120), Row(7, "이수", 0), Row(7, "내방", 90)]
    g = SubwayGraph.from_rows(rows)
    assert Node("총신대입구", 4) not in g.edges
    assert _edges(g, Node("이수", 4))[Node("이수", 7)] == _data_seconds(4, 7, "총신대입구", "이수")


def test_first_row_of_line_does_not_link_to_previous_line():
    rows = [Row(1, "청량리", 0), Row(2, "시청", 0), Row(2, "을지로입구", 90)]
    g = SubwayGraph.from_rows(rows)
    assert _edges(g, Node("시청", 2)) == {Node("을지로입구", 2): 90}


def test_real_graph_branch_heads_and_alias_attach():
    # 연결만 보는 테스트는 BRANCH_HEADS·ALIASES를 비워도 통과한다. 이웃을 정확히 고정한다
    g = SubwayGraph.from_rows(load_rows())
    assert _edges(g, Node("용답", 2)) == {Node("성수", 2): 180, Node("신답", 2): 90}
    assert _edges(g, Node("도림천", 2)) == {Node("신도림", 2): 90, Node("양천구청", 2): 150}
    assert _edges(g, Node("이수", 4))[Node("이수", 7)] == _data_seconds(4, 7, "총신대입구", "이수")
    assert Node("총신대입구", 4) not in g.edges


def test_real_graph_is_connected():
    g = SubwayGraph.from_rows(load_rows())
    seen, stack = {Node("서울역", 1)}, [Node("서울역", 1)]
    while stack:
        for n, _ in g.edges[stack.pop()]:
            if n not in seen:
                seen.add(n)
                stack.append(n)
    assert seen == set(g.edges)


def _data_seconds(line_from: int, line_to: int, *names: str) -> int:
    """환승 CSV를 csv 모듈로 직접 읽어 그 행의 소요 시간(초)을 구한다."""
    import csv

    from subway_route_agent.constants import TRANSFER_DATA

    with open(TRANSFER_DATA, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if (r["환승역명"] in names and r["호선"] == str(line_from)
                    and r["환승노선"] == f"{line_to}호선"):
                m, s = r["환승소요시간"].split(":")
                return int(m) * 60 + int(s)
    raise AssertionError(f"{names} {line_from}→{line_to}호선 행이 환승 CSV에 없다")


def test_real_transfer_edge_uses_data_value():
    g = SubwayGraph.from_rows(load_rows())
    # 데이터의 역 이름은 총신대입구(4호선 쪽)와 이수(7호선 쪽) 둘이다. 둘 다 이수로 맞춘다
    assert _edges(g, Node("이수", 4))[Node("이수", 7)] == _data_seconds(4, 7, "총신대입구", "이수")
    assert _edges(g, Node("이수", 7))[Node("이수", 4)] == _data_seconds(7, 4, "총신대입구", "이수")


def test_real_transfer_edge_falls_back_to_opposite_direction():
    g = SubwayGraph.from_rows(load_rows())
    # 데이터에는 까치산 5→2호선 14초뿐이다. 2→5호선은 반대 방향 값을 쓴다
    assert _data_seconds(5, 2, "까치산") == 14
    assert _edges(g, Node("까치산", 2))[Node("까치산", 5)] == 14
    assert _edges(g, Node("까치산", 5))[Node("까치산", 2)] == 14


def test_transfer_without_data_stays_180():
    rows = [Row(1, "A", 0), Row(1, "B", 60), Row(2, "B", 0), Row(2, "C", 60)]
    g = SubwayGraph.from_rows(rows)  # 데이터에 없는 역
    assert _edges(g, Node("B", 1))[Node("B", 2)] == TRANSFER_SECONDS
    real = [Row(4, "사당", 0), Row(4, "총신대입구", 120), Row(7, "이수", 0), Row(7, "내방", 90)]
    g = SubwayGraph.from_rows(real, transfers={})
    assert _edges(g, Node("이수", 4))[Node("이수", 7)] == TRANSFER_SECONDS


def test_count_transfers_on_real_graph():
    from subway_route_agent.network.data import load_transfers

    g = SubwayGraph.from_rows(load_rows())
    c = g.count_transfers(load_transfers())
    assert c.directions == 78
    assert (c.direct, c.reverse, len(c.default), len(c.mismatch)) == (77, 1, 0, 0)
    assert (c.data_stations, len(c.default_stations)) == (35, 0)
    assert len(c.unused_directions) == 9
    unused = set(c.unused_directions)
    assert TransferDirection("성수", 2, 2) in unused and TransferDirection("창동", 4, 1) in unused


def test_count_transfers_flags_default_and_mismatch():
    rows = [Row(1, "A", 0), Row(1, "B", 60), Row(2, "B", 0), Row(2, "C", 60)]
    g = SubwayGraph.from_rows(rows, transfers={})
    c = g.count_transfers({})
    assert (c.directions, c.direct, c.reverse, len(c.default)) == (2, 0, 0, 2)
    assert c.default_stations == ["B"] and c.data_stations == 0
    # 데이터에 값이 있는데 그래프가 180초를 쓰면 (라)다
    c2 = g.count_transfers({TransferDirection("B", 1, 2): 50})
    assert len(c2.mismatch) == 2 and c2.reverse == 0 and len(c2.default) == 0
    assert c2.data_stations == 0  # 값이 다른 방향이 있는 환승역은 데이터 환승 시간을 쓴 역이 아니다


def test_transfer_prefers_own_direction_over_reverse():
    rows = [Row(1, "A", 0), Row(1, "B", 60), Row(2, "B", 0), Row(2, "C", 60)]
    t = {TransferDirection("B", 1, 2): 50, TransferDirection("B", 2, 1): 70}
    g = SubwayGraph.from_rows(rows, transfers=t)
    assert _edges(g, Node("B", 1))[Node("B", 2)] == 50
    assert _edges(g, Node("B", 2))[Node("B", 1)] == 70
    c = g.count_transfers(t)
    assert (c.direct, c.reverse, c.mismatch) == (2, 0, [])
    # 한 방향만 있으면 반대 방향 값을 쓴다
    g2 = SubwayGraph.from_rows(rows, transfers={TransferDirection("B", 1, 2): 50})
    assert _edges(g2, Node("B", 2))[Node("B", 1)] == 50
