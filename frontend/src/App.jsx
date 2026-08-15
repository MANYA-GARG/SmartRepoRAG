import { useState, useRef, useEffect } from 'react'
import './App.css'

const API_URL = import.meta.env.VITE_API_URL

function Spinner() {
  return <span className="spinner" aria-label="Loading" />
}

function SourceCard({ source, index, onCopy, copiedIndex }) {
  return (
    <details className="source">
      <summary>
        <span className="source-file">📄 {source.file_path}</span>
        <span className="source-meta">
          {source.name}() · lines {source.start_line}–{source.end_line} · similarity {source.similarity}
        </span>
      </summary>
      <div className="source-body">
        <button className="copy-btn" onClick={() => onCopy(source.text, index)}>
          {copiedIndex === index ? 'Copied!' : 'Copy'}
        </button>
        <pre>{source.text}</pre>
      </div>
    </details>
  )
}

function App() {
  const [repoUrl, setRepoUrl] = useState('')
  const [repoId, setRepoId] = useState(null)
  const [repoName, setRepoName] = useState('')
  const [ingesting, setIngesting] = useState(false)
  const [ingestMessage, setIngestMessage] = useState(null)

  // messages holds the FULL conversation, not just the latest exchange.
  // Each entry is either { role: 'user', text } or
  // { role: 'assistant', text, sources }. This is the key structural
  // change from before -- previously we only ever kept the most recent
  // question/answer in state, which threw away everything older the
  // moment a new question was asked. A real chat UI needs the whole
  // history to render as a scrolling conversation.
  const [messages, setMessages] = useState([])
  const [question, setQuestion] = useState('')
  const [asking, setAsking] = useState(false)
  const [copiedIndex, setCopiedIndex] = useState(null)

  // A ref to an empty div at the bottom of the chat -- scrollIntoView()
  // on it is how we auto-scroll to the newest message. Refs are React's
  // way of reaching into the actual DOM element, bypassing normal state.
  const bottomRef = useRef(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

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
        setRepoName(repoUrl.replace('https://github.com/', ''))
        setIngestMessage({ type: 'success', text: `Indexed ${data.num_chunks} code chunks.` })
        setMessages([])  // starting fresh with a newly ingested repo
      } else {
        setIngestMessage({ type: 'error', text: data.detail || 'Ingestion failed.' })
      }
    } catch (err) {
      setIngestMessage({ type: 'error', text: 'Could not reach the backend. Is uvicorn running?' })
    } finally {
      setIngesting(false)
    }
  }

  async function handleAsk() {
    if (!question || !repoId || asking) return

    const userText = question
    setQuestion('')
    // Append the user's message to history immediately, so it shows up
    // in the chat right away rather than waiting for the API response.
    setMessages((prev) => [...prev, { role: 'user', text: userText }])
    setAsking(true)

    try {
      const response = await fetch(`${API_URL}/query`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ repo_id: repoId, question: userText, k: 5 }),
      })
      const data = await response.json()

      if (response.ok) {
        setMessages((prev) => [...prev, { role: 'assistant', text: data.answer, sources: data.sources }])
      } else {
        setMessages((prev) => [...prev, { role: 'assistant', text: data.detail || 'Query failed.', error: true }])
      }
    } catch (err) {
      setMessages((prev) => [...prev, { role: 'assistant', text: 'Could not reach the backend. Is uvicorn running?', error: true }])
    } finally {
      setAsking(false)
    }
  }

  async function handleCopy(text, index) {
    await navigator.clipboard.writeText(text)
    setCopiedIndex(index)
    setTimeout(() => setCopiedIndex(null), 2000)
  }

  return (
    <div className="app">
      <header className="header">
        <h1>CodeQuery</h1>
        <p>Ask natural-language questions about any public GitHub repo, grounded in the actual code.</p>
      </header>

      <section className="panel ingest-panel">
        <div className="input-row">
          <input
            type="text"
            placeholder="https://github.com/psf/requests"
            value={repoUrl}
            onChange={(e) => setRepoUrl(e.target.value)}
          />
          <button onClick={handleIngest} disabled={ingesting}>
            {ingesting ? <><Spinner /> Indexing...</> : 'Ingest repo'}
          </button>
        </div>

        {ingestMessage && (
          <p className={ingestMessage.type === 'success' ? 'message-success' : 'message-error'}>
            {ingestMessage.text}
          </p>
        )}
      </section>

      {repoId && (
        <div className="chat-window">
          <div className="chat-header">
            💬 Chatting with <strong>{repoName}</strong>
          </div>

          <div className="chat-messages">
            {messages.length === 0 && (
              <p className="hint chat-empty">Ask something about this repo to get started.</p>
            )}

            {messages.map((msg, i) =>
              msg.role === 'user' ? (
                <div key={i} className="chat-row user">
                  <div className="bubble user-bubble">
                    <span className="avatar">👤</span>
                    <p>{msg.text}</p>
                  </div>
                </div>
              ) : (
                <div key={i} className="chat-row assistant">
                  <div className={`bubble assistant-bubble ${msg.error ? 'error' : ''}`}>
                    <span className="avatar">🤖</span>
                    <div className="assistant-content">
                      <p>{msg.text}</p>
                      {msg.sources && msg.sources.length > 0 && (
                        <details className="sources-collapse">
                          <summary>Sources ({msg.sources.length})</summary>
                          {msg.sources.map((source, si) => (
                            <SourceCard
                              key={si}
                              source={source}
                              index={`${i}-${si}`}
                              onCopy={handleCopy}
                              copiedIndex={copiedIndex}
                            />
                          ))}
                        </details>
                      )}
                    </div>
                  </div>
                </div>
              )
            )}

            {asking && (
              <div className="chat-row assistant">
                <div className="bubble assistant-bubble">
                  <span className="avatar">🤖</span>
                  <p><Spinner /> Searching code and generating answer...</p>
                </div>
              </div>
            )}

            {/* Empty anchor div -- scrolling this into view is how we
                auto-scroll to the bottom on every new message. */}
            <div ref={bottomRef} />
          </div>

          <div className="chat-input-row">
            <input
              type="text"
              placeholder="Where is authentication handled?"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && handleAsk()}
              disabled={asking}
            />
            <button onClick={handleAsk} disabled={asking || !question}>
              Send
            </button>
          </div>
        </div>
      )}
    </div>
  )
}

export default App