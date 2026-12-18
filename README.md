# AI Meeting Intelligence Platform — Meetwise

A full-stack internship project for uploaded recordings. React + Vite, FastAPI, PostgreSQL (or SQLite for quick local development), faster-whisper, optional pyannote speaker diarization and optional OpenAI-compatible evidence selection.

## Run locally on Windows (VS Code)

### 1. Extract the ZIP
Open the extracted **AI-Meeting-Intelligence** folder in VS Code. Install Python 3.11 or 3.12, Node.js 20+ and FFmpeg (for diarization). Open Terminal > New Terminal.

### 2. Start the backend
In the first terminal (PowerShell):

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
python -m uvicorn app.main:app --reload
```

If activating is blocked by PowerShell policy, use `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` and `.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload` instead. To use SQLite no database setup is needed. API docs: http://localhost:8000/docs.

### 3. Start the frontend
In another terminal at the project root:

```powershell
cd frontend
npm install
npm run dev
```

Open http://localhost:5173. Register an account. Select **Try sample transcript** to explore timestamped segments, decisions, action items, search and PDF export without installing any AI model. The sample is clearly marked as illustrative.

### 4. Set up PostgreSQL (recommended for internship)
If PostgreSQL is already installed on port 5433, use pgAdmin to create database `meeting_intelligence`. Edit `backend/.env`:

```dotenv
DATABASE_URL=postgresql://postgres:YOUR_PASSWORD@localhost:5433/meeting_intelligence
```

Alternatively install Docker Desktop, run `docker compose up -d postgres` at project root, and use `postgresql://postgres:meeting_dev_only@localhost:5433/meeting_intelligence`. Do not use this sample password in production. Restart backend; tables are created automatically. Existing SQLite data does not migrate automatically.

Generate a permanent JWT secret using `python -c "import secrets; print(secrets.token_urlsafe(48))"` and replace JWT_SECRET. Never commit .env. A placeholder uses a temporary secret, so restarting will invalidate sessions.

### 5. Enable actual audio transcription
In the backend terminal's virtual environment:

```powershell
pip install -r requirements-ai.txt
```

These packages are large; the first upload downloads the configured Whisper model. By default model=base and device=cpu. A GPU is optional. Restart backend, then upload an actual recording and wait for processing. Whisper runs locally rather than requiring a paid transcription API.

Speaker diarization is optional: create a Hugging Face account and read/accept the access conditions for `pyannote/speaker-diarization-community-1`; add a valid read token to `HF_TOKEN` in backend .env. Ensure FFmpeg is installed and on PATH. Restart backend. Segments are assigned to the speaker with greatest temporal overlap; overlapping speech can be mislabeled. Without a configured/working diarizer the app reports unknown speakers, not fabricated identities. Diarization labels are anonymous, not verified names.

### 6. Optional LLM extraction
For evidence-selected outputs, set LLM_API_KEY and LLM_MODEL in backend .env with your own provider credentials; the default endpoint is an OpenAI-compatible chat/completions API. Calls can incur cost. Without a key, conservative local rules produce an extractive preview, not a generative summary. With a key, transcript excerpts are sent to the provider, so only enable this with proper permission and privacy review. The application validates exact quotes against segment IDs; classification accuracy still requires human review. Owner/deadline values are only retained when found in the quote, except first-person owners can be linked to an anonymous speaker label. Missing values remain Unspecified.

## Included functionality
- Registration, login, logout, profile; PBKDF2 password hashing and expiring JWT.
- Meeting upload, list, detail, search, date filters, status polling, delete, retry.
- Local recording storage, access-controlled audio retrieval.
- Background task processing (single-process development worker).
- Timestamped transcription, speaker labels, evidence-linked outputs, PDF report.
- Dashboard, responsive React interface, explicit sample meeting.
- Editable source code, database design, test and deployment guidance.

## Testing

```powershell
cd backend
python -m unittest discover -s tests -v
```

Test suite uses temporary SQLite. Includes login/auth isolation, sample meeting, extraction validation, search, PDF export, upload validation, and deletion. Run `npm run build` from frontend to verify the React production build.

## Deployment / scope
This is a local-development project, not already deployed. For staging, provision managed PostgreSQL, persistent private storage, one backend process and a frontend build served over HTTPS. Set FRONTEND_ORIGIN to your frontend origin and VITE_API_URL to the backend HTTPS API endpoint before building. Add a durable queue (Celery/Redis), object storage, migrations, monitoring and rate limits before scaling. Do not run multiple API workers with the current in-process job runner. Restart marks interrupted jobs failed for explicit retry. Local sample processing and backend tests are not a substitute for evaluating real recordings.

## Project structure
- backend/app/main.py — API endpoints, upload, reports
- backend/app/auth.py — password and JWT security
- backend/app/db.py — database access and schema
- backend/app/processing.py — speech and speaker pipeline
- backend/app/intelligence.py — evidence-based extraction
- backend/tests — automated tests
- frontend/src — React UI and styles
- docs — architecture, evaluation, deployment plan and learning checklist

For your existing GitHub repository, review these files and merge changes in a new branch. Do not overwrite your existing work or commit credentials. This is a standalone package because your local GitHub repo was not available here.
## Implementation Status

- React and FastAPI integration completed.
- JWT authentication implemented.
- PostgreSQL database connected and verified.
- Whisper audio transcription implemented.
- Pyannote speaker diarization integrated.
- Ollama Qwen 2.5:3B integrated for evidence extraction.
- Meeting summaries, decisions, action items and risks implemented.
- PDF report export implemented.
- Transcription settings optimized.
- All 3 automated test cases passed.

## Current Limitations

- CPU-based processing can take significant time.
- AI-generated classifications require human review.
- Online deployment and production security hardening are pending.
## Deployment Status

- Frontend successfully deployed on Vercel.
- Temporary backend connected through Cloudflare Tunnel.
- Online registration and dashboard tested successfully.
- Audio upload and transcription verified.
- Meeting summaries and action items generated.
- PDF export tested successfully.
- Permanent backend hosting is pending.
- Online speaker diarization and Ollama integration are pending.

Live Demo:
https://meetwise-deployment.vercel.app

The demo backend requires the local computer and tunnel to remain running.