import os
import time
import shutil
import logging
import subprocess

from watchdog.observers.polling import PollingObserver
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

    # Claude Code 중첩 실행 방지 환경변수 제거
    env = dict(os.environ)
    env.pop("CLAUDECODE", None)
    env.pop("CLAUDECODE_SESSION", None)

    for attempt in range(2):  # 최대 2회 시도
        try:
            result = subprocess.run(
                [
                    "/opt/homebrew/bin/claude",
                    "-p", prompt,
                    "--allowedTools", "mcp__notion*",
                    "--permission-mode", "bypassPermissions",
                ],
                capture_output=True,
                text=True,
                timeout=600,
                env=env,
                cwd=config.PROJECT_DIR,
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

    observer = PollingObserver(timeout=10)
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
