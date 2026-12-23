import json

from subway_route_agent.answering.answerers import ANSWERERS, answer_with_stub
from subway_route_agent.constants import ROOT
from subway_route_agent.models import Answer


def test_stub_returns_empty_answer_for_any_text():
    for text in ["강남에서 홍대입구까지", "", "아무 문장"]:
        a = answer_with_stub(text)
        assert a == Answer(path=[], seconds=None, tool_calls=0)
        assert (a.parse_error, a.tokens, a.raw) == (None, 0, None)


def test_registry_has_stub_llm_and_both_tool_configurations():
    assert list(ANSWERERS) == [
        "stub", "llm", "llm-tools", "llm-tools-coarse", "llm-tools-search"]


def test_questions_file_has_ten_questions_with_fields():
    qs = json.loads((ROOT / "data" / "questions.json").read_text(encoding="utf-8"))
    assert [q["id"] for q in qs] == [f"q{i}" for i in range(1, 11)]
    for q in qs:
        assert {"text", "origin", "dest", "max_transfers", "depart", "arrive_by"} <= q.keys()


def test_answer_no_route_defaults_to_false():
    assert Answer().no_route is False
