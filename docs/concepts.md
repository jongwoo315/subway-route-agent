# 개념과 용어

## 용어

plan·리포트·PR 본문·판단 기록에서 쓰는 말이다. 「쓰지 말 말」은 같은 개념을 가리키는 다른 이름이다.

| 용어 | 뜻 | 쓰지 말 말 | 제안자 | 만든 티켓 |
| --- | --- | --- | --- | --- |
| 답하는 쪽 | 질문 문장을 받아 경로와 소요 시간을 돌려주는 것. stub, LLM 혼자, LLM + 도구가 여기 들어간다 | 에이전트, 솔버 | Claude | #185 |
| 정답 | 다익스트라가 1~8호선 그래프에서 구한 경로와 소요 시간 | 기준 경로, 레퍼런스 | Claude | #185 |
| 지어낸 역 | 답 경로의 역 중 데이터에 없는 역 | 환각 역 | Claude | #185 |
| 지어낸 소요 시간 | 답이 말한 시간이 그 경로의 실제 소요 시간과 60초 넘게 다른 것 | | Claude | #185 |
| 조건 어김 | 출발역·도착역·환승 상한·도착 시한 중 하나를 안 지켰거나 경로가 끊긴 것 | 제약 위반 | Claude | #185 |
| 정답률 | 맞은 질문 수 ÷ 질문 수. 맞으려면 답이 있고, 빠진 역을 채운 경로가 이어지고, 조건 어김이 0개이고, 실제 소요 시간이 정답과 같아야 한다. 정답 없음 질문은 길이 없다고 답해야 맞고, 경로를 내면 틀린다 | | Claude | #185, #193, #190에서 고침 |
| LLM 혼자 | 질문 문장만 받고 역 목록·그래프·도구 없이 답하는 답하는 쪽 | 순수 LLM, 베이스라인 LLM | Claude | #186 |
| 파싱 실패 | LLM이 돌려준 원문을 정해진 답 형식으로 읽지 못한 것 | 형식 오류, 포맷 에러 | Claude | #186 |
| 직접 계산한 값 | 다익스트라를 쓰지 않고 CSV 구간 소요시간을 직접 더해 구한 정답 소요 시간 | 손 계산 값, 수동 정답, 기대값 | Claude | #187 |
| 정답 없음 | 출발역과 도착역은 그래프에 있지만, 환승 상한이나 도착 시한을 지키는 경로가 없는 질문 | 도달 불가, 답 없음 | Claude | #187 | <!-- style-exempt -->
| LLM + 도구 | 질문 문장과 도구 셋을 받아 도구를 불러 가며 답하는 답하는 쪽 | 에이전트, tool agent | Claude | #188 |
| 비교 리포트 | 명령 하나로 돌린 답하는 쪽들의 결과를 질문마다 한 줄에 놓은 리포트(`reports/compare.md`) | 대조표 | Claude | #188 |
| 답 경로 소요 시간 | 답이 낸 경로를 그래프로 잰 실제 소요 시간 | | Claude | #188 |
| 답이 말한 시간 | 답하는 쪽이 직접 말한 소요 시간(`Answer.seconds`) | | Claude | #188 |
| 채운 역 | 답 경로에서 빠진 중간 역을 채점이 채운 역. 같은 호선 안의 두 역 사이, 또는 한 번만 쓴 갈아타는 역에서만 채운다 | 보정 역, 보간 | Claude | #193 |
| 데이터 환승 시간 | 서울교통공사 환승역 데이터(15044419)의 `환승소요시간`. 최단 환승거리를 초당 1.2m로 나눈 예상값 | 실측 환승 시간 | Claude | #189 |
| 갈아타는 방향 | (역, 앞 호선 → 뒤 호선) 하나 | 환승 쌍 | Claude | #189 |
| 180초가 남은 환승역 | 갈아타는 방향 중 하나라도 데이터에 양쪽 값이 다 없어 180초를 쓰는 환승역 | 기본값 환승, fallback 환승 | Claude | #189 |
| 도구 구성 | LLM + 도구에게 주는 도구 묶음 하나. #190은 잘게 나눈 도구·크게 묶은 도구 둘, #223에서 경로 탐색 도구를 더했다 | 툴셋, 도구 세트 | Claude | #190, #223에서 고침 |
| 잘게 나눈 도구 | 역 검색·노선 조회·한 호선 구간 시간·환승 시간처럼 일 하나씩 따로 부르는 도구 구성(`llm-tools`) | fine-grained, 세분화 도구 | Claude | #190 |
| 크게 묶은 도구 | 여러 단계를 한 번에 해 주는 도구 구성(`llm-tools-coarse`) | coarse-grained, 통합 도구 | Claude | #190 |
| 실행 간 범위 | 같은 답하는 쪽을 여러 번 돌렸을 때 지표 하나의 최저~최고 | 분산, 편차 | Claude | #190 |
| 경로 탐색 도구 | 출발역·도착역·환승 상한을 받아 가장 빠른 경로를 돌려주는 도구 구성(`llm-tools-search`). 경로를 고르는 일을 도구가 한다 | 검색 도구, 길찾기 툴, 라우팅 도구 | Claude | #223 | <!-- style-exempt -->

