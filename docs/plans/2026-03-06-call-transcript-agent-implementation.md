# Call Transcript Agent — Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** iCloud 폴더의 통화 녹취록(.txt)을 watchdog으로 감지하여 Claude CLI(Notion MCP)로 분석 및 Notion 페이지 자동 생성

**Architecture:** watchdog 데몬이 iCloud 폴더를 감시하고, 새 .txt 파일을 감지하면 subprocess로 Claude CLI를 호출한다. Claude는 CLAUDE.md 프롬프트에 따라 녹취록을 분석하고 Notion MCP를 통해 직접 child page를 생성한다.

**Tech Stack:** Python, watchdog, python-dotenv, subprocess (claude CLI), Notion MCP

---

### Task 1: 프로젝트 초기 설정

**Files:**
- Create: `032_Call_Transcript_Agent/requirements.txt`
- Create: `032_Call_Transcript_Agent/.env.example`
- Create: `032_Call_Transcript_Agent/.env`
- Create: `032_Call_Transcript_Agent/.gitignore`

**Step 1: requirements.txt 생성**

```
watchdog>=4.0.0
python-dotenv>=1.0.0
```

**Step 2: .env.example 생성**

```
WATCH_FOLDER=/Users/hh/Library/Mobile Documents/com~apple~CloudDocs/Meeting Notes(txt)
PARENT_PAGE_ID=2ceb5922-0286-80a5-9a72-f2f593ed36af
PROJECT_DIR=/Users/hh/Library/CloudStorage/GoogleDrive-davidlikessangria@gmail.com/My Drive/Python/032_Call_Transcript_Agent
```

**Step 3: .env 생성 (.env.example과 동일한 값으로)**

실제 값을 채워서 생성.

**Step 4: .gitignore 생성**

```
.env
__pycache__/
*.pyc
venv/
processed/
failed/
```

**Step 5: venv 생성 및 의존성 설치**

```bash
cd 032_Call_Transcript_Agent
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

---

### Task 2: config.py — 환경변수 로딩

**Files:**
- Create: `032_Call_Transcript_Agent/config.py`

**Step 1: config.py 작성**

```python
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
```

**Step 2: 검증**

```bash
python -c "import config; print(config.WATCH_FOLDER)"
```

Expected: `/Users/hh/Library/Mobile Documents/com~apple~CloudDocs/Meeting Notes(txt)`

---

### Task 3: main.py — watchdog 감시 + Claude CLI 호출

**Files:**
- Create: `032_Call_Transcript_Agent/main.py`

**Step 1: main.py 작성**

```python
import os
import sys
import time
import shutil
import logging
import subprocess
from pathlib import Path

from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

import config

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger(__name__)


def wait_for_stable(filepath: str) -> bool:
    """iCloud 동기화 완료까지 파일 크기 안정화 대기."""
    prev_size = -1
    elapsed = 0
    while elapsed < config.STABILITY_CHECK_MAX_WAIT:
        try:
            curr_size = os.path.getsize(filepath)
        except OSError:
            return False
        if curr_size == prev_size and curr_size > 0:
            return True
        prev_size = curr_size
        time.sleep(config.STABILITY_CHECK_INTERVAL)
        elapsed += config.STABILITY_CHECK_INTERVAL
    return prev_size > 0


def process_file(filepath: str) -> bool:
    """녹취록 파일을 Claude CLI로 처리."""
    filename = os.path.basename(filepath)
    log.info(f"Processing: {filename}")

    # 파일 크기 체크
    if os.path.getsize(filepath) < config.MIN_FILE_SIZE:
        log.warning(f"Skipping (too small): {filename}")
        return False

    # 녹취록 읽기
    with open(filepath, "r", encoding="utf-8") as f:
        transcript = f.read()

    # Claude CLI 호출
    prompt = (
        f"아래 통화 녹취록을 분석하고, "
        f"Notion 페이지 ID '{config.PARENT_PAGE_ID}' 아래에 "
        f"child page를 생성해줘.\n\n"
        f"---\n{transcript}"
    )

    for attempt in range(2):  # 최대 2회 시도
        try:
            result = subprocess.run(
                [
                    "claude",
                    "-p", prompt,
                    "--project-dir", config.PROJECT_DIR,
                    "--allowedTools", "mcp__notion*",
                ],
                capture_output=True,
                text=True,
                timeout=120,
            )
            if result.returncode == 0:
                log.info(f"Success: {filename}")
                log.info(f"Claude output: {result.stdout[:200]}")
                return True
            else:
                log.error(f"Attempt {attempt+1} failed: {result.stderr[:200]}")
        except subprocess.TimeoutExpired:
            log.error(f"Attempt {attempt+1} timed out: {filename}")
        except Exception as e:
            log.error(f"Attempt {attempt+1} error: {e}")

    return False


