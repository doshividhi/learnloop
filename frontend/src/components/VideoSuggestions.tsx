import { useEffect, useState } from 'react'
import { api, ApiError, type Video } from '../api'

interface Group {
  concept: string
  videos: Video[]
}

interface Props {
  concepts: string[]
  title: string
}

// Short YouTube explainers for the concepts the learner is struggling with.
// Hides itself completely if the video feature isn't set up on the server.
export default function VideoSuggestions({ concepts, title }: Props) {
  // Max 2 concepts per view: each search uses part of the free daily quota.
  const wanted = concepts.filter(Boolean).slice(0, 2)
  if (wanted.length === 0) return null
  // A new key gives a fresh component (and fresh loading state) when the concepts change.
  return <VideoList key={wanted.join('|')} concepts={wanted} title={title} />
}

function VideoList({ concepts: wanted, title }: Props) {
  const [groups, setGroups] = useState<Group[] | null>(null)
  const [hidden, setHidden] = useState(false)
  const [notice, setNotice] = useState('')
  const key = wanted.join('|')

  useEffect(() => {
    let cancelled = false
    Promise.all(key.split('|').map(async (concept) => ({ concept, videos: await api.videos(concept) })))
      .then((g) => !cancelled && setGroups(g.filter((x) => x.videos.length > 0)))
      .catch((e) => {
        if (cancelled) return
        if (e instanceof ApiError && e.status === 503 && e.message.includes("aren't set up")) setHidden(true)
        else setNotice(e instanceof Error ? e.message : 'Videos are unavailable right now.')
      })
    return () => {
      cancelled = true
    }
  }, [key])

  if (hidden) return null

  return (
    <div className="videos">
      <h2>🎬 {title}</h2>
      {notice && <p className="muted small">{notice}</p>}
      {!groups && !notice && <p className="muted small">Finding short explainer videos…</p>}
      {groups?.length === 0 && <p className="muted small">No videos found for this one.</p>}
      {groups?.map((g) => (
        <div key={g.concept} className="video-group">
          {wanted.length > 1 && <div className="video-concept">{g.concept}</div>}
          <div className="video-grid">
            {g.videos.map((v) => (
              <a key={v.video_id} className="video-card" href={v.url} target="_blank" rel="noopener noreferrer">
                <div className="thumb">
                  <img src={v.thumbnail} alt="" loading="lazy" />
                  <span className="play">▶</span>
                </div>
                <div className="video-title">{v.title}</div>
                <div className="muted small">{v.channel}</div>
              </a>
            ))}
          </div>
        </div>
      ))}
    </div>
  )
}
