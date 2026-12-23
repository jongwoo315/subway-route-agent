"""역간 소요시간 CSV와 환승역 CSV를 읽는다."""

import csv
import re
from pathlib import Path

from subway_route_agent.constants import DATA, TRANSFER_DATA
from subway_route_agent.errors import TransferDataError
from subway_route_agent.models import Row, TransferDirection


def load_rows(path: Path = DATA) -> list[Row]:
    """역간 소요시간 CSV를 행 순서대로 읽는다.

    Args:
        path: CSV 경로.

    Returns:
        CSV 행 목록. 같은 호선의 이웃한 역이 차례로 놓여 있다.
    """
    with open(path, encoding="utf-8", newline="") as file:
        return [
            Row(int(record["호선"]), record["역명"].strip(), parse_mmss(record["소요시간"]))
            for record in csv.DictReader(file)
        ]


def load_transfers(path: Path = TRANSFER_DATA) -> dict[TransferDirection, int]:
    """환승역 CSV에서 환승노선이 1~8호선인 행만 읽는다.

    Args:
        path: CSV 경로.

    Returns:
        갈아타는 방향 → 환승 소요시간(초). 역 이름은 CSV에 적힌 그대로다.

    Raises:
        TransferDataError: 1~8호선 환승 행이 하나도 없을 때.
    """
    transfers = {}
    with open(path, encoding="utf-8", newline="") as file:
        for record in csv.DictReader(file):
            to_line = re.fullmatch(r"([1-8])호선", record["환승노선"].strip())
            if to_line:
                direction = TransferDirection(
                    record["환승역명"].strip(), int(record["호선"]), int(to_line[1])
                )
                transfers[direction] = parse_mmss(record["환승소요시간"])
    if not transfers:  # 헤더·노선 표기가 바뀌면 전부 180초로 조용히 돌아가므로 여기서 멈춘다
        raise TransferDataError(f"{path.name}에 1~8호선 환승 행이 없다")
    return transfers


def parse_mmss(text: str) -> int:
    """MM:SS를 초로 바꾼다.

    Args:
        text: "01:40" 같은 문자열.

    Returns:
        초.
    """
    minutes, seconds = text.strip().split(":")
    return int(minutes) * 60 + int(seconds)