def move_file(filepath: str, dest_dir: str):
    """처리 완료/실패 파일을 대상 폴더로 이동."""
    os.makedirs(dest_dir, exist_ok=True)
    dest = os.path.join(dest_dir, os.path.basename(filepath))
    shutil.move(filepath, dest)
    log.info(f"Moved to: {dest}")


class TranscriptHandler(FileSystemEventHandler):
    def on_created(self, event):
        if event.is_directory:
            return
        if not event.src_path.endswith(".txt"):
            return
        # processed/, failed/ 하위 파일은 무시
        if "/processed/" in event.src_path or "/failed/" in event.src_path:
            return

        log.info(f"New file detected: {event.src_path}")

        if not wait_for_stable(event.src_path):
            log.warning(f"File not stable, skipping: {event.src_path}")
            return

        success = process_file(event.src_path)
        if success:
            move_file(event.src_path, config.PROCESSED_DIR)
        else:
            move_file(event.src_path, config.FAILED_DIR)


def main():
    log.info(f"Watching: {config.WATCH_FOLDER}")
    log.info(f"Notion parent page: {config.PARENT_PAGE_ID}")

    observer = Observer()
    observer.schedule(TranscriptHandler(), config.WATCH_FOLDER, recursive=False)
    observer.start()

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        log.info("Stopping...")
        observer.stop()
    observer.join()


if __name__ == "__main__":
    main()
```

**Step 2: 수동 테스트**

```bash
python main.py
```

Expected: `Watching: /Users/hh/Library/Mobile Documents/com~apple~CloudDocs/Meeting Notes(txt)` 로그 출력 후 대기.

테스트용 .txt 파일을 감시 폴더에 복사하면 Claude CLI가 호출되고 Notion 페이지가 생성되는지 확인.

---

### Task 4: CLAUDE.md — 플레이스홀더 생성

**Files:**
- Create: `032_Call_Transcript_Agent/CLAUDE.md`

**Step 1: 플레이스홀더 CLAUDE.md 작성**

```markdown
# Call Transcript Agent

## 역할

통화 녹취록을 분석하고 Notion에 정리된 미팅 노트 페이지를 생성합니다.

## Notion 설정

- 부모 페이지 ID: 2ceb5922-0286-80a5-9a72-f2f593ed36af
- 페이지명: "Meeting Note 2026 Overview" 하위에 child page 생성
- Notion MCP 도구를 사용하여 직접 페이지를 생성하세요

## 출력 형식

(사용자가 별도 프롬프트를 제공할 예정)
```

> 참고: 사용자가 005 meeting note 참고하여 별도 프롬프트를 제공할 예정. 이 파일은 그때 교체됨.

---

### Task 5: 수동 통합 테스트

**Step 1: 테스트용 녹취록 준비**

감시 폴더에 테스트 .txt 파일을 복사:

```bash
echo "테스트 통화 녹취록입니다. 홍길동과 김철수가 프로젝트 일정에 대해 논의했습니다. 다음 주 월요일까지 기획서를 완성하기로 했습니다." > "/Users/hh/Library/Mobile Documents/com~apple~CloudDocs/Meeting Notes(txt)/test_transcript.txt"
```

**Step 2: main.py 실행 및 확인**

```bash
cd 032_Call_Transcript_Agent
source venv/bin/activate
python main.py
```

**검증 항목:**
- [ ] watchdog이 파일 감지 로그 출력
- [ ] Claude CLI 호출 성공
- [ ] Notion "Meeting Note 2026 Overview" 아래에 새 child page 생성됨
- [ ] 파일이 `processed/` 폴더로 이동됨

---

## 요약

| Task | 내용 | 예상 시간 |
|------|------|----------|
| 1 | 프로젝트 초기 설정 | 3분 |
| 2 | config.py | 2분 |
| 3 | main.py (핵심 로직) | 5분 |
| 4 | CLAUDE.md 플레이스홀더 | 1분 |
| 5 | 수동 통합 테스트 | 5분 |
