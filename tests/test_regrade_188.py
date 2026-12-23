"""#188 main 실행 원문을 새 채점으로 다시 채점한다. 실제 LLM 답이라 API 없이 쓴다."""

import json
from itertools import pairwise
from pathlib import Path

import pytest

from subway_route_agent.answering.answerers import parse_answer
from subway_route_agent.constants import QUESTIONS
from subway_route_agent.errors import AnswerParseError
from subway_route_agent.evaluation.grade import Grader
from subway_route_agent.models import Answer, Question
from subway_route_agent.network.data import load_rows
from subway_route_agent.network.graph import SubwayGraph

FIXTURES = Path(__file__).parent / "fixtures" / "gate188"
G = SubwayGraph.from_rows(load_rows())
GRADER = Grader(G)
QS = {q["id"]: Question.from_dict(q)
      for q in json.loads(QUESTIONS.read_text(encoding="utf-8"))}


def _answers(name: str) -> dict[str, Answer]:
    out = {}
    for qid, rec in json.loads((FIXTURES / name).read_text(encoding="utf-8")).items():
        try:
            parsed = parse_answer(rec["raw"] or "")
            path, seconds = parsed.path, parsed.seconds
        except AnswerParseError:
            path, seconds = [], None  # 실패·빈 경로는 답 없음
        out[qid] = Answer(path=path, seconds=seconds)
    return out


def _minutes(hhmm: str) -> int:
    """제품 코드의 시한 비교와 따로 계산한다."""
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _old_correct(q: Question, ans: Answer, truth) -> bool:
    """#188까지의 맞음 판정. 빠진 역을 채우지 않고 답 경로를 그대로 쓴다."""
    if not ans.path or truth is None:
        return False
    path = ans.path
    actual = G.calculate_path_seconds(path)
    if actual is None or path[0].station != q.origin or path[-1].station != q.dest:
        return False
    if q.max_transfers is not None:
        if sum(a.line != b.line for a, b in pairwise(path)) > q.max_transfers:
            return False
    if q.arrive_by and q.depart:
        if _minutes(q.depart) * 60 + actual > _minutes(q.arrive_by) * 60:
            return False
    return actual == truth.seconds


# (원문 파일, 질문 수, 지나는 역을 다 쓴 답 수). 숫자를 박아 두어 파싱이 조용히 비어도 잡힌다
FULL_PATH_COUNTS = [("raw-llm.json", 10, 7), ("raw-llm-tools.json", 10, 2)]


@pytest.mark.parametrize("name,total,full", FULL_PATH_COUNTS)
def test_full_path_answers_grade_like_188(name, total, full):
    unchanged = 0
    answers = _answers(name)
    assert len(answers) == total
    for qid, ans in answers.items():
        q = QS[qid]
        truth = GRADER.find_truth(q)
        new = GRADER.grade(q, ans, truth)
        if ans.path and new.filled == 0:
            assert new.correct == _old_correct(q, ans, truth), (name, qid)
            unchanged += 1
    assert unchanged == full
