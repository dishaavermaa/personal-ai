"""
FastAPI server — the backbone of the Chief of Staff agent.
Exposes REST API for the frontend + handles webhooks from Gmail/Telegram.
"""

import asyncio
import os
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Optional

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, BackgroundTasks, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from loguru import logger

load_dotenv()

# ── Config from env ────────────────────────────────────────────────────────────
CONFIG = {
    "openai_api_key": os.getenv("OPENAI_API_KEY", ""),
    "google_client_id": os.getenv("GOOGLE_CLIENT_ID", ""),
    "google_client_secret": os.getenv("GOOGLE_CLIENT_SECRET", ""),
    "telegram_bot_token": os.getenv("TELEGRAM_BOT_TOKEN", ""),
    "telegram_chat_id": os.getenv("TELEGRAM_CHAT_ID", ""),
    "chroma_persist_dir": os.getenv("CHROMA_PERSIST_DIR", "./data/chroma"),
    "timezone": os.getenv("AGENT_TIMEZONE", "Asia/Kolkata"),
    "agent_wake_hour": int(os.getenv("AGENT_WAKE_HOUR", "7")),
    "confidence_threshold": float(os.getenv("AUTONOMY_CONFIDENCE_THRESHOLD", "0.82")),
    "user_name": os.getenv("USER_NAME", "User"),
    "voice_profile_path": "./data/voice_profile",
}
# Load Google OAuth token if it exists
import json as _json
_token_path = "./data/google_token.json"
if os.path.exists(_token_path):
    with open(_token_path) as _f:
        CONFIG["google_credentials"] = _json.load(_f)

