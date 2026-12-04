<div align="center">

# 🎙️ AMIP
### Autonomous Meeting Intelligence Platform

**From conversation to action: transcribe, understand, remember and follow through.**

<p>
  <img src="https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python">
  <img src="https://img.shields.io/badge/FastAPI-009688?style=for-the-badge&logo=fastapi&logoColor=white" alt="FastAPI">
  <img src="https://img.shields.io/badge/React_19-20232A?style=for-the-badge&logo=react&logoColor=white" alt="React 19">
  <img src="https://img.shields.io/badge/Vite-646CFF?style=for-the-badge&logo=vite&logoColor=white" alt="Vite">
  <img src="https://img.shields.io/badge/Tailwind_CSS-0F766E?style=for-the-badge&logo=tailwindcss&logoColor=white" alt="Tailwind CSS">
  <img src="https://img.shields.io/badge/SQLite-003B57?style=for-the-badge&logo=sqlite&logoColor=white" alt="SQLite">
  <img src="https://img.shields.io/badge/Gemini-4F46E5?style=for-the-badge&logo=googlegemini&logoColor=white" alt="Gemini">
</p>

[Features](#-features) • [Architecture](#-architecture) • [Getting started](#-getting-started) • [Configuration](#-configuration) • [API](#-api-overview) • [Privacy](#-privacy)

<br>

<img src="docs/screenshots/overview.jpg" alt="AMIP workspace overview" width="100%">

</div>

---

## ✨ At a glance

| 🎧 Capture | 🧠 Understand | 🔍 Remember | ✅ Follow through |
| :---: | :---: | :---: | :---: |
| Uploads and live tab audio | Summaries, tasks, decisions, risks | Cited answers across meetings | Drift tracking, reminders, integrations |

## ✨ Features

### 🎧 Meeting input
- **Upload a recording:** MP3 or WAV in the web app, up to 500 MiB. The API also accepts AAC, FLAC, M4A, MP4, MPEG, MPGA, OGG and WebM. AssemblyAI transcribes it with language detection and speaker labels.
- **Live meeting analysis:** share the meeting's browser tab with audio (optionally adding your microphone). A live transcript with speaker labels appears as people talk. Recording requires a consent checkbox. A WAV backup (up to 150 MB) can be downloaded, and failed processing can be retried.
- **Minutes recipients:** save contacts and select who receives the minutes automatically after processing.

### 🧠 Meeting intelligence
- Executive summary and key topics
- Action items with owner, due date and due time; relative dates such as "tomorrow" are resolved against the processing date
- Decisions marked **Approved**, **Contested** or **Open Question**, with rationale
- Project risks with severity (Low to Critical), mitigation and owner
- A timeline of events (returned by the API; not currently shown in the web app)
- Output validated against Pydantic schemas, with retries for temporary provider errors

<details>
<summary><b>📸 See the meeting intelligence view</b></summary>
<br>
<img src="docs/screenshots/meeting-detail.png" alt="Meeting detail view" width="100%">
</details>

### 🗣️ Speakers and participation
- Speaker names inferred from self-introductions ("my name is …") and name-and-reply exchanges
- Names can be edited and confirmed; matching task and risk owners are updated
- Participation snapshot: word count, filler words ("um", "uh", "like"), estimated length and words per minute

### 🔍 Meeting memory
- Redacted transcripts are split into overlapping chunks and stored in ChromaDB
- Ask questions across all meetings; answers cite the meeting and timestamp
- Citations to excerpts that were not retrieved are rejected
- The API can also restrict a query to one meeting

### ✅ Follow-through
- Edit deadlines, complete and reopen tasks
- **Action drift:** new tasks are compared with earlier open ones using text similarity and owner match. Results are labelled as carried forward, changed, delayed or not mentioned (completed and blocked are also supported), and can be reviewed
- **Risk register:** resolve and reopen risks
- **Reminders:** scheduled email digests of overdue tasks and open risks, at most one per item, recipient and day

### 🔗 Integrations
- **Email:** meeting minutes with summary and action items, delivery report, and unsubscribe handling
- **Google and Outlook Calendar:** OAuth sign-in, upcoming events (30 days), and task deadlines as events that update when the deadline changes. Tokens are stored encrypted
- **GitHub Issues and Jira:** create an issue from a task; later deadline changes are pushed to it

### 🧩 Other
- Spoken recap of the executive summary (Edge TTS)
- Delete a meeting with its transcript, memory index and uploaded recording. External issues and calendar events remain

## 🏗️ Architecture

```mermaid
flowchart LR
    A[Uploaded recording] --> B[AssemblyAI prerecorded API]
    C[Shared tab audio + microphone] --> D[AssemblyAI streaming]
    B --> E[Local redaction]
    D --> E
    E --> F[Gemini structured extraction]
    F --> G[(SQLite)]
    E --> H[(ChromaDB)]
    H --> I[Cited answers via Gemini]
    G --> J[Dashboard and follow-through]
    J --> K[Email, Calendar, GitHub, Jira]
```

| Area | Technology |
| --- | --- |
| Frontend | React 19, Vite, Tailwind CSS |
| Backend | FastAPI, Pydantic, SQLAlchemy, Alembic |
| Storage | SQLite, ChromaDB, local files |
| Speech-to-text | AssemblyAI (`universal-3-pro` for uploads, `u3-rt-pro` for live) |
| LLM | Gemini (`gemini-3.5-flash-lite`) through LiteLLM and Instructor |
| Text-to-speech | Edge TTS |

## 🚀 Getting started

Requirements: Python 3.11 or 3.12, Node.js 20+, an AssemblyAI API key and a Gemini API key. Live capture needs a current Chrome or Edge.

### Backend

```bash
cd backend
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env             # then fill in your keys
python -m uvicorn app.main:app --reload --port 8000
```

The database is created and migrated on startup. API docs: http://127.0.0.1:8000/docs

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173.

## ⚙️ Configuration

Settings live in `backend/.env`.

| Variable | Purpose |
| --- | --- |
| `ASSEMBLYAI_API_KEY` | Required for transcription |
| `GEMINI_API_KEY` | Required for analysis and memory answers |
| `GEMINI_ANALYSIS_API_KEY`, `GEMINI_SEARCH_API_KEY` | Optional separate keys; fall back to `GEMINI_API_KEY` |
| `SMTP_SERVER`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `SMTP_FROM_EMAIL`, `SMTP_USE_TLS` | Email |
| `REMINDERS_ENABLED`, `REMINDERS_INTERVAL_MINUTES`, `REMINDER_TIMEZONE` | Reminders; timezone also applies to deadlines |
| `AMIP_PUBLIC_BASE_URL`, `FRONTEND_BASE_URL` | Unsubscribe links and OAuth redirects |
| `CALENDAR_TOKEN_ENCRYPTION_KEY` | Fernet key for calendar tokens |
| `GOOGLE_CALENDAR_CLIENT_ID`, `GOOGLE_CALENDAR_CLIENT_SECRET` | Google Calendar |
| `MICROSOFT_CALENDAR_CLIENT_ID`, `MICROSOFT_CALENDAR_CLIENT_SECRET`, `MICROSOFT_CALENDAR_TENANT` | Outlook Calendar |
| `GITHUB_TOKEN` | GitHub Issues |
| `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN`, `JIRA_PROJECT_KEY`, `JIRA_ISSUE_TYPE` | Jira |

Generate the encryption key:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

OAuth redirect URI: `<AMIP_PUBLIC_BASE_URL>/api/v1/calendar/{google|microsoft}/callback`

## 🔌 API overview

| Prefix | Purpose |
| --- | --- |
| `/api/v1/audio` | Upload and process recordings |
| `/api/assemblyai` | Streaming token and live transcript processing |
| `/api/v1/meetings` | List, view, delete, speaker names |
| `/api/v1/rag` | Memory queries and spoken recap |
| `/api/v1/follow-through` | Tasks, drift, risks, reminder status |
| `/api/v1/workflows` | Recipients, minutes, unsubscribe, GitHub, Jira |
| `/api/v1/calendar` | OAuth, events, task sync |
| `/health` | Health check |

## 📁 Project structure

```text
backend/app/api/        REST endpoints
backend/app/services/   Audio, analytics, memory, integrations, workflows, voice
backend/app/db/         Database models
backend/migrations/     Alembic migrations
backend/tests/          Unit and integration tests
frontend/src/           React app, components and API client
docs/                   Notes and screenshots
```

Tests: `pip install -r requirements-dev.txt`, then `pytest` from `backend/`.

## 🔒 Privacy

- Audio is sent to AssemblyAI.
- Passwords, API keys, tokens, card numbers and phone numbers are redacted by pattern matching before the transcript is stored, indexed or sent to Gemini. **Names, email addresses and other personal details are not redacted.**
- The summary is sent to Microsoft's speech service when a spoken recap is generated.
- Uploaded recordings are kept on disk under `data/uploads/` until the meeting is deleted.

## ⚠️ Limitations

- No user authentication; intended for local, single-workspace use
- No bot joins meetings; live capture relies on browser tab sharing
- Words per minute and meeting length are estimates based on an assumed 150 words per minute
- Timeline and decision timestamps are model estimates, as the model receives no timing data
- Redaction is regex-based and not exhaustive

## 👥 Team

A four-person major project at The National Institute of Engineering, Mysuru.
