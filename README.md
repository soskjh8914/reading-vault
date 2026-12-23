# 읽을 서랍 (reading-vault)

URL을 담으면 **AI가 그 페이지를 읽고 제목·요약·핵심 포인트·태그를 자동으로 정리**해주는 개인 읽을거리 보관함입니다. 저장한 링크들에 대해 **AI에게 물어볼 수도** 있습니다.

나중에 읽으려고 링크만 쌓아두면 결국 뭐가 뭔지 몰라 안 보게 되는 문제를, "담는 순간 AI가 내용을 정리해두고, 나중에 물어보면 찾아주는" 방식으로 풀어봤습니다.

---

**웹 데모:** https://reading-vault-frontend.onrender.com

현재 배포 주소의 실제 기능 동작은 별도 확인이 필요합니다.

## 주요 기능

- **URL 담기** — 링크를 붙여넣으면 페이지 본문을 가져와 AI(Gemini)가 제목·요약·핵심 포인트·한 줄 평·태그를 생성해 저장합니다.
- **보관함 보기** — 저장한 링크를 카드로 모아 봅니다. 요약과 핵심 포인트만 훑어도 어떤 글인지 파악됩니다.
- **키워드 검색 및 태그 필터** — 키워드로 저장 콘텐츠를 찾고 태그별로 링크를 필터링합니다.
- **삭제** — 확인을 거쳐 링크를 지웁니다.
- **중복 방지** — 이미 담은 URL은 다시 저장하지 않고 안내합니다. (불필요한 AI 호출도 아낍니다)
- **보관함 챗봇 및 SSE 스트리밍** — "Postgres 관련 뭐 담았지?"처럼 물으면, 저장된 링크들을 근거로 AI가 답합니다. 담지 않은 내용은 지어내지 않고 "담아두지 않으셨어요"라고 답합니다.

---

## 기술 스택

| 구분 | 사용 기술 |
|------|-----------|
| 백엔드 | Python, FastAPI, Uvicorn |
| 데이터베이스 | PostgreSQL (Neon, 서버리스) |
| AI | Google Gemini |
| 웹 크롤링 | requests, BeautifulSoup |
| 프론트엔드 | React, TypeScript, Vite |
| 패키지 관리 | uv (백엔드), npm (프론트엔드) |

---

## 아키텍처

```
[React 화면]  ──담기 / 목록 / 삭제 / 질문──▶  [FastAPI (main.py)]
  frontend/                                     backend/
                                                   │
                              ┌────────────────────┼────────────────────┐
                        [ai.py]                                       [db.py]
              웹페이지 본문 추출 + Gemini                        Neon Postgres에
              요약·태그 생성 / 링크 근거로 답변                   저장 / 조회 / 삭제
```

프론트엔드는 백엔드 API만 호출합니다. 백엔드는 역할별로 나뉩니다.

- **main.py** — API 서버(입구). 요청을 받아 ai/db를 엮습니다.
- **ai.py** — URL에서 본문을 가져오고(requests·BeautifulSoup) Gemini로 요약·태그를 만들며, 저장된 링크를 근거로 질문에 답합니다.
- **db.py** — Neon Postgres에 저장·조회·삭제합니다.

> 챗봇은 데이터를 새로 저장하지 않습니다. 이미 저장된 링크를 **읽어서** AI에게 근거로 넘기고, "목록에 없으면 지어내지 말라"고 지시해 근거 없는 답변을 줄이도록 설계합니다. 생성된 답변의 정확성을 보장하지는 않습니다.

---

## 폴더 구조

```
reading-vault/
├── backend/                # FastAPI 백엔드
│   ├── main.py             # API 서버 (/links, /ask 등)
│   ├── ai.py               # 크롤링 + AI 요약·태그 + 링크 근거 답변
│   ├── db.py               # DB 저장·조회·삭제
│   ├── pyproject.toml
│   └── .env                # DB 주소·API 키 (git에 올리지 않음)
│
└── frontend/               # React 화면
    └── src/
        ├── App.tsx         # 화면 + API 호출
        └── App.css         # 스타일
```

---

## 로컬 실행 방법

백엔드와 프론트엔드를 **각각 별도 터미널**에서 실행합니다.

### 사전 준비

- Python 3.10 이상, [uv](https://docs.astral.sh/uv/)
- Node.js (npm 포함)
- [Neon](https://neon.com) 무료 Postgres 데이터베이스 (연결 문자열 발급)
- Gemini API 키 ([Google AI Studio](https://aistudio.google.com)에서 무료 발급)

### 1. 백엔드 (터미널 1)

```bash
cd backend
uv sync

# .env 파일을 만들고 아래를 채운다
#   DATABASE_URL=postgresql://...neon.tech/...?sslmode=require
#   GEMINI_API_KEY=발급받은_키

uv run uvicorn main:app --reload
```

서버가 `http://127.0.0.1:8000` 에서 실행됩니다. (`http://127.0.0.1:8000/docs` 에서 API 문서 확인 가능)

### 2. 프론트엔드 (터미널 2)

```bash
cd frontend
npm install
npm run dev
```

`http://localhost:5173` 에 접속하면 화면이 나타납니다.

> `.env`, `node_modules`, `.venv` 는 저장소에 포함되지 않습니다. `.env`는 직접 만들고, 의존성은 `uv sync` / `npm install` 로 설치합니다.

---

## 환경 변수 (`backend/.env`)

| 변수 | 설명 |
|------|------|
| `DATABASE_URL` | Neon Postgres 연결 문자열 (필수) |
| `GEMINI_API_KEY` | Gemini API 키 (필수) |

---

## API

| 메서드 | 경로 | 설명 |
|--------|------|------|
| `POST` | `/links` | URL을 받아 AI 정리 후 저장 (중복이면 거절) |
| `GET` | `/links` | 저장된 링크 전체 조회 |
| `DELETE` | `/links/{id}` | 링크 삭제 |
| POST | /ask | 저장된 링크들을 근거로 질문에 답 (챗봇) |
| GET | /links/search | 저장 콘텐츠 키워드 검색 |
| POST | /ask/stream | SSE 기반 스트리밍 답변 |

---

## 구현 상태 및 검증 범위

- **검색** — 키워드 검색 API 구현.
- **답변 스트리밍** — SSE 기반 답변 API 및 화면 구현.
- **배포** — 기존 Render 연결 주소 유지, 현재 서비스 및 실제 DB 저장 동작은 미검증.

---

## 라이선스

개인 학습·포트폴리오 목적으로 제작되었습니다.