# ── Lazy imports to avoid startup failures if deps missing ────────────────────
brain = None
scheduler = None
active_websockets: list[WebSocket] = []


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown logic."""
    global brain, scheduler
    logger.info("Starting Personal AI Chief of Staff...")

    try:
        from agent.brain import AgentBrain
        from agent.scheduler import AgentScheduler
        
        brain = AgentBrain(CONFIG)
        scheduler = AgentScheduler(brain, CONFIG)
        scheduler.start()
        logger.info("Agent brain and scheduler started")
    except Exception as e:
        logger.error(f"Failed to start agent: {e}")
        logger.warning("Running in degraded mode — API available but agent offline")

    yield

    if scheduler:
        scheduler.stop()
    logger.info("Chief of Staff shutting down")


app = FastAPI(
    title="Personal AI Chief of Staff",
    description="Autonomous agent that manages your professional life",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000", os.getenv("FRONTEND_URL", "*")],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ── Pydantic models ────────────────────────────────────────────────────────────

class ChatMessage(BaseModel):
    message: str
    context: Optional[dict] = None

class TriggerCycleRequest(BaseModel):
    reason: str = "manual"

class ApprovalRequest(BaseModel):
    action_id: str
    approved: bool

class UpdateThresholdRequest(BaseModel):
    threshold: float

class TrainVoiceRequest(BaseModel):
    email_count: int = 100


# ── Health & Status ────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    return {
        "status": "ok",
        "agent_online": brain is not None,
        "scheduler_running": scheduler is not None and scheduler.scheduler.running,
        "timestamp": datetime.now().isoformat()
    }

@app.get("/api/status")
async def get_status():
    """Dashboard status endpoint."""
    if not brain:
        return {"status": "offline", "error": "Agent not initialized"}
    
    try:
        commitment_stats = await brain.deadline_watchdog.get_stats()
        recent_actions = await brain.action_logger.get_recent(10)
        voice_profile = await brain.email_drafter.voice_profile.get_profile()
        
        return {
            "status": "online",
            "timestamp": datetime.now().isoformat(),
            "commitments": commitment_stats,
            "recent_actions": recent_actions,
            "voice_profile": {
                "trained_on": voice_profile.get("trained_on", 0),
                "formality": voice_profile.get("formality", "unknown"),
                "last_updated": voice_profile.get("last_updated", "never")
            },
            "confidence_threshold": CONFIG["confidence_threshold"],
            "next_scheduled_check": scheduler.scheduler.get_jobs()[0].next_run_time.isoformat() 
                if scheduler and scheduler.scheduler.get_jobs() else None
        }
    except Exception as e:
        logger.error(f"Status endpoint failed: {e}")
        return {"status": "degraded", "error": str(e)}


# ── Agent interaction ──────────────────────────────────────────────────────────

@app.post("/api/chat")
async def chat(msg: ChatMessage):
    """Send a message to the agent and get a response."""
    if not brain:
        raise HTTPException(503, "Agent not initialized")
    
    try:
        response = await brain.handle_user_message(msg.message, msg.context)
        return {"response": response, "timestamp": datetime.now().isoformat()}
    except Exception as e:
        logger.error(f"Chat failed: {e}")
        raise HTTPException(500, str(e))

@app.post("/api/cycle/trigger")
async def trigger_cycle(req: TriggerCycleRequest, background_tasks: BackgroundTasks):
    """Manually trigger a proactive reasoning cycle."""
    if not brain:
        raise HTTPException(503, "Agent not initialized")
    
    background_tasks.add_task(_run_cycle_and_notify, req.reason)
    return {"status": "cycle_triggered", "reason": req.reason}

async def _run_cycle_and_notify(reason: str):
    try:
        results = await brain.run_proactive_cycle()
        await _broadcast_ws({"type": "cycle_complete", "results": results})
    except Exception as e:
        logger.error(f"Background cycle failed: {e}")
        await _broadcast_ws({"type": "cycle_error", "error": str(e)})


# ── Email endpoints ────────────────────────────────────────────────────────────

@app.get("/api/emails")
async def get_emails(max_results: int = 20, since_hours: Optional[int] = None):
    """Fetch and triage recent emails."""
    if not brain:
        raise HTTPException(503, "Agent not initialized")
    
    emails = await brain.email_reader.fetch(max_results=max_results, since_hours=since_hours)
    
    # Triage each email
    for email in emails:
        triage = await brain.email_triager.triage(
            email_id=email["id"],
            subject=email["subject"],
            body=email["body"],
            sender=email["from"]
        )
        email["triage"] = triage
    
    return {"emails": emails, "count": len(emails)}

@app.post("/api/emails/{email_id}/draft")
async def draft_reply(email_id: str, intent: str, tone: str = "casual"):
    """Draft a reply to an email in the user's voice."""
    if not brain:
        raise HTTPException(503, "Agent not initialized")
    
    # Fetch the email first
    emails = await brain.email_reader.fetch(max_results=50)
    original = next((e for e in emails if e["id"] == email_id), None)
    
    draft = await brain.email_drafter.draft(
        email_id=email_id,
        intent=intent,
        tone=tone,
        original_email=original
    )
    return draft


# ── Calendar endpoints ─────────────────────────────────────────────────────────

@app.get("/api/calendar")
async def get_calendar(days_ahead: int = 7):
    """Get upcoming calendar events."""
    if not brain:
        raise HTTPException(503, "Agent not initialized")
    
    events = await brain.calendar_reader.get_events(days_ahead=days_ahead)
    return {"events": events, "count": len(events)}

@app.get("/api/calendar/{event_id}/brief")
async def get_meeting_brief(event_id: str):
    """Get meeting preparation brief."""
    if not brain:
        raise HTTPException(503, "Agent not initialized")
    
    brief = await brain.meeting_prep.prepare(event_id=event_id)
    return brief


# ── Commitments endpoints ──────────────────────────────────────────────────────

@app.get("/api/commitments")
async def get_commitments(overdue_only: bool = False, due_within_hours: Optional[int] = None):
    """Get tracked commitments."""
    if not brain:
        raise HTTPException(503, "Agent not initialized")
    
    commitments = await brain.deadline_watchdog.get_pending(
        overdue_only=overdue_only,
        due_within_hours=due_within_hours
    )
    stats = await brain.deadline_watchdog.get_stats()
    return {"commitments": commitments, "stats": stats}

