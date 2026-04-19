"""
tools/email/commitment_extractor.py
------------------------------------
Extracts implicit commitments from emails and messages.

Examples:
- "I'll send you the doc by Friday" → commitment to YOU, due Friday
- "Let me know what you think by EOW" → commitment FROM sender, due this week  
- "I'll follow up after the meeting" → commitment to YOU, due after meeting
- "Can you review this by Thursday?" → commitment REQUEST to you, due Thursday

Stores all commitments to the commitment tracker.
"""

import json
import re
from datetime import datetime, timedelta
from dataclasses import dataclass
from typing import Optional
from openai import OpenAI
from loguru import logger


EXTRACTION_PROMPT = """Extract all commitments from this text. A commitment is any promise, 
obligation, or time-sensitive request — explicit or implicit.

For each commitment, extract:
- description: what was promised
- committed_by: "me" (the user) or "them" (the other party)
- committed_to: who it was promised to
- due_date: ISO date if mentioned, or null
- due_relative: relative description if no exact date ("EOW", "tomorrow", "after meeting")
- confidence: 0.0-1.0 how certain this is a real commitment

Return ONLY valid JSON array. No prose.

Text to analyse:
{text}

Participants: {participants}
Today's date: {today}
"""


@dataclass
class Commitment:
    id: str
    description: str
    committed_by: str      # "me" or contact name
    committed_to: str
    source_id: str         # email_id or message_id
    source_type: str       # "email" | "slack" | "meeting_note"
    due_date: Optional[str]
    due_relative: Optional[str]
    confidence: float
    created_at: str
    status: str = "pending"  # pending | done | overdue


class CommitmentExtractor:
    def __init__(self, client: OpenAI):
        self.client = client
        self.commitments: list[Commitment] = []  # In-memory; persisted via DB

    async def extract(
        self,
        text: str,
        source_id: str,
        participants: list[str] = None
    ) -> list[dict]:
        """Extract commitments from text. Returns list of Commitment dicts."""
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o",
                max_tokens=1000,
                messages=[{
                    "role": "user",
                    "content": EXTRACTION_PROMPT.format(
                        text=text[:4000],
                        participants=", ".join(participants or []),
                        today=datetime.now().strftime("%Y-%m-%d")
                    )
                }]
            )
            
            raw = response.choices[0].message.content.strip()
            # Strip any markdown fencing
            raw = re.sub(r"^```json\n?", "", raw)
            raw = re.sub(r"\n?```$", "", raw)
            
            extracted = json.loads(raw)
            
            commitments = []
            for i, item in enumerate(extracted):
                if item.get("confidence", 0) >= 0.6:
                    commitment = {
                        "id": f"{source_id}_{i}",
                        "description": item.get("description", ""),
                        "committed_by": item.get("committed_by", "unknown"),
                        "committed_to": item.get("committed_to", "unknown"),
                        "source_id": source_id,
                        "source_type": "email",
                        "due_date": item.get("due_date"),
                        "due_relative": item.get("due_relative"),
                        "confidence": item.get("confidence", 0.7),
                        "created_at": datetime.now().isoformat(),
                        "status": "pending"
                    }
                    commitments.append(commitment)
            
            logger.info(f"Extracted {len(commitments)} commitments from {source_id}")
            return commitments
            
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse commitment JSON: {e}")
            return []
        except Exception as e:
            logger.error(f"Commitment extraction failed: {e}")
            return []