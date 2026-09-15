# main.py
#
# [역할] 웹 API 서버. 바깥(브라우저 등)에서 요청을 받아 ai.py·db.py를 엮어 처리한다.
# code-agent의 server.py와 같은 자리 — 실제 로직은 ai/db에 있고, 여기선 "입구" 역할.

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse   # ← 스트리밍용, 추가
from pydantic import BaseModel

import db   # 우리가 만든 db.py
import ai   # 우리가 만든 ai.py

app = FastAPI()

# CORS: React 프론트(다른 주소)에서 이 API를 부를 수 있게 허용.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# 서버가 시작될 때 딱 한 번 실행 → 테이블이 있는지 보장.
@app.on_event("startup")
def on_startup():
    db.init_table()


# ── 요청 본문의 형태 정의 ──
# POST /links 로 올 때 몸통에 {"url": "..."} 형태로 온다는 뜻.
# pydantic이 자동으로 "url이 문자열인지" 검사해준다.
class LinkRequest(BaseModel):
    url: str

# 챗봇 질문 요청: {"question": "..."}
class AskRequest(BaseModel):
    question: str


# ── API 1: 상태 확인용 ──
@app.get("/")
def health():
    return {"status": "ok"}


# ── API 2: 링크 추가 (핵심) ──
# 브라우저가 POST /links 에 {"url": "..."} 를 보내면:
#   1. ai.process_url 로 페이지 긁고 AI 요약·핵심포인트·한줄평·태그 생성
#   2. db.save_link 로 DB에 저장
#   3. 저장된 결과를 돌려준다(프론트가 바로 화면에 표시)
@app.post("/links")
def add_link(req: LinkRequest):
    # 이미 담긴 URL이면 저장하지 않고 409(중복) 에러로 안내.
    # AI 호출 전에 먼저 막아서 불필요한 API 비용도 아낀다.
    if db.url_exists(req.url):
        raise HTTPException(status_code=409, detail="이미 담긴 링크예요.")

    try:
        # 1) AI 처리: URL → {title, summary, key_points, comment, tags}
        data = ai.process_url(req.url)

        # 2) DB 저장 → 새 id 받기
        new_id = db.save_link(
            url=req.url,
            title=data["title"],
            summary=data["summary"],
            tags=data["tags"],
            key_points=data["key_points"],   # AI가 만든 핵심 포인트
            comment=data["comment"],         # AI가 만든 한 줄 평
        )

        # 3) 저장 결과를 응답으로
        return {
            "id": new_id,
            "url": req.url,
            "title": data["title"],
            "summary": data["summary"],
            "tags": data["tags"],
            "key_points": data["key_points"],
            "comment": data["comment"],
        }
    except Exception as e:
        # 크롤링·AI·DB 어디서 실패하든 500 에러로 안내.
        raise HTTPException(status_code=500, detail=f"처리 중 오류: {e}")


# ── API 3: 저장된 링크 전체 조회 ──
@app.get("/links")
def list_links():
    return db.get_links()


# ── API 4: 링크 삭제 ──
# DELETE /links/5 처럼 부르면 id=5 링크를 지운다.
@app.delete("/links/{link_id}")
def remove_link(link_id: int):
    ok = db.delete_link(link_id)
    if not ok:
        raise HTTPException(status_code=404, detail="그런 링크가 없어요.")
    return {"deleted": link_id}

# ── API 5: 챗봇 — 내 링크들을 근거로 질문에 답 ──
# 저장은 하지 않고, 저장된 링크를 '읽어서' AI에게 물어본다.
@app.post("/ask")
def ask(req: AskRequest):
    links = db.get_links()                       # 저장된 링크 읽기(기존 함수 재사용)
    answer = ai.ask_links(req.question, links)   # AI에게 물어보기
    return {"answer": answer}

# ── API 6: 링크 검색 ──
# GET /links/search?q=검색어  →  제목·요약에 그 단어가 든 링크만 돌려준다.
@app.get("/links/search")
def search(q: str = ""):
    if not q.strip():
        return db.get_links()   # 검색어가 비면 전체 반환
    return db.search_links(q.strip())



# ── API 7: 챗봇 스트리밍 — 답을 조각조각 흘려보냄 (SSE) ──
# /ask는 답을 한 번에 주지만, 이건 AI가 만드는 대로 조각을 계속 보낸다.
@app.post("/ask/stream")
def ask_stream(req: AskRequest):
    links = db.get_links()

    # 조각을 SSE 형식으로 감싸 하나씩 내보내는 제너레이터.
    # SSE 규칙: 각 조각을 "data: 내용\n\n" 형식으로 보낸다(브라우저가 이 형식을 이해).
    def event_generator():
        for chunk in ai.ask_links_stream(req.question, links):
            yield f"data: {chunk}\n\n"

    # StreamingResponse: 제너레이터가 조각을 낼 때마다 바로 클라이언트로 흘려보낸다.
    # media_type="text/event-stream" = "이건 SSE 스트림이야"라고 알림.
    return StreamingResponse(event_generator(), media_type="text/event-stream")