@app.post("/api/commitments/{commitment_id}/complete")
async def mark_commitment_complete(commitment_id: str):
    """Mark a commitment as done."""
    if not brain:
        raise HTTPException(503, "Agent not initialized")
    
    success = await brain.deadline_watchdog.mark_complete(commitment_id)
    if not success:
        raise HTTPException(404, "Commitment not found")
    return {"status": "completed"}


# ── Action log & approvals ─────────────────────────────────────────────────────

@app.get("/api/actions")
async def get_actions(limit: int = 50):
    """Get recent autonomous actions."""
    if not brain:
        raise HTTPException(503, "Agent not initialized")
    
    actions = await brain.action_logger.get_recent(limit)
    return {"actions": actions}

@app.post("/api/actions/approve")
async def approve_action(req: ApprovalRequest):
    """Approve or reject a pending autonomous action."""
    if not brain:
        raise HTTPException(503, "Agent not initialized")
    
    success = await brain.action_logger.resolve_approval(req.action_id, req.approved)
    if not success:
        raise HTTPException(404, "Action not found in pending approvals")
    return {"status": "resolved", "approved": req.approved}


# ── Settings ───────────────────────────────────────────────────────────────────

@app.post("/api/settings/threshold")
async def update_threshold(req: UpdateThresholdRequest):
    """Update the autonomy confidence threshold."""
    if not brain:
        raise HTTPException(503, "Agent not initialized")
    
    if not 0.5 <= req.threshold <= 0.99:
        raise HTTPException(400, "Threshold must be between 0.5 and 0.99")
    
    brain.decision_engine.update_threshold(req.threshold)
    CONFIG["confidence_threshold"] = req.threshold
    return {"threshold": req.threshold, "status": "updated"}

@app.post("/api/voice/train")
async def train_voice_profile(req: TrainVoiceRequest):
    """Train the voice profile from sent emails."""
    if not brain:
        raise HTTPException(503, "Agent not initialized")
    
    sent_emails = await brain.email_reader.fetch(
        max_results=req.email_count,
        label="SENT"
    )
    
    profile = await brain.email_drafter.voice_profile.train(
        sent_emails,
        brain.client
    )
    return {"status": "trained", "profile": profile}


# ── Memory endpoints ───────────────────────────────────────────────────────────

@app.get("/api/memory/search")
async def search_memory(q: str, n: int = 5):
    """Search episodic memory."""
    if not brain:
        raise HTTPException(503, "Agent not initialized")
    
    results = await brain.episodic.search(q, n_results=n)
    return {"results": results, "query": q}


# ── WebSocket for real-time updates ───────────────────────────────────────────

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    active_websockets.append(websocket)
    logger.info(f"WebSocket connected. Total: {len(active_websockets)}")
    
    try:
        while True:
            data = await websocket.receive_text()
            # Echo back for heartbeat
            await websocket.send_json({"type": "pong", "timestamp": datetime.now().isoformat()})
    except WebSocketDisconnect:
        active_websockets.remove(websocket)
        logger.info(f"WebSocket disconnected. Total: {len(active_websockets)}")

async def _broadcast_ws(message: dict):
    """Broadcast a message to all connected WebSocket clients."""
    if not active_websockets:
        return
    
    disconnected = []
    for ws in active_websockets:
        try:
            await ws.send_json(message)
        except Exception:
            disconnected.append(ws)
    
    for ws in disconnected:
        active_websockets.remove(ws)


# ── Gmail webhook ──────────────────────────────────────────────────────────────

@app.post("/webhooks/gmail")
async def gmail_webhook(payload: dict, background_tasks: BackgroundTasks):
    """Handle Gmail push notifications."""
    if scheduler:
        email_data = payload.get("message", {})
        background_tasks.add_task(scheduler.handle_email_webhook, email_data)
    return {"status": "received"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True, log_level="info")