// App.tsx — reading-vault 메인 화면
//
// [하는 일]
// 1. URL 입력창 + "담기" 버튼 → 백엔드 POST /links → 링크 저장
// 2. 저장된 링크들을 GET /links 로 불러와 카드로 표시
//    (제목 / 요약 / 핵심 포인트 / 한 줄 평 / 태그)
// 3. 카드의 × 버튼 → DELETE /links/{id} 로 삭제
// 4. 태그를 클릭 → 그 태그가 달린 링크만 보기 (프론트에서 걸러냄)

import { useState, useEffect } from "react";
import "./App.css";

// 백엔드 주소. uvicorn이 이 주소에서 돌고 있어야 한다.
const API = "http://127.0.0.1:8000";

// 링크 한 건의 모양(타입). 백엔드가 돌려주는 JSON과 일치.
type Link = {
  id: number;
  url: string;
  title: string;
  summary: string;
  tags: string[];
  key_points: string[];  // 핵심 포인트 (여러 줄)
  comment: string;       // 한 줄 평
};

export default function App() {
  const [url, setUrl] = useState("");             // 입력창의 현재 값
  const [links, setLinks] = useState<Link[]>([]); // 저장된 링크 목록(전체)
  const [loading, setLoading] = useState(false);  // "담는 중" 상태
  const [error, setError] = useState("");         // 에러 메시지
  const [activeTag, setActiveTag] = useState<string | null>(null); // 필터 중인 태그 (null=전체)

  // 저장된 링크 목록을 백엔드에서 불러온다.
  async function loadLinks() {
    try {
      const res = await fetch(`${API}/links`);
      const data = await res.json();
      setLinks(data);
    } catch {
      setError("서버에 연결할 수 없어요. 백엔드가 켜져 있는지 확인하세요.");
    }
  }

  // 화면이 처음 뜰 때 한 번 목록을 불러온다.
  useEffect(() => {
    loadLinks();
  }, []);

  // "담기" 버튼: URL을 백엔드로 보내 저장.
  async function addLink() {
    const trimmed = url.trim();
    if (!trimmed) return;

    setLoading(true);
    setError("");
    try {
      const res = await fetch(`${API}/links`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url: trimmed }),
      });

      // 409 = 중복. 별도 메시지로 안내하고 여기서 멈춤.
      if (res.status === 409) {
        setError("이미 담긴 링크예요.");
        setLoading(false);   // ← 버튼을 "담기"로 되돌림
        return;
      }
      if (!res.ok) throw new Error();

      setUrl("");        // 입력창 비우기
      await loadLinks();
    } catch {
      setError("담지 못했어요. 주소가 올바른지 확인해 주세요.");
    } finally {
    }
  }

  // 카드의 삭제 버튼: 해당 id를 백엔드에 DELETE 요청.
  async function removeLink(id: number) {
    // 확인받기. "취소"를 누르면 여기서 멈춘다.
    if (!window.confirm("이 링크를 삭제할까요?")) return;
    try {
      const res = await fetch(`${API}/links/${id}`, { method: "DELETE" });
      if (!res.ok) throw new Error();
      await loadLinks(); // 목록 새로고침 → 지운 카드가 사라짐
    } catch {
      setError("삭제하지 못했어요.");
    }
  }

  // ── 화면에 실제로 보여줄 목록 ──
  // activeTag가 있으면 그 태그를 가진 링크만, 없으면 전체.
  const shown = activeTag
      ? links.filter((link) => link.tags?.includes(activeTag))
      : links;

  return (
      <div className="page">
        <header className="masthead">
          <h1 className="wordmark">읽을 서랍</h1>
          <p className="tagline">주소를 넣으면 안에 든 이야기를 정리해 둡니다.</p>
        </header>

        <div className="composer">
          <input
              className="composer-input"
              type="url"
              placeholder="https://…  나중에 읽을 링크를 붙여넣기"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && !loading && addLink()}
          />
          <button className="composer-btn" onClick={addLink} disabled={loading}>
            {loading ? "정리하는 중…" : "담기"}
          </button>
        </div>

        {error && <p className="notice">{error}</p>}

        {/* 태그 필터 중일 때만 보이는 안내 줄 + '전체 보기' 버튼 */}
        {activeTag && (
            <div className="filter-bar">
              <span>🏷️ '{activeTag}' 태그로 보는 중</span>
              <button className="filter-clear" onClick={() => setActiveTag(null)}>
                전체 보기
              </button>
            </div>
        )}

        <main className="shelf">
          {shown.length === 0 && !error ? (
              <p className="empty">
                {activeTag
                    ? `'${activeTag}' 태그가 달린 링크가 없어요.`
                    : "아직 서랍이 비어 있어요. 첫 링크를 담아보세요."}
              </p>
          ) : (
              shown.map((link) => (
                  <article key={link.id} className="card">
                    {/* 제목 + 삭제 버튼 */}
                    <div className="card-head">
                      <a className="card-title" href={link.url} target="_blank" rel="noreferrer">
                        {link.title || link.url}
                      </a>
                      <button className="card-del" onClick={() => removeLink(link.id)} aria-label="삭제">
                        ×
                      </button>
                    </div>

                    {/* 요약 */}
                    {link.summary && <p className="card-summary">{link.summary}</p>}

                    {/* 핵심 포인트 (목록) */}
                    {link.key_points && link.key_points.length > 0 && (
                        <ul className="card-points">
                          {link.key_points.map((p, i) => (
                              <li key={i}>{p}</li>
                          ))}
                        </ul>
                    )}

                    {/* 한 줄 평 */}
                    {link.comment && <p className="card-comment">“{link.comment}”</p>}

                    {/* 태그 (클릭하면 그 태그로 필터) */}
                    {link.tags && link.tags.length > 0 && (
                        <div className="card-tags">
                          {link.tags.map((t) => (
                              <button
                                  key={t}
                                  className={`tag ${activeTag === t ? "tag-on" : ""}`}
                                  onClick={() => setActiveTag(t)}
                              >
                                {t}
                              </button>
                          ))}
                        </div>
                    )}
                  </article>
              ))
          )}
        </main>
      </div>
  );
}