## 개념

코드에 이름이 있는 개념이다. 이름은 코드 식별자 그대로 쓴다.

| 이름 | 뜻 | 정의한 곳 | 만든 티켓 |
| --- | --- | --- | --- |
| `Answer.path` | 답하는 쪽이 말한 경로. (역, 호선) 목록이다. 비어 있으면 답이 없다 | `src/subway_route_agent/models.py:129` | #185 |
| `Answer.seconds` | 답하는 쪽이 말한 소요 시간(초). 말하지 않았으면 `None` | `src/subway_route_agent/models.py:130` | #185 |
| `Answer.tool_calls` | 질문 하나에 쓴 도구 호출 수. stub은 0 | `src/subway_route_agent/models.py:131` | #185 |
| `Answer.parse_error` | LLM 원문을 답 형식으로 읽지 못한 이유 한 줄. 읽었으면 `None`. 값이 있는 행을 리포트의 `파싱 실패`로 센다 | `src/subway_route_agent/models.py:132` | #186 |
| `Answer.tokens` | 질문 하나에 쓴 입력 + 출력 토큰. stub은 0 | `src/subway_route_agent/models.py:133` | #186 |
| `Answer.raw` | LLM이 돌려준 원문. `--raw`로 질문별로 파일에 쓴다 | `src/subway_route_agent/models.py:134` | #186 |
| `max_transfers` | 조건. 환승 횟수 상한. `None`이면 제한 없음 | `src/subway_route_agent/models.py:51` | #185 |
| `depart` | 조건. 출발 시각(`HH:MM`). `arrive_by`와 같이 있을 때만 시한을 잰다. 둘 중 하나만 있으면 시한을 재지 않는다 | `src/subway_route_agent/models.py:52` | #185 |
| `arrive_by` | 조건. 도착 시한(`HH:MM`). 출발 시각 + 실제 소요 시간이 이보다 늦으면 어긴 것. `depart`와 같이 있을 때만 잰다 | `src/subway_route_agent/models.py:53` | #185 |
| `hand_path` | 질문 필드(선택). 직접 계산한 경로. 호선 구간 목록 `[{"line": 2, "stations": [...]}]`이다. 갈아타는 역은 앞 구간의 끝과 다음 구간의 처음에 둘 다 쓴다 | `data/questions.json:10` | #187 |
| `hand_seconds` | 질문 필드(선택). 직접 계산한 값(초). 역간 CSV 구간 소요시간 합 + 갈아탄 곳마다 환승역 CSV의 `환승소요시간`(그 방향 값, 없으면 반대 방향 값)이다. 테스트가 두 CSV 행만 더해 다시 계산해 `find_shortest_route()` 결과와 맞춰 본다 | `data/questions.json:13` | #187 |
| `hand_note` | 질문 필드. 계산 과정 한 줄. `hand_path`가 없는 질문에서는 정답이 없는 이유다 | `data/questions.json:14` | #187 |
| 역 검사 | 실행 전에 질문의 출발·도착역이 그래프에 있는지 본다(별칭은 바꾼 뒤). 하나라도 없으면 `질문 q5: 그래프에 없는 역 — 무슨역`을 stderr에 쓰고 exit 2. 리포트를 쓰지 않는다 | `src/subway_route_agent/cli.py:50` | #187 |
| 시한을 못 맞추면 정답 없음 | `depart`와 `arrive_by`가 둘 다 있고 최단 경로로도 출발 시각 + 소요 시간이 시한보다 늦으면 `Grader.find_truth`가 정답 없음(`None`)을 돌려준다 | `src/subway_route_agent/evaluation/grade.py:20` | #187 |
| `직접 계산으로 확인한 정답` | 리포트 머리 줄 `K/M`. M = 정답이 있는 질문 수, K = 그중 `hand_seconds`가 있는 질문 수 | `src/subway_route_agent/evaluation/report.py:51` | #187 |
| `출발역 다름` | 조건 어김. 답 경로의 첫 역이 질문의 출발역과 다르다 | `src/subway_route_agent/evaluation/grade.py:72` | #185 |
| `도착역 다름` | 조건 어김. 답 경로의 끝 역이 질문의 도착역과 다르다 | `src/subway_route_agent/evaluation/grade.py:74` | #185 |
| `경로 끊김` | 조건 어김. 채울 수 없을 때만 붙는다 — 답 경로에서 이웃하지 않은 두 노드를 `fill_skipped_stations`가 못 이었다(같은 호선이 아니고 갈아타는 역을 한 번 쓴 것도 아니거나, 데이터에 없는 노드가 있다). 이웃하지 않아도 채워지면 안 붙는다 | `src/subway_route_agent/evaluation/grade.py:76` | #185 |
| `환승 초과` | 조건 어김. 답 경로의 환승 횟수가 `max_transfers`보다 많다 | `src/subway_route_agent/evaluation/grade.py:79` | #185 |
| `시한 초과` | 조건 어김. 출발 시각 + 실제 소요 시간이 `arrive_by`보다 늦다 | `src/subway_route_agent/evaluation/grade.py:81` | #185 |
| 정답 없음 채점 | `Answer.no_route`가 `True`면 답은 한 것(`답 있음` O)이고, 정답 없음 질문(`truth`가 `None`)이면 맞다. 정답이 있는 질문이면 틀리다. 조건 어김·지어낸 역·지어낸 소요 시간은 0이다. `no_route`가 false인 답은 그대로이고, 정답 없음 질문에 경로를 내면 틀리다 | `src/subway_route_agent/evaluation/grade.py:48` | #190 |
| 리포트 열 | `COLUMNS` 12개: 질문 · 정답 경로 · 정답 시간 · 답 있음 · 맞음 · 채운 역 · 지어낸 역 · 지어낸 소요 시간 · 조건 어김 · 도구 호출 · 응답 시간(ms) · 토큰 | `src/subway_route_agent/evaluation/report.py:10` | #185, #186, #193 |
| `ANSWERERS` | 답하는 쪽 목록. `stub`·`llm`·`llm-tools`·`llm-tools-coarse`·`llm-tools-search` 다섯. `llm`과 세 도구 구성은 첫 호출 때 client를 만든다 | `src/subway_route_agent/answering/answerers.py:204` | #185, #186, #188, #190, #223에서 고침 |
| `llm` | 답하는 쪽. LLM 혼자 — 질문 문장만 OpenAI에 보내고 JSON으로 경로와 소요 시간을 받는다. `--answerer llm`으로 고른다 | `src/subway_route_agent/answering/answerers.py:27` | #186 |
| `SYSTEM` | LLM 혼자의 시스템 지시. 답 형식만 설명하고 역 목록·정답·질문별 힌트는 넣지 않는다. 「조건을 지키는 길이 없으면 `no_route`를 true로, path를 빈 목록으로 쓴다. 길이 있으면 `no_route`는 false다」 뒤에, 마지막 문장으로 「출발 시각과 도착 시한이 둘 다 있으면 출발 시각에 소요 시간을 더해 시한보다 늦은지 확인하고, 늦으면 길이 없는 것이다」가 있다(질문별 힌트가 아닌 일반 규칙). 세 도구 구성 지시문도 `SYSTEM`으로 시작하므로 두 문장이 같이 들어간다 | `src/subway_route_agent/answering/prompts.py:7` | #186, #190, #223에서 고침 |
| `SCHEMA`의 `no_route` | 답 형식의 필드 `no_route: boolean`. strict 스키마라 `path`·`seconds`와 같이 required다 | `src/subway_route_agent/answering/prompts.py:52` | #190 |
| `OPENAI_MODEL` | 환경변수. `llm`이 쓰는 모델 이름. 비면 `gpt-5.4-mini` | `src/subway_route_agent/constants.py:12` | #186 |
| `find_station` | 도구. 역 이름 → 그래프 역 이름과 지나는 호선 목록. 없으면 이름에 그 글자가 든 역 후보 최대 10개. 별칭(`총신대입구` → `이수`)은 바꿔서 찾는다 | `src/subway_route_agent/answering/tools.py:198` | #188 |
| `line_stations` | 도구. 호선 하나의 구간 목록을 `{"line": N, "main": [구간…], "branches": [{"from_station": 갈라지는 역, "segments": [구간…]}]}`로 돌려준다. 구간은 `{from, to, seconds, one_way}`이다. `main`은 CSV 행 순서 그대로 첫 지선이 시작하기 전까지이고, 지선(`BRANCH_HEADS`의 행에서 시작)은 갈라지는 역에서 `branches`로 나눠 준다. 5호선은 `main`이 방화~하남검단산, `branches`가 강동에서 갈라지는 둔촌동~마천이다. 지선이 없는 호선은 `branches`가 빈 목록이다. 응암순환은 한 방향(`one_way`)이다. 도구 설명에 「지선과 본선은 갈라지는 역에서만 이어진다」가 있다 | `src/subway_route_agent/answering/tools.py:64` | #188, #190에서 고침 |
| `travel_seconds` | 도구. 한 호선 안에서 갈아타지 않고 두 역 사이를 갈 때의 소요 시간(초). 경로와 여러 호선을 거치는 시간은 돌려주지 않고, 두 역이 그 호선에 없으면 오류를 돌려준다 | `src/subway_route_agent/answering/tools.py:97` | #188 |
| `transfer_seconds` | 도구(잘게 나눈 쪽). 한 역에서 앞 호선 → 뒤 호선으로 갈아타는 시간(초) `{"seconds": N}`. 그래프의 갈아타는 간선 가중치를 그대로 돌려준다(그 방향 → 반대 방향 → 180초). 갈아타는 역이 아니거나 그 호선이 없으면 `{"error": …}` | `src/subway_route_agent/answering/tools.py:120` | #190 |
| `route_seconds` | 도구(크게 묶은 쪽). 고른 경로 `[{station, line}]`의 전체 소요 시간과 환승 수 `{"seconds": N, "transfers": K}`를 돌려준다. 같은 호선 안의 중간 역은 빼도 되고(`fill_skipped_stations`로 채운다) 채점과 같은 방법(`calculate_path_seconds`)으로 잰다. 갈아타는 역은 내리는 호선으로 한 번, 타는 호선으로 한 번 쓴다(도구 설명에 있다). 경로는 돌려주지 않는다. 오류는 `candidates`(없는 역과 이름이 비슷한 역)·`lines`(그 역이 지나는 호선)를 붙이거나, 이을 수 없는 두 역의 번호·이름·호선과 이유를 문장으로 적는다. 출력 키는 테스트로 `seconds`·`transfers`·`error`·`candidates`·`lines`에 고정돼 있다 | `src/subway_route_agent/answering/tools.py:141` | #190 |
| `FINE_TOOLS`·`COARSE_TOOLS` | 도구 구성 두 개. `FINE_TOOLS`는 `find_station`·`line_stations`·`travel_seconds`·`transfer_seconds` 넷, `COARSE_TOOLS`는 `route_seconds` 하나다 | `src/subway_route_agent/answering/prompts.py:76` | #190 |
| `SubwayTools.call_tool` | 도구 이름과 JSON 인자를 받아 결과를 JSON 문자열로 돌려준다. 자기 도구 구성에 없는 이름은 다른 구성의 도구라도 모르는 도구로 돌려준다. 인자는 키 집합과 타입을 검사하고(`bool`은 정수로 안 친다), `path`는 `{station, line}` 목록이고, `max_transfers`만 정수 또는 `null`이다. 틀리면 예외 대신 `{"error": …}`다 | `src/subway_route_agent/answering/tools.py:52` | #188, #190, #223에서 고침 |
| `shortest_route` | 도구(경로 탐색 쪽). `shortest_route(origin, dest, max_transfers)`가 정답과 같은 `SubwayGraph.find_shortest_route`를 도구의 그래프(`SubwayTools.graph`, 환승 시간은 데이터 값)로 불러 `{"path": [{station, line}…], "seconds": N, "transfers": K}`를 돌려준다. path는 지나는 역을 빠짐없이, 갈아타는 역은 내리는 호선·타는 호선으로 두 번 쓴다. 조건을 지키는 길이 없으면 `{"no_route": true}`, 데이터에 없는 역이면 `{"error": …, "candidates": …}`다. 별칭(`총신대입구` → `이수`)은 바꿔서 찾는다. 시한 비교는 하지 않는다(LLM이 한다). 출력 키는 테스트로 `path`·`seconds`·`transfers`·`no_route`·`error`·`candidates`에 고정돼 있다 | `src/subway_route_agent/answering/tools.py:171` | #223 |
| `SEARCH_TOOLS` | 도구 구성. `find_station`·`shortest_route` 둘이다. `shortest_route`의 `max_transfers`는 `{"type": ["integer", "null"]}`이고 strict라 세 인자 모두 required다 | `src/subway_route_agent/answering/prompts.py:119` | #223 |
| `TOOL_CALL_LIMIT` | 질문 하나에 실행하는 도구 호출 상한(25). 닿으면 그 질문은 `parse_error="도구 호출 상한(25)에 닿았다"`로 끝나고 파싱 실패로 센다 | `src/subway_route_agent/constants.py:13` | #188 |
| `TOOLS_SYSTEM` | 잘게 나눈 도구 구성의 시스템 지시. `SYSTEM` 뒤에 도구 안내 한 문장(역·노선·한 호선 안 소요 시간·환승 시간)과 「환승 시간은 역과 호선마다 다르다. 경로는 직접 고른다」를 덧붙인 것이다. 환승 시간 숫자는 넣지 않는다. 역 목록·정답·질문별 힌트는 넣지 않는다 | `src/subway_route_agent/answering/prompts.py:23` | #188, #190에서 고침 |
| `llm-tools` | 답하는 쪽 이름. LLM + 잘게 나눈 도구(`FINE_TOOLS`) — 도구를 함께 주고, 도구 호출이 없는 응답이 올 때까지 결과를 붙여 다시 부른다. `--answerer llm-tools`로 고른다. 도구 구성과 지시문을 받는 `LlmToolsAnswerer`가 답한다 | `src/subway_route_agent/answering/answerers.py:207` | #188, #190에서 고침 |
| `COARSE_SYSTEM` | 크게 묶은 도구 구성의 시스템 지시. `TOOLS_SYSTEM`과 도구 안내 한 문장(「도구로 고른 경로의 전체 소요 시간을 확인할 수 있다」)만 다르고 나머지는 같다. 테스트가 둘의 차이를 이 한 문장으로 고정한다 | `src/subway_route_agent/answering/prompts.py:26` | #190 |
| `llm-tools-coarse` | 답하는 쪽 이름. LLM + 크게 묶은 도구(`COARSE_TOOLS`, `COARSE_SYSTEM`). `--answerer llm-tools llm-tools-coarse`로 두 도구 구성을 같은 질문 셋에 돌려 비교 리포트를 만든다 | `src/subway_route_agent/answering/answerers.py:208` | #190 |
| `SEARCH_SYSTEM` | 경로 탐색 도구 구성의 시스템 지시. `SYSTEM` 뒤에 도구 안내 한 문장(「도구로 역과 두 역 사이의 가장 빠른 경로(환승 상한 반영)를 확인할 수 있다」)과 「환승 시간은 역과 호선마다 다르다」를 덧붙인 것이다. 「경로는 직접 고른다」는 없다 — 경로를 도구가 고르기 때문이다 | `src/subway_route_agent/answering/prompts.py:28` | #223 |
| `llm-tools-search` | 답하는 쪽 이름. LLM + 경로 탐색 도구(`SEARCH_TOOLS`, `SEARCH_SYSTEM`). 맞힌 것은 길 찾기가 아니라 질문에서 역과 조건을 읽어 도구를 맞게 부른 것이다. `--answerer llm-tools llm-tools-coarse llm-tools-search`로 세 구성을 같은 질문 셋에 돌린다 | `src/subway_route_agent/answering/answerers.py:209` | #223 |
| `--repeat` | CLI 옵션 `--repeat N`(기본 1, 1 이상). 답하는 쪽마다 질문 셋을 N번 돈다. `--raw`는 N이 2 이상이면 `<파일명>-<이름>-<회차>.json`(회차는 1부터)이다. 답하는 쪽 하나 리포트는 마지막 회차로 쓴다 | `src/subway_route_agent/cli.py:181` | #190 |
| `compare.md` | 비교 리포트. 답하는 쪽이 둘 이상일 때 `reports/compare.md`에 쓴다. 회차가 하나면 머리에 답하는 쪽마다 한 줄, 표는 질문마다 정답 시간과 `맞음`·`채운 역`·`답 경로 소요 시간`·`답이 말한 시간`이다(머리 줄에 `채우지 않고도 맞은 질문 K/N`). `--repeat`이 2 이상이면 머리 줄 대신 회차별 지표 표(행 = 답하는 쪽 × 회차 + 「범위」 행, 열 = 정답률·지어낸 역·지어낸 소요 시간·질문당 도구 호출·질문당 응답 시간·파싱 실패·토큰·도구 호출 상한에 닿은 질문)가 있고, 질문 표는 `<이름> 맞은 횟수`·`<이름> 도구 호출`(회차별)이다. 답하는 쪽이 둘 이상이면 회차별 지표 표 아래에 평균 차이 줄이 있다(아래 평균 차이 줄 행). 길이 없다고 답한 질문의 `답 경로 소요 시간` 칸은 `길 없음`이다. 도구 구성이 둘 이상 있으면 머리에 그 구성들의 도구 이름이 있고, `llm-tools-coarse`가 있으면 「크게 묶은 도구는 한 호선의 역 목록을 볼 수 없다」, `llm-tools-search`가 있으면 「경로 탐색 도구는 정답과 같은 다익스트라(`route.shortest`)를 부른다」와 「`llm-tools-search` 지시문에는 「경로는 직접 고른다」가 없다」가 있다 | `src/subway_route_agent/evaluation/compare_report.py:84` | #188, #193, #190, #223에서 고침 |
| 평균 차이 줄 | 비교 리포트의 줄. 답하는 쪽이 둘 이상이고 회차가 2 이상일 때만, 회차별 지표 표 아래에 지표마다 한 줄(정답률(맞은 질문 수)·질문당 도구 호출·질문당 응답 시간(초)·토큰)이다. 셋 이상이면 모든 짝(앞 대 뒤 순서: 첫째 대 둘째, 첫째 대 셋째, 둘째 대 셋째)마다 같은 네 줄이 있고 줄 머리에 `<앞 이름> 대 <뒤 이름>`을 쓴다. 짝의 두 쪽의 회차별 값 평균과 표준편차, `d` = 앞 답하는 쪽 평균 − 뒤 답하는 쪽 평균, `e` = 2 × √(s₁²/n₁ + s₂²/n₂)(`s`는 회차별 값의 표본 표준편차 `statistics.stdev`, `n`은 회차 수), `\|d\| ≥ e`인지(`예`/`아니오`)를 적는다. 회차가 1이면 쓰지 않는다. 구간 판정은 정답률 줄로 한다 | `src/subway_route_agent/evaluation/compare_report.py:254` | #190, #223에서 고침 |
| `--answerer` 여러 값 | `--answerer stub llm llm-tools llm-tools-coarse`처럼 여러 이름을 받는다. 같은 이름은 한 번만 돈다. `--out`은 하나면 그 리포트, 둘 이상이면 비교 리포트 경로이고 `--raw`는 둘 이상이면 `<파일명>-<이름>.json`이다 | `src/subway_route_agent/cli.py:175` | #188 |
| `fill_skipped_stations` | 채점이 답 경로의 빠진 중간 역을 채운다. 붙은 두 노드가 이웃하면 그대로 두고, 같은 호선이면 그 호선 간선만으로 가장 짧은 길(순환선은 짧은 쪽), 호선이 다르고 뒤 역이 앞 호선에도 있으면 갈아타는 역을 한 번만 쓴 것으로 보고 `앞 → … → (뒤 역, 앞 호선) → (뒤 역, 뒤 호선)`으로 채운다. 못 채우면 `None` | `src/subway_route_agent/network/graph.py:100` | #193 |
| `Grade.filled` | 채점이 채운 역 수. 갈아타는 역을 앞 호선으로 한 번 더 쓴 노드도 1로 센다. 못 채웠거나 채울 게 없으면 0. 리포트의 `채운 역` 열이다 | `src/subway_route_agent/models.py:147` | #193 |
| `채운 역` 열 | 리포트 열. 질문마다 `Grade.filled`. 비교 리포트에서는 답하는 쪽마다 `<이름> 채운 역` | `src/subway_route_agent/evaluation/report.py:10` | #193 |
| `Answer.tool_log` | 질문 하나의 도구 호출 기록. 호출마다 `{name, arguments, output}`이고 `output`은 결과 앞 200자다. `--raw`의 `tool_log`로 파일에 쓴다 | `src/subway_route_agent/models.py:135` | #193 |
| `Answer.no_route` | 조건을 지키는 길이 없다고 답했다. 기본 `False`. `True`면 `path`는 비어 있다. `parse_answer`가 원문의 `no_route`를 읽고, 필드가 없으면 `False`로 본다(녹화 fixture가 이 필드 없이 녹화됐다). `True`인데 path가 비어 있지 않거나 `no_route`가 bool이 아니면 파싱 실패다 | `src/subway_route_agent/models.py:136` | #190 |
| `load_transfers` | 환승역 CSV(`data/seoul_metro_transfer_260831.csv`)를 읽어 (역 이름, 앞 호선, 뒤 호선) → 환승 시간(초) dict를 돌려준다. `환승노선`이 1~8호선인 86행만 담고, 역 이름은 `strip()`만 한다(별칭은 `SubwayGraph.from_rows`가 바꾼다) | `src/subway_route_agent/network/data.py:28` | #189 |
| `TRANSFER_SECONDS` | 180. 환승역 데이터에 그 방향과 반대 방향이 둘 다 없는 환승에만 쓴다. 지금 실제 그래프에서는 0개다 | `src/subway_route_agent/network/graph.py:26` | #185, #189에서 뜻이 바뀜 |
| `SubwayGraph.from_rows`의 `transfers` 인자 | `SubwayGraph.from_rows(rows, transfers=None)`. `None`이면 `load_transfers()`를 읽고, `{}`를 주면 갈아타는 간선이 전부 180초다. 간선 가중치는 그 방향 값 → 반대 방향 값 → 180초 순서다 | `src/subway_route_agent/network/graph.py:42` | #189 |
| `count_transfers` | 그래프의 갈아타는 방향을 환승 데이터와 맞춰 센다. 방향 수, 그 방향 값을 쓴 수, 반대 방향 값을 쓴 수, 180초가 남은 방향, 데이터와 값이 다른 방향, 환승역 수, 그래프에 안 쓰인 데이터 행을 `TransferCounts`로 돌려준다 | `src/subway_route_agent/network/graph.py:182` | #189 |
| 리포트 머리 환승 줄 | 리포트·비교 리포트 머리의 두 줄. 환승 시간 출처 줄과, 「데이터 환승 시간을 쓴 환승역 N개 · 180초가 남은 환승역 M개」 줄이다. 숫자는 그 실행의 그래프를 `count_transfers`로 센 값이다 | `src/subway_route_agent/evaluation/report.py:165` | #189 |
