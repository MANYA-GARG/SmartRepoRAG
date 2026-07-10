import { useState } from 'react'
import './App.css'

// Base URL of our FastAPI backend. Kept as one constant at the top so
// if the backend ever runs on a different port/host, there's exactly
// one place to change it -- not scattered across every fetch() call.
const API_URL = 'http://127.0.0.1:8000'

function App() {
  // React state: these values persist across re-renders and trigger a
  // re-render themselves whenever they change (that's what useState does).
  // This is conceptually similar to Streamlit's session_state, but React
  // re-renders only the parts of the UI that actually depend on the
  // changed state, rather than re-running the whole script top to bottom.
  const [repoUrl, setRepoUrl] = useState('')
  const [repoId, setRepoId] = useState(null)
  const [ingesting, setIngesting] = useState(false)
  const [ingestMessage, setIngestMessage] = useState(null)

  const [question, setQuestion] = useState('')
  const [asking, setAsking] = useState(false)
  const [answer, setAnswer] = useState(null)
  const [sources, setSources] = useState([])
  const [queryError, setQueryError] = useState(null)

  async function handleIngest() {
    if (!repoUrl) return

    setIngesting(true)
    setIngestMessage(null)

    try {
      const response = await fetch(`${API_URL}/ingest`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ repo_url: repoUrl }),
      })
      const data = await response.json()

      if (response.ok) {
        setRepoId(data.repo_id)
        setIngestMessage({ type: 'success', text: `Indexed ${data.num_chunks} code chunks.` })
      } else {
        setIngestMessage({ type: 'error', text: data.detail || 'Ingestion failed.' })
      }
    } catch (err) {
      // A fetch() network failure (backend not running, wrong port, etc.)
      // throws instead of returning a normal response -- this catch
      // block is specifically for that case, distinct from the server
      // returning an error status above.
      setIngestMessage({ type: 'error', text: 'Could not reach the backend. Is uvicorn running?' })
    } finally {
      setIngesting(false)
    }
  }

  async function handleAsk() {
    if (!question || !repoId) return

    setAsking(true)
    setAnswer(null)
    setQueryError(null)

    try {
      const response = await fetch(`${API_URL}/query`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ repo_id: repoId, question, k: 5 }),
      })
      const data = await response.json()

      if (response.ok) {
        setAnswer(data.answer)
        setSources(data.sources)
      } else {
        setQueryError(data.detail || 'Query failed.')
      }
    } catch (err) {
      setQueryError('Could not reach the backend. Is uvicorn running?')
    } finally {
      setAsking(false)
    }
  }

  return (
    <div className="app">
      <header className="header">
        <h1>CodeQuery</h1>
        <p>Ask natural-language questions about any public GitHub repo, grounded in the actual code.</p>
      </header>

      <section className="panel">
        <h2>1. Index a repository</h2>
        <div className="input-row">
          <input
            type="text"
            placeholder="https://github.com/psf/requests"
            value={repoUrl}
            onChange={(e) => setRepoUrl(e.target.value)}
          />
          <button onClick={handleIngest} disabled={ingesting}>
            {ingesting ? 'Indexing...' : 'Ingest repo'}
          </button>
        </div>

        {ingestMessage && (
          <p className={ingestMessage.type === 'success' ? 'message-success' : 'message-error'}>
            {ingestMessage.text}
          </p>
        )}

        {repoId && <p className="repo-badge">Active repo: <code>{repoId}</code></p>}
      </section>

      <section className="panel">
        <h2>2. Ask a question</h2>

        {!repoId ? (
          <p className="hint">Index a repo first.</p>
        ) : (
          <>
            <div className="input-row">
              <input
                type="text"
                placeholder="Where is authentication handled?"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleAsk()}
              />
              <button onClick={handleAsk} disabled={asking}>
                {asking ? 'Thinking...' : 'Ask'}
              </button>
            </div>

            {queryError && <p className="message-error">{queryError}</p>}

            {answer && (
              <div className="answer-block">
                <h3>Answer</h3>
                <p>{answer}</p>

                <h3>Sources</h3>
                {sources.map((source, i) => (
                  <details key={i} className="source">
                    <summary>
                      {source.file_path} :: {source.name} (lines {source.start_line}-{source.end_line})
                      {' — similarity '}{source.similarity}
                    </summary>
                    <pre>{source.text}</pre>
                  </details>
                ))}
              </div>
            )}
          </>
        )}
      </section>
    </div>
  )
}

export default App
