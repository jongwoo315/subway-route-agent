# #258 code-style 리팩토링 plan

**Tier:** B — 여러 파일의 구조를 바꾸지만 동작은 그대로이고, 테스트 234개와 변경 전 코드로 비교할 수 있다
**Notion:** #258 https://app.notion.com/p/43f41e6165c08137ab4cc21b03c53b6d
**흐름:** 이미 있다. 바꾸는 stub 없음
**실행:** orch나 ralph 루프로 넘기지 않고 이 세션에서 직접 구현한다

## jw 기준

「rules/code-style을 따라 리팩토링하고, 그 결과로 내가 읽기 쉬운 코드가 된다」

기준을 세운 사례: jw가 `cheongyak-rag` 코드를 읽고 쓴 `/Users/jw/prv/cheongyak-rag/proj_feedback.md`. 2026-12-23에 jw가 두 레포 리팩토링에서 클래스 규칙이 「제일 큰 문제」라고 했다.

## 통과 기준

- 아래 규칙 표의 모든 항목에 결과가 적혀 있다
- 테스트 234개 통과, `ruff check` 통과. 테스트 기대값은 그대로다
- 변경 전 코드(main `ceee712`)와 변경 후 코드의 출력이 같다(아래 「동작 비교」)

## 실패 징후

1. **jw 기준** — 「읽기 쉬운가」는 jw가 PR 게이트에서 판정한다. 「규칙을 따랐나」는 `style.py`·`params.py`·`priv.py`로 다시 잰다. baseline은 변경 전 값이다: 메서드 0개, 부르는 함수가 아래에 있는 쌍 45/47, 한 글자 파라미터 19개, docstring 없는 public 함수 10개·클래스 6개
   - 통과: 한 글자 파라미터·`_` 함수 import·안쪽 함수·docstring 없는 public 함수와 클래스가 모두 0이고, 거꾸로 된 호출 쌍이 0이다
   - 다시 고친다: 0이 아닌 항목이 있으면 고치거나 규칙 표에 이유를 적는다
   - 미완: 이유 없이 0이 아닌 항목이 남는다
2. **동작이 바뀐다** — 동작 비교에서 다른 값이 1건이라도 나오면 바뀐 것이다. 기대값을 고치지 않고 코드를 고친다
3. **LLM에 보내는 값이 바뀐다** — 지시문·답 schema·도구 정의의 JSON이 한 글자라도 다르면 지난 측정값과 비교할 수 없다. 0건이어야 한다

## 새 구조

| 파일 | 역할 | 들어가는 것 |
| --- | --- | --- |
| `constants.py` (새로) | 프로젝트 전체 상수 | 파일 경로, `MODEL`, `TOOL_CALL_LIMIT`, `LIMIT_REACHED` |
| `errors.py` (새로) | 예외 | `AnswerParseError`, `TransferDataError` (둘 다 `ValueError`를 상속) |
| `models.py` (새로) | 모듈끼리 주고받는 값 | `Node`, `Row`, `TransferDirection`, `Question`, `Route`, `FilledPath`, `TransferCounts`, `Answer`, `Grade`, `Result` |
| `data.py` | CSV 읽기 | `load_rows`, `load_transfers`, `parse_mmss` |
| `graph.py` | 지하철 그래프 | `SubwayGraph`, `resolve_alias` |
| `prompts.py` (새로) | LLM에 보내는 글자 전부 | 지시문 4개, 답 schema, 도구 정의 |
| `tools.py` | LLM이 부른 도구를 실행 | `SubwayTools` |
| `answerers.py` | 답하는 쪽 | `answer_with_stub`, `LlmAnswerer`, `LlmToolsAnswerer`, `ANSWERERS` |
| `grade.py` | 정답 구하기와 채점 | `Grader` |
| `report.py` | 답하는 쪽 하나의 리포트 | `AnswererReport`, 표시 형식 함수 |
| `compare_report.py` (새로) | 비교 리포트 | `Metric`, `CompareReport` |
| `cli.py` | 명령 실행 | `Evaluation`, `main` |
| `route.py` | 없앤다 | `Route`는 `models.py`로, `shortest`는 `SubwayGraph`로 |

