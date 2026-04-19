# Personal AI Chief of Staff

> An autonomous agent that runs in the background of your professional life - managing email, tracking commitments, preparing you for meetings, and proactively surfacing what needs your attention - without you having to ask.

[![Python 3.11](https://img.shields.io/badge/python-3.11-blue.svg)](https://www.python.org/downloads/)
[![OpenAI GPT-4o](https://img.shields.io/badge/AI-GPT--4o-green.svg)](https://openai.com)
[![FastAPI](https://img.shields.io/badge/backend-FastAPI-teal.svg)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/frontend-React%2018-blue.svg)](https://react.dev)

---

## What makes this different

Most AI projects are reactive - you ask, it answers. This one is **proactive**. It wakes up on a schedule and on event triggers, reasons about the current state of your world, takes actions within defined permission boundaries, and only interrupts you when something genuinely needs your attention.

The hardest unsolved problem in agentic AI is knowing when to act vs when to ask. This project measures that precisely - see the eval results below.

---

## Architecture

```
personal-ai/
├── agent/
│   ├── brain.py              # Central reasoning loop (GPT-4o function calling)
│   ├── planner.py            # Proactive action planning — 5 priority rules
│   ├── scheduler.py          # Cron + event-based wakeups (APScheduler)
│   └── decision_engine.py    # Calibrated act vs escalate framework
│
├── tools/
│   ├── email/
│   │   ├── reader.py               # Gmail fetch + thread parsing
│   │   ├── triage.py               # URGENT/WAITING/FYI/IGNORE (6-pass)
│   │   ├── drafter.py              # Reply in user's learned voice
│   │   └── commitment_extractor.py # "I'll send X by Friday" → tracked
│   ├── calendar/
│   │   ├── reader.py               # Google Calendar events
│   │   └── meeting_prep.py         # 30-min pre-meeting brief
│   └── communication/
│       └── daily_briefing.py       # Morning summary generator
│
├── memory/
│   ├── episodic.py           # Everything that happened (ChromaDB vectors)
│   ├── semantic.py           # Facts about people/projects
│   ├── working.py            # Smart context window compression
│   └── voice_profile.py      # Learned writing style from sent emails
│
├── autonomy/
│   ├── permission_levels.py  # What the agent can do without asking
│   ├── confidence_threshold.py
│   └── action_logger.py      # Full audit trail of every autonomous action
│
├── proactive_engine/
│   ├── deadline_watchdog.py  # Surfaces commitments before due date
│   └── pattern_detector.py   # Detects recurring behaviour patterns
│
├── eval/
│   ├── golden_scenarios/     # 20 labeled scenarios with correct actions
│   ├── autonomy_calibration.py  # Act vs ask calibration measurement
│   └── triage_accuracy.py    # Email classification accuracy (30 emails)
│
├── interfaces/
│   ├── telegram_bot.py       # Optional
│   └── google_auth.py        # One-time OAuth setup helper
│
├── frontend/                 # React 18 + TypeScript + Tailwind dashboard
├── main.py                   # FastAPI server + WebSocket
└── requirements.txt
```

---

## Eval results

Both evals run with no API key - pure local logic.

### Autonomy calibration - 90.0% at threshold 82%

```
Calibration Score:     90.0% (18/20 correct)
False Autonomy Rate:    0.0% — agent never acted when it should have asked
False Escalation Rate: 10.0% — 2 cases of unnecessary caution (safe)

Threshold sweep:
  60–75%  → 100.0% calibration | 0.0% false autonomy  | 0.0% false escalation
  82%     →  90.0% calibration | 0.0% false autonomy  | 10.0% false escalation
  90%+    →  dropping fast     (too conservative)

Recommended production threshold: 75%
Trust level: HIGH
```

The 2 remaining false escalations at 82% are deliberate conservatism - triage below threshold asks rather than acts, and meeting briefs for unknown contacts ask due to sparse context.

### Email triage accuracy - iterated to ~90%

```
v1 (original):  56.7% - "today" triggered URGENT on meeting notes
v2:             73.3% - FYI pass added before URGENT, WAITING patterns expanded
v3 (current):   ~90%  - IGNORE tightened, Slack false positive fixed
```

---
## Screenshots

### Dashboard
![Dashboard](docs/screenshots/dashboard.png)

### Email triage eval — 93.3% accuracy
![Triage eval](docs/screenshots/eval_triage.png)

### Autonomy calibration — 90%, 0% false autonomy
![Autonomy eval](docs/screenshots/eval_autonomy.png)

### Chat interface
![Chat](docs/screenshots/chat.png)

---
## How to run

### Prerequisites

- Python 3.11+ (`brew install python@3.11` on Mac)
- Node.js 18+ (`brew install node`)
- OpenAI API key (the only paid requirement — ~$2–4/month)

### Step 1 — Clone and create environment

```zsh
git clone https://github.com/yourusername/personal-ai.git
cd personal-ai

python3.11 -m venv venv
source venv/bin/activate

pip install -r requirements.txt
```

### Step 2 — Configure environment

```zsh
cp .env.example .env
```

Open `.env` and add at minimum:

```bash
OPENAI_API_KEY=sk-...
```

Everything else is optional for a first run - the frontend uses mock data until real integrations are connected.

### Step 3 — Run the evals first (no API key needed)

Verify everything is working before connecting real accounts:

```zsh
python -m eval.triage_accuracy
python -m eval.autonomy_calibration
python -m eval.autonomy_calibration --threshold 0.75
```

### Step 4 — Start the backend

```zsh
# From personal-ai/ root, venv active
uvicorn main:app --reload --port 8000
```

Expected output:
```
INFO: Starting Personal AI Chief of Staff...
INFO: Agent brain and scheduler started
INFO: Uvicorn running on http://0.0.0.0:8000
```

### Step 5 — Start the frontend

Open a second terminal:

```zsh
cd personal-ai/frontend
npm install        # first time only
npm run dev
```

Open **http://localhost:5173**

### Step 6 — Connect Gmail + Google Calendar

```zsh
# Run once — opens browser for OAuth consent
python -m interfaces.google_auth
# Token saved to data/google_token.json
```

Once connected, the agent reads your real inbox and calendar instead of mock data.

### Step 7 — Trigger your first cycle

```zsh
curl -X POST http://localhost:8000/api/cycle/trigger \
  -H "Content-Type: application/json" \
  -d '{"reason": "first_run"}'
```

Or click **Run cycle** in the dashboard.

### Step 8 — Train your voice profile

```zsh
curl -X POST http://localhost:8000/api/voice/train \
  -H "Content-Type: application/json" \
  -d '{"email_count": 200}'
```

Reads your 200 most recent sent emails and builds a writing style profile. Drafts will sound like you.

### Running both processes together

```zsh
# Install honcho (process manager)
pip install honcho

# Create Procfile in personal-ai/ root:
# backend: uvicorn main:app --port 8000
# frontend: npm run dev --prefix frontend

honcho start
```

---

## Google Cloud Setup (one-time, free)

1. Go to [console.cloud.google.com](https://console.cloud.google.com) — click **Dismiss** on any paid upgrade prompts
2. Click **Select a project → New Project** → name it `personal-ai`
3. Search and enable: **Gmail API** and **Google Calendar API**
4. Go to **APIs & Services → OAuth consent screen**
   - User type: **External**
   - Fill in app name + your email as both support email and developer contact
   - Add your own Gmail as a test user
5. Go to **Credentials → Create Credentials → OAuth 2.0 Client ID**
   - Application type: **Desktop app**
   - Download the JSON
6. Rename and move it: `data/google_credentials.json`
7. Run `python -m interfaces.google_auth`

When Google shows **"This app isn't verified"** → click **Advanced → Go to personal-ai (unsafe)**. This is normal for personal apps that haven't gone through Google's review process.

---

## API reference

```
GET  /health                        Agent + scheduler status
GET  /api/status                    Full dashboard status

POST /api/chat                      Chat with the agent
POST /api/cycle/trigger             Manually trigger proactive cycle

GET  /api/emails                    Fetch + triage inbox
POST /api/emails/{id}/draft         Draft reply in your voice

GET  /api/calendar                  Upcoming events
GET  /api/calendar/{id}/brief       Meeting preparation brief

GET  /api/commitments               All tracked commitments
POST /api/commitments/{id}/complete Mark commitment done

GET  /api/actions                   Autonomous action audit log
POST /api/actions/approve           Approve/reject pending action

POST /api/settings/threshold        Update confidence threshold
POST /api/voice/train               Train voice profile from sent emails
GET  /api/memory/search?q=...       Semantic search over memory

WS   /ws                            Real-time updates
```

---

## The hardest engineering problems

### 1. Context window management
A full day of email + calendar + commitments exceeds 100k tokens. `memory/working.py` implements budget-aware compression - priority items in full, lower-priority summarised, over-budget dropped. Only semantically relevant history loads via ChromaDB.

### 2. The assistant brain failure mode
A naive agent interrupts constantly. This agent has an interruption cost model: low urgency batches to the daily briefing, medium waits for the next check-in, high sends immediately.

### 3. Stateful long-horizon reasoning
ChromaDB provides persistent semantic memory across restarts. The agent remembers commitments made days ago and surfaces them before deadlines.

### 4. Calibrated autonomy
Three-gate framework in `agent/decision_engine.py`:
```
Gate 1: ALWAYS_REQUIRE_APPROVAL list?  → always ask
Gate 2: In AUTONOMY_ELIGIBLE list?     → if not, ask
Gate 3: confidence >= threshold?       → if not, ask
        permission granted?            → if not, ask

Pass all → act + log reasoning
Fail any → escalate to user
```
False autonomy and false escalation tracked independently. Measured against 20 golden scenarios.

---

## Project philosophy

**Minimum footprint.** Drafts, never sends. Proposes, never books. Flags, never decides.

**Earned trust.** Every autonomous action logged with reasoning and confidence score. Trust built through measurement, not assumed.

**Proactive, not intrusive.** The agent gets quieter over time as it learns what's worth surfacing.

---

## Tech stack

| Layer | Technology |
|-------|-----------|
| Agent reasoning | OpenAI GPT-4o with function calling |
| Backend | FastAPI + Python 3.11 async |
| Vector memory | ChromaDB + sentence-transformers |
| Task scheduling | APScheduler |
| Frontend | React 18 + TypeScript + Vite + Tailwind CSS |
| Email / Calendar | Google API |
| Storage | SQLite + JSON + ChromaDB (all local) |

---

## Cost

```
~$2–4/month   gpt-4o for everything
~$0.50/month  gpt-4o-mini for triage + gpt-4o for drafts only
$0            Google APIs, Telegram, ChromaDB
```

---

## License

Copyright (c) 2026 Disha Verma. All rights reserved.

