"""
Audit trail of every autonomous action the agent takes.
Essential for trust — the user can always see what the agent did and why.
"""

import json
import os
from datetime import datetime
from dataclasses import dataclass, asdict
from typing import Optional
from loguru import logger


@dataclass
class ActionRecord:
    id: str
    action_type: str
    description: str
    confidence: float
    reasoning: str
    reversible: bool
    timestamp: str
    status: str = "completed"      # completed | pending_approval | rolled_back
    user_feedback: Optional[str] = None
    rollback_data: Optional[dict] = None


class ActionLogger:
    def __init__(self, log_dir: str = "./data"):
        self.log_dir = log_dir
        self.log_file = os.path.join(log_dir, "action_log.jsonl")
        os.makedirs(log_dir, exist_ok=True)
        self._pending_approvals: list[ActionRecord] = []

    async def log(
        self,
        action_type: str,
        description: str,
        confidence: float,
        reasoning: str,
        reversible: bool,
        rollback_data: dict = None
    ) -> str:
        """Log an autonomous action. Returns action ID."""
        action_id = f"action_{datetime.now().strftime('%Y%m%d_%H%M%S_%f')}"
        
        record = ActionRecord(
            id=action_id,
            action_type=action_type,
            description=description,
            confidence=confidence,
            reasoning=reasoning,
            reversible=reversible,
            timestamp=datetime.now().isoformat(),
            rollback_data=rollback_data
        )
        
        # Write to JSONL file
        try:
            with open(self.log_file, "a") as f:
                f.write(json.dumps(asdict(record)) + "\n")
        except Exception as e:
            logger.error(f"Failed to write action log: {e}")
        
        logger.info(f"Action logged: {action_type} | confidence: {confidence:.2f}")
        return action_id

    async def get_recent(self, limit: int = 50) -> list[dict]:
        """Get the most recent logged actions."""
        records = []
        try:
            if os.path.exists(self.log_file):
                with open(self.log_file, "r") as f:
                    lines = f.readlines()
                for line in reversed(lines[-limit:]):
                    records.append(json.loads(line.strip()))
        except Exception as e:
            logger.error(f"Failed to read action log: {e}")
        return records

    async def count_pending_approvals(self) -> int:
        return len(self._pending_approvals)

    async def add_pending_approval(self, record: ActionRecord):
        self._pending_approvals.append(record)

    async def resolve_approval(self, action_id: str, approved: bool) -> bool:
        for i, record in enumerate(self._pending_approvals):
            if record.id == action_id:
                record.user_feedback = "approved" if approved else "rejected"
                record.status = "completed" if approved else "rolled_back"
                self._pending_approvals.pop(i)
                await self.log(
                    action_type=f"approval_{record.action_type}",
                    description=f"User {'approved' if approved else 'rejected'}: {record.description}",
                    confidence=1.0,
                    reasoning="User explicit feedback",
                    reversible=True
                )
                return True
        return False