### 함수가 옮겨 가는 곳

| 클래스 | 지금 함수 → 메서드 |
| --- | --- |
| `SubwayGraph(edges)` | `build_graph` → `from_rows` · `shortest` → `find_shortest_route` · `_on_line` → `find_path_on_line` · `fill_path` → `fill_skipped_stations` · `path_seconds` → `calculate_path_seconds` · `count_transfers` → `count_transfers` |
| `SubwayTools(definitions)` | 도구 함수 6개는 LLM이 부르는 이름 그대로 메서드가 된다 · `call_tool` → `call_tool` · 전역 `_graph()`·`_rows()` → 처음 쓸 때 읽는 속성 `graph`·`rows` |
| `LlmAnswerer(system, client)` | `make_llm` → `answer` |
| `LlmToolsAnswerer(tools, system, client)` | `make_llm_tools` → `answer`. `LlmAnswerer`를 상속해 요청·응답 읽기를 같이 쓴다. `_llm`·`_llm_tools`·`_llm_tools_coarse`·`_llm_tools_search`는 없어진다 |
| `Grader(graph)` | `cli.truth_for` → `find_truth` · `grade` → `grade` |
| `Question` | 시한 비교 두 곳(`truth_for`, `grade`) → `misses_deadline(seconds)` |
| `AnswererReport` | `render` → `render` |
| `CompareReport` | `render_compare`(83줄) → `render`와 부분별 메서드 · `_metric_rows`·`_diff_lines`·`_pair_lines`·`_path_cell` → 메서드 |
| `Evaluation` | `main`의 실행 부분, `_write_raw`, `_raw_path`, `_notes` → 메서드 |

- 함수로 두는 것: `parse_mmss`, `load_rows`, `load_transfers`, `resolve_alias`, `format_seconds`, `format_path`, `answer_with_stub`, `parse_answer`. 상태가 없고 값 하나를 바꾼다
- 순환 import는 없어진다. `route_seconds`가 쓰는 두 함수가 `SubwayGraph`로 가서 `tools.py`가 `grade.py`를 import하지 않는다
- `Node`는 지금 tuple `(역, 호선)`이다. `Node(station, line)` dataclass로 바꿔 `n[0]`·`a[1]`이 `node.station`·`node.line`이 된다. 순서 비교(`order=True`)를 켜서 다익스트라가 같은 시간일 때 고르는 경로도 그대로다

## 규칙 표

「결과」 칸은 구현을 끝내고 채운다.

