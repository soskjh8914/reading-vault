// App.tsx — reading-vault 메인 화면
//
// [하는 일]
// 1. URL 담기 (POST /links)
// 2. 목록 보기 (GET /links) — 첫 로딩 중엔 스피너 표시
// 3. 삭제 (DELETE /links/{id})
// 4. 태그 필터 — 태그 클릭 시 그 태그 링크만 (프론트에서 거름)
// 5. 검색 (GET /links/search?q=) — 제목·요약에서 DB가 찾음
// 6. 챗봇 (POST /ask) — 저장된 링크 근거로 답

import { useState, useEffect } from "react";
import "./App.css";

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

  // 첫 데이터를 불러오는 중인지. true인 동안엔 "비었어요" 대신 스피너를 보여준다.
  // (데이터를 받아오기 전 순간적으로 "비었어요"가 깜빡이는 것을 막는다)
  const [initialLoading, setInitialLoading] = useState(true);

  // ── 검색 상태 ──
  const [query, setQuery] = useState("");
  const [searching, setSearching] = useState(false);

  // ── 챗봇 상태 ──
  const [question, setQuestion] = useState("");
  const [answer, setAnswer] = useState("");
  const [asking, setAsking] = useState(false);

  // 전체 목록 불러오기
  async function loadLinks() {
    try {
      const res = await fetch(`${API}/links`);
      const data = await res.json();
      setLinks(data);
      setSearching(false);
    } catch {
      setError("서버에 연결할 수 없어요. 백엔드가 켜져 있는지 확인하세요.");
    } finally {
      setInitialLoading(false);   // 성공이든 실패든 첫 로딩은 끝
    }
  }

  useEffect(() => {
    loadLinks();
  }, []);

  // 링크 담기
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

  // 삭제
  async function removeLink(id: number) {
    if (!window.confirm("이 링크를 삭제할까요?")) return;
    try {
      const res = await fetch(`${API}/links/${id}`, { method: "DELETE" });
      if (!res.ok) throw new Error();
      // 검색 중이면 검색 결과를, 아니면 전체를 새로고침
      if (searching && query.trim()) {
        await runSearch();
      } else {
        await loadLinks();
      }
    } catch {
      setError("삭제하지 못했어요.");
    }
  }

  // ── 검색 실행 ──
  async function runSearch() {
    const q = query.trim();
    if (!q) {
      await loadLinks();   // 검색어 비면 전체로
      return;
    }
    try {
      setActiveTag(null);  // 검색하면 태그 필터는 해제
      const res = await fetch(`${API}/links/search?q=${encodeURIComponent(q)}`);
      const data = await res.json();
      setLinks(data);
      setSearching(true);
    } catch {
      setError("검색에 실패했어요.");
    }
  }

  // 챗봇
  async function askDrawer() {
    const q = question.trim();
    if (!q) return;
    setAsking(true);
    setAnswer("");
    try {
      // 스트리밍 엔드포인트 호출
      const res = await fetch(`${API}/ask/stream`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: q }),
      });
      if (!res.ok || !res.body) throw new Error();

      // res.body는 '읽기 스트림'. reader로 조각(chunk)을 하나씩 읽는다.
      const reader = res.body.getReader();
      const decoder = new TextDecoder();   // 받은 바이트를 글자로 변환
      let acc = "";                        // 지금까지 이어붙인 답

      // 스트림이 끝날 때까지 계속 조각을 읽는다.
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;   // 더 이상 조각 없으면 종료

        // 받은 바이트 덩어리를 글자로 변환
        const text = decoder.decode(value, { stream: true });

        // 서버가 "data: 내용\n\n" 형식으로 보냈으니, 그 껍데기를 벗겨 내용만 추출.
        // 한 번에 여러 조각이 올 수 있어 줄 단위로 처리한다.
        for (const line of text.split("\n")) {
          if (line.startsWith("data: ")) {
            acc += line.slice(6);       // "data: " (6글자) 뒤가 실제 내용
            setAnswer(acc);             // 받을 때마다 화면 갱신 → 타자 치듯 보임
          }
        }
      }
    } catch {
      setAnswer("답을 가져오지 못했어요. 잠시 후 다시 시도해 주세요.");
    } finally {
      setAsking(false);
    }
  }

  // 태그 필터 (검색 결과에도 적용)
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

        {/* 검색 */}
        <div className="search-row">
          <input
              className="search-input"
              type="text"
              placeholder="🔍 제목·요약에서 검색"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && runSearch()}
          />
          <button className="search-btn" onClick={runSearch}>검색</button>
          {searching && (
              <button className="search-clear" onClick={() => { setQuery(""); loadLinks(); }}>
                전체
              </button>
          )}
        </div>

        {/* 챗봇 */}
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

        {/* 검색 결과 안내 */}
        {searching && query.trim() && !activeTag && (
            <div className="filter-bar">
              <span>🔍 '{query.trim()}' 검색 결과 {shown.length}개</span>
              <button className="filter-clear" onClick={() => { setQuery(""); loadLinks(); }}>
                전체 보기
              </button>
            </div>
        )}

        {/* 링크 카드 */}
        <main className="shelf">
          {initialLoading ? (
              /* 첫 로딩 중: 스피너 (아직 데이터를 모르니 '비었어요'를 띄우지 않는다) */
              <div className="loading">
                <div className="spinner"></div>
                <p>서랍을 여는 중…</p>
              </div>
          ) : shown.length === 0 && !error ? (
              <p className="empty">
                {searching
                    ? "검색 결과가 없어요."
                    : activeTag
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
