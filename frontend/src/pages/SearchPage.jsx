import { useState } from "react";
import { FileText, LoaderCircle, Search } from "lucide-react";
import { api } from "../components/api";

export default function SearchPage() {
  const [question, setQuestion] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function ask(event) {
    event.preventDefault();
    if (!question.trim()) return setError("Ask a question to search the knowledge base.");
    setLoading(true);
    setError("");
    setResult(null);
    try {
      setResult(await api("/api/search", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question }),
      }));
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }

  return <div className="search-pane">
    <p className="eyebrow">SEARCH KNOWLEDGE</p>
    <h1>Find the answer.<br />Keep the evidence.</h1>
    <form onSubmit={ask}>
      <label htmlFor="question">What do you need to know?</label>
      <div className="query">
        <input id="question" value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="e.g. When should I submit an expense?" />
        <button title="Search knowledge base" disabled={loading}>{loading ? <LoaderCircle className="spin" /> : <Search />}</button>
      </div>
    </form>
    {error && <p className="error" role="alert">{error}</p>}
    {result && <article className="answer"><div className="answer-label">ANSWER <span>{result.used_llm ? "AI-DRAFTED" : "SOURCE-BASED"}</span></div><p>{result.answer}</p><small>{result.latency_ms} ms response time</small></article>}
    {result && <section className="sources"><h2>Sources used</h2>{result.sources.map((source) => <article className="source" key={source.document_id + source.section}><FileText size={18} /><div><strong>{source.file_name}</strong><p>{source.section} · relevance {Math.round(source.score * 100)}%</p><blockquote>{source.snippet}</blockquote></div></article>)}</section>}
  </div>;
}
