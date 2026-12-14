# BOBA · Personal AI companion

BOBA is a local web companion for students and workers. Switch between Companion, Study, Work and Listen while keeping one conversation. Check in with a mood or revisit a previous chat.

![BOBA chat screen](docs/desktop.png)

## Run on Windows

Install Python 3.11 and Node.js 22 with npm. Double-click **Start BOBA.cmd**. First launch installs dependencies and builds the UI. Keep the terminal open while using [BOBA](http://127.0.0.1:8000). Press Ctrl+C to stop. If installation is interrupted, use the commands below.

Create a local profile with a fictional address such as student@example.com and a unique password. There is no verification email. Sign in again after 24 hours. The scripted demo uses preset responses and requires no model.

For local generation, start Ollama and install one of the supported models with `ollama pull llama3.2`, `ollama pull llama3` or `ollama pull mistral`. Click the refresh icon and choose an installed model. Model loading may take several minutes. If a model fails, BOBA keeps the draft for retry. No cloud fallback runs.

## Manual setup and development

From the repository root in PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r BOBA/requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
Set-Location BOBA
..\.venv\Scripts\python run.py
```

Rebuild after frontend changes. For hot reload, run `npm --prefix frontend run dev` from the root in another terminal and use http://127.0.0.1:5173. The API documentation lives at /docs. Copy .env.example to BOBA/.env only for overrides. Keep Ollama on loopback.

## Verification

From the repository root run:

```powershell
.venv\Scripts\python -m pip install pytest
.venv\Scripts\python -m pytest BOBA -q
.venv\Scripts\python benchmark.py
```

The benchmark sends a fictional SQL study prompt to three local models. One run measured 52.2, 8.0 and 9.7 generated tokens per second for Llama 3.2, Llama 3 and Mistral respectively. End-to-end times including loading were 147, 38 and 20 seconds. These are single observations with a 95-token cap, not a quality ranking.

## Scope and privacy

This Phase 1 prototype builds on Nabil Imran's university project. Codex assisted with the React frontend, local inference, session handling and tests. The original FastAPI data models remain. Chat, mood and history routes use cookie sessions instead of accepting a user ID. The old unauthenticated user router, xAI, voice and automatic profile extraction are inactive. Back up any existing database before testing. Start with a fresh SQLite database.

Chats, moods and profile data are stored locally in BOBA/boba.db without disk encryption. Use fictional data. Keep this prototype on localhost. It is not a medical or emergency service. A phone-sized browser layout is included. Native desktop overlays, cross-device sync and long-term memory are later work.
