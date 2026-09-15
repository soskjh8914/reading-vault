# stream_probe.py — 스트리밍 디버그
import db
import ai

links = db.get_links()
print(f"📚 링크 {len(links)}개\n")   # 링크가 실제로 있는지 먼저 확인
print("🤖 답변 (스트리밍):\n")

count = 0
for chunk in ai.ask_links_stream("Postgres 관련 뭐 담았어?", links):
    count += 1
    print(f"[조각{count}] {repr(chunk)}")   # 조각을 하나씩, 정확히 보이게 출력

print(f"\n총 {count}개 조각")