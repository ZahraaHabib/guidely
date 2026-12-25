import { useEffect, useState } from "react";
import { Database, FileText, Pencil, Save, Trash2, Upload, X } from "lucide-react";
import { api } from "../components/api";

export default function AdminPage() {
  const [documents, setDocuments] = useState([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [uploading, setUploading] = useState(false);
  const [editingFile, setEditingFile] = useState(null);
  const [editingContent, setEditingContent] = useState("");
  const [saving, setSaving] = useState(false);

  const loadDocuments = () => api("/api/documents").then((body) => setDocuments(body.documents)).catch((requestError) => setError(requestError.message));
  useEffect(() => { loadDocuments(); }, []);

  async function upload(event) {
    const file = event.target.files?.[0];
    if (!file) return;
    setUploading(true); setError(""); setNotice("");
    try {
      const form = new FormData();
      form.append("file", file);
      await api("/api/documents/upload", { method: "POST", body: form });
      await loadDocuments();
      setNotice(`${file.name} was indexed.`);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setUploading(false); event.target.value = "";
    }
  }

  async function reindexSamples() {
    setUploading(true); setError(""); setNotice("");
    try {
      const response = await api("/api/documents/reindex-samples", { method: "POST" });
      await loadDocuments();
      const indexed = response.results.filter((result) => !result.skipped).length;
      setNotice(indexed ? `Indexed ${indexed} sample documents.` : "Sample documents are already indexed.");
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setUploading(false);
    }
  }

  async function startEdit(fileName) {
    setError(""); setNotice("");
    try {
      const body = await api(`/api/documents/${encodeURIComponent(fileName)}`);
      setEditingFile(fileName);
      setEditingContent(body.content);
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  async function saveEdit() {
    setSaving(true); setError(""); setNotice("");
    try {
      await api(`/api/documents/${encodeURIComponent(editingFile)}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ content: editingContent }),
      });
      await loadDocuments();
      setNotice(`${editingFile} was re-indexed.`);
      setEditingFile(null);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setSaving(false);
    }
  }

  async function removeDocument(fileName) {
    setError(""); setNotice("");
    try {
      await api(`/api/documents/${encodeURIComponent(fileName)}`, { method: "DELETE" });
      await loadDocuments();
      setNotice(`${fileName} was removed.`);
    } catch (requestError) {
      if (requestError.message.includes("No document named")) {
        await loadDocuments();
        setNotice(`${fileName} was already removed. The document list was refreshed.`);
      } else {
        setError(requestError.message);
      }
    }
  }

  return <div className="admin-page">
    <p className="eyebrow">ADMINISTRATION</p>
    <h1>Manage documents.</h1>
    <p className="admin-intro">Add source material to the knowledge base, edit existing text, then re-index it for search.</p>
    <button className="sample-index" onClick={reindexSamples} disabled={uploading}><Database size={18} /><span>{uploading ? "Indexing samples..." : "Index sample documents"}</span></button>
    <label className="upload"><Upload size={18} /><span>Upload text or Markdown</span><input type="file" accept=".txt,.md,text/plain,text/markdown" onChange={upload} disabled={uploading} /></label>
    {notice && <p className="notice" role="status">{notice}</p>}
    {error && <p className="error" role="alert">{error}</p>}
    <section className="admin-documents">
      <h2>Indexed documents</h2>
      {documents.length ? documents.map((document) => (
        <div className="document" key={document.id}>
          <FileText size={17} />
          <div className="document-info">
            <strong>{document.file_name}</strong>
            <span>{document.chunks} chunk{document.chunks === 1 ? "" : "s"}</span>
            {editingFile === document.file_name && (
              <div className="editor">
                <textarea value={editingContent} onChange={(event) => setEditingContent(event.target.value)} rows={8} />
                <div className="editor-actions">
                  <button onClick={saveEdit} disabled={saving}><Save size={14} /> {saving ? "Saving..." : "Save & re-index"}</button>
                  <button onClick={() => setEditingFile(null)} disabled={saving}><X size={14} /> Cancel</button>
                </div>
              </div>
            )}
          </div>
          <div className="document-actions">
            <button title="Edit document" onClick={() => startEdit(document.file_name)}><Pencil size={15} /></button>
            <button title="Delete document" onClick={() => removeDocument(document.file_name)}><Trash2 size={15} /></button>
          </div>
        </div>
      )) : <p className="empty">No documents indexed yet.</p>}
    </section>
  </div>;
}

