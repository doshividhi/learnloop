import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { api, type Progress } from '../api'
import StepHeader from '../components/StepHeader'
import VideoSuggestions from '../components/VideoSuggestions'

export default function ProgressPage() {
  const [data, setData] = useState<Progress | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    api.progress().then(setData).catch((e: Error) => setError(e.message))
  }, [])

  return (
    <section>
      <StepHeader
        step={4}
        title="Your progress"
        subtitle="Scores by topic. Study your weakest one, then go around the loop again."
      />
      {error && <p className="error">{error}</p>}
      {!data && !error && <p className="muted">Loading…</p>}

      {data && (
        <>
          {data.weakest_topic ? (
            <div className="card next">
              <div>
                <div className="eyebrow">Focus next on</div>
                <div className="next-title">{data.weakest_topic}</div>
                <p className="muted">It has your lowest quiz average.</p>
              </div>
              <div className="row wrap">
                <Link className="button secondary" to="/tutor">
                  Review with tutor
                </Link>
                <Link className="button" to={`/quiz?topic=${encodeURIComponent(data.weakest_topic)}`}>
                  Quiz me again →
                </Link>
              </div>
            </div>
          ) : (
            <div className="warn">
              No quiz scores yet. <Link to="/quiz">Take your first quiz →</Link>
            </div>
          )}

          {data.weakest_topic && (
            <VideoSuggestions concepts={[data.weakest_topic]} title={`Videos to strengthen ${data.weakest_topic}`} />
          )}

          {data.topics.length === 0 ? (
            <p className="muted">
              Nothing here yet. <Link to="/notes">Start by adding notes →</Link>
            </p>
          ) : (
            <table className="card table">
              <thead>
                <tr>
                  <th>Topic</th>
                  <th>Notes</th>
                  <th>Questions</th>
                  <th>Quizzes</th>
                  <th>Avg score</th>
                </tr>
              </thead>
              <tbody>
                {data.topics.map((t) => (
                  <tr key={t.topic}>
                    <td>{t.topic}</td>
                    <td>{t.notes}</td>
                    <td>{t.questions_asked}</td>
                    <td>{t.quizzes_taken}</td>
                    <td>
                      {t.avg_quiz_score === null ? (
                        <Link className="small" to={`/quiz?topic=${encodeURIComponent(t.topic)}`}>
                          Take a quiz
                        </Link>
                      ) : (
                        <div className="bar">
                          <div
                            className={
                              t.avg_quiz_score < 0.6 ? 'fill low' : t.avg_quiz_score < 0.8 ? 'fill mid' : 'fill'
                            }
                            style={{ width: `${Math.round(t.avg_quiz_score * 100)}%` }}
                          />
                          <span>{Math.round(t.avg_quiz_score * 100)}%</span>
                        </div>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </>
      )}
    </section>
  )
}
