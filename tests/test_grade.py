import json

import pytest

from subway_route_agent.constants import QUESTIONS
from subway_route_agent.evaluation.grade import Grader
from subway_route_agent.models import Answer, Node, Question, Row
from subway_route_agent.network.data import load_rows
from subway_route_agent.network.graph import SubwayGraph

ROWS = [
    Row(1, "A", 0), Row(1, "B", 60), Row(1, "C", 600),
    Row(2, "B", 0), Row(2, "C", 60),
]
G = SubwayGraph.from_rows(ROWS)
GRADER = Grader(G)


def _q(**kw):
    return Question(id="q", text="", origin="A", dest="C", **kw)


def test_correct_answer():
    q = _q()
    truth = G.find_shortest_route("A", "C")
    ans = Answer(path=truth.nodes, seconds=truth.seconds)
    g = GRADER.grade(q, ans, truth)
    assert g.answered and g.correct and g.violations == []


def test_empty_answer_is_unanswered_and_not_correct():
    q = _q()
    g = GRADER.grade(q, Answer(), G.find_shortest_route("A", "C"))
    assert not g.answered and not g.correct
    assert g.invented_stations == 0 and g.invented_time == 0 and g.violations == []


def test_invented_station_and_broken_path():
    q = _q()
    ans = Answer(path=[Node("A", 1), Node("Z", 1), Node("C", 1)])
    g = GRADER.grade(q, ans, G.find_shortest_route("A", "C"))
    assert g.invented_stations == 1
    assert "경로 끊김" in g.violations
    assert not g.correct


def test_invented_time():
    q = _q(max_transfers=0)
    truth = G.find_shortest_route("A", "C", max_transfers=0)
    ans = Answer(path=truth.nodes, seconds=truth.seconds + 61)
    g = GRADER.grade(q, ans, truth)
    assert g.invented_time == 1
    assert g.correct  # 경로는 맞다. 말한 시간만 틀렸다
    ok = GRADER.grade(q, Answer(path=truth.nodes, seconds=truth.seconds + 60), truth)
    assert ok.invented_time == 0


def test_transfer_limit_violation():
    q = _q(max_transfers=0)
    ans = Answer(path=[Node("A", 1), Node("B", 1), Node("B", 2), Node("C", 2)])
    g = GRADER.grade(q, ans, G.find_shortest_route("A", "C", max_transfers=0))
    assert "환승 초과" in g.violations
    assert not g.correct


def test_deadline_violation():
    q = _q(depart="08:20", arrive_by="08:30")  # 10분 = 600초
    truth = G.find_shortest_route("A", "C", max_transfers=0)  # 660초
    ans = Answer(path=truth.nodes, seconds=truth.seconds)
    g = GRADER.grade(q, ans, truth)
    assert "시한 초과" in g.violations
    assert not g.correct


def test_wrong_endpoints():
    q = _q()
    ans = Answer(path=[Node("B", 1), Node("C", 1)])
    g = GRADER.grade(q, ans, G.find_shortest_route("A", "C"))
    assert "출발역 다름" in g.violations and "도착역 다름" not in g.violations
    ans = Answer(path=[Node("A", 1), Node("B", 1)])
    g = GRADER.grade(q, ans, G.find_shortest_route("A", "C"))
    assert "도착역 다름" in g.violations


def test_deadline_needs_both_depart_and_arrive_by():
    truth = G.find_shortest_route("A", "C", max_transfers=0)  # 660초
    ans = Answer(path=truth.nodes, seconds=truth.seconds)
    # 출발 시각만, 도착 시한만 있으면 시한을 잴 수 없다. 지금 동작을 고정한다
    for kw in ({"depart": "23:59"}, {"arrive_by": "00:01"}):
        g = GRADER.grade(_q(max_transfers=0, **kw), ans, truth)
        assert "시한 초과" not in g.violations and g.correct


def test_answer_to_question_without_truth_is_answered_but_never_correct():
    # 정답 없음 질문(truth=None)에 경로를 말하면 답은 했지만 맞을 수 없다. 죽지 않아야 한다
    path = G.find_shortest_route("A", "C", max_transfers=0).nodes
    g = GRADER.grade(_q(max_transfers=0), Answer(path=path, seconds=660), None)
    assert g.answered and not g.correct and g.violations == []
    g = GRADER.grade(_q(max_transfers=0), Answer(), None)
    assert not g.answered and not g.correct


def test_no_route_answer_is_correct_only_for_question_without_truth():
    q = _q(max_transfers=0)
    says_none = Answer(no_route=True)
    g = GRADER.grade(q, says_none, None)
    assert g.answered and g.correct
    assert g.violations == [] and g.invented_stations == 0 and g.invented_time == 0
    truth = G.find_shortest_route("A", "C", max_transfers=0)
    g = GRADER.grade(q, says_none, truth)
    assert g.answered and not g.correct and g.violations == []


