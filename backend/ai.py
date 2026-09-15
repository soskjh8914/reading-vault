# ai.py
#
# [역할] URL에서 본문을 가져오고, AI로 제목·요약·핵심포인트·한줄평·태그를 만드는 것.
# db.py가 "저장"을 숨겼듯, 여기는 "웹 크롤링 + AI 처리"를 숨긴다.
# 다른 파일은 process_url(url) 하나만 부르면, 정리된 결과 딕셔너리를 받는다.

import os
import json
from dotenv import load_dotenv
import requests
from bs4 import BeautifulSoup
from google import genai

load_dotenv()
GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise SystemExit("GEMINI_API_KEY가 없습니다. .env를 확인하세요.")

client = genai.Client(api_key=GEMINI_API_KEY)


def fetch_text(url: str) -> str:
    """URL의 웹페이지에서 본문 텍스트만 추출한다.
    HTML의 태그·스크립트를 걷어내고 사람이 읽을 글자만 뽑아, AI에게 줄 재료를 만든다."""
    # 일부 사이트는 '진짜 브라우저'가 아니면 막는다 → User-Agent로 브라우저인 척.
    # timeout: 10초 넘게 응답 없으면 포기(무한 대기 방지).
    headers = {"User-Agent": "Mozilla/5.0"}
    response = requests.get(url, headers=headers, timeout=10)
    response.raise_for_status()   # 404 등 접속 실패면 여기서 에러.

    soup = BeautifulSoup(response.text, "html.parser")
    # 읽을 필요 없는 태그(script=코드, style=디자인)를 통째로 제거.
    for tag in soup(["script", "style"]):
        tag.decompose()

    text = soup.get_text(separator="\n", strip=True)
    # 너무 길면 앞 3000자만 (AI에 통째로 주면 비싸고 느리니 적당히 자른다).
    if len(text) > 3000:
        text = text[:3000] + "\n...(생략)"
    return text


def summarize(text: str) -> dict:
    """본문 텍스트를 받아 제목·요약·핵심포인트·한줄평·태그를 담은 딕셔너리를 돌려준다."""
    # ── AI에게 '구조화된 출력'을 요청하는 프롬프트 ──
    # "JSON으로만, 간결하게" 못 박아야 프로그램이 바로 파싱해 DB에 넣을 수 있다.
    prompt = f"""다음 글을 읽고 아래 형식의 JSON으로만 답해라.
설명이나 마크다운(```) 없이 순수 JSON만 출력해라.
간결하게, 한눈에 훑어보기 좋게 작성해라. 불필요하게 길게 늘이지 마라.

형식:
{{
  "title": "글의 제목 (한 줄, 25자 내외)",
  "summary": "글의 핵심 요약 (2~3문장)",
  "key_points": ["핵심 포인트 (각 한 줄, 정확히 3개)", "...", "..."],
  "comment": "이 글이 어떤 사람에게 왜 볼 만한지 한 줄 평",
  "tags": ["관련", "키워드", "3~5개"]
}}

글:
{text}
"""
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    raw = response.text.strip()
    # 혹시 ```json ... ``` 으로 감싸서 오면 그 표시를 벗겨낸다.
    cleaned = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
    return json.loads(cleaned)   # 문자열 → 파이썬 딕셔너리


def process_url(url: str) -> dict:
    """URL 하나를 받아 → 본문 추출 → AI 요약까지 한 번에.
    이 함수 하나가 'AI 처리'의 대표 창구다. main.py는 이것만 부르면 된다."""
    text = fetch_text(url)   # 1. 웹페이지 본문 가져오기
    data = summarize(text)   # 2. AI로 제목·요약·핵심포인트·한줄평·태그 생성
    return data

