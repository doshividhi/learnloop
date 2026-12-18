# LearnLoop — an AI tutor that learns from *your* notes

![CI](https://github.com/doshividhi/learnloop/actions/workflows/ci.yml/badge.svg)

Most AI tutors give everyone the same generic answer. LearnLoop remembers what **you** studied. It searches your own notes, your earlier questions and the quiz questions you got wrong, answers with that context, and **cites which of your notes it used**. Then it quizzes you on your weakest topic.

## 🎬 Demo

<p align="center">
  <a href="https://drive.google.com/file/d/1ex-Afcm6j7uPRfEoOGETylAZJ4hmkyoB/view?usp=sharing">
    <img src="docs/demo-thumbnail.png" alt="Watch the LearnLoop demo video" width="820">
  </a>
  <br>
  <sub><a href="https://drive.google.com/file/d/1ex-Afcm6j7uPRfEoOGETylAZJ4hmkyoB/view?usp=sharing">Watch on Google Drive</a> · or <a href="docs/LearnLoop-Demo.mp4">download the MP4</a></sub>
</p>

## 📸 Screenshots

| Home: always shows your next step | Add notes | Tutor answers with citations |
|---|---|---|
| ![Home](docs/screenshots/home.png) | ![Notes](docs/screenshots/notes.png) | ![Tutor](docs/screenshots/tutor.png) |
| **Quiz written from your notes** | **Results, explanations and videos** | **Progress by topic** |
| ![Quiz](docs/screenshots/quiz.png) | ![Results](docs/screenshots/results.png) | ![Progress](docs/screenshots/progress.png) |
| **Past quizzes are saved** | **Retake with shuffled options** | **Sign in (Google or email)** |
| ![History](docs/screenshots/history.png) | ![Retake](docs/screenshots/retake.png) | ![Login](docs/screenshots/login.png) |

---

## What it does

- **Grounded tutor (RAG).** Ask a question, and the answer builds on your own notes and past mistakes, with inline citations like `[1]` that link back to the exact note.
- **Adaptive quizzes.** Leave the topic blank and LearnLoop picks your lowest-scoring topic, writes multiple-choice questions from your material, grades them, and explains each answer.
- **Learning loop.** Every Q&A and every quiz result is saved and embedded, so the next answer and the next quiz know what you got wrong last time.
- **Saved tutor chat.** Your conversation with the tutor is saved, so you can come back and scroll through earlier answers.
- **Quiz history and retakes.** Every finished quiz is saved with your answers. Reopen it to review the explanations, or retake it with the options shuffled.
- **Video suggestions.** After a quiz, LearnLoop finds short YouTube explainers for the exact concepts you missed (YouTube Data API, cached for a day to save quota).
- **Progress view.** Per-topic notes, questions, quizzes and average score, plus a "focus next" pick.
- **Accounts.** Google or email sign-in through Firebase Auth. Each user only ever sees their own data.

## How the RAG works (plain English first)

1. When you save something, it's turned into an **embedding**: a list of numbers that captures its meaning.
2. When you ask a question, the question gets embedded the same way.
3. The backend finds your past items whose meaning is closest (**cosine similarity**) and drops anything below a relevance threshold.
4. Those items go into the prompt with numbers, and the model is told to build on them and cite them.
5. The Q&A itself is saved and embedded too, so the loop keeps getting better.

## Architecture

```mermaid
flowchart LR
    U[React + TypeScript app] -- Firebase ID token --> API[FastAPI backend]
    U -- sign in --> FA[Firebase Auth]
    API -- verify token --> FA
    API -- per-user history + embeddings --> FS[(Firestore)]
    API -- LangChain: prompt → model → parser --> GEM[Google Gemini\nchat + embeddings]
```

| Layer | Tech |
|---|---|
| Frontend | React 19, TypeScript, Vite, React Router, Firebase Auth SDK |
| Backend | Python, FastAPI, LangChain (prompt templates, chains, Pydantic output parsing) |
| AI | Google Gemini `gemini-3.5-flash-lite` (chat), `gemini-embedding-001` (embeddings) |
| Data | Firestore: `users/{uid}/items`, `users/{uid}/quizzes` and `users/{uid}/chats` |
| Videos | YouTube Data API v3 (optional) |
| Quality | pytest (28 tests, run offline with fake LLM + embeddings), Ruff, oxlint, GitHub Actions CI |

## Design decisions

- **The API key never touches the browser.** All LLM calls go through the backend. The browser sends only a Firebase ID token, which the backend verifies on every request.
- **Firestore is locked to clients** (`firestore.rules` denies all direct access). Every read and write goes through the API and is scoped to the verified `uid`.
- **Structured quiz output.** The model must return JSON that matches a Pydantic schema (exactly 4 options, valid answer index). Malformed output returns a clean `502` instead of crashing. Answer keys stay server-side until you submit.
- **Similarity search in the API, not a vector DB.** One learner's history is small (hundreds of items), so NumPy cosine similarity over their recent items is fast and simple. For scale, swap `retrieve()` for Firestore vector search or pgvector. The store is behind an interface, so routes don't change.
- **Testable without keys.** Auth, store, LLM and embeddings are FastAPI dependencies, so tests swap in an in-memory store, a scripted fake model and keyword embeddings.

## Run it locally

You need Python 3.12+, Node 22+, a free Firebase project and a free Gemini API key. Running it costs nothing. Full step-by-step guide: **[docs/SETUP.md](docs/SETUP.md)**.

```bash
# Backend
cd backend
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env          # add GOOGLE_API_KEY + path to Firebase service-account JSON
uvicorn app.main:app --reload # http://localhost:8000/docs

# Frontend (new terminal)
cd frontend
npm install
cp .env.example .env.local    # add your Firebase web config
npm run dev                   # http://localhost:5173
```

## Tests

```bash
cd backend && pytest -q        # 28 tests, no API keys needed
cd frontend && npm run build   # type-check + production build
```

CI runs lint, tests and the type-checked build on every push and pull request.

## API

| Method | Route | What it does |
|---|---|---|
| `POST` | `/notes` | Save and embed a note |
| `GET` | `/history` | Your recent activity |
| `POST` | `/tutor/ask` | Grounded answer + cited sources |
| `GET` | `/tutor/chat` | Your saved tutor conversation |
| `POST` | `/quiz` | Adaptive quiz (weakest topic by default) |
| `POST` | `/quiz/{id}/submit` | Grade, explain, record mistakes |
| `GET` | `/quizzes` | Your finished quizzes |
| `GET` | `/quizzes/{id}` | Review one quiz with your answers |
| `POST` | `/quizzes/{id}/retake` | Retake a quiz with shuffled options |
| `GET` | `/progress` | Per-topic stats and weakest topic |
| `GET` | `/videos?concept=` | YouTube explainers for a concept |

Interactive docs at `/docs` when the backend is running.

## Roadmap

- Upload PDFs and slides as notes (chunking + OCR)
- Streaming answers
- Spaced-repetition scheduling for quiz topics
- Retake only the questions you got wrong

## Author

**Vidhi Hemal Doshi** · MS Information Systems, California State University, Long Beach
[LinkedIn](https://www.linkedin.com/in/vidhi-doshi2003/) · [GitHub](https://github.com/doshividhi)
