#!/bin/bash
# Call Transcript Agent — 자동 시작 제거 스크립트

PLIST_NAME="com.call-transcript-agent.plist"

launchctl unload "$HOME/Library/LaunchAgents/$PLIST_NAME" 2>/dev/null
rm -f "$HOME/Library/LaunchAgents/$PLIST_NAME"

echo "제거 완료! 에이전트가 중지되었습니다."
