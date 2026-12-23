"""LLM에 보내는 글자 전부: 지시문, 답 형식, 도구 정의.

한 글자라도 바꾸면 지난 측정값과 비교할 수 없다.
"""

# LLM 혼자: 역 목록·정답·질문별 힌트를 넣지 않는다. 답 형식만 설명한다
SYSTEM = (
    "서울 지하철 1~8호선만 써서 질문에 답한다. "
    "출발역부터 도착역까지 지나는 역을 빠짐없이 순서대로 path에 쓰고, "
    "역마다 그 구간에서 탄 호선 번호(1~8)를 line에 쓴다. "
    "갈아타는 역은 내리는 호선으로 한 번, 타는 호선으로 한 번, 같은 역을 두 번 쓴다. "
    "seconds는 전체 소요 시간을 초 단위 정수로 쓴다. 모르면 null이다. "
    "조건을 지키는 길이 없으면 no_route를 true로, path를 빈 목록으로 쓴다. "
    "길이 있으면 no_route는 false다. "
    "출발 시각과 도착 시한이 둘 다 있으면 출발 시각에 소요 시간을 더해 "
    "시한보다 늦은지 확인하고, 늦으면 길이 없는 것이다."
)

# LLM + 도구: 답 형식 설명은 SYSTEM 그대로. 역 목록·정답·질문별 힌트는 넣지 않는다.
# 잘게 나눈 도구·크게 묶은 도구 두 구성의 지시문은 도구 안내 한 문장만 다르다.
# 경로 탐색 도구 지시문(SEARCH_SYSTEM)은 「경로는 직접 고른다」가 없어 이 둘과 더 다르다
_TOOLS_TAIL = " 환승 시간은 역과 호선마다 다르다. 경로는 직접 고른다."
TOOLS_SYSTEM = (
    SYSTEM + " 도구로 역·노선·한 호선 안 소요 시간·환승 시간을 확인할 수 있다." + _TOOLS_TAIL
)
COARSE_SYSTEM = SYSTEM + " 도구로 고른 경로의 전체 소요 시간을 확인할 수 있다." + _TOOLS_TAIL
# 경로 탐색 도구는 경로를 도구가 고른다. 「경로는 직접 고른다」는 이 구성의 뜻과 반대라 넣지 않는다
SEARCH_SYSTEM = (
    SYSTEM + " 도구로 역과 두 역 사이의 가장 빠른 경로(환승 상한 반영)를 확인할 수 있다."
    " 환승 시간은 역과 호선마다 다르다."
)

_STRING = {"type": "string"}
_INTEGER = {"type": "integer"}

# 답의 path와 도구 route_seconds의 path가 같은 형식을 쓴다
PATH_SCHEMA = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {"station": _STRING, "line": _INTEGER},
        "required": ["station", "line"],
        "additionalProperties": False,
    },
}

SCHEMA = {
    "type": "object",
    "properties": {
        "path": PATH_SCHEMA,
        "seconds": {"type": ["integer", "null"]},
        "no_route": {"type": "boolean"},
    },
    "required": ["path", "seconds", "no_route"],
    "additionalProperties": False,
}


def _build_tool_definition(name: str, description: str, properties: dict) -> dict:
    """OpenAI 함수 도구 정의 하나를 만든다. 인자는 모두 필수다."""
    return {
        "type": "function",
        "name": name,
        "description": description,
        "parameters": {
            "type": "object",
            "properties": properties,
            "required": list(properties),
            "additionalProperties": False,
        },
        "strict": True,
    }


# 잘게 나눈 도구: 일 하나씩 따로 부른다
FINE_TOOLS = [
    _build_tool_definition(
        "find_station",
        "역 이름으로 그 역을 지나는 호선 목록을 돌려준다. 없는 이름이면 이름에 그 글자가 "
        "들어간 역 후보를 돌려준다.",
        {"name": _STRING},
    ),
    _build_tool_definition(
        "line_stations",
        "호선 하나의 구간 목록을 돌려준다. 구간마다 출발 역, 도착 역, 소요 시간(초), "
        "한 방향으로만 가는 구간인지가 들어 있다. "
        "main은 본선, branches는 갈라지는 역에서 시작하는 지선이다. "
        "지선과 본선은 갈라지는 역에서만 이어진다.",
        {"line": _INTEGER},
    ),
    _build_tool_definition(
        "travel_seconds",
        "한 호선 안에서 갈아타지 않고 두 역 사이를 갈 때의 소요 시간(초)을 돌려준다. "
        "두 역이 그 호선에 없으면 오류를 돌려준다.",
        {"line": _INTEGER, "from_station": _STRING, "to_station": _STRING},
    ),
    _build_tool_definition(
        "transfer_seconds",
        "한 역에서 앞 호선에서 뒤 호선으로 갈아타는 시간(초)을 돌려준다. "
        "그 역이 두 호선에 없으면 오류를 돌려준다.",
        {"station": _STRING, "from_line": _INTEGER, "to_line": _INTEGER},
    ),
]

# 크게 묶은 도구: 고른 경로를 통째로 재 준다. 경로는 돌려주지 않는다
COARSE_TOOLS = [
    _build_tool_definition(
        "route_seconds",
        "고른 경로(역과 호선의 순서)의 전체 소요 시간(초, 환승 포함)과 환승 횟수를 돌려준다. "
        "갈아타는 역은 내리는 호선으로 한 번, 타는 호선으로 한 번 쓴다. "
        "같은 호선 안의 중간 역만 뺄 수 있다. 데이터에 없는 역이면 이름이 비슷한 역 후보를, "
        "그 호선에 없는 역이면 그 역이 지나는 호선을, "
        "이을 수 없으면 몇 번째 역 사이인지를 돌려준다.",
        {"path": PATH_SCHEMA},
    ),
]

# 경로 탐색 도구: 가장 빠른 경로를 도구가 고른다. 시한 비교는 LLM이 한다
SEARCH_TOOLS = [
    FINE_TOOLS[0],
    _build_tool_definition(
        "shortest_route",
        "출발역에서 도착역까지 가장 빠른 경로를 돌려준다. 경로는 지나는 역을 빠짐없이, "
        "갈아타는 역은 내리는 호선으로 한 번, 타는 호선으로 한 번 쓴다. "
        "소요 시간(초, 환승 포함)과 환승 횟수도 돌려준다. "
        "max_transfers는 환승 횟수 상한이고, 제한이 없으면 null이다. "
        "상한을 지키는 길이 없으면 no_route가 true다. "
        "데이터에 없는 역이면 이름이 비슷한 역 후보를 돌려준다.",
        {"origin": _STRING, "dest": _STRING, "max_transfers": {"type": ["integer", "null"]}},
    ),
]

# 답하는 쪽 이름 → 도구 구성
TOOL_SETS = {
    "llm-tools": FINE_TOOLS,
    "llm-tools-coarse": COARSE_TOOLS,
    "llm-tools-search": SEARCH_TOOLS,
}
