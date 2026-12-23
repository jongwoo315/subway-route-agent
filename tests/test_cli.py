import json

from subway_route_agent.cli import main
from subway_route_agent.constants import QUESTIONS
from subway_route_agent.evaluation.compare_report import COMPARE_COLUMNS, CompareReport
from subway_route_agent.evaluation.report import AnswererReport, format_path, format_seconds
from subway_route_agent.models import Answer, Grade, Node, Result, Route, Row
from subway_route_agent.network.graph import SubwayGraph

NO_TRUTH = {"q6", "q7"}


def render(answerer, data_name, results, model=None, counts=None):
    return AnswererReport(
        answerer, data_name, results, model=model, transfer_counts=counts).render()


def render_compare(data_name, rounds_by_answerer, models, graph, counts=None):
    return CompareReport(data_name, rounds_by_answerer, models, graph, counts).render()


def _cells(text):
    """리포트 표를 {질문: {열 이름: 값}}으로 읽는다. 열 위치에 기대지 않는다."""
    lines = [ln for ln in text.splitlines() if ln.startswith("| ")]
    cols = [c.strip() for c in lines[0].strip("| ").split(" | ")]
    return {row.strip("| ").split(" | ")[0]: dict(zip(cols, [c.strip() for c in
            row.strip("| ").split(" | ")], strict=True))
            for row in lines[2:]}


