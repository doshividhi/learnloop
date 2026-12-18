import { useEffect, useRef, useState, type FormEvent, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { api, type Source } from '../api'
import StepHeader, { NextStep } from '../components/StepHeader'

interface Turn {
  question: string
  answer?: string
  sources?: Source[]
  grounded?: boolean
  error?: string
}

const KIND_LABEL = { note: 'Your note', qa: 'Your past question', quiz_result: 'Your quiz result' } as const

// ---------- Answer formatting ----------
// Gemini replies in Markdown (**bold**, `code`, bullet lists). This small renderer
// turns that into real formatting, and turns "[1]" citations into badges.
// It builds React elements (never raw HTML), so model output can't inject markup.

const INLINE = /(\*\*[^*]+\*\*|`[^`]+`|\[\d+\]|\*[^*\s][^*]*\*)/g

function inline(text: string, keyBase: string): ReactNode[] {
  return text.split(INLINE).map((part, i) => {
    const key = `${keyBase}-${i}`
    if (/^\*\*[^*]+\*\*$/.test(part)) return <strong key={key}>{inline(part.slice(2, -2), key)}</strong>
    if (/^`[^`]+`$/.test(part)) return <code key={key} className="inline-code">{part.slice(1, -1)}</code>
    if (/^\[\d+\]$/.test(part)) return <sup key={key} className="cite">{part}</sup>
    if (/^\*[^*\s][^*]*\*$/.test(part)) return <em key={key}>{part.slice(1, -1)}</em>
    return part
  })
}

type Block =
  | { kind: 'p'; lines: string[] }
  | { kind: 'h'; text: string }
  | { kind: 'ul'; items: string[] }
  | { kind: 'ol'; items: string[] }

function toBlocks(text: string): Block[] {
  const blocks: Block[] = []
  for (const raw of text.replace(/\r/g, '').split('\n')) {
    const line = raw.trim()
    const last = blocks[blocks.length - 1]
    const bullet = line.match(/^[*\-•]\s+(.*)$/)
    const numbered = line.match(/^\d+[.)]\s+(.*)$/)
    const heading = line.match(/^#{1,4}\s+(.*)$/)
    if (!line) {
      blocks.push({ kind: 'p', lines: [] }) // blank line ends the current block
    } else if (heading) {
      blocks.push({ kind: 'h', text: heading[1] })
    } else if (bullet) {
      if (last?.kind === 'ul') last.items.push(bullet[1])
      else blocks.push({ kind: 'ul', items: [bullet[1]] })
    } else if (numbered) {
      if (last?.kind === 'ol') last.items.push(numbered[1])
      else blocks.push({ kind: 'ol', items: [numbered[1]] })
    } else if (last?.kind === 'p' && last.lines.length > 0) {
      last.lines.push(line)
    } else {
      blocks.push({ kind: 'p', lines: [line] })
    }
  }
  return blocks.filter((b) => b.kind !== 'p' || b.lines.length > 0)
}

function Answer({ text }: { text: string }) {
  return (
    <div className="answer" style={{ whiteSpace: 'normal' }}>
      {toBlocks(text).map((b, i) => {
        const key = `b${i}`
        if (b.kind === 'h') return <p key={key} style={{ fontWeight: 700, marginTop: '0.75rem' }}>{inline(b.text, key)}</p>
        if (b.kind === 'ul' || b.kind === 'ol') {
          const List = b.kind === 'ul' ? 'ul' : 'ol'
          return (
            <List key={key} style={{ margin: '0.4rem 0', paddingLeft: '1.4rem' }}>
              {b.items.map((item, j) => (
                <li key={j} style={{ margin: '0.2rem 0' }}>{inline(item, `${key}-${j}`)}</li>
              ))}
            </List>
          )
        }
        if (b.kind !== 'p') return null
        return (
          <p key={key} style={{ margin: '0.5rem 0' }}>
            {b.lines.map((line, j) => (
              <span key={j}>
                {j > 0 && <br />}
                {inline(line, `${key}-${j}`)}
              </span>
            ))}
          </p>
        )
      })}
    </div>
  )
}

