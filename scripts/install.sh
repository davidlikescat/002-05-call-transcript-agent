#!/bin/bash
# Call Transcript Agent — 자동 시작 설치 스크립트

PROJECT_DIR="/Users/hh/Library/CloudStorage/GoogleDrive-davidlikessangria@gmail.com/My Drive/Python/032_Call_Transcript_Agent"
PLIST_NAME="com.call-transcript-agent.plist"

# 로그 폴더 생성
mkdir -p "$PROJECT_DIR/logs"

# plist를 LaunchAgents에 심볼릭 링크
ln -sf "$PROJECT_DIR/$PLIST_NAME" "$HOME/Library/LaunchAgents/$PLIST_NAME"

# 에이전트 로드 (즉시 시작)
launchctl load "$HOME/Library/LaunchAgents/$PLIST_NAME"

echo "설치 완료! 에이전트가 실행 중입니다."
echo "로그 확인: tail -f \"$PROJECT_DIR/logs/agent.log\""