| 규칙 | 걸린 곳 | 계획 | 결과 |
| --- | --- | --- | --- |
| 이름: 동사 + 대상, 넓은 동사 금지 | `make_llm`, `make_llm_tools`, `stub`, `shortest`, `render_compare` | 위 표대로 바꾼다. 도구 메서드(`line_stations` 등)는 LLM이 보는 이름이라 그대로 둔다 | 고침. 예외: 도구 메서드 6개와 값을 읽는 `@property`(명사). `answer`·`grade`·`render`는 클래스 이름과 인자가 대상을 말해서 동사만 썼다(`Grader.grade(question, answer, truth)`). `misses_deadline`은 `is_` 대신 뜻이 드러나는 동사를 썼다 |
| 이름: 한 글자 파라미터·변수 금지 | 파라미터 19, 대입 28, 반복 변수 26 | 모두 바꾼다 | 고침. `src`·`scripts` 기준 파라미터 0, 대입 0, 반복 변수 0. 테스트에는 남아 있다 |
| 이름: 반환값 변수·필드가 무엇인지 보인다 | `v`, `c`, `bad`, `off`, `per`, `rs`, `fill`, `cap` | 바꾼다. 필드 이름(`Answer.path` 등)은 `docs/concepts.md`에 있는 말이라 그대로 둔다 | 고침 |
| 모듈: 한 모듈 한 역할 | `cli.py`(정답 계산), `answerers.py`(지시문), `tools.py`(도구 설명), `report.py`(리포트 두 가지) | 위 표대로 나눈다 | 고침. `report.py`는 두 리포트가 같이 쓰는 표시 형식과 `RoundStats`도 갖는다. `compare_report.py`가 가져다 쓴다 |
| 모듈: 예외·타입·상수는 전용 모듈 | `ValueError` 8곳, dataclass 6개가 여섯 파일에 흩어짐 | `errors.py`·`models.py`·`constants.py` | 고침 |
| 모듈: 공통 함수는 `utils/` | 없음 | 만들지 않는다 | 만들지 않음. 여러 모듈이 쓰는 함수(`resolve_alias`·`count_line_changes`, 표시 형식 `format_*`)는 `Node`나 리포트에 딸린 것이라 `graph.py`·`report.py`에 둔다 |
| 모듈: `_` 함수를 밖에서 import 금지 | `grade._minutes`, 테스트의 `_graph`·`_parse`·`_minutes` | 없앤다 | 고침. 0곳 |
| 모듈: 같은 함수 두 개 금지 | `cli._graph_name` = `tools._name`, `cli.TOOL_SETS` = `report.TOOL_CONFIGS`, 한 호선 다익스트라 두 개(`_on_line`, `travel_seconds`) | 하나씩만 남긴다 | 고침. 두 `main`은 서로 다른 명령의 진입점이라 이름만 같다 |
| 모듈: 하위 폴더는 기능별 | 하위 폴더 없음 | 만들지 않는다. 파일 12개를 한 폴더에 둔다 | 만들지 않음 |
| 클래스: 같은 인자를 받는 함수는 메서드로 | `g`를 받는 함수 9개 등 | 위 표대로 | 고침. 모듈 함수 53 → 30, 메서드 0 → 85. 결과 목록을 받아 세는 함수 12개는 `RoundStats`로 묶었다(plan에 없던 클래스) |
| 클래스: 데이터 묶음은 dataclass로 통일 | `Node` tuple, 질문 dict, `(역, 호선, 호선)` tuple, `_parse`·`fill_path`의 tuple 반환 | dataclass로 바꾼다 | 고침. tuple은 바로 두 이름으로 푸는 것만 남는다: 간선 `(이웃, 초)`, `find_missing_stations`의 `(질문 id, 역)`, `BRANCH_HEADS`의 키. `tool_log`는 JSON 파일에 그대로 쓰는 기록이라 dict 목록으로 둔다 |
| 클래스 안 순서 | 클래스에 메서드가 없었다 | 클래스 변수 → `__init__` → public → private | 지킴 |
| 파일 안 순서: 부르는 쪽이 위 | 45/47쌍 | 뒤집는다 | 고침. 모듈 함수 0쌍(변경 전 45). `main`은 규칙대로 맨 아래. 메서드는 public → private 순서가 먼저라, private인 `_find_segment`가 위의 public 메서드를 부른다 |
| 파일 안 순서: 상수는 맨 위 | `answerers`·`cli`·`report`·`tools`의 상수 29개 | 맨 위나 전용 모듈로 | 고침. 예외 6개: `ANSWERERS`·`METRICS`·도구 정의 3벌·`TOOL_SETS`는 위에 정의한 클래스나 함수를 불러서 만들므로 그 아래에 있다 |
| 함수: 안 쓰는 파라미터 | `stub(question_text)` | `_question_text`로 바꾸고 이유를 적는다 | 고침 |
| 함수: 안쪽 함수 | `make_llm`, `make_llm_tools` | 메서드로 | 고침. 0개 |
| 예외: 직접 만든 예외 | `_parse` 7곳, `load_transfers` 1곳 | `AnswerParseError`, `TransferDataError` | 고침. 두 예외 모두 `ValueError`를 상속해 `ValueError`로 잡던 코드도 그대로 돈다 |
| 예외: `assert`, 넓은 `except` | 없음 | — | 없음 |
| python: ruff 규칙 | 설정이 이미 같다 | — | 통과 |
| python: comprehension은 `for` 하나·조건 하나 | `cli.py:91`, `report.py:264`, `report.py:276` | 반복문으로 | 고침 |
| python: 빈 컨테이너, 문자열 `+=`, 줄바꿈 | 없음 (`+=` 1건은 리스트) | — | 없음 |
| docstring: Google style | 0개 | public 함수·클래스·메서드 전부 | 고침. docstring 없는 public 함수·클래스 0개 |

