import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { api, type Quiz, type QuizResult } from '../api'
import StepHeader, { NextStep } from '../components/StepHeader'
import VideoSuggestions from '../components/VideoSuggestions'
import PastQuizzes from '../components/PastQuizzes'

export default function QuizPage() {
  const [params] = useSearchParams()
  const [topic, setTopic] = useState(params.get('topic') ?? '')
  const [topics, setTopics] = useState<string[]>([])
  const [count, setCount] = useState(5)
  const [quiz, setQuiz] = useState<Quiz | null>(null)
  const [answers, setAnswers] = useState<(number | null)[]>([])
  const [result, setResult] = useState<QuizResult | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  // True when looking back at an old quiz rather than taking a new one.
  const [reviewing, setReviewing] = useState(false)

  useEffect(() => {
    api
      .progress()
      .then((p) => setTopics(p.topics.map((t) => t.topic)))
      .catch(() => {})
  }, [])

  function backToStart() {
    setQuiz(null)
    setResult(null)
    setAnswers([])
    setReviewing(false)
    setError('')
  }

  async function openReview(quizId: string) {
    setBusy(true)
    setError('')
    try {
      const r = await api.quizReview(quizId)
      setQuiz({
        quiz_id: r.quiz_id,
        topic: r.topic,
        reason: `Taken ${new Date(r.submitted_at).toLocaleString()}`,
        questions: r.questions,
      })
      setAnswers(r.result.results.map((x) => x.your_answer))
      setResult(r.result)
      setReviewing(true)
      window.scrollTo({ top: 0, behavior: 'smooth' })
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not open that quiz.')
    } finally {
      setBusy(false)
    }
  }

  async function generate() {
    setReviewing(false)
    setBusy(true)
    setError('')
    setResult(null)
    setQuiz(null)
    try {
      const q = await api.makeQuiz(topic || null, count)
      setQuiz(q)
      setAnswers(q.questions.map(() => null))
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not make a quiz.')
    } finally {
      setBusy(false)
    }
  }

  // Start the same quiz again, with the options in a new order.
  async function retake() {
    if (!quiz) return
    setBusy(true)
    setError('')
    try {
      const q = await api.retakeQuiz(quiz.quiz_id)
      setQuiz(q)
      setAnswers(q.questions.map(() => null))
      setResult(null)
      setReviewing(false)
      window.scrollTo({ top: 0, behavior: 'smooth' })
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not restart this quiz.')
    } finally {
      setBusy(false)
    }
  }

  async function submit() {
    if (!quiz) return
    setBusy(true)
    setError('')
    try {
      setResult(await api.submitQuiz(quiz.quiz_id, answers as number[]))
      window.scrollTo({ top: document.body.scrollHeight, behavior: 'smooth' })
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Could not submit.')
    } finally {
      setBusy(false)
    }
  }

  const answered = answers.filter((a) => a !== null).length
  const allAnswered = answers.length > 0 && answered === answers.length

  return (
    <section>
      <StepHeader
        step={3}
        title="Test yourself"
        subtitle="Questions are written from your notes. Anything you get wrong is remembered for next time."
      />

      {!quiz && (
        <div className="card stack">
          <label className="field">
            <span>Topic</span>
            <select value={topic} onChange={(e) => setTopic(e.target.value)} className="wide">
              <option value="">✨ Pick for me (my weakest topic)</option>
              {topics.map((t) => (
                <option key={t} value={t}>
                  {t}
                </option>
              ))}
            </select>
          </label>
          <label className="field">
            <span>Number of questions</span>
            <select value={count} onChange={(e) => setCount(Number(e.target.value))}>
              {[3, 5, 8, 10].map((n) => (
                <option key={n}>{n}</option>
              ))}
            </select>
          </label>
          <div>
            <button onClick={generate} disabled={busy}>
              {busy ? 'Writing your quiz…' : 'Start quiz'}
            </button>
          </div>
        </div>
      )}
      {error && <p className="error">{error}</p>}
      {!quiz && <PastQuizzes onOpen={openReview} />}

      {quiz && (
        <div className="quiz">
          <div className="banner row between">
            <span>
              {reviewing && <span className="review-tag">Review</span>}
              <strong>{quiz.topic}</strong> — {quiz.reason}
            </span>
            {!result && (
              <span className="small">
                {answered}/{quiz.questions.length} answered
              </span>
            )}
          </div>
          {quiz.questions.map((q, qi) => {
            const r = result?.results[qi]
            return (
              <div key={qi} className="card question">
                <p className="q">
                  {qi + 1}. {q.question}
                </p>
                <div className="options">
                  {q.options.map((opt, oi) => {
                    let cls = 'option'
                    if (answers[qi] === oi) cls += ' picked'
                    if (r && oi === r.correct_answer) cls += ' right'
                    if (r && oi === r.your_answer && !r.correct) cls += ' wrong'
                    return (
                      <button
                        key={oi}
                        className={cls}
                        disabled={!!result}
                        onClick={() => setAnswers((a) => a.map((v, i) => (i === qi ? oi : v)))}
                      >
                        {String.fromCharCode(65 + oi)}. {opt}
                      </button>
                    )
                  })}
                </div>
                {r && (
                  <p className="explain">
                    {r.correct ? '✓ Correct. ' : '✗ Not quite. '}
                    {r.explanation}
                  </p>
                )}
              </div>
            )
          })}

          {!result ? (
            <button onClick={submit} disabled={!allAnswered || busy}>
              {busy ? 'Grading…' : allAnswered ? 'Submit answers' : `Answer all ${quiz.questions.length} to submit`}
            </button>
          ) : (
            <>
              <div className="card score">
                You scored <strong>{result.correct}/{result.total}</strong> ({Math.round(result.score * 100)}%).{' '}
                {result.correct < result.total
                  ? 'Your mistakes are saved, so the tutor and your next quiz will focus on them.'
                  : 'Perfect score!'}
              </div>
              <VideoSuggestions concepts={result.missed_concepts} title="Watch to fix what you missed" />
              <div className="row wrap">
                <button onClick={retake} disabled={busy}>
                  {busy ? 'Starting…' : '🔁 Retake this quiz'}
                </button>
                <button className="secondary" onClick={backToStart} disabled={busy}>
                  {reviewing ? '← Back to my quizzes' : 'Another quiz'}
                </button>
                {!reviewing && <NextStep to="/progress" label="Next: See my progress" />}
              </div>
            </>
          )}
        </div>
      )}
    </section>
  )
}
