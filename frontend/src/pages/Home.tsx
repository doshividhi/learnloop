import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type Progress } from '../api'
import { useAuth } from '../useAuth'
import { SAMPLE_NOTES } from '../sampleNotes'

interface Step {
  n: number
  title: string
  body: string
  to: string
  cta: string
  done: boolean
  stat: string
}

export default function Home() {
  const { user } = useAuth()
  const [progress, setProgress] = useState<Progress | null>(null)
  const [error, setError] = useState('')
  const [loadingSamples, setLoadingSamples] = useState(false)

  const load = () => api.progress().then(setProgress).catch((e: Error) => setError(e.message))
  useEffect(() => {
    load()
  }, [])

  async function addSamples() {
    setLoadingSamples(true)
    setError('')
    try {
      for (const n of SAMPLE_NOTES) await api.addNote(n.topic, n.text)
      await load()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not add sample notes.')
    } finally {
      setLoadingSamples(false)
    }
  }

  const topics = progress?.topics ?? []
  const notes = topics.reduce((s, t) => s + t.notes, 0)
  const questions = topics.reduce((s, t) => s + t.questions_asked, 0)
  const quizzes = topics.reduce((s, t) => s + t.quizzes_taken, 0)
  const firstName = (user?.displayName ?? user?.email ?? '').split(/[ @]/)[0]

  const steps: Step[] = [
    {
      n: 1,
      title: 'Add your notes',
      body: 'Paste notes from class, grouped by topic. This is what the tutor learns from.',
      to: '/notes',
      cta: 'Add notes',
      done: notes > 0,
      stat: `${notes} note${notes === 1 ? '' : 's'}`,
    },
    {
      n: 2,
      title: 'Ask the tutor',
      body: 'Ask anything. Answers use your notes and show which ones they came from.',
      to: '/tutor',
      cta: 'Ask a question',
      done: questions > 0,
      stat: `${questions} question${questions === 1 ? '' : 's'}`,
    },
    {
      n: 3,
      title: 'Take a quiz',
      body: 'Get questions on your weakest topic. Wrong answers are remembered.',
      to: '/quiz',
      cta: 'Start a quiz',
      done: quizzes > 0,
      stat: `${quizzes} quiz${quizzes === 1 ? '' : 'zes'}`,
    },
    {
      n: 4,
      title: 'Check your progress',
      body: 'See scores by topic and what to study next. Then loop back to step 2.',
      to: '/progress',
      cta: 'View progress',
      done: quizzes > 0,
      stat: progress?.weakest_topic ? `Focus: ${progress.weakest_topic}` : 'After your first quiz',
    },
  ]
  const allDone = steps.every((s) => s.done)
  const weakest = progress?.weakest_topic
  // Once every step is done, point the user back into the loop at their weakest topic.
  const next: Step =
    steps.find((s) => !s.done) ??
    (weakest
      ? {
          ...steps[2],
          title: `Keep going: quiz yourself on ${weakest}`,
          body: `${weakest} is your lowest-scoring topic. Another round will lock it in.`,
          to: `/quiz?topic=${encodeURIComponent(weakest)}`,
          cta: `Quiz me on ${weakest}`,
        }
      : steps[1])

  return (
    <section>
      <h1>{firstName ? `Hi ${firstName} 👋` : 'Welcome'}</h1>
      <p className="muted">LearnLoop is a study tutor that learns from your own notes and your quiz mistakes.</p>

      {error && <p className="error">{error}</p>}

      <div className="card next">
        <div>
          <div className="eyebrow">Your next step</div>
          <div className="next-title">
            {allDone ? next.title : `Step ${next.n}: ${next.title}`}
          </div>
          <p className="muted">{next.body}</p>
        </div>
        <Link className="button" to={next.to}>
          {next.cta} →
        </Link>
      </div>

      {progress && notes === 0 && (
        <div className="card sample">
          <div>
            <strong>Just exploring?</strong>
            <p className="muted">Load 3 sample notes (Deep Learning, Cybersecurity, SQL) to try the app in seconds.</p>
          </div>
          <button className="secondary" onClick={addSamples} disabled={loadingSamples}>
            {loadingSamples ? 'Adding…' : 'Load sample notes'}
          </button>
        </div>
      )}

      <h2>How it works</h2>
      <div className="steps">
        {steps.map((s) => (
          <Link key={s.n} to={s.to} className={`step ${s.done ? 'done' : ''} ${!allDone && s.n === next.n ? 'current' : ''}`}>
            <div className="step-top">
              <span className="num">{s.done ? '✓' : s.n}</span>
              <span className="muted small">{progress ? s.stat : ''}</span>
            </div>
            <div className="step-title">{s.title}</div>
            <p className="muted small">{s.body}</p>
          </Link>
        ))}
      </div>
      <p className="muted small loop-note">
        ↻ Every question and quiz result is saved, so each loop the tutor knows you a little better.
      </p>
    </section>
  )
}
