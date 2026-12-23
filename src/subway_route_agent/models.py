"""모듈끼리 주고받는 데이터 타입."""

from dataclasses import dataclass, field


@dataclass(frozen=True, order=True)
class Node:
    """그래프의 노드. 같은 역도 호선마다 노드가 따로 있다.

    다익스트라가 소요 시간이 같은 경로를 노드 순서로 고르므로 크기 비교(order)가 필요하다.
    """

    station: str
    line: int


@dataclass(frozen=True)
class Row:
    """역간 소요시간 CSV의 한 행."""

    line: int
    station: str
    seconds: int  # 바로 위 행의 역에서 이 역까지. 노선 첫 행은 0


@dataclass(frozen=True)
class TransferDirection:
    """갈아타는 방향 하나. 같은 역이라도 앞뒤 호선이 바뀌면 다른 방향이다."""

    station: str
    from_line: int
    to_line: int

    def to_opposite(self) -> "TransferDirection":
        """반대 방향으로 바꾼다.

        Returns:
            앞뒤 호선을 바꾼 방향.
        """
        return TransferDirection(self.station, self.to_line, self.from_line)


@dataclass(frozen=True)
class Question:
    """질문 하나와 채점에 쓰는 조건. 답하는 쪽은 `text`만 받는다."""

    id: str
    text: str
    origin: str
    dest: str
    max_transfers: int | None = None  # None이면 환승 제한 없음
    depart: str | None = None  # 출발 시각 HH:MM
    arrive_by: str | None = None  # 도착 시한 HH:MM
    hand_seconds: int | None = None  # 사람이 직접 계산한 정답 소요 시간

    @classmethod
    def from_dict(cls, data: dict) -> "Question":
        """질문 파일의 항목 하나를 읽는다.

        Args:
            data: `data/questions.json`의 항목. 채점에 안 쓰는 필드는 무시한다.

        Returns:
            읽은 질문.
        """
        return cls(
            id=data["id"],
            text=data["text"],
            origin=data["origin"],
            dest=data["dest"],
            max_transfers=data["max_transfers"],
            depart=data.get("depart"),
            arrive_by=data.get("arrive_by"),
            hand_seconds=data.get("hand_seconds"),
        )

    def misses_deadline(self, seconds: int) -> bool:
        """이만큼 걸리면 도착 시한보다 늦는지 본다.

        Args:
            seconds: 출발역에서 도착역까지 걸리는 시간(초).

        Returns:
            늦으면 True. 출발 시각과 도착 시한 중 하나라도 없으면 잴 수 없으므로 False.
        """
        if not self.depart or not self.arrive_by:
            return False
        return _parse_hhmm(self.depart) + seconds > _parse_hhmm(self.arrive_by)


@dataclass
class Route:
    """그래프에서 구한 경로."""

    nodes: list[Node]
    seconds: int
    transfers: int


@dataclass
class FilledPath:
    """빠진 중간 역을 채운 경로."""

    nodes: list[Node]
    filled_count: int  # 채운 역 수


@dataclass
class TransferCounts:
    """그래프의 갈아타는 방향을 환승 데이터와 맞춰 센 결과."""

    directions: int = 0  # 갈아타는 방향 수
    direct: int = 0  # (가) 그 방향의 데이터 값을 쓴 방향
    reverse: int = 0  # (나) 반대 방향의 데이터 값을 쓴 방향
    # (다) 데이터에 양쪽 다 없어 180초가 남은 방향
    default: list[TransferDirection] = field(default_factory=list)
    # (라) 데이터에 값이 있는데 그래프 간선이 다른 값인 방향
    mismatch: list[TransferDirection] = field(default_factory=list)
    data_stations: int = 0  # 모든 방향이 (가)·(나)인 환승역
    default_stations: list[str] = field(default_factory=list)  # 방향 하나라도 (다)인 환승역
    # 데이터에 있지만 그래프에 안 쓰인 방향
    unused_directions: list[TransferDirection] = field(default_factory=list)


@dataclass
class Answer:
    """답하는 쪽이 질문 하나에 낸 답."""

    path: list[Node] = field(default_factory=list)
    seconds: int | None = None
    tool_calls: int = 0
    parse_error: str | None = None  # LLM 원문을 답 형식으로 읽지 못한 이유
    tokens: int = 0  # 입력 + 출력 토큰
    raw: str | None = None  # LLM 원문
    tool_log: list[dict] = field(default_factory=list)  # 도구 호출마다 {name, arguments, output}
    no_route: bool = False  # 조건을 지키는 길이 없다고 답했다. 이때 path는 비어 있다


@dataclass
class Grade:
    """답 하나를 채점한 결과."""

    answered: bool
    correct: bool
    invented_stations: int = 0
    invented_time: int = 0
    filled: int = 0  # 채점이 채운 역 수. 못 채우면 0
    violations: list[str] = field(default_factory=list)


@dataclass
class Result:
    """질문 하나의 정답·답·채점을 묶은 것. 리포트의 한 줄이 된다."""

    qid: str
    truth: Route | None  # 조건을 지키는 길이 없으면 None
    answer: Answer
    grade: Grade
    elapsed_ms: float
    hand_checked: bool = False  # 질문에 직접 계산한 값(hand_seconds)이 있다


def _parse_hhmm(clock: str) -> int:
    """HH:MM 시각을 자정부터 센 초로 바꾼다."""
    hours, minutes = clock.split(":")
    return (int(hours) * 60 + int(minutes)) * 60
