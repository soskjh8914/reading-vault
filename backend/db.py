# db.py
#
# [역할] DB(Neon Postgres) 관련 모든 것 — 연결, 테이블 준비, 저장, 조회, 삭제.
# 다른 파일들은 "어떻게 저장되는지" 몰라도 되고, 여기 함수만 부르면 된다.

import os
from dotenv import load_dotenv
import psycopg

load_dotenv()
DATABASE_URL = os.environ.get("DATABASE_URL")
if not DATABASE_URL:
    raise SystemExit("DATABASE_URL이 없습니다. .env를 확인하세요.")


def init_table():
    """links 테이블을 준비한다(없으면 만들고, 필요한 컬럼도 보장).
    서버 시작할 때 한 번 불러서, 테이블이 항상 존재하도록 한다."""
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            # 기본 테이블. id는 자동 증가, url은 필수.
            cur.execute("""
                        CREATE TABLE IF NOT EXISTS links (
                                                             id SERIAL PRIMARY KEY,
                                                             url TEXT NOT NULL,
                                                             title TEXT,
                                                             summary TEXT,
                                                             tags TEXT[]
                        );
                        """)
            # 이미 만들어진 테이블에도 새 칸을 보장한다(없을 때만 추가).
            #   key_points: 핵심 포인트 여러 개 → TEXT[](문자열 배열)
            #   comment:    한 줄 평 → TEXT
            cur.execute("ALTER TABLE links ADD COLUMN IF NOT EXISTS key_points TEXT[];")
            cur.execute("ALTER TABLE links ADD COLUMN IF NOT EXISTS comment TEXT;")
            conn.commit()


def save_link(url: str, title: str, summary: str, tags: list[str],
              key_points: list[str], comment: str) -> int:
    """링크 하나를 저장하고, 새로 생긴 행의 id를 돌려준다."""
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            # RETURNING id: INSERT하면서 방금 만들어진 id를 바로 돌려받는다.
            # 값은 %s 자리표시자로 분리해 넘긴다(SQL 인젝션 방지).
            cur.execute(
                "INSERT INTO links (url, title, summary, tags, key_points, comment) "
                "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id;",
                (url, title, summary, tags, key_points, comment),
            )
            new_id = cur.fetchone()[0]
            conn.commit()
            return new_id


def get_links() -> list[dict]:
    """저장된 모든 링크를 최신순으로 돌려준다. 각 링크는 딕셔너리.
    (API로 내보낼 때 JSON으로 깔끔하게 나가게 하려고 튜플 → 딕셔너리로 변환)"""
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT id, url, title, summary, tags, key_points, comment "
                "FROM links ORDER BY id DESC;"
            )
            rows = cur.fetchall()

    return [
        {
            "id": r[0], "url": r[1], "title": r[2], "summary": r[3],
            "tags": r[4], "key_points": r[5], "comment": r[6],
        }
        for r in rows
    ]


def delete_link(link_id: int) -> bool:
    """id로 링크 하나를 삭제한다. 삭제됐으면 True, 없던 id면 False."""
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            # WHERE id = %s 로 딱 그 id 하나만 지운다. (WHERE 없으면 전부 지워지니 주의!)
            cur.execute("DELETE FROM links WHERE id = %s;", (link_id,))
            # rowcount: 실제로 몇 줄이 지워졌는지. 0이면 그런 id가 없었던 것.
            deleted = cur.rowcount > 0
            conn.commit()
            return deleted

def url_exists(url: str) -> bool:
    """이 url이 이미 저장돼 있으면 True, 없으면 False."""
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            # 그 url을 가진 행이 있는지 센다. COUNT(*) → 개수를 돌려줌.
            cur.execute("SELECT COUNT(*) FROM links WHERE url = %s;", (url,))
            count = cur.fetchone()[0]
            return count > 0   # 1개 이상이면 이미 있는 것

def search_links(keyword: str) -> list[dict]:
    """제목이나 요약에 keyword가 들어간 링크를 최신순으로 찾는다."""
    with psycopg.connect(DATABASE_URL) as conn:
        with conn.cursor() as cur:
            # ILIKE: 대소문자 구분 없는 LIKE (Postgres 기능). "postgres"로 쳐도 "Postgres" 찾음.
            # %s 자리에 %keyword% 를 넣는다. %는 "앞뒤 아무 글자나"라는 와일드카드.
            #   예: '%neon%' → neon이 어디든 들어간 것 다 매칭.
            # title 또는(OR) summary 중 하나라도 매칭되면 찾는다.
            pattern = f"%{keyword}%"
            cur.execute(
                "SELECT id, url, title, summary, tags, key_points, comment "
                "FROM links "
                "WHERE title ILIKE %s OR summary ILIKE %s "
                "ORDER BY id DESC;",
                (pattern, pattern),   # %s가 두 개라 pattern을 두 번 넘김
            )
            rows = cur.fetchall()

    return [
        {
            "id": r[0], "url": r[1], "title": r[2], "summary": r[3],
            "tags": r[4], "key_points": r[5], "comment": r[6],
        }
        for r in rows
    ]