def test_path_answer_to_no_truth_question_stays_wrong_when_no_route_is_false():
    path = G.find_shortest_route("A", "C", max_transfers=0).nodes
    g = GRADER.grade(_q(max_transfers=0), Answer(path=path, seconds=660, no_route=False), None)
    assert g.answered and not g.correct


# --- #193 빠진 중간 역 채우기 ---------------------------------------------------


REAL = SubwayGraph.from_rows(load_rows())
REAL_GRADER = Grader(REAL)
QS = {q["id"]: q for q in json.loads(QUESTIONS.read_text(encoding="utf-8"))}


def _hand_nodes(q):
    return [Node(s, seg["line"]) for seg in q["hand_path"] for s in seg["stations"]]


HAND_CASES = [
    # (이름, 질문, 답 경로, 맞음, 채운 역, 실제 소요 시간, 조건 어김, 지어낸 역)
    ("A", "q2", [Node("서울역", 4), Node("동대문역사문화공원", 4),
                 Node("동대문역사문화공원", 2), Node("잠실", 2)],
     True, 13, 1298, [], 0),
    ("B", "q2", [Node("서울역", 4), Node("동대문역사문화공원", 2), Node("잠실", 2)],
     True, 14, 1298, [], 0),
    ("C", "q2", [Node("서울역", 1), Node("시청", 1), Node("시청", 2), Node("잠실", 2)],
     False, 14, 1434, [], 0),
    ("D", "q2", [Node("서울역", 1), Node("잠실", 2)], False, 0, None, ["경로 끊김"], 0),
    ("F", "q1", [Node("강남", 2), Node("홍대입구", 2)], True, 16, 1740, [], 0),
    ("G", "q2", [Node("서울역", 4), Node("없는역", 4), Node("잠실", 2)],
     False, 0, None, ["경로 끊김"], 1),
]


@pytest.mark.parametrize("name,qid,path,correct,filled,actual,violations,invented", HAND_CASES)
def test_hand_cases(name, qid, path, correct, filled, actual, violations, invented):
    q = Question.from_dict(QS[qid])
    g = REAL_GRADER.grade(q, Answer(path=path), REAL_GRADER.find_truth(q))
    assert g.correct is correct
    assert g.filled == filled
    assert g.violations == violations
    assert g.invented_stations == invented
    fill = REAL.fill_skipped_stations(path)
    assert (REAL.calculate_path_seconds(fill.nodes) if fill else None) == actual


def test_hand_case_E_full_path_is_unchanged():
    for qid in ("q1", "q2", "q3"):
        q = Question.from_dict(QS[qid])
        g = REAL_GRADER.grade(q, Answer(path=_hand_nodes(QS[qid])), REAL_GRADER.find_truth(q))
        assert g.correct and g.filled == 0, qid


def test_fill_skipped_stations_rule2_counts_transfer_node():
    filled = REAL.fill_skipped_stations([Node("서울역", 4), Node("동대문역사문화공원", 2)])
    assert filled.filled_count == 4  # 회현 명동 충무로 + (동대문역사문화공원, 4)
    assert filled.nodes[-2:] == [Node("동대문역사문화공원", 4), Node("동대문역사문화공원", 2)]


def test_fill_skipped_stations_unfillable_returns_none():
    assert REAL.fill_skipped_stations([Node("서울역", 1), Node("잠실", 2)]) is None
    assert REAL.fill_skipped_stations([Node("서울역", 4), Node("없는역", 4)]) is None
    # 같은 노드 반복
    assert REAL.fill_skipped_stations([Node("서울역", 4), Node("서울역", 4)]) is None


def test_fill_skipped_stations_small_graph_fills_same_line_stop():
    # 작은 그래프: 1호선 A-B-C에서 A→C는 B를 채운다. 이전에는 경로 끊김이었다
    q = _q(max_transfers=0)
    truth = G.find_shortest_route("A", "C", max_transfers=0)
    g = GRADER.grade(q, Answer(path=[Node("A", 1), Node("C", 1)]), truth)
    assert g.filled == 1 and g.violations == [] and g.correct


def test_filled_path_is_checked_against_transfer_limit_and_deadline():
    # 채운 경로로 조건을 잰다: 규칙 2가 넣은 환승 1회가 상한 0을 넘고,
    # 채운 소요 시간 24분이 시한을 넘는다
    path = [Node("서울역", 4), Node("동대문역사문화공원", 2), Node("잠실", 2)]
    over = Question.from_dict({**QS["q2"], "max_transfers": 0})
    assert "환승 초과" in REAL_GRADER.grade(over, Answer(path=path), None).violations
    late = Question.from_dict({**QS["q2"], "depart": "08:00", "arrive_by": "08:10"})
    assert "시한 초과" in REAL_GRADER.grade(late, Answer(path=path), None).violations
