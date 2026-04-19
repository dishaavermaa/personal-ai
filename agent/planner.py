"""
Decides WHAT to do next, proactively.
This is NOT reactive - it reasons about the user's world state and generates
a prioritised list of actions without being asked.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional
from enum import Enum
from loguru import logger


class ActionType(str, Enum):
    TRIAGE_EMAIL = "triage_email"
    DRAFT_REPLY = "draft_reply"
    MEETING_PREP = "meeting_prep"
    COMMITMENT_REMINDER = "commitment_reminder"
    CALENDAR_CONFLICT = "calendar_conflict"
    DAILY_BRIEFING = "daily_briefing"
    PATTERN_ALERT = "pattern_alert"
    ANOMALY_ALERT = "anomaly_alert"


@dataclass
class PlannedAction:
    action_type: ActionType
    priority: int          # 1 = highest
    description: str
    context: dict
    deadline: Optional[datetime] = None
    estimated_tokens: int = 500


class Planner:
    """
    Generates a prioritised action plan based on current world state.
    
    Priority rules:
    1. Meeting in < 30 mins → prepare brief
    2. Overdue commitment → surface immediately  
    3. Urgent unread emails > 2 → triage batch
    4. Calendar conflict today → flag
    5. Daily briefing time → generate
    """

    def plan(self, world_state: dict) -> list[PlannedAction]:
        """
        Given the current world state, return ordered list of actions.
        
        world_state keys:
        - emails: list of unread email dicts
        - events: list of upcoming calendar events
        - commitments: list of pending commitments
        - last_briefing: datetime of last daily briefing
        - now: current datetime
        """
        actions = []
        now = world_state.get("now", datetime.now())

        # ── Rule 1: Imminent meeting (T-30 min) ────────────────────────────
        for event in world_state.get("events", []):
            event_time = event.get("start_datetime")
            if event_time and isinstance(event_time, datetime):
                minutes_away = (event_time - now).total_seconds() / 60
                if 15 <= minutes_away <= 45:
                    actions.append(PlannedAction(
                        action_type=ActionType.MEETING_PREP,
                        priority=1,
                        description=f"Meeting in {int(minutes_away)}min: {event.get('title', 'Unknown')}",
                        context={"event": event},
                        deadline=event_time,
                        estimated_tokens=800
                    ))

        # ── Rule 2: Overdue commitments ─────────────────────────────────────
        for commitment in world_state.get("commitments", []):
            due = commitment.get("due_date")
            if due and isinstance(due, datetime) and due < now:
                actions.append(PlannedAction(
                    action_type=ActionType.COMMITMENT_REMINDER,
                    priority=1,
                    description=f"OVERDUE: {commitment.get('description', '')}",
                    context={"commitment": commitment},
                    deadline=due,
                    estimated_tokens=300
                ))
            elif due and isinstance(due, datetime) and (due - now) < timedelta(hours=24):
                actions.append(PlannedAction(
                    action_type=ActionType.COMMITMENT_REMINDER,
                    priority=2,
                    description=f"Due in {int((due - now).total_seconds()/3600)}h: {commitment.get('description', '')}",
                    context={"commitment": commitment},
                    deadline=due,
                    estimated_tokens=300
                ))

        # ── Rule 3: Urgent email batch ──────────────────────────────────────
        urgent_emails = [e for e in world_state.get("emails", []) if e.get("urgency") == "URGENT"]
        if urgent_emails:
            actions.append(PlannedAction(
                action_type=ActionType.TRIAGE_EMAIL,
                priority=2,
                description=f"{len(urgent_emails)} urgent email(s) need attention",
                context={"emails": urgent_emails},
                estimated_tokens=600
            ))

        # ── Rule 4: Calendar conflicts ──────────────────────────────────────
        events_today = [e for e in world_state.get("events", [])
                       if e.get("start_datetime") and 
                       isinstance(e["start_datetime"], datetime) and
                       e["start_datetime"].date() == now.date()]
        conflicts = self._detect_conflicts(events_today)
        for conflict in conflicts:
            actions.append(PlannedAction(
                action_type=ActionType.CALENDAR_CONFLICT,
                priority=2,
                description=f"Double-booking: {conflict['event1']} overlaps {conflict['event2']}",
                context={"conflict": conflict},
                estimated_tokens=400
            ))

        # ── Rule 5: Daily briefing ──────────────────────────────────────────
        last_briefing = world_state.get("last_briefing")
        briefing_hour = world_state.get("briefing_hour", 7)
        if (not last_briefing or 
            (now - last_briefing).total_seconds() > 20 * 3600) and \
           now.hour >= briefing_hour:
            actions.append(PlannedAction(
                action_type=ActionType.DAILY_BRIEFING,
                priority=3,
                description="Generate morning briefing",
                context={},
                estimated_tokens=1200
            ))

        # Sort by priority
        actions.sort(key=lambda a: a.priority)
        
        logger.info(f"Planner generated {len(actions)} actions")
        return actions

    def _detect_conflicts(self, events: list[dict]) -> list[dict]:
        """Detect overlapping calendar events."""
        conflicts = []
        for i in range(len(events)):
            for j in range(i + 1, len(events)):
                e1, e2 = events[i], events[j]
                s1, e1_end = e1.get("start_datetime"), e1.get("end_datetime")
                s2, e2_end = e2.get("start_datetime"), e2.get("end_datetime")
                
                if all([s1, e1_end, s2, e2_end]):
                    if s1 < e2_end and e1_end > s2:
                        conflicts.append({
                            "event1": e1.get("title", "Event 1"),
                            "event2": e2.get("title", "Event 2"),
                            "overlap_start": max(s1, s2).isoformat(),
                            "overlap_end": min(e1_end, e2_end).isoformat()
                        })
        return conflicts