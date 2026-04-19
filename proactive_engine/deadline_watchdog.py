"""
proactive_engine/deadline_watchdog.py
--------------------------------------
Monitors commitments and surfaces them before they're due.
The feature that catches what you would have dropped.
"""

import json
import os
from datetime import datetime, timedelta
from typing import Optional
from loguru import logger


class DeadlineWatchdog:
    def __init__(self, data_dir: str = "./data"):
        self.data_dir = data_dir
        self.commitments_file = os.path.join(data_dir, "commitments.json")
        os.makedirs(data_dir, exist_ok=True)

    def _load_commitments(self) -> list[dict]:
        if os.path.exists(self.commitments_file):
            try:
                with open(self.commitments_file, "r") as f:
                    return json.load(f)
            except Exception:
                pass
        return []

    def _save_commitments(self, commitments: list[dict]):
        with open(self.commitments_file, "w") as f:
            json.dump(commitments, f, indent=2, default=str)

    async def add_commitments(self, new_commitments: list[dict]):
        existing = self._load_commitments()
        existing_ids = {c["id"] for c in existing}
        
        added = 0
        for c in new_commitments:
            if c["id"] not in existing_ids:
                existing.append(c)
                added += 1
        
        self._save_commitments(existing)
        logger.info(f"Added {added} new commitments (total: {len(existing)})")

    async def get_pending(
        self,
        overdue_only: bool = False,
        due_within_hours: Optional[int] = None
    ) -> list[dict]:
        """Get pending commitments, optionally filtered by urgency."""
        all_commitments = self._load_commitments()
        now = datetime.now()
        
        pending = [c for c in all_commitments if c.get("status", "pending") == "pending"]
        
        result = []
        for c in pending:
            due_date_str = c.get("due_date")
            
            if due_date_str:
                try:
                    due_date = datetime.fromisoformat(due_date_str.replace("Z", "+00:00").replace("+00:00", ""))
                    c["overdue"] = due_date < now
                    c["hours_until_due"] = (due_date - now).total_seconds() / 3600
                    
                    if overdue_only and not c["overdue"]:
                        continue
                    
                    if due_within_hours and c["hours_until_due"] > due_within_hours:
                        continue
                    
                    result.append(c)
                except ValueError:
                    if not overdue_only:
                        result.append(c)
            else:
                if not overdue_only and not due_within_hours:
                    result.append(c)
        
        # Sort: overdue first, then by due date
        result.sort(key=lambda x: (
            not x.get("overdue", False),
            x.get("hours_until_due", 9999)
        ))
        
        return result

    async def mark_complete(self, commitment_id: str) -> bool:
        commitments = self._load_commitments()
        for c in commitments:
            if c["id"] == commitment_id:
                c["status"] = "done"
                c["completed_at"] = datetime.now().isoformat()
                self._save_commitments(commitments)
                return True
        return False

    async def get_stats(self) -> dict:
        all_c = self._load_commitments()
        now = datetime.now()
        
        overdue = 0
        due_today = 0
        due_this_week = 0
        
        for c in all_c:
            if c.get("status") != "pending":
                continue
            due_str = c.get("due_date")
            if not due_str:
                continue
            try:
                due = datetime.fromisoformat(due_str)
                if due < now:
                    overdue += 1
                elif due < now + timedelta(hours=24):
                    due_today += 1
                elif due < now + timedelta(days=7):
                    due_this_week += 1
            except ValueError:
                pass
        
        return {
            "total": len(all_c),
            "pending": len([c for c in all_c if c.get("status") == "pending"]),
            "done": len([c for c in all_c if c.get("status") == "done"]),
            "overdue": overdue,
            "due_today": due_today,
            "due_this_week": due_this_week
        }