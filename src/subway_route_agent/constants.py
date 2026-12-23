"""프로젝트 전체에서 쓰는 상수: 파일 경로와 LLM 실행 설정."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "seoul_metro_1to8_240810.csv"
TRANSFER_DATA = ROOT / "data" / "seoul_metro_transfer_260831.csv"
QUESTIONS = ROOT / "data" / "questions.json"
REPORT_DIR = ROOT / "reports"

MODEL = os.environ.get("OPENAI_MODEL") or "gpt-5.4-mini"
TOOL_CALL_LIMIT = 25  # 질문 하나에 실행하는 도구 호출 상한
LIMIT_REACHED = f"도구 호출 상한({TOOL_CALL_LIMIT})에 닿았다"  # 리포트가 이 문자열로 센다
