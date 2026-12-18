import { useEffect, useState } from 'react'
import { api, type QuizSummary } from '../api'

// The list of finished quizzes shown under "Start quiz". Click one to review it.
export default function PastQuizzes({ onOpen }: { onOpen: (quizId: string) => void }) {
  const [quizzes, setQuizzes] = useState<QuizSummary[] | null>(null)

  useEffect(() => {
    api
      .quizHistory()
      .then(setQuizzes)
      .catch(() => setQuizzes([]))
  }, [])

  if (!quizzes || quizzes.length === 0) return null

  return (
    <div className="past-quizzes">
      <h2>📚 Your past quizzes</h2>
      <div className="past-list">
        {quizzes.map((q) => {
          const pct = Math.round(q.score * 100)
          const level = pct >= 80 ? 'high' : pct >= 60 ? 'mid' : 'low'
          return (
            <button key={q.quiz_id} className="past-item" onClick={() => onOpen(q.quiz_id)}>
              <span className={`past-score ${level}`}>{pct}%</span>
              <span className="past-main">
                <strong>{q.topic}</strong>
                <span className="muted small">
                  {q.correct}/{q.total} correct · {new Date(q.submitted_at).toLocaleString()}
                </span>
              </span>
              <span className="past-open">Review / Retake →</span>
            </button>
          )
        })}
      </div>
    </div>
  )
}
