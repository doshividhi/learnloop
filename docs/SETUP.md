# Setup, screenshots and demo video

This takes about 30–45 minutes the first time.

## 1. Firebase project (free)

1. Go to https://console.firebase.google.com and create a project (for example `learnloop-vidhi`). Google Analytics isn't needed.
2. **Authentication → Get started → Sign-in method.** Turn on **Google** and **Email/Password**.
3. **Firestore Database → Create database.** Choose production mode and a US region.
   Then open the **Rules** tab, paste in the contents of `firestore.rules`, and click Publish.
4. **Project settings (gear) → General → Your apps → Web (`</>`).** Register an app.
   Copy `apiKey`, `authDomain`, `projectId` and `appId` into `frontend/.env.local`, using `frontend/.env.example` as the template.
5. **Project settings → Service accounts → Generate new private key.** Save the file as
   `backend/service-account.json`. **Never commit it.** `.gitignore` already blocks it.

## 2. Gemini key (free, no card)

1. Go to https://aistudio.google.com/apikey and sign in with your Google account.
2. Click **Create API key**. If it asks for a project, pick the Firebase project you just made.
3. Put it in `backend/.env`:

```
GOOGLE_API_KEY=AIza...
GOOGLE_APPLICATION_CREDENTIALS=./service-account.json
```

The app uses `gemini-3.5-flash-lite` (chat) and `gemini-embedding-001` (embeddings), both on the free tier.
**Don't add a billing account**: without one, you can't be charged. The free tier has per-minute and
per-day request limits. If you ever see a "429" or "quota" error, wait a minute and try again.

Note: on the free tier, Google may use your prompts to improve its products, so don't paste anything private into the app.

## 2b. YouTube key (optional, free): video suggestions

Without this key the app works fine; it just doesn't show videos.

1. Go to https://console.cloud.google.com and pick **learnloop-vidhi** in the project dropdown at the top.
2. Search for **YouTube Data API v3** in the top search bar, open it, and click **Enable**.
3. Go to **APIs & Services → Credentials → + Create credentials → API key**.
4. Click the new key, choose **Restrict key → YouTube Data API v3**, and click **Save**.
5. Add it to `backend/.env` and restart the backend:

```
YOUTUBE_API_KEY=AIza...
```

The free quota is about 100 video searches a day. Results are cached for a day, so repeat views cost nothing.

## 3. Run it

```bash
cd backend && source .venv/bin/activate && uvicorn app.main:app --reload
cd frontend && npm run dev
```

Open http://localhost:5173, sign in with Google, and you're in.

If you see "Invalid sign-in token", check that the backend's service-account JSON comes from the **same** Firebase project as the frontend config.

## 4. Seed real study data (makes the demo convincing)

Use your actual course material, for example IS 675 Deep Learning and IS 665 Cybersecurity Analytics:

1. **Notes page.** Add 4–6 notes across 2–3 topics (paste from your class notes).
2. **Tutor.** Ask 3–4 questions that your notes cover. Check that the answers cite `[1]`, `[2]`.
3. **Quiz.** Take a quiz on one topic and get a couple wrong on purpose.
4. **Quiz again with the topic blank.** It should pick your weakest topic and say why.
5. **Tutor.** Ask "What did I get wrong on <topic>?" It should use your quiz result.
6. **Progress.** Your weakest topic is highlighted.

## 5. Screenshots

Take them at a browser width of about 1280px. Save into `docs/screenshots/` with exactly these names, because the README links to them:

- `tutor.png`: an answer with citations and the sources list visible
- `quiz.png`: a graded quiz showing green and red answers and explanations
- `progress.png`: the topic table with score bars

Mac: `Cmd+Shift+4`, then drag. Windows: `Win+Shift+S`.

## 6. Demo video + GIF

**Record (60–90 seconds).** Follow step 4 in one take: save a note → ask the tutor → show citations → quiz → progress.
- Mac: `Cmd+Shift+5` → Record Selected Portion
- Windows: `Win+Alt+R` (Xbox Game Bar), or the Snipping Tool's video mode

**Make the README GIF** from the recording:

```bash
ffmpeg -i demo.mov -vf "fps=12,scale=900:-1:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse" docs/demo.gif
```

(Or upload to https://ezgif.com/video-to-gif.) Keep the GIF under ~10 MB so GitHub shows it.

Also upload the full MP4 with voice-over as an unlisted YouTube video or a LinkedIn post, and link it at the top of the README. A 60-second walkthrough where you explain *why* you built it this way is great interview prep too.

## 7. Push to GitHub

1. Create a **new** public repo named `learnloop` (no README; this project already has one).
2. From the project folder:

```bash
git init -b main
git add .
git status        # make sure .env, .env.local and service-account.json are NOT listed
git commit -m "LearnLoop: RAG tutor with adaptive quizzes"
git remote add origin https://github.com/doshividhi/learnloop.git
git push -u origin main
```

3. Open the **Actions** tab and confirm CI is green. The badge at the top of the README will turn green too.
4. Delete the old `AI-based-Education-System` repo: Settings → scroll to the bottom → Delete this repository.
5. Pin `learnloop` on your profile: Profile → Customize your pins.
6. On the repo page, click ⚙ next to About. Add a one-line description and topics:
   `rag`, `langchain`, `gemini`, `fastapi`, `react`, `typescript`, `firebase`.
