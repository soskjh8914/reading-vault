// App.tsx — reading-vault 메인 화면
//
// [하는 일]
// 1. URL 담기 (POST /links) — AI가 요약·핵심포인트·태그 생성해 저장
// 2. 목록 보기 (GET /links) — 카드로 표시
// 3. 삭제 (DELETE /links/{id})
// 4. 태그 필터 — 태그 클릭 시 그 태그 링크만
// 5. 챗봇 (POST /ask) — 내 서랍에 물어보면 AI가 저장된 링크 근거로 답

import { useState, useEffect } from "react";
import "./App.css";

// 배포 시엔 빌드할 때 넣은 VITE_API_URL을 쓰고,
// 로컬 개발 시엔 없으니까 기본값(로컬 백엔드)을 쓴다.
const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

type Link = {
  id: number;
  url: string;
  title: string;
  summary: string;
  tags: string[];
  key_points: string[];
  comment: string;
};

export default function App() {
  const [url, setUrl] = useState("");
  const [links, setLinks] = useState<Link[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [activeTag, setActiveTag] = useState<string | null>(null);

  // ── 챗봇 관련 상태 ──
  const [question, setQuestion] = useState("");   // 질문 입력값
  const [answer, setAnswer] = useState("");       // AI 답변
  const [asking, setAsking] = useState(false);    // 답 기다리는 중

  async function loadLinks() {
    try {
      const res = await fetch(`${API}/links`);
      const data = await res.json();
      setLinks(data);
    } catch {
      setError("서버에 연결할 수 없어요. 백엔드가 켜져 있는지 확인하세요.");
    }
  }

  useEffect(() => {
    loadLinks();
  }, []);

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
      if (res.status === 409) {
        setError("이미 담긴 링크예요.");
        return;
      }
      if (!res.ok) throw new Error();
      setUrl("");
      await loadLinks();
    } catch {
      setError("담지 못했어요. 주소가 올바른지 확인해 주세요.");
    } finally {
      setLoading(false);
    }
  }

  async function removeLink(id: number) {
    if (!window.confirm("이 링크를 삭제할까요?")) return;
    try {
      const res = await fetch(`${API}/links/${id}`, { method: "DELETE" });
      if (!res.ok) throw new Error();
      await loadLinks();
    } catch {
      setError("삭제하지 못했어요.");
    }
  }

  // ── 챗봇: 서랍에 물어보기 ──
  async function askDrawer() {
    const q = question.trim();
    if (!q) return;

    setAsking(true);
    setAnswer("");
    try {
      const res = await fetch(`${API}/ask`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: q }),
      });
      if (!res.ok) throw new Error();
      const data = await res.json();
      setAnswer(data.answer);
    } catch {
      setAnswer("답을 가져오지 못했어요. 잠시 후 다시 시도해 주세요.");
    } finally {
      setAsking(false);
    }
  }

  const shown = activeTag
      ? links.filter((link) => link.tags?.includes(activeTag))
      : links;

  return (
      <div className="page">
        <header className="masthead">
          <h1 className="wordmark">읽을 서랍</h1>
          <p className="tagline">주소를 넣으면 안에 든 이야기를 정리해 둡니다.</p>
        </header>

        {/* 링크 담기 */}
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

        {/* ── 챗봇: 서랍에 물어보기 ── */}
        <div className="ask-box">
          <div className="ask-row">
            <input
                className="ask-input"
                type="text"
                placeholder="서랍에 물어보기 — 예: Postgres 관련 뭐 담았지?"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && !asking && askDrawer()}
            />
            <button className="ask-btn" onClick={askDrawer} disabled={asking}>
              {asking ? "찾는 중…" : "물어보기"}
            </button>
          </div>
          {/* 답변이 있으면 표시 */}
          {answer && <div className="ask-answer">{answer}</div>}
        </div>

        {/* 태그 필터 안내 */}
        {activeTag && (
            <div className="filter-bar">
              <span>🏷️ '{activeTag}' 태그로 보는 중</span>
              <button className="filter-clear" onClick={() => setActiveTag(null)}>
                전체 보기
              </button>
            </div>
        )}

        {/* 링크 카드 목록 */}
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
                    <div className="card-head">
                      <a className="card-title" href={link.url} target="_blank" rel="noreferrer">
                        {link.title || link.url}
                      </a>
                      <button className="card-del" onClick={() => removeLink(link.id)} aria-label="삭제">
                        ×
                      </button>
                    </div>

                    {link.summary && <p className="card-summary">{link.summary}</p>}

                    {link.key_points && link.key_points.length > 0 && (
                        <ul className="card-points">
                          {link.key_points.map((p, i) => (
                              <li key={i}>{p}</li>
                          ))}
                        </ul>
                    )}

                    {link.comment && <p className="card-comment">“{link.comment}”</p>}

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