def test_main_runs_end_to_end(tmp_path, capsys, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)  # stub은 키 없이 끝까지 돈다
    out = tmp_path / "stub.md"
    assert main(["--out", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert capsys.readouterr().out.strip() == text.strip()
    rows = {line.split(" | ")[0].lstrip("| "): line.split(" | ") for line in text.splitlines()}
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    for q in questions:
        assert q["id"] in rows
        # 정답 없음 질문(q6 시한을 못 맞춘다, q7 환승 0회로 갈 길이 없다)만 정답이 없음이다
        none = q["id"] in NO_TRUTH
        assert (rows[q["id"]][1] == "없음") == none and (rows[q["id"]][2] == "없음") == none
    assert f"정답률 0/{len(questions)} (0%)" in text
    assert "- 직접 계산으로 확인한 정답: 8/8" in text
    # 환승 시간 머리: 출처 한 줄, 환승역 수 한 줄. 실제 그래프는 35개 모두 데이터 값이다
    assert ("- 환승 시간: 서울교통공사 환승역 거리·소요시간 (data.go.kr 15044419, 2026-08-31 기준, "
            "최단 환승거리 ÷ 초당 1.2m)") in text
    assert ("- 데이터 환승 시간을 쓴 환승역 35개 · 180초가 남은 환승역 0개 "
            "(갈아타는 방향 78개 중 반대 방향 값 1개). 기다리는 시간은 0으로 본다") in text
    assert "고정한 stub" not in text  # 정답이 있는 8개 모두 직접 계산한 값이 있다
    assert rows["q1"][1] == "강남(2) → 홍대입구(2)" and rows["q1"][2] == "29분 0초"


def test_render_counts_correct_and_answered_rows():
    # stub만 돌리면 정답률이 늘 0이라 hits 계산이 고장 나도 안 걸린다
    route = Route([Node("A", 1), Node("C", 1)], 660, 0)
    hit = Result("q1", route, Answer(path=route.nodes, seconds=660), Grade(True, True), 1.0)
    miss = Result("q2", route, Answer(), Grade(False, False), 1.0)
    text = render("t", "d.csv", [hit, miss])
    assert "정답률 1/2 (50%)" in text
    rows = {line.split(" | ")[0].lstrip("| "): line.split(" | ") for line in text.splitlines()}
    assert rows["q1"][3:5] == ["O", "O"] and rows["q2"][3:5] == ["X", "X"]


def test_unknown_answerer_is_rejected(tmp_path):
    import pytest

    with pytest.raises(SystemExit):
        main(["--answerer", "gpt", "--out", str(tmp_path / "x.md")])


def test_format_seconds():
    assert format_seconds(1740) == "29분 0초"
    assert format_seconds(65) == "1분 5초"
    assert format_seconds(None) == "없음"


def test_format_path_shows_endpoints_and_transfer_stations_only():
    rows = [
        Row(1, "A", 0), Row(1, "B", 60), Row(1, "C", 600),
        Row(2, "B", 0), Row(2, "C", 60),
    ]
    g = SubwayGraph.from_rows(rows)
    assert format_path(g.find_shortest_route("A", "C", max_transfers=0)) == "A(1) → C(1)"
    assert format_path(g.find_shortest_route("A", "C")) == "A(1) → B(1→2) → C(2)"
    assert format_path(None) == "없음"


def test_default_report_path_follows_answerer(tmp_path, monkeypatch):
    from subway_route_agent import cli

    monkeypatch.setattr(cli, "REPORT_DIR", tmp_path)
    assert main([]) == 0
    assert (tmp_path / "stub.md").exists()


def test_render_counts_parse_failures_and_shows_tokens():
    route = Route([Node("A", 1), Node("C", 1)], 660, 0)
    ok = Result("q1", route, Answer(path=route.nodes, tokens=120), Grade(True, True), 1.0)
    bad = Result("q2", route, Answer(parse_error="JSON 아님", tokens=80), Grade(False, False), 1.0)
    text = render("llm", "d.csv", [ok, bad], model="gpt-x")
    assert "- 파싱 실패 1/2" in text
    assert "- 답하는 쪽: llm (모델 gpt-x)" in text
    lines = text.splitlines()
    header = next(line for line in lines if line.startswith("| 질문"))
    assert header.split(" | ")[-1].strip(" |") == "토큰"
    assert lines[0] == "# 리포트"
    rows = {line.split(" | ")[0].lstrip("| "): line.split(" | ") for line in lines}
    assert rows["q1"][-1].strip(" |") == "120" and rows["q2"][-1].strip(" |") == "80"


def _question(qid, origin, dest, **kw):
    q = {"id": qid, "text": f"{origin}에서 {dest}까지", "origin": origin, "dest": dest,
         "max_transfers": None, "depart": None, "arrive_by": None}
    return {**q, **kw}


def _run_with(monkeypatch, tmp_path, questions):
    from subway_route_agent import cli

    qfile = tmp_path / "questions.json"
    qfile.write_text(json.dumps(questions, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(cli, "QUESTIONS", qfile)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    out = tmp_path / "stub.md"
    return main(["--out", str(out)]), out


def _rows(text):
    return {line.split(" | ")[0].lstrip("| "): line.split(" | ") for line in text.splitlines()}


def test_station_missing_from_graph_stops_before_running(monkeypatch, tmp_path, capsys):
    qs = [_question("q1", "강남", "홍대입구"), _question("q5", "강남", "무슨역")]
    code, out = _run_with(monkeypatch, tmp_path, qs)
    assert code == 2 and not out.exists()
    assert "질문 q5: 그래프에 없는 역 — 무슨역" in capsys.readouterr().err


def test_every_missing_station_is_reported(monkeypatch, tmp_path, capsys):
    qs = [_question("q1", "가나다", "라마바")]
    code, _ = _run_with(monkeypatch, tmp_path, qs)
    err = capsys.readouterr().err
    assert code == 2 and "가나다" in err and "라마바" in err


def test_alias_station_name_passes_the_check_and_is_found(monkeypatch, tmp_path):
    # 총신대입구는 그래프에서 이수다. 별칭을 바꾼 뒤 검사하고 정답도 같은 이름으로 찾는다
    code, out = _run_with(monkeypatch, tmp_path, [_question("q1", "총신대입구", "사당")])
    assert code == 0
    assert _rows(out.read_text(encoding="utf-8"))["q1"][1] != "없음"


def test_deadline_that_even_shortest_route_misses_has_no_truth(monkeypatch, tmp_path):
    # 건대입구→강남 최단은 15분인데 시한까지 10분이다
    missed = _question("q6", "건대입구", "강남", depart="08:40", arrive_by="08:50")
    kept = _question("q7", "건대입구", "강남", depart="08:40", arrive_by="09:00")
    code, out = _run_with(monkeypatch, tmp_path, [missed, kept])
    rows = _rows(out.read_text(encoding="utf-8"))
    assert code == 0
    assert rows["q6"][1] == "없음" and rows["q6"][2] == "없음"
    assert rows["q7"][1] != "없음" and rows["q7"][2] == "15분 0초"


def test_arriving_exactly_at_the_deadline_keeps_truth(monkeypatch, tmp_path):
    # 건대입구→강남 최단은 900초. 8시 40분 + 15분 = 8시 55분에 딱 맞으면 정답이 있다.
    # 1분 모자라면 없다
    on_time = _question("a", "건대입구", "강남", depart="08:40", arrive_by="08:55")
    one_minute_short = _question("b", "건대입구", "강남", depart="08:40", arrive_by="08:54")
    code, out = _run_with(monkeypatch, tmp_path, [on_time, one_minute_short])
    rows = _rows(out.read_text(encoding="utf-8"))
    assert code == 0
    assert rows["a"][2] == "15분 0초" and rows["b"][2] == "없음"


def test_render_counts_hand_checked_answers_among_questions_with_truth():
    route = Route([Node("A", 1), Node("C", 1)], 660, 0)
    g = Grade(False, False)
    checked = Result("q1", route, Answer(), g, 1.0, hand_checked=True)
    unchecked = Result("q2", route, Answer(), g, 1.0)
    no_truth = Result("q3", None, Answer(), g, 1.0, hand_checked=True)  # 정답 없음은 세지 않는다
    text = render("t", "d.csv", [checked, unchecked, no_truth])
    assert "- 직접 계산으로 확인한 정답: 1/2" in text
    lines = text.splitlines()
    assert lines.index("- 파싱 실패 0/3") + 1 == lines.index("- 직접 계산으로 확인한 정답: 1/2")


# ---- 여러 답하는 쪽 · 비교 리포트 (#188) ----

_Q1 = json.loads(QUESTIONS.read_text(encoding="utf-8"))[0]
# q1 직접 계산한 경로
GOOD_PATH = [Node(st, seg["line"]) for seg in _Q1["hand_path"] for st in seg["stations"]]


def _fake_answerers(monkeypatch, tmp_path):
    """API 없이 도는 가짜 답하는 쪽. good은 q1 직접 계산한 경로를 모든 질문에 말한다."""
    from subway_route_agent import cli
    from subway_route_agent.answering.answerers import ANSWERERS

    monkeypatch.setattr(cli, "REPORT_DIR", tmp_path / "reports")
    monkeypatch.setitem(ANSWERERS, "good", lambda text: Answer(
        path=GOOD_PATH, seconds=1740, tool_calls=2, tokens=50, raw="g"))
    monkeypatch.setitem(ANSWERERS, "broken", lambda text: Answer(
        path=[Node("강남", 2), Node("홍대입구", 5)], tool_calls=0, tokens=7, raw="b"))
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    return tmp_path / "reports"


def test_single_answerer_writes_no_compare_report(monkeypatch, tmp_path):
    reports = _fake_answerers(monkeypatch, tmp_path)
    assert main(["--answerer", "stub"]) == 0
    assert (reports / "stub.md").exists() and not (reports / "compare.md").exists()


def test_duplicate_answerer_name_runs_once_without_compare(monkeypatch, tmp_path):
    reports = _fake_answerers(monkeypatch, tmp_path)
    assert main(["--answerer", "stub", "stub"]) == 0
    assert not (reports / "compare.md").exists()


def test_two_answerers_write_each_report_and_compare_with_one_row_per_question(
    monkeypatch, tmp_path
):
    reports = _fake_answerers(monkeypatch, tmp_path)
    assert main(["--answerer", "stub", "good"]) == 0
    assert (reports / "stub.md").exists() and (reports / "good.md").exists()
    text = (reports / "compare.md").read_text(encoding="utf-8")
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    table = [line for line in text.splitlines() if line.startswith("| q")]
    assert len(table) == len(questions) == 10
    header = next(line for line in text.splitlines() if line.startswith("| 질문"))
    for name in ("stub", "good"):
        for col in ("맞음", "채운 역", "답 경로 소요 시간", "답이 말한 시간"):
            assert f"{name} {col}" in header
    assert header.startswith("| 질문 | 정답 시간 |")
    assert "지시문에만" not in text  # llm-tools를 돌리지 않았으면 지시문 차이 줄도 없다
    assert "- 데이터 환승 시간을 쓴 환승역 35개 · 180초가 남은 환승역 0개" in text
    # 질문마다 두 답하는 쪽 값이 다 있다(열 수 = 2 + 4 × 2)
    assert all(len(row.strip("| ").split(" | ")) == 10 for row in table)


def test_compare_marks_broken_path_and_empty_answer_and_times(monkeypatch, tmp_path):
    reports = _fake_answerers(monkeypatch, tmp_path)
    assert main(["--answerer", "stub", "broken", "good"]) == 0
    text = (reports / "compare.md").read_text(encoding="utf-8")
    q1 = _cells(text)["q1"]
    assert [q1[f"stub {c}"] for c in COMPARE_COLUMNS] == ["X", "0", "답 없음", "없음"]
    assert [q1[f"broken {c}"] for c in COMPARE_COLUMNS] == ["X", "0", "끊김", "없음"]
    assert [q1[f"good {c}"] for c in COMPARE_COLUMNS] == ["O", "0", "29분 0초", "29분 0초"]
    assert "good" in text and "- good: 정답률 1/10" in text


def test_compare_shows_filled_path_time_not_broken_for_filled_correct_answer(
    monkeypatch, tmp_path
):
    from subway_route_agent.answering.answerers import ANSWERERS

    reports = _fake_answerers(monkeypatch, tmp_path)
    monkeypatch.setitem(ANSWERERS, "gap", lambda text: Answer(
        path=[Node("강남", 2), Node("홍대입구", 2)], seconds=1740, raw="g"))
    assert main(["--answerer", "stub", "gap"]) == 0
    q1 = _cells((reports / "compare.md").read_text(encoding="utf-8"))["q1"]
    assert [q1[f"gap {c}"] for c in COMPARE_COLUMNS] == ["O", "16", "29분 0초", "29분 0초"]


def test_compare_head_counts_calls_tokens_seconds_match_and_limit(monkeypatch, tmp_path):
    from subway_route_agent import cli
    from subway_route_agent.answering.answerers import ANSWERERS
    from subway_route_agent.constants import LIMIT_REACHED

    reports = _fake_answerers(monkeypatch, tmp_path)
    monkeypatch.setattr(cli, "QUESTIONS", _write_questions(tmp_path, [
        _question("a", "강남", "홍대입구", max_transfers=1),
        _question("b", "강남", "홍대입구", max_transfers=1)]))  # q1과 같은 조건
    answers = iter([Answer(path=GOOD_PATH, seconds=1740, tool_calls=3, tokens=10),
                    Answer(parse_error=LIMIT_REACHED, tool_calls=25, tokens=90)])
    monkeypatch.setitem(ANSWERERS, "capped", lambda text: next(answers))
    assert main(["--answerer", "stub", "capped"]) == 0
    text = (reports / "compare.md").read_text(encoding="utf-8")
    line = next(ln for ln in text.splitlines() if ln.startswith("- capped:"))
    assert "정답률 1/2" in line and "파싱 실패 1/2" in line
    assert "도구 호출 28" in line and "토큰 100" in line
    assert "답이 말한 시간이 정답과 같은 질문 1/2" in line
    assert "도구 호출 상한에 닿은 질문 1" in line


def _write_questions(tmp_path, questions):
    qfile = tmp_path / "questions.json"
    qfile.write_text(json.dumps(questions, ensure_ascii=False), encoding="utf-8")
    return qfile


def test_out_with_two_answerers_is_the_compare_path_and_raw_is_split(monkeypatch, tmp_path):
    reports = _fake_answerers(monkeypatch, tmp_path)
    out, raw = tmp_path / "x" / "cmp.md", tmp_path / "r" / "raw.json"
    assert main(["--answerer", "stub", "good", "--out", str(out), "--raw", str(raw)]) == 0
    assert out.exists() and (reports / "stub.md").exists() and (reports / "good.md").exists()
    assert not (reports / "compare.md").exists()
    assert json.loads((tmp_path / "r" / "raw-good.json").read_text("utf-8"))["q1"]["raw"] == "g"
    assert (tmp_path / "r" / "raw-stub.json").exists() and not raw.exists()


def test_raw_with_one_answerer_keeps_the_given_path(monkeypatch, tmp_path):
    _fake_answerers(monkeypatch, tmp_path)
    raw = tmp_path / "raw.json"
    assert main(["--answerer", "good", "--raw", str(raw)]) == 0
    assert raw.exists()


def test_llm_tools_without_key_exits_2_before_any_report(monkeypatch, tmp_path, capsys):
    reports = _fake_answerers(monkeypatch, tmp_path)
    assert main(["--answerer", "stub", "llm-tools"]) == 2
    assert "OPENAI_API_KEY가 없다" in capsys.readouterr().err
    assert not reports.exists()


def test_llm_tools_report_names_model_and_tools(monkeypatch, tmp_path):
    from subway_route_agent.answering.answerers import ANSWERERS
    from subway_route_agent.constants import MODEL

    reports = _fake_answerers(monkeypatch, tmp_path)
    monkeypatch.setenv("OPENAI_API_KEY", "dummy")
    monkeypatch.setitem(ANSWERERS, "llm-tools", lambda text: Answer(tool_calls=4))
    assert main(["--answerer", "llm-tools"]) == 0
    text = (reports / "llm-tools.md").read_text(encoding="utf-8")
    assert f"- 답하는 쪽: llm-tools (모델 {MODEL})" in text
    assert ("- 도구: find_station, line_stations, travel_seconds, transfer_seconds "
            "(호출 상한 25)") in text
    assert _cells(text)["q1"]["도구 호출"] == "4"


def test_api_error_in_second_answerer_keeps_first_raw_and_writes_no_report(
    monkeypatch, tmp_path
):
    import openai

    from subway_route_agent.answering.answerers import ANSWERERS

    reports = _fake_answerers(monkeypatch, tmp_path)

    def fail(text):
        raise openai.APIError("연결 실패", request=None, body=None)

    monkeypatch.setenv("OPENAI_API_KEY", "dummy")
    monkeypatch.setitem(ANSWERERS, "llm-tools", fail)
    raw = tmp_path / "raw.json"
    assert main(["--answerer", "good", "llm-tools", "--raw", str(raw)]) == 1
    assert (tmp_path / "raw-good.json").exists()
    assert not reports.exists()


def test_render_compare_unit_head_and_rows():
    g = SubwayGraph.from_rows([Row(1, "A", 0), Row(1, "B", 60), Row(1, "C", 600)])
    truth = Route([Node("A", 1), Node("C", 1)], 660, 0)
    path = [Node("A", 1), Node("B", 1), Node("C", 1)]
    hit = Result("q1", truth, Answer(path=path, seconds=660, tool_calls=1, tokens=5),
                 Grade(True, True), 2000.0)
    miss = Result("q1", truth, Answer(), Grade(False, False), 500.0)
    text = render_compare("d.csv", {"x": [[hit]], "y": [[miss]]}, {"x": "m1", "y": None}, g)
    assert "- x (모델 m1): 정답률 1/1" in text and "- y: 정답률 0/1" in text
    assert "응답 시간 합 2.0초" in text and "응답 시간 합 0.5초" in text
    row = next(line for line in text.splitlines() if line.startswith("| q1"))
    assert [c.strip(" |") for c in row.split(" | ")][1:] == [
        "11분 0초", "O", "0", "11분 0초", "11분 0초", "X", "0", "답 없음", "없음"]


def test_report_shows_no_route_answer_as_answered_and_compare_cell_says_no_route():
    g = SubwayGraph.from_rows([Row(1, "A", 0), Row(1, "B", 60)])
    r = Result("q6", None, Answer(no_route=True), Grade(True, True), 1.0)
    assert _cells(render("t", "d.csv", [r]))["q6"]["답 있음"] == "O"
    text = render_compare("d.csv", {"x": [[r]]}, {}, g)
    assert _cells(text)["q6"]["x 답 경로 소요 시간"] == "길 없음"


def _rounds_with_hits(hits, n=10, tool_calls=1, tokens=10, ms=1000.0):
    """회차마다 질문 n개 중 hits[i]개가 맞은 가짜 결과."""
    truth = Route([Node("A", 1), Node("B", 1)], 60, 0)
    return [[Result(f"q{i + 1}", truth, Answer(tool_calls=tool_calls, tokens=tokens),
                    Grade(True, i < k), ms) for i in range(n)] for k in hits]


def test_render_compare_mean_difference_and_double_standard_error_from_rejected_values():
    g = SubwayGraph.from_rows([Row(1, "A", 0), Row(1, "B", 60)])
    by = {"llm-tools": _rounds_with_hits([2, 3, 3, 2, 2]),
          "llm-tools-coarse": _rounds_with_hits([3, 2, 2, 5, 4])}
    text = render_compare("d.csv", by, {}, g)
    line = next(ln for ln in text.splitlines() if ln.startswith("- 정답률(맞은 질문 수):"))
    assert "llm-tools 평균 2.40(표준편차 0.55)" in line
    assert "llm-tools-coarse 평균 3.20(표준편차 1.30)" in line
    assert "d = -0.80" in line and "e = 1.26" in line and line.endswith("|d| ≥ e: 아니오")
    # 지표마다 한 줄, 회차별 지표 표 아래에 있다
    labels = ["정답률(맞은 질문 수)", "질문당 도구 호출", "질문당 응답 시간(초)", "토큰"]
    lines = text.splitlines()
    idx = [next(i for i, ln in enumerate(lines) if ln.startswith(f"- {lab}:")) for lab in labels]
    assert idx == sorted(idx)
    last_range = max(i for i, ln in enumerate(lines) if ln.startswith("| llm-tools-coarse | 범위"))
    assert idx[0] > last_range


def test_render_compare_says_yes_when_difference_exceeds_double_standard_error():
    g = SubwayGraph.from_rows([Row(1, "A", 0), Row(1, "B", 60)])
    by = {"x": _rounds_with_hits([2, 2, 3, 2, 2]), "y": _rounds_with_hits([8, 8, 9, 8, 8])}
    text = render_compare("d.csv", by, {}, g)
    line = next(ln for ln in text.splitlines() if ln.startswith("- 정답률(맞은 질문 수):"))
    assert "d = -6.00" in line and line.endswith("|d| ≥ e: 예")


def test_render_compare_mean_difference_lines_read_each_metric_from_its_own_column():
    # 정답률 말고 세 줄도 열 위치가 맞는지 보려고 회차마다 값을 다르게 넣는다
    g = SubwayGraph.from_rows([Row(1, "A", 0), Row(1, "B", 60)])
    truth = Route([Node("A", 1), Node("B", 1)], 60, 0)

    def rounds(per_round):  # (질문당 도구 호출, 질문당 토큰, 질문당 ms) 회차마다, 질문 2개
        return [[Result(f"q{i}", truth, Answer(tool_calls=c, tokens=t), Grade(True, True), ms)
                 for i in (1, 2)] for c, t, ms in per_round]

    by = {"x": rounds([(1, 10, 1000.0), (2, 20, 2000.0), (3, 30, 3000.0)]),
          "y": rounds([(1, 10, 1000.0)] * 3)}
    text = render_compare("d.csv", by, {}, g)
    lines = {ln.split(":")[0]: ln for ln in text.splitlines() if ln.startswith("- 질문당")
             or ln.startswith("- 토큰")}
    assert "d = +1.00, e = 1.15, |d| ≥ e: 아니오" in lines["- 질문당 도구 호출"]
    assert "x 평균 2.00(표준편차 1.00)" in lines["- 질문당 도구 호출"]
    assert "d = +1.00, e = 1.15, |d| ≥ e: 아니오" in lines["- 질문당 응답 시간(초)"]
    assert "x 평균 40.00(표준편차 20.00)" in lines["- 토큰"]
    assert "d = +20.00, e = 23.09, |d| ≥ e: 아니오" in lines["- 토큰"]


def test_render_compare_says_no_when_both_answerers_have_identical_rounds():
    # d = 0, e = 0이면 0 ≥ 0이 참이 되어 차이가 없는데 「예」가 나왔다
    g = SubwayGraph.from_rows([Row(1, "A", 0), Row(1, "B", 60)])
    by = {"x": _rounds_with_hits([3, 3, 3]), "y": _rounds_with_hits([3, 3, 3])}
    text = render_compare("d.csv", by, {}, g)
    line = next(ln for ln in text.splitlines() if ln.startswith("- 정답률(맞은 질문 수):"))
    assert "d = +0.00, e = 0.00" in line and line.endswith("|d| ≥ e: 아니오")


def test_render_compare_has_no_mean_difference_lines_for_one_round():
    g = SubwayGraph.from_rows([Row(1, "A", 0), Row(1, "B", 60)])
    one = {"x": _rounds_with_hits([2]), "y": _rounds_with_hits([3])}
    assert "|d| ≥ e" not in render_compare("d.csv", one, {}, g)
    three_one = {k: _rounds_with_hits([2]) for k in "xyz"}
    assert "|d| ≥ e" not in render_compare("d.csv", three_one, {}, g)
    three = {k: _rounds_with_hits([2, 3]) for k in "xyz"}
    assert "- x 대 z 정답률(맞은 질문 수):" in render_compare("d.csv", three, {}, g)
    two = {k: _rounds_with_hits([2, 3]) for k in "xy"}
    assert "|d| ≥ e" in render_compare("d.csv", two, {}, g)


def test_render_heads_name_stations_that_keep_180_seconds():
    g = SubwayGraph.from_rows([Row(1, "A", 0), Row(1, "B", 60), Row(2, "B", 0), Row(2, "C", 60)],
                    transfers={})
    counts = g.count_transfers({})
    r = Result("q1", None, Answer(), Grade(False, False), 0.0)
    line = ("- 데이터 환승 시간을 쓴 환승역 0개 · 180초가 남은 환승역 1개(B) "
            "(갈아타는 방향 2개 중 반대 방향 값 0개). 기다리는 시간은 0으로 본다")
    assert line in render("t", "d.csv", [r], counts=counts)
    assert line in render_compare("d.csv", {"x": [[r]]}, {}, g, counts=counts)


def test_render_compare_shows_instruction_difference_only_with_llm_tools():
    g = SubwayGraph.from_rows([Row(1, "A", 0), Row(1, "B", 60)])
    r = Result("q1", None, Answer(), Grade(False, False), 0.0)
    with_tools = render_compare("d.csv", {"stub": [[r]], "llm-tools": [[r]]}, {}, g)
    assert ("- LLM + 도구 지시문에만 도구 안내 한 문장과 「환승 시간은 역과 호선마다 다르다. "
            "경로는 직접 고른다」 문장이 있다") in with_tools
    without = render_compare("d.csv", {"stub": [[r]], "llm": [[r]]}, {}, g)
    assert "지시문에만" not in without


def test_render_compare_does_not_count_empty_answer_as_matching_no_truth_question():
    # 정답 없음 질문(truth=None)에서 말한 시간도 None이어도 「정답과 같은 질문」으로 세지 않는다
    g = SubwayGraph.from_rows([Row(1, "A", 0), Row(1, "B", 60)])
    r = Result("q6", None, Answer(), Grade(False, False), 0.0)
    text = render_compare("d.csv", {"stub": [[r]], "llm": [[r]]}, {}, g)
    assert "답이 말한 시간이 정답과 같은 질문 0/1" in text


def test_report_has_filled_column_right_after_correct():
    route = Route([Node("A", 1), Node("C", 1)], 660, 0)
    r = Result("q1", route, Answer(path=route.nodes), Grade(True, True, filled=3), 1.0)
    text = render("t", "d.csv", [r])
    header = next(ln for ln in text.splitlines() if ln.startswith("| 질문"))
    cols = [c.strip() for c in header.strip("| ").split(" | ")]
    assert cols[cols.index("맞음") + 1] == "채운 역"
    assert _cells(text)["q1"]["채운 역"] == "3"


def test_compare_head_counts_correct_answers_without_filling():
    g = SubwayGraph.from_rows([Row(1, "A", 0), Row(1, "B", 60), Row(1, "C", 600)])
    truth = Route([Node("A", 1), Node("C", 1)], 660, 0)
    full = Result("q1", truth, Answer(), Grade(True, True, filled=0), 1.0)
    filled = Result("q2", truth, Answer(), Grade(True, True, filled=2), 1.0)
    wrong = Result("q3", truth, Answer(), Grade(True, False, filled=0), 1.0)
    text = render_compare("d.csv", {"x": [[full, filled, wrong]]}, {}, g)
    line = next(ln for ln in text.splitlines() if ln.startswith("- x:"))
    assert "정답률 2/3" in line and "채우지 않고도 맞은 질문 1/3" in line
    assert _cells(text)["q2"]["x 채운 역"] == "2"


def test_compare_head_does_not_count_no_route_answer_as_correct_without_filling():
    # 길 없음으로 맞힌 답은 경로가 없어 채울 것도 없다. 섞이면 이 숫자가 부푼다
    g = SubwayGraph.from_rows([Row(1, "A", 0), Row(1, "B", 60)])
    r = Result("q6", None, Answer(no_route=True), Grade(True, True, filled=0), 1.0)
    text = render_compare("d.csv", {"x": [[r]]}, {}, g)
    line = next(ln for ln in text.splitlines() if ln.startswith("- x:"))
    assert "정답률 1/1" in line and "채우지 않고도 맞은 질문 0/1" in line


def test_raw_file_has_tool_log(monkeypatch, tmp_path):
    from subway_route_agent.answering.answerers import ANSWERERS

    reports = _fake_answerers(monkeypatch, tmp_path)
    log = [{"name": "find_station", "arguments": "{}", "output": "{}"}]
    monkeypatch.setitem(ANSWERERS, "logged", lambda text: Answer(raw="x", tool_log=log))
    raw = tmp_path / "raw.json"
    assert main(["--answerer", "logged", "--raw", str(raw)]) == 0
    assert json.loads(raw.read_text("utf-8"))["q1"]["tool_log"] == log
    assert reports.exists()


# ---- #190: --repeat · 회차별 지표 · 실행 간 범위 ----


def _tables(text):
    """리포트의 표를 [(머리 칸, [행 칸...])]로 읽는다. 표는 빈 줄로 갈린다."""
    out, cur = [], []
    for ln in text.splitlines() + [""]:
        if ln.startswith("| "):
            cur.append([c.strip() for c in ln.strip("| ").split(" | ")])
        elif cur:
            out.append((cur[0], cur[2:]))
            cur = []
    return out


def _metric_table(text):
    """회차별 지표 표를 {(답하는 쪽, 회차): {열 이름: 값}}로 읽는다."""
    head, rows = next(t for t in _tables(text) if t[0][:2] == ["답하는 쪽", "회차"])
    return head, {(r[0], r[1]): dict(zip(head, r, strict=True)) for r in rows}


METRIC_COLUMNS = [
    "정답률", "지어낸 역", "지어낸 소요 시간", "질문당 도구 호출", "질문당 응답 시간(초)",
    "파싱 실패", "토큰", "도구 호출 상한에 닿은 질문",
]


def _result(qid, correct, *, invented=0, invented_time=0, calls=0, ms=0.0, tokens=0, error=None):
    route = Route([Node("A", 1), Node("C", 1)], 660, 0)
    return Result(qid, route, Answer(tool_calls=calls, tokens=tokens, parse_error=error),
                  Grade(True, correct, invented_stations=invented, invented_time=invented_time),
                  ms)


def test_repeat_must_be_at_least_one():
    import pytest

    for bad in ("0", "-1", "x"):
        with pytest.raises(SystemExit):
            main(["--repeat", bad])


def test_repeat_runs_each_answerer_that_many_times_and_splits_raw_by_round(
    monkeypatch, tmp_path
):
    from subway_route_agent.answering.answerers import ANSWERERS

    reports = _fake_answerers(monkeypatch, tmp_path)
    calls = []
    monkeypatch.setitem(ANSWERERS, "counted", lambda text: calls.append(text) or Answer(raw="c"))
    raw = tmp_path / "r" / "raw.json"
    assert main(["--answerer", "counted", "good", "--repeat", "2", "--raw", str(raw)]) == 0
    assert len(calls) == 2 * 10
    for name in ("counted", "good"):
        for rnd in (1, 2):
            assert (tmp_path / "r" / f"raw-{name}-{rnd}.json").exists()
    assert not raw.exists() and not (tmp_path / "r" / "raw-good.json").exists()
    assert (reports / "compare.md").exists() and (reports / "good.md").exists()


def test_repeat_with_one_answerer_still_splits_raw_by_round(monkeypatch, tmp_path):
    _fake_answerers(monkeypatch, tmp_path)
    raw = tmp_path / "raw.json"
    assert main(["--answerer", "good", "--repeat", "2", "--raw", str(raw)]) == 0
    assert (tmp_path / "raw-good-1.json").exists() and (tmp_path / "raw-good-2.json").exists()
    assert not raw.exists()


def test_single_answerer_report_uses_the_last_round(monkeypatch, tmp_path):
    from subway_route_agent.answering.answerers import ANSWERERS

    reports = _fake_answerers(monkeypatch, tmp_path)
    seen = iter(range(100))
    monkeypatch.setitem(ANSWERERS, "grow", lambda text: Answer(tool_calls=next(seen) // 10))
    assert main(["--answerer", "grow", "--repeat", "3"]) == 0
    text = (reports / "grow.md").read_text(encoding="utf-8")
    assert {c["도구 호출"] for c in _cells(text).values()} == {"2"}  # 회차 3(0부터 2)
    assert "- 3회 중 마지막 회차 결과다" in text  # 한 회차만 보인다는 것을 리포트가 말한다


def test_report_has_no_last_round_note_when_run_once(monkeypatch, tmp_path):
    reports = _fake_answerers(monkeypatch, tmp_path)
    assert main(["--answerer", "good"]) == 0
    assert "마지막 회차" not in (reports / "good.md").read_text(encoding="utf-8")


def test_repeat_two_compare_has_per_round_metric_table_and_range_rows(monkeypatch, tmp_path):
    reports = _fake_answerers(monkeypatch, tmp_path)
    assert main(["--answerer", "stub", "good", "--repeat", "2"]) == 0
    text = (reports / "compare.md").read_text(encoding="utf-8")
    head, rows = _metric_table(text)
    assert head == ["답하는 쪽", "회차", *METRIC_COLUMNS]
    assert set(rows) == {("stub", "1"), ("stub", "2"), ("stub", "범위"),
                         ("good", "1"), ("good", "2"), ("good", "범위")}
    good1 = rows[("good", "1")]
    assert good1["정답률"] == "1/10" and good1["질문당 도구 호출"] == "2.0"
    assert good1["토큰"] == "500" and good1["파싱 실패"] == "0"
    # 값이 하나로 모이는 쪽은 범위도 한 값이다
    assert rows[("good", "범위")]["정답률"] == "1/10~1/10"
    assert rows[("stub", "범위")]["정답률"] == "0/10~0/10"
    # 열 수가 빈칸 없이 채워져 있다
    assert all(v for row in rows.values() for v in row.values())


def test_repeat_two_question_table_counts_hits_and_tool_calls_per_round(monkeypatch, tmp_path):
    from subway_route_agent.answering.answerers import ANSWERERS

    reports = _fake_answerers(monkeypatch, tmp_path)
    rounds = iter([0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 5, 5, 5, 5, 5, 5, 5, 5, 5, 5])
    monkeypatch.setitem(ANSWERERS, "varying", lambda text: Answer(
        path=GOOD_PATH, seconds=1740, tool_calls=next(rounds)))
    assert main(["--answerer", "good", "varying", "--repeat", "2"]) == 0
    text = (reports / "compare.md").read_text(encoding="utf-8")
    head, rows = next(t for t in _tables(text) if t[0][0] == "질문")
    assert head[:2] == ["질문", "정답 시간"]
    assert "good 맞은 횟수" in head and "varying 도구 호출" in head
    q1 = dict(zip(head, next(r for r in rows if r[0] == "q1"), strict=True))
    assert q1["good 맞은 횟수"] == "2/2" and q1["good 도구 호출"] == "2/2"
    assert q1["varying 맞은 횟수"] == "2/2" and q1["varying 도구 호출"] == "0/5"


def test_render_compare_ranges_and_per_question_averages():
    g = SubwayGraph.from_rows([Row(1, "A", 0), Row(1, "B", 60), Row(1, "C", 600)])
    r1 = [_result("q1", True, calls=2, ms=1000, tokens=10),
          _result("q2", False, invented=2, invented_time=1, calls=4, ms=3000, tokens=20)]
    r2 = [_result("q1", True, calls=0, ms=500, tokens=5),
          _result("q2", True, invented=1, calls=1, ms=500, tokens=5, error="JSON 아님")]
    text = render_compare("d.csv", {"x": [r1, r2]}, {}, g)
    _, rows = _metric_table(text)
    one, two, span = rows[("x", "1")], rows[("x", "2")], rows[("x", "범위")]
    assert (one["정답률"], one["지어낸 역"], one["지어낸 소요 시간"]) == ("1/2", "2", "1")
    assert (two["정답률"], two["지어낸 역"], two["지어낸 소요 시간"]) == ("2/2", "1", "0")
    assert one["질문당 도구 호출"] == "3.0" and two["질문당 도구 호출"] == "0.5"
    assert one["질문당 응답 시간(초)"] == "2.0" and two["질문당 응답 시간(초)"] == "0.5"
    assert one["파싱 실패"] == "0" and two["파싱 실패"] == "1"
    assert one["토큰"] == "30" and two["토큰"] == "10"
    assert span["정답률"] == "1/2~2/2" and span["지어낸 역"] == "1~2"
    assert span["지어낸 소요 시간"] == "0~1" and span["질문당 도구 호출"] == "0.5~3.0"
    assert span["질문당 응답 시간(초)"] == "0.5~2.0" and span["토큰"] == "10~30"
    assert span["파싱 실패"] == "0~1"


def test_render_compare_counts_questions_that_hit_the_tool_call_limit_per_round():
    from subway_route_agent.constants import LIMIT_REACHED

    g = SubwayGraph.from_rows([Row(1, "A", 0), Row(1, "B", 60)])
    capped = _result("q1", False, calls=25, error=LIMIT_REACHED)
    ok = _result("q2", True, calls=1)
    text = render_compare("d.csv", {"x": [[capped, capped], [ok, ok]]}, {}, g)
    _, rows = _metric_table(text)
    col = "도구 호출 상한에 닿은 질문"
    assert [rows[("x", "1")][col], rows[("x", "2")][col], rows[("x", "범위")][col]] == [
        "2", "0", "0~2"]


def test_render_compare_one_round_keeps_current_question_columns_and_has_no_range_rows():
    g = SubwayGraph.from_rows([Row(1, "A", 0), Row(1, "B", 60)])
    text = render_compare("d.csv", {"x": [[_result("q1", True)]]}, {}, g)
    head = next(t for t in _tables(text) if t[0][0] == "질문")[0]
    assert head == ["질문", "정답 시간"] + [f"x {c}" for c in COMPARE_COLUMNS]
    assert "범위" not in text


def test_compare_head_names_both_tool_sets_and_coarse_limit_only_when_present():
    from subway_route_agent.answering.prompts import COARSE_TOOLS, FINE_TOOLS

    g = SubwayGraph.from_rows([Row(1, "A", 0), Row(1, "B", 60)])
    r = [[_result("q1", True)]]
    both = render_compare("d.csv", {"llm-tools": r, "llm-tools-coarse": r}, {}, g)
    fine = ", ".join(t["name"] for t in FINE_TOOLS)
    coarse = ", ".join(t["name"] for t in COARSE_TOOLS)
    assert f"- 도구 구성: llm-tools = {fine} / llm-tools-coarse = {coarse}. " \
           "두 지시문은 도구 안내 한 문장만 다르다" in both
    assert "- 크게 묶은 도구는 한 호선의 역 목록을 볼 수 없다" in both
    only_fine = render_compare("d.csv", {"stub": r, "llm-tools": r}, {}, g)
    assert "역 목록을 볼 수 없다" not in only_fine and "도구 구성:" not in only_fine


def test_coarse_report_names_its_tools(monkeypatch, tmp_path):
    from subway_route_agent.answering.answerers import ANSWERERS
    from subway_route_agent.constants import MODEL

    reports = _fake_answerers(monkeypatch, tmp_path)
    monkeypatch.setenv("OPENAI_API_KEY", "dummy")
    monkeypatch.setitem(ANSWERERS, "llm-tools-coarse", lambda text: Answer(tool_calls=1))
    assert main(["--answerer", "llm-tools-coarse"]) == 0
    text = (reports / "llm-tools-coarse.md").read_text(encoding="utf-8")
    assert "- 도구: route_seconds (호출 상한 25)" in text
    assert f"- 답하는 쪽: llm-tools-coarse (모델 {MODEL})" in text


def test_coarse_without_key_exits_2(monkeypatch, tmp_path, capsys):
    _fake_answerers(monkeypatch, tmp_path)
    assert main(["--answerer", "llm-tools-coarse"]) == 2
    assert "OPENAI_API_KEY가 없다" in capsys.readouterr().err


def test_api_error_in_round_two_keeps_round_one_raw_and_writes_no_report(monkeypatch, tmp_path):
    import openai

    from subway_route_agent.answering.answerers import ANSWERERS

    reports = _fake_answerers(monkeypatch, tmp_path)
    seen = []

    def flaky(text):
        seen.append(text)
        if len(seen) > 10:
            raise openai.APIError("연결 실패", request=None, body=None)
        return Answer(raw="ok")

    monkeypatch.setenv("OPENAI_API_KEY", "dummy")
    monkeypatch.setitem(ANSWERERS, "llm-tools", flaky)
    raw = tmp_path / "raw.json"
    assert main(["--answerer", "llm-tools", "--repeat", "2", "--raw", str(raw)]) == 1
    assert (tmp_path / "raw-llm-tools-1.json").exists()
    assert json.loads((tmp_path / "raw-llm-tools-2.json").read_text("utf-8")) == {}
    assert not reports.exists()


def test_render_compare_with_repeat_names_each_model_in_the_head():
    g = SubwayGraph.from_rows([Row(1, "A", 0), Row(1, "B", 60)])
    r = [[_result("q1", True)], [_result("q1", True)]]
    text = render_compare("d.csv", {"x": r, "stub": r}, {"x": "gpt-test", "stub": None}, g)
    assert "- x (모델 gpt-test)" in text
    assert "stub (모델" not in text  # 모델이 없는 답하는 쪽은 줄이 없다


def _three_answerer_text():
    g = SubwayGraph.from_rows([Row(1, "A", 0), Row(1, "B", 60)])
    by = {"llm-tools": _rounds_with_hits([2, 3, 3, 2, 2]),
          "llm-tools-coarse": _rounds_with_hits([3, 2, 2, 5, 4]),
          "llm-tools-search": _rounds_with_hits([8, 9, 8, 9, 8])}
    return render_compare("d.csv", by, {}, g)


def test_render_compare_three_answerers_write_mean_difference_per_pair():
    text = _three_answerer_text()
    lines = [ln for ln in text.splitlines() if "정답률(맞은 질문 수)" in ln and ln.startswith("- ")]
    pairs = [("llm-tools", "llm-tools-coarse"), ("llm-tools", "llm-tools-search"),
             ("llm-tools-coarse", "llm-tools-search")]
    assert len(lines) == 3
    for line, (a, b) in zip(lines, pairs, strict=True):
        assert line.startswith(f"- {a} 대 {b} ") and f"{a} 평균" in line and f"{b} 평균" in line
    # 지표마다 짝마다 한 줄: 4개 지표 x 3짝
    assert sum(ln.startswith("- llm-tools") and " 대 " in ln.split(":")[0] for ln in
               text.splitlines()) == 12
    second = lines[1]
    assert "d = -6.00" in second and "|d| ≥ e: 예" in second


def test_render_compare_two_answerers_diff_lines_unchanged():
    g = SubwayGraph.from_rows([Row(1, "A", 0), Row(1, "B", 60)])
    by = {"x": _rounds_with_hits([2, 2, 3, 2, 2]), "y": _rounds_with_hits([8, 8, 9, 8, 8])}
    text = render_compare("d.csv", by, {}, g)
    assert text.count("- 평균 차이 d = x 평균 − y 평균") == 1
    assert sum(ln.startswith("- 정답률(맞은 질문 수):") for ln in text.splitlines()) == 1
    assert " 대 " not in "".join(ln for ln in text.splitlines() if ln.startswith("- 정답률"))


def test_render_compare_three_answerers_head_names_three_tool_sets_and_search_note():
    from subway_route_agent.answering.prompts import COARSE_TOOLS, FINE_TOOLS, SEARCH_TOOLS

    text = _three_answerer_text()
    for tools in (FINE_TOOLS, COARSE_TOOLS, SEARCH_TOOLS):
        assert ", ".join(t["name"] for t in tools) in text
    head = next(ln for ln in text.splitlines() if ln.startswith("- 도구 구성:"))
    assert "llm-tools-search = find_station, shortest_route" in head
    assert "- 경로 탐색 도구는 정답과 같은 다익스트라(`route.shortest`)를 부른다" in text
    # 「경로는 직접 고른다」는 경로 탐색 지시문에 없다. 머리 줄이 셋 모두에 있다고 하지 않는다
    assert "- llm-tools-search 지시문에는 「경로는 직접 고른다」가 없다" in text


def test_render_compare_without_search_has_no_search_note():
    g = SubwayGraph.from_rows([Row(1, "A", 0), Row(1, "B", 60)])
    r = [[_result("q1", True)]]
    text = render_compare("d.csv", {"llm-tools": r, "llm-tools-coarse": r}, {}, g)
    assert "다익스트라" not in text


def test_render_compare_two_tool_sets_with_search_still_names_both_configs():
    g = SubwayGraph.from_rows([Row(1, "A", 0), Row(1, "B", 60)])
    r = [[_result("q1", True)]]
    text = render_compare("d.csv", {"llm-tools": r, "llm-tools-search": r}, {}, g)
    head = next(ln for ln in text.splitlines() if ln.startswith("- 도구 구성:"))
    assert "llm-tools-search = find_station, shortest_route" in head
    assert "한 문장만 다르다" not in head  # 검색 구성은 지시문 차이가 한 문장이 아니다


def test_search_report_names_its_tools(monkeypatch, tmp_path):
    from subway_route_agent.answering.answerers import ANSWERERS

    reports = _fake_answerers(monkeypatch, tmp_path)
    monkeypatch.setenv("OPENAI_API_KEY", "dummy")
    monkeypatch.setitem(ANSWERERS, "llm-tools-search", lambda text: Answer(tool_calls=1))
    assert main(["--answerer", "llm-tools-search"]) == 0
    text = (reports / "llm-tools-search.md").read_text(encoding="utf-8")
    assert "- 도구: find_station, shortest_route (호출 상한 25)" in text


def test_render_compare_search_lines_appear_only_with_search():
    g = SubwayGraph.from_rows([Row(1, "A", 0), Row(1, "B", 60)])
    r = [[_result("q1", True)]]
    no_search = render_compare("d.csv", {"llm-tools": r, "llm-tools-coarse": r}, {}, g)
    assert "llm-tools-search 지시문" not in no_search
    only_search = render_compare("d.csv", {"llm-tools-search": r}, {}, g)
    assert "- 도구 구성:" not in only_search  # 구성이 하나면 비교 줄이 없다
    assert "크게 묶은 도구는 한 호선의 역 목록을 볼 수 없다" not in only_search
