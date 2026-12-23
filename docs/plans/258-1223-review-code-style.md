# #258 code-style 리팩토링 리뷰

구현을 보지 않은 하위 에이전트가 변경 전·후 코드와 규칙 문서를 읽고 지적했다. 처리는 구현한 세션이 했다.

| 심각도 | 위치 | 지적 | 처리 |
| --- | --- | --- | --- |
| 중 | `tests/test_regrade_188.py` | 비교용 옛 채점이 제품 코드의 시한 비교를 불러 같이 틀릴 수 있다 | 고침. 시·분 계산을 테스트에 직접 썼다 |
| 중 | `cli.py` `ask_answerers` | API 호출과 파일 쓰기가 겹친 comprehension 안에 있다 | 고침. 반복문으로 풀었다 |
| 중 | `graph.py` `_connect`, `compare_report.py` `measure`, `tools.py` `call` | 대상이 안 보이는 이름 | 고침. `_find_segment`, `calculate_value`, `call_tool` |
| 중 | `graph.py`, `models.py` | `row`가 CSV 행과 갈아타는 방향 두 가지를 뜻한다 | 고침. `direction`, `unused_directions` |
| 중 | `tools.py` | `Returns:`가 실제 반환값(dict)과 다르다 | 고침 |
| 중 | `tools.py`, `report.py`, `compare_report.py` | 불리는 메서드가 부르는 메서드보다 위에 있다 | 고침 |
| 중 | plan 규칙 표 | 「0쌍」, 「여러 모듈이 쓰는 함수가 남지 않는다」가 사실과 다르다 | 고침. 세는 범위와 예외를 적었다 |
| 중 | `report.py` | 두 리포트가 같이 쓰는 표시 형식과 `RoundStats`가 한쪽 리포트 모듈에 있다 | defer. jw가 승인한 파일 12개를 지켰다. 나누면 14개가 된다 |
| 중 | `graph.py` `_find_segment` | private 메서드가 위에 있는 public 메서드를 부른다 | won't-fix. 클래스 안에서는 public → private 순서 규칙이 먼저다 |
| 하 | `cli.py` `_parse_repeat` | `--repeat x`의 오류 문구에 찍히는 내부 함수 이름이 바뀐다 | won't-fix. 종료 코드는 같다. 문구를 지키려면 읽기 어려운 옛 이름 `_repeat`를 남겨야 한다 |
| 하 | `models.py` `Question` | 질문 파일에 `"hand_seconds": null`이 있거나 필드가 빠지면 결과가 다르다 | won't-fix. 지금 질문 파일에 없다. plan에 적었다 |
| 하 | `models.py` `Answer.tool_log` | dataclass가 아니라 dict 목록이다 | won't-fix. JSON 파일에 그대로 쓰는 기록이다 |
| 하 | `models.py` `misses_deadline` | 참/거짓 함수인데 `is_`로 시작하지 않는다 | won't-fix. `is_`로 바꾸면 무엇이 늦는지 덜 드러난다 |
| 하 | `models.py` `reversed` | 내장 함수와 이름이 같고 `Returns:`가 없다 | 고침. `to_opposite` |
| 하 | `compare_report.py` `SEARCH_NOTE` | 리포트 글자가 없어진 `route.shortest`를 가리킨다 | 글자는 그대로 두고 이유를 주석으로 적었다 |
| 하 | `tests/` | 테스트 이름에 옛 함수 이름이 남았다 | 고침 |
| 하 | `docs/flow.archify.json` | 역 검사와 `_csv_seconds`의 줄 번호가 전부터 틀렸다 | 고침 |

- 동작 비교: 고친 뒤 다시 돌렸다. 다른 값은 `--repeat x` 오류 문구 1개다
