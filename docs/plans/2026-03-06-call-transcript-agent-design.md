# Call Transcript Agent — Design Document

**Date**: 2026-03-06
**Status**: Approved
**Project**: 032_Call_Transcript_Agent

---

## 1. 목적

iPhone 통화 녹취록(.txt)이 iCloud 폴더에 추가되면 자동으로 감지하여,
Claude CLI가 녹취록을 분석하고 Notion MCP를 통해 직접 Notion 페이지를 생성한다.

---

## 2. 아키텍처

```
[iCloud Drive]                    [032 프로젝트]              [Notion]
Meeting Notes(txt)/   ──watchdog──>  main.py                    |
  └─ 새파일.txt                      ├─ .txt 읽기               |
                                     └─ claude CLI 호출          |
                                         (--project-dir -> CLAUDE.md)
                                         Claude가 직접:          |
                                         ├─ 녹취록 분석          |
                                         └─ Notion MCP ─────────>|
                                             child page 생성      |
                                                          Meeting Note 2026 Overview
                                                            └─ [새 child page]
```

### 핵심 결정사항

| 항목 | 결정 |
|------|------|
| 입력 | iCloud "Meeting Notes(txt)" 폴더의 .txt 파일 (이미 전사됨) |
| Claude 호출 | subprocess로 claude CLI + `--project-dir` (CLAUDE.md 컨텍스트) |
| Notion 연동 | Claude가 Notion MCP로 직접 child page 생성 (Python에서 Notion API 호출 안 함) |
| 실행 방식 | watchdog 실시간 감시 (데몬) |
| Notion 저장 위치 | "Meeting Note 2026 Overview" 페이지 하위 child page |
| 사용자 워크플로우 | 에이전트가 child page 생성 -> 사용자가 리뷰 -> 수동으로 MN2026_DB에 이동 |

---

## 3. 프로젝트 구조

```
032_Call_Transcript_Agent/
├── main.py                  # watchdog 감시 + claude CLI 호출
├── config.py                # 환경변수 로딩
├── .env                     # WATCH_FOLDER, PARENT_PAGE_ID
├── .env.example
├── CLAUDE.md                # 분석 + Notion 페이지 생성 프롬프트 (별도 제공 예정)
└── requirements.txt         # watchdog, python-dotenv
```

---

## 4. 주요 경로 및 ID

| 항목 | 값 |
|------|-----|
| 감시 폴더 | `/Users/hh/Library/Mobile Documents/com~apple~CloudDocs/Meeting Notes(txt)` |
| Notion 부모 페이지 ID | `2ceb5922-0286-80a5-9a72-f2f593ed36af` |
| Notion 부모 페이지명 | Meeting Note 2026 Overview |

---

## 5. 데이터 플로우

1. watchdog이 "Meeting Notes(txt)/" 폴더에서 .txt 파일 생성 감지
2. iCloud 동기화 완료 대기 (파일 크기 안정화 체크)
3. .txt 내용 읽기
4. `subprocess.run(["claude", "-p", prompt, "--project-dir", project_dir])` 호출
   - stdin으로 녹취록 텍스트 전달
   - CLAUDE.md 프롬프트: 분석 + Notion MCP로 child page 생성 지시
   - Claude가 Notion MCP를 통해 직접 페이지 생성
5. 처리 완료 -> 파일을 `processed/` 하위폴더로 이동
6. 로그 출력

---

## 6. 에러 핸들링

- Claude CLI 실패 -> 재시도 1회, 실패 시 `failed/` 폴더로 이동 + 로그
- 빈 파일 / 너무 짧은 파일 -> 스킵 + 로그
- iCloud 동기화 미완료 -> 파일 크기 변화 없을 때까지 대기 (최대 30초)

---

## 7. 의존성

- `watchdog` — 폴더 감시
- `python-dotenv` — 환경변수 관리
- `claude` CLI — 이미 설치됨 (Notion MCP 설정 포함)

---

## 8. 미결 사항

- [ ] CLAUDE.md 분석 프롬프트 (사용자가 별도 제공 예정, 005 meeting note 참고)
