# Guidely

Guidely is a small knowledge assistant. You can upload company documents, ask questions about them, and see the documents used to create each answer.

## What You Need

- Python 3.10 or newer
- Node.js and npm

## Run the Project on Windows

Open **two PowerShell terminals** in the project folder. In VS Code, this is the folder that contains `backend`, `frontend`, and `requirements.txt`.

### Terminal 1: Start the Backend

Create the Python environment and install the backend packages. You only need to do this once:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Start the FastAPI server:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --port 8000
```

Keep this terminal open. The backend runs at http://127.0.0.1:8000.

If PowerShell blocks activation, run this once and then activate again:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

### Terminal 2: Start the Frontend

Open a second terminal in the same project folder and run:

```powershell
Set-Location frontend
npm install
npm run dev
```

Open the URL shown in the terminal, usually http://localhost:5173.

## How to Use Guidely

1. Open the **Admin** page.
2. Click **Index sample documents** to load the five example documents.
3. Open the **Search** page and ask a question, such as `How many vacation days can carry over?`.
4. Read the answer and check the source files and snippets underneath it.
5. Return to **Admin** to upload, edit, delete, or re-index `.txt` and `.md` files.

The app works without an API key because it has a local answer fallback. To use OpenRouter for hosted answer generation, copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

Then open `.env` and set your OpenRouter key. Never commit this file or share any API keys.

In `.env`, configure OpenRouter:

```env
OPENROUTER_API_KEY=your_key_here
OPENROUTER_MODEL=openrouter/free
```

The exact free model name and usage limits can change. Check the current model list in your OpenRouter account if this model is unavailable.

Guidely tries OpenRouter first and then uses the local source-based fallback. Both are optional, so the app can still run without a provider key.

## Dataset

The sample dataset is in `backend/data/sample-docs/` and contains five text or Markdown documents:

- `leave-policy.txt`
- `remote-work-faq.txt`
- `expense-guide.md`
- `security-guide.md`
- `support-handbook.txt`

These documents provide the policies, FAQs, and support information used by the example searches.

## Run the Tests

From the project folder, activate the virtual environment and run:

```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest backend/tests -q
```

The test suite covers search, citations, empty questions, document editing and deletion, missing documents, no results, OpenRouter, and the local fallback.

## How It Works

1. A document is converted into text and split into smaller sections.
2. Each section is converted into an embedding and saved in `backend/data/index.json`.
3. A question is converted into an embedding too.
4. The system finds the closest document sections.
5. The configured answer provider creates an answer from the retrieved context, and the API returns the answer together with source file names, sections, snippets, and relevance scores.

Embeddings are cached by document content, so unchanged documents do not need to be embedded again. Successful OpenRouter answers are also cached for repeated questions, and the cache is cleared when documents change.

## Project Folders

```text
backend/                  FastAPI server and search logic
backend/data/sample-docs/ Five example company documents
backend/tests/            Backend tests
frontend/                 React/Vite application
README.md                 This guide
requirements.txt          Python dependencies
```

## Useful Backend URLs

While the backend is running:

- http://127.0.0.1:8000/docs: interactive API documentation
- http://127.0.0.1:8000/health: server health check
- http://127.0.0.1:8000/metrics: query, latency, cache, and failure metrics

## Testing & Metrics

The sample documents were tested again on 2026-09-12 using 10 questions with OpenRouter answer generation and the local embedding fallback. The table records both manual validation results and metrics collected by the backend:

| Check | Target | Result |
| --- | --- | --- |
| Retrieval@3 | At least 80% | 90% (9/10) |
| Answer reference coverage | At least 90% | 90% (9/10); the backend adds a source citation when OpenRouter omits one |
| Source precision | At least 80% | 90% (9/10) |
| Median / p95 latency | Under 3s / 5s | Latest check: 2692.20ms / 5384.15ms. The first OpenRouter request took 5384.15ms; an identical cached request took 0.25ms inside the API and 4.09ms from the client. |
| Repeated-query embedding cache | 100% unchanged cache hits | Passed: repeated questions created 0 new embeddings and produced 2 embedding cache hits; the complete AI answer cache produced 1 answer-cache hit. |
| Failure handling | Clear error responses | Passed: empty query 422, corrupted file 422, and no-results query 404; missing OpenRouter key uses the documented local fallback |
| Sample indexing | Five files without errors | Passed: five files indexed in 67.62ms; repeated runs skip unchanged files |

## API Summary

- `POST /api/documents/upload`: upload and index a `.txt` or `.md` file.
- `GET /api/documents`: list indexed documents.
- `GET /api/documents/{file_name}`: get a document for editing.
- `PUT /api/documents/{file_name}`: edit and re-index a document.
- `DELETE /api/documents/{file_name}`: remove a document.
- `POST /api/documents/reindex-samples`: index the bundled sample documents.
- `POST /api/search`: ask a question and receive an answer with sources.
