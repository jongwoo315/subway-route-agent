# #260 기능별 하위 폴더 plan

**Tier:** A — 파일을 옮기고 import만 고친다. 테스트 234개와 변경 전 코드로 비교할 수 있다
**Notion:** #260 https://app.notion.com/p/subway_route_agent-43f41e6165c0816aad13deefbab73d62
**흐름:** 이미 있다. 바꾸는 stub 없음
**실행:** orch나 ralph 루프로 넘기지 않고 이 세션에서 직접 구현한다

## jw 기준

「폴더로 나눈다」 (선택지에서 고름)

새로 받은 기준 문장은 없다. #258 기준 「rules/code-style을 따라 리팩토링하고, 그 결과로 내가 읽기 쉬운 코드가 된다」를 이어서 쓴다.

기준을 세운 사례: #258 머지 뒤 jw가 「subway_route_agent/ 하위를 모듈로 나눌 필요는 없었어?」라고 물었다. #258은 파일 12개를 한 폴더에 두었고 그 이유를 plan에 적지 않았다.

## 구조

| 위치 | 하는 일 | 파일 |
| --- | --- | --- |
| `subway_route_agent/` | 여러 기능이 같이 쓰는 것과 명령 실행 | `cli.py` `constants.py` `errors.py` `models.py` |
| `network/` | 데이터 읽기와 길 찾기 | `data.py` `graph.py` |
| `answering/` | LLM에게 묻고 답 읽기 | `prompts.py` `tools.py` `answerers.py` |
| `evaluation/` | 채점과 리포트 | `grade.py` `report.py` `compare_report.py` |

`cli.py`는 `pyproject.toml`의 `subway-eval`이 가리키는 자리라 옮기지 않는다.

## 통과 기준

- 옮긴 파일에서 바뀐 줄은 import뿐이다
- 테스트 234개와 `ruff check` 통과. 테스트는 import 경로만 바뀐다
- 변경 전 코드(main `e0b3142`)와 출력이 같다
- `docs/concepts.md`·`docs/flow.archify.json`이 가리키는 파일과 줄이 있다

## 이번에 안 하는 것

- 함수·클래스 이름 바꾸기, `report.py` 더 나누기
- `tests/` 폴더 나누기. 파일 10개가 한 폴더에 있다
- 지난 `docs/plans/` 문서 고치기. 당시 기록이다

## 실패 징후

1. **jw 기준** — 읽기 쉬운지는 jw가 PR 게이트에서 판정한다
2. **동작이 바뀐다** — 출력 비교에서 다른 값 0건이면 통과, 1건이라도 나오면 바뀐 것이다
3. **폴더끼리 서로 import한다** — `network/`가 `answering/`이나 `evaluation/`을 import하면 나눈 자리가 틀렸다. 0건이면 통과