export default function Tutor() {
  const [turns, setTurns] = useState<Turn[]>([])
  const [question, setQuestion] = useState('')
  const [busy, setBusy] = useState(false)
  const [topics, setTopics] = useState<string[] | null>(null)
  // False until the saved conversation has loaded, so suggestions don't flash first.
  const [chatLoaded, setChatLoaded] = useState(false)
  const endRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    // Ignore answers that arrive after the page was left (also stops a double load in dev mode).
    let cancelled = false
    api
      .history(100)
      .then((items) => {
        if (!cancelled) setTopics([...new Set(items.filter((i) => i.kind === 'note').map((i) => i.topic))])
      })
      .catch(() => !cancelled && setTopics([]))
    // Bring back the earlier conversation so you can scroll up through it.
    api
      .tutorChat()
      .then((chat) => {
        if (cancelled) return
        setTurns((current) => [
          ...chat.map((c) => ({ question: c.question, answer: c.answer, sources: c.sources, grounded: c.grounded })),
          ...current,
        ])
      })
      .catch(() => {})
      .finally(() => !cancelled && setChatLoaded(true))
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [turns])

  async function send(q: string) {
    q = q.trim()
    if (!q) return
    setQuestion('')
    setBusy(true)
    setTurns((t) => [...t, { question: q }])
    try {
      const res = await api.ask(q)
      setTurns((t) => t.map((turn, i) => (i === t.length - 1 ? { ...turn, ...res } : turn)))
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Something went wrong.'
      setTurns((t) => t.map((turn, i) => (i === t.length - 1 ? { ...turn, error: msg } : turn)))
    } finally {
      setBusy(false)
    }
  }

  function ask(e: FormEvent) {
    e.preventDefault()
    send(question)
  }

  const suggestions = (topics ?? []).slice(0, 3).map((t) => `Explain the key ideas of ${t} in simple words`)
  const lastTopic = [...turns].reverse().find((t) => t.sources?.length)?.sources?.[0].topic

  return (
    <section className="tutor">
      <StepHeader
        step={2}
        title="Ask the tutor"
        subtitle="Answers are built from your notes. Numbers like [1] show which note was used."
      />

      {topics !== null && topics.length === 0 && (
        <div className="warn">
          You haven't added any notes yet, so answers will be generic.{' '}
          <Link to="/notes">Add notes first →</Link>
        </div>
      )}

      <div className="chat">
        {!chatLoaded && <p className="muted center-text">Loading your conversation…</p>}
        {chatLoaded && turns.length === 0 && (
          <div className="empty">
            <p>Try one of these, or type your own question below:</p>
            <div className="chips">
              {(suggestions.length ? suggestions : ['What is gradient descent?', 'What does a LEFT JOIN do?']).map(
                (s) => (
                  <button key={s} className="chip" onClick={() => send(s)} disabled={busy}>
                    {s}
                  </button>
                ),
              )}
            </div>
          </div>
        )}
        {turns.map((t, i) => (
          <div key={i} className="turn">
            <div className="bubble user-bubble">{t.question}</div>
            <div className="bubble bot-bubble">
              {t.error && <p className="error">{t.error}</p>}
              {!t.answer && !t.error && <p className="muted">Reading your notes…</p>}
              {t.answer && <Answer text={t.answer} />}
              {t.answer && (
                <div className="sources">
                  {t.grounded ? (
                    <>
                      <span className="muted small">Based on:</span>
                      {t.sources!.map((s, n) => (
                        <div key={s.id} className="source" title={s.snippet}>
                          <span className="cite">[{n + 1}]</span> {KIND_LABEL[s.kind]} · {s.topic}
                        </div>
                      ))}
                    </>
                  ) : (
                    <span className="muted small">No matching notes found, so this is a general answer.</span>
                  )}
                </div>
              )}
            </div>
          </div>
        ))}
        <div ref={endRef} />
      </div>

      {chatLoaded && turns.some((t) => t.answer) && (
        <NextStep
          to={lastTopic ? `/quiz?topic=${encodeURIComponent(lastTopic)}` : '/quiz'}
          label={lastTopic ? `Next: Quiz me on ${lastTopic}` : 'Next: Take a quiz'}
          hint="Think you've got it?"
        />
      )}

      <form className="ask" onSubmit={ask}>
        <input
          placeholder="Ask anything about your notes…"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          disabled={busy}
        />
        <button disabled={busy || !question.trim()}>{busy ? '…' : 'Ask'}</button>
      </form>
    </section>
  )
}
