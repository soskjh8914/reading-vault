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