## Task

1. `constants.py`·`errors.py`·`models.py`를 만들고 `data.py`·`graph.py`를 `SubwayGraph`로 바꾼다. 쓰는 곳과 테스트도 같이 고친다
2. `prompts.py`를 떼어 내고 `SubwayTools`를 만든다
3. `LlmAnswerer`·`LlmToolsAnswerer`와 녹화 스크립트를 바꾼다
4. `Grader`와 두 리포트를 바꾼다
5. `Evaluation`으로 `cli.py`를 바꾼다
6. 동작 비교를 돌리고 규칙 표의 결과 칸을 채운다
7. `docs/concepts.md`와 `docs/flow.archify.json`의 이름과 `파일:줄`을 고친다

Task마다 테스트와 ruff가 통과한 뒤 커밋한다.

실제로는 Task 1~5를 커밋 하나로 묶었다. `Node`와 `SubwayGraph`가 모든 파일에 걸려 있어 나누면 테스트가 깨진 커밋이 남는다.

## 동작 비교

변경 전 코드(main `ceee712`)를 scratchpad에 따로 두고 같은 입력을 넣어 비교한다. OpenAI는 부르지 않는다.

- LLM에 보내는 값: 지시문 4개, 답 schema, 도구 정의 3벌의 JSON, 요청 인자 전체
- 도구 6개: 모든 역과 호선 조합에서 뽑은 입력과 틀린 입력의 반환 JSON
- 그래프: 간선 전부, 모든 역 쌍의 한 호선 구간 시간, 최단 경로와 경로가 지나는 역
- 채점: `tests/fixtures/gate188`의 실제 LLM 답
- 리포트: stub 리포트, 녹화 응답 재생 리포트, 비교 리포트(회차 1·3). 응답 시간 값만 빼고 비교한다

결과: `src`와 변경 전 코드에 같은 입력 약 4만 개를 넣어 비교했고 다른 값은 1개다. `--repeat x`처럼 숫자가 아닌 값을 주면 argparse가 내부 함수 이름을 오류 문구에 넣어 `invalid _repeat value`가 `invalid _parse_repeat value`로 바뀐다. 종료 코드 2는 같다.

비교에 없는 입력에서 다른 것: 질문 파일에 `"hand_seconds": null`이 있으면 변경 전에는 직접 계산한 값이 있는 것으로 셌고 지금은 세지 않는다. 질문에 `text`나 `max_transfers`가 빠지면 역 검사보다 먼저 `KeyError`로 끝난다. 지금 질문 파일에는 둘 다 없다.

## 이번에 안 하는 것

- 버그 수정과 기능 추가. 찾으면 보고만 한다
- 리포트의 「`route.shortest`를 부른다」 문장. 리포트 글자를 바꾸지 않기로 해서 `route.py`가 없어진 뒤에도 옛 이름이 남는다
- 지난 `docs/plans/` 문서와 `reports/`

## Done criteria

- [ ] Task 1~7
- [ ] Pre-PR 점검: 새 환경변수, `uv run subway-eval` 실행, 전체 테스트, README 실행 예
- [ ] PR 본문 맨 위에 `## 착수 전 기준 (jw)` 절
- [ ] Notion `PR` 칸
