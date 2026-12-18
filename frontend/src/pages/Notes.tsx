import { useEffect, useState, type FormEvent } from 'react'
import { api, type HistoryItem } from '../api'
import StepHeader, { NextStep } from '../components/StepHeader'
import { SAMPLE_NOTES } from '../sampleNotes'

const KIND_LABEL = { note: 'Note', qa: 'Asked tutor', quiz_result: 'Quiz' } as const

export default function Notes() {
  const [items, setItems] = useState<HistoryItem[]>([])
  const [loaded, setLoaded] = useState(false)
  const [topic, setTopic] = useState('')
  const [text, setText] = useState('')
  const [error, setError] = useState('')
  const [saved, setSaved] = useState('')
  const [busy, setBusy] = useState(false)
  const [filter, setFilter] = useState<'note' | 'all'>('note')

  const load = () =>
    api
      .history(100)
      .then(setItems)
      .catch((e: Error) => setError(e.message))
      .finally(() => setLoaded(true))

  useEffect(() => {
    load()
  }, [])

  async function save(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError('')
    setSaved('')
    try {
      const note = await api.addNote(topic.trim(), text.trim())
      setItems((prev) => [note, ...prev])
      setText('')
      setSaved(note.topic)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not save.')
    } finally {
      setBusy(false)
    }
  }

  async function addSamples() {
    setBusy(true)
    setError('')
    try {
      for (const n of SAMPLE_NOTES) await api.addNote(n.topic, n.text)
      await load()
      setSaved('the sample topics')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not add samples.')
    } finally {
      setBusy(false)
    }
  }

  const notes = items.filter((i) => i.kind === 'note')
  const shown = filter === 'all' ? items : notes
  const topics = [...new Set(notes.map((n) => n.topic))]

  return (
    <section>
      <StepHeader
        step={1}
        title="Add your notes"
        subtitle="Paste what you're studying, one topic at a time. The tutor and quizzes are built from these."
      />

      <form className="card stack" onSubmit={save}>
        <label className="field">
          <span>Topic</span>
          <input
            placeholder="e.g. Deep Learning"
            value={topic}
            onChange={(e) => setTopic(e.target.value)}
            list="topics"
            required
            maxLength={80}
          />
          <datalist id="topics">
            {topics.map((t) => (
              <option key={t} value={t} />
            ))}
          </datalist>
        </label>
        <label className="field">
          <span>Notes</span>
          <textarea
            placeholder="Paste or type your notes here…"
            rows={5}
            value={text}
            onChange={(e) => setText(e.target.value)}
            required
            maxLength={5000}
          />
        </label>
        <div className="row">
          <button disabled={busy}>{busy ? 'Saving…' : 'Save note'}</button>
          {loaded && notes.length === 0 && (
            <button type="button" className="secondary" onClick={addSamples} disabled={busy}>
              Or load 3 sample notes
            </button>
          )}
          {error && <span className="error">{error}</span>}
        </div>
      </form>

      {saved && (
        <div className="success">
          ✓ Saved to <strong>{saved}</strong>. Add more, or move on and ask the tutor about it.
        </div>
      )}

      {notes.length > 0 && (
        <NextStep to="/tutor" label="Next: Ask the tutor" hint={`${notes.length} note${notes.length === 1 ? '' : 's'} saved.`} />
      )}

      {items.length > 0 && (
        <>
          <div className="row tabs">
            <button className={filter === 'note' ? 'tab active' : 'tab'} onClick={() => setFilter('note')}>
              My notes ({notes.length})
            </button>
            <button className={filter === 'all' ? 'tab active' : 'tab'} onClick={() => setFilter('all')}>
              All activity ({items.length})
            </button>
          </div>
          <div className="list">
            {shown.map((i) => (
              <article key={i.id} className="card item">
                <div className="row between">
                  <span className={`tag ${i.kind}`}>{KIND_LABEL[i.kind]}</span>
                  <span className="muted small">
                    {i.topic} · {new Date(i.created_at).toLocaleString()}
                  </span>
                </div>
                <p className="pre">{i.text}</p>
              </article>
            ))}
          </div>
        </>
      )}
    </section>
  )
}
