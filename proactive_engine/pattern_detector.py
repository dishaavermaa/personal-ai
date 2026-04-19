"""
proactive_engine/pattern_detector.py
--------------------------------------
Detects recurring patterns in the user's behaviour.
e.g. "You always forget to follow up on Tuesdays"
"""

from collections import defaultdict
from datetime import datetime
from loguru import logger


class PatternDetector:
    def __init__(self):
        self._events: list[dict] = []

    def record(self, event_type: str, metadata: dict = None):
        self._events.append({
            "type": event_type,
            "timestamp": datetime.now().isoformat(),
            "weekday": datetime.now().strftime("%A"),
            "hour": datetime.now().hour,
            "metadata": metadata or {}
        })

    def detect_patterns(self) -> list[dict]:
        patterns = []

        # Missed follow-ups by day of week
        missed_by_day = defaultdict(int)
        for e in self._events:
            if e["type"] == "commitment_overdue":
                missed_by_day[e["weekday"]] += 1

        for day, count in missed_by_day.items():
            if count >= 3:
                patterns.append({
                    "type": "recurring_miss",
                    "description": f"You've missed {count} commitments on {day}s",
                    "suggestion": f"Block focus time on {day}s for follow-ups"
                })

        return patterns