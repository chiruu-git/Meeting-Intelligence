# AMIP · Autonomous Meeting Intelligence Platform

**Turn meeting conversations into clear decisions and accountable follow-through.** AMIP is a four-person capstone project combining meeting transcription, structured Gemini analysis, searchable meeting memory, and task workflows in one dashboard.

<p align="center">
  <img src="docs/screenshots/overview.jpg" alt="AMIP workspace overview dashboard" width="100%" />
</p>

<p align="center">
  React and FastAPI monorepo · Cross-platform local development · <a href="https://github.com/ArunKumarR55/Meeting-Intelligence">GitHub repository</a>
</p>

## What AMIP does

- **Transcribes meetings:** Upload a recording or share a browser tab’s audio for AssemblyAI transcription. Speaker labels and editable speaker names help organize who said what.
- **Extracts meeting intelligence:** Gemini produces executive summaries, topics, timelines, action items, decisions, and project risks.
- **Redacts sensitive transcript content:** PII and secret patterns are scrubbed locally before transcript text is sent to Gemini for analysis.
- **Makes meeting history searchable:** ChromaDB stores transcript chunks; semantic search returns answers with meeting and timestamp citations.
- **Tracks follow-through:** Review tasks, owners, deadlines, status, risks, and action-item drift across meetings. Update deadlines, close tasks, and sync dated tasks to connected calendars.
- **Connects team workflows:** Send meeting minutes by email, configure overdue-task and risk reminders, create or update linked issues in GitHub or Jira, and sync action items to Notion. Google and Microsoft calendar connections are supported.
- **Adds voice and participation insights:** Review participation and speech metrics, and generate spoken meeting recaps.

<details>
  <summary><strong>Meeting intelligence view</strong></summary>
  <br />
  <img src="docs/screenshots/meeting-detail.png" alt="AMIP meeting detail with executive summary and spoken recap" width="100%" />
</details>

## How it works

```mermaid
flowchart LR
    A[Uploaded recording] --> B[AssemblyAI prerecorded transcription]
    C[Shared browser-tab audio] --> D[AssemblyAI live transcription]
    B --> E[Local transcript redaction]
    D --> E
    E --> F[Gemini structured analysis]
    F --> G[SQLite meeting records]
    E --> H[ChromaDB meeting memory]
    G --> I[Dashboard and follow-through]
    H --> J[Semantic search and citations]
    I --> K[Calendar, MOM email, GitHub and Jira]
```

Uploaded audio and live tab audio are sent to AssemblyAI for transcription. The resulting transcript is redacted locally before analysis by Gemini. Calendar, email, GitHub, Jira, AssemblyAI, and Gemini are external services; use them according to your institution’s and organization’s data policies.

## Technology

| Area | Technologies |
| --- | --- |
| Frontend | React 19, Vite, Tailwind CSS |
| API and data | FastAPI, SQLAlchemy, SQLite, Alembic |
| Audio transcription | AssemblyAI prerecorded API and Streaming v3 |
| Structured analysis | Gemini 3.5 Flash-Lite through LiteLLM and Instructor, validated with Pydantic |
| Meeting memory | ChromaDB semantic retrieval |
| Integrations | Google Calendar, Outlook Calendar, SMTP email, GitHub Issues, Jira, Notion |
| Spoken recaps | Edge TTS |

## Run locally

Run the backend and frontend in separate terminals. Python 3.11 or 3.12 and Node.js 20 or newer are recommended.

### 1. Configure the backend

```bash
cd backend
python -m venv .venv
```

Activate the virtual environment:

```bash
# macOS / Linux
source .venv/bin/activate

# Windows PowerShell
.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

Copy `backend/.env.example` to `backend/.env` and add the credentials you intend to use. From the repository root, run `cp backend/.env.example backend/.env` on macOS/Linux or `Copy-Item backend/.env.example backend/.env` in PowerShell. Set `ASSEMBLYAI_API_KEY` for audio transcription and `GEMINI_API_KEY` for meeting analysis. Other integrations are optional.

Start the API from the `backend/` directory:

```bash
python -m uvicorn app.main:app --reload --port 8000
```

The interactive API reference is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

### 2. Start the frontend

In another terminal:

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). Vite proxies `/api` requests to the local FastAPI server.

## Configuration guide

Create `backend/.env` from `backend/.env.example`; never commit that file or real credentials.

| Setting | Used for |
| --- | --- |
| `ASSEMBLYAI_API_KEY` | Uploaded audio, live transcription, and temporary browser tokens |
| `GEMINI_API_KEY` | Meeting extraction and cited meeting-memory answers |
| `HF_TOKEN` | Optional access to gated Hugging Face models, if enabled in your setup |
| `SMTP_SERVER`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `SMTP_FROM_EMAIL` | Meeting minutes and reminder email |
| `GOOGLE_CALENDAR_CLIENT_ID`, `GOOGLE_CALENDAR_CLIENT_SECRET` | Google Calendar OAuth and event sync |
| `MICROSOFT_CALENDAR_CLIENT_ID`, `MICROSOFT_CALENDAR_CLIENT_SECRET` | Microsoft Calendar OAuth and event sync |
| `CALENDAR_TOKEN_ENCRYPTION_KEY` | Encrypting saved calendar OAuth tokens; keep it stable |
| `GITHUB_TOKEN` | GitHub issue creation |
| `JIRA_BASE_URL`, `JIRA_EMAIL`, `JIRA_API_TOKEN`, `JIRA_PROJECT_KEY` | Jira issue creation and updates |
| `NOTION_API_KEY`, `NOTION_DATA_SOURCE_ID` | Create and update task pages in a shared Notion database |
| `REMINDERS_ENABLED`, `REMINDERS_INTERVAL_MINUTES`, `REMINDER_TIMEZONE` | Scheduled overdue-task and open-risk reminders |

See [`backend/.env.example`](backend/.env.example) for the complete list and callback URL notes. Calendar OAuth also requires matching redirect URLs in each provider’s developer console. For Notion, create an internal integration, grant it read/insert/update content capabilities, share the target database with it, and set the matching data source ID. Features whose credentials are omitted remain unavailable until configured.

## Repository map

```text
backend/   FastAPI application, services, database models, and migrations
frontend/  React dashboard and API client
data/      Local database, model cache, and generated development artifacts
docs/      Architecture notes, module documentation, and screenshots
```

## Privacy and demo data

Meeting audio is sent to AssemblyAI for transcription. Transcript redaction runs locally before redacted text is sent to Gemini for analysis and memory answers. Calendar, email, GitHub, Jira, and Notion data is sent to the corresponding provider when those integrations are used. Keep credentials in `backend/.env`; use synthetic or approved recordings for demos; never commit recordings, transcripts, API keys, or OAuth tokens.

The screenshots in this README use synthetic example meeting data for demonstration.

## Project status

AMIP is an active academic capstone project. Integration availability depends on local setup and provider credentials. This repository is intended for development and demonstration; review applicable policies before processing real meeting data.

## Team

Built by a four-person project team at **The National Institute of Engineering**. Contributions, bug reports, and project feedback are welcome through GitHub.
