"""이 프로젝트가 던지는 예외."""


class AnswerParseError(ValueError):
    """LLM 원문을 답 형식으로 읽지 못했다. 메시지가 이유 한 줄이다."""


class TransferDataError(ValueError):
    """환승역 CSV에서 1~8호선 환승 행을 하나도 읽지 못했다."""