def ask_links(question: str, links: list[dict]) -> str:
    """저장된 링크들을 근거로 질문에 답한다.
    links: db.get_links()가 준 링크 목록 (각 링크는 title/summary/tags 등을 가진 딕셔너리).
    이 함수는 저장하지 않고, 이미 있는 링크를 '읽어서' AI에게 넘겨 답만 받는다."""

    # 저장된 게 하나도 없으면 AI 부를 것도 없이 바로 안내.
    if not links:
        return "아직 담아둔 링크가 없어요. 먼저 링크를 담아보세요."

    # ── 링크들을 AI가 읽기 좋은 텍스트로 정리 ──
    # 각 링크의 제목·요약·태그를 한 덩어리로 만든다. 본문 전체는 너무 기니 요약만 쓴다.
    # (id를 붙여두면 AI가 "몇 번 링크"처럼 가리킬 수도 있다)
    context = ""
    for link in links:
        tags = ", ".join(link.get("tags") or [])
        context += f"- 제목: {link['title']}\n"
        context += f"  요약: {link['summary']}\n"
        context += f"  태그: {tags}\n\n"

    # ── 프롬프트 ──
    # 핵심: "아래 목록 안에서만 답하고, 없으면 없다고 해라" — 지어내기 방지.
    # (code-agent/doc-qa에서 한 '근거 기반 답변, 환각 방지'와 같은 원리)
    prompt = f"""너는 사용자의 '읽을거리 보관함'을 도와주는 비서다.
아래는 사용자가 저장해 둔 링크 목록(제목·요약·태그)이다.

규칙:
- 이 목록 안에서만 근거를 찾아 답한다. 목록에 없는 내용은 지어내지 말고
  "그건 담아두지 않으셨어요"라고 답한다.
- 답은 실제 대화하듯 자연스러운 한국어 문장으로 쓴다.
- 관련된 링크가 있으면 그 링크의 '실제 제목'을 따옴표로 인용하며 설명한다.
  (예: '네이버 메인 페이지 구조'라는 링크가 있어요.)
- 양식 표시(<>, 대괄호 등)나 빈 자리표시자를 그대로 출력하지 마라.
- 관련 링크가 여러 개면 간단히 묶어서 안내한다.

[저장된 링크 목록]
{context}
[질문]
{question}
"""

    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    return response.text.strip()

def ask_links_stream(question: str, links: list[dict]):
    """ask_links의 스트리밍 버전.
    답을 통째로 return하지 않고, AI가 만드는 조각(chunk)을 하나씩 내보낸다(yield).
    return이 아니라 yield라서, 이 함수는 '조각을 하나씩 주는 발전기(generator)'가 된다."""

    if not links:
        yield "아직 담아둔 링크가 없어요. 먼저 링크를 담아보세요."
        return

    # (ask_links와 동일하게) 링크들을 텍스트로 정리
    context = ""
    for link in links:
        tags = ", ".join(link.get("tags") or [])
        context += f"- 제목: {link['title']}\n  요약: {link['summary']}\n  태그: {tags}\n\n"

    prompt = f"""너는 사용자의 '읽을거리 보관함'을 도와주는 비서다.
아래는 사용자가 저장해 둔 링크 목록(제목·요약·태그)이다.

규칙:
- 이 목록 안에서만 근거를 찾아 답한다. 목록에 없는 내용은 지어내지 말고
  "그건 담아두지 않으셨어요"라고 답한다.
- 답은 자연스러운 한국어 문장으로 쓴다.
- 관련된 링크가 있으면 그 링크의 실제 제목을 따옴표로 인용하며 설명한다.

[저장된 링크 목록]
{context}
[질문]
{question}
"""

    # ── 핵심: generate_content_stream ──
    # 일반 generate_content는 답을 다 만들고 한 번에 주지만,
    # generate_content_stream은 답을 만드는 대로 조각(chunk)을 계속 내보낸다.
    stream = client.models.generate_content_stream(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    # 조각이 올 때마다 그 텍스트를 yield → 부르는 쪽으로 하나씩 흘려보냄
    for chunk in stream:
        if chunk.text:
            yield chunk.text