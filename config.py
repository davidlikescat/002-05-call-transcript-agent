import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

WATCH_FOLDER = os.environ["WATCH_FOLDER"]
PARENT_PAGE_ID = os.environ["PARENT_PAGE_ID"]
PROJECT_DIR = os.environ.get(
    "PROJECT_DIR",
    str(Path(__file__).parent)
)

# 처리 완료/실패 파일 이동 폴더
PROCESSED_DIR = os.path.join(WATCH_FOLDER, "processed")
FAILED_DIR = os.path.join(WATCH_FOLDER, "failed")

# 파일 안정화 대기 설정
STABILITY_CHECK_INTERVAL = 2   # 초
STABILITY_CHECK_MAX_WAIT = 30  # 최대 대기 초

# 최소 파일 크기 (바이트) - 너무 짧은 파일 스킵
MIN_FILE_SIZE = 50
