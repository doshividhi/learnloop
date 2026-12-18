// Typed client for the LearnLoop API. Every call sends the signed-in
// user's Firebase ID token, which the backend verifies.
import { auth } from './firebase'

const BASE = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

export type ItemKind = 'note' | 'qa' | 'quiz_result'

export interface HistoryItem {
  id: string
  kind: ItemKind
  topic: string
  text: string
  created_at: string
  score: number | null
}

export interface Source {
  id: string
  kind: ItemKind
  topic: string
  snippet: string
  score: number
}

export interface AskResult {
  answer: string
  sources: Source[]
  grounded: boolean
}

export interface ChatTurn {
  id: string
  question: string
  answer: string
  sources: Source[]
  grounded: boolean
  created_at: string
}

export interface Quiz {
  quiz_id: string
  topic: string
  reason: string
  questions: { question: string; options: string[] }[]
}

export interface QuizResult {
  score: number
  correct: number
  total: number
  results: {
    question: string
    your_answer: number
    correct_answer: number
    correct: boolean
    explanation: string
    concept: string
  }[]
  missed_concepts: string[]
}

export interface QuizSummary {
  quiz_id: string
  topic: string
  submitted_at: string
  correct: number
  total: number
  score: number
}

export interface QuizReview {
  quiz_id: string
  topic: string
  submitted_at: string
  questions: { question: string; options: string[] }[]
  result: QuizResult
}

export interface Video {
  video_id: string
  title: string
  channel: string
  thumbnail: string
  url: string
}

// Thrown when the API answers with an error, so callers can react to the status.
export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

export interface TopicStats {
  topic: string
  notes: number
  questions_asked: number
  quizzes_taken: number
  avg_quiz_score: number | null
}

export interface Progress {
  topics: TopicStats[]
  weakest_topic: string | null
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const user = auth.currentUser
  if (!user) throw new Error('Please sign in again.')
  const token = await user.getIdToken()
  const res = await fetch(`${BASE}${path}`, {
    ...init,
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${token}`,
      ...init.headers,
    },
  })
  if (!res.ok) {
    const body = await res.json().catch(() => ({}))
    const detail = typeof body.detail === 'string' ? body.detail : `Request failed (${res.status})`
    throw new ApiError(detail, res.status)
  }
  return res.json() as Promise<T>
}

const post = <T>(path: string, body: unknown) =>
  request<T>(path, { method: 'POST', body: JSON.stringify(body) })

export const api = {
  history: (limit = 50) => request<HistoryItem[]>(`/history?limit=${limit}`),
  addNote: (topic: string, text: string) => post<HistoryItem>('/notes', { topic, text }),
  ask: (question: string, topic?: string) => post<AskResult>('/tutor/ask', { question, topic }),
  tutorChat: () => request<ChatTurn[]>('/tutor/chat'),
  makeQuiz: (topic: string | null, numQuestions: number) =>
    post<Quiz>('/quiz', { topic, num_questions: numQuestions }),
  submitQuiz: (quizId: string, answers: number[]) =>
    post<QuizResult>(`/quiz/${quizId}/submit`, { answers }),
  quizHistory: () => request<QuizSummary[]>('/quizzes'),
  quizReview: (quizId: string) => request<QuizReview>(`/quizzes/${quizId}`),
  retakeQuiz: (quizId: string) => post<Quiz>(`/quizzes/${quizId}/retake`, {}),
  progress: () => request<Progress>('/progress'),
  videos: (concept: string, limit = 3) =>
    request<Video[]>(`/videos?concept=${encodeURIComponent(concept)}&limit=${limit}`),
}
