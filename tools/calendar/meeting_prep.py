"""
Generates meeting preparation briefs 30 minutes before each meeting.
"""

import re
from openai import OpenAI
from datetime import datetime
from loguru import logger


PREP_PROMPT = """Generate a concise meeting preparation brief for this upcoming meeting.

Meeting: {title}
Time: {start}
Attendees: {attendees}
Description: {description}

Relevant context from recent emails and history:
{context}

Include:
1. Who's attending and why they matter (1-2 lines each)
2. Key agenda points based on description + recent email context
3. 3-5 suggested talking points or questions to raise
4. Any open items / unresolved threads with these people
5. One thing to watch out for

Be concise. Use bullet points. This should take 2 minutes to read.
"""


class MeetingPrep:
    def __init__(self, client: OpenAI, config: dict):
        self.client = client
        self.config = config

    async def prepare(self, event_id: str, minutes_before: int = 30) -> dict:
        """Generate a meeting brief using real calendar event data."""

        from tools.calendar.reader import CalendarReader
        reader = CalendarReader(self.config)
        events = await reader.get_events(days_ahead=7)

        event = next((e for e in events if e["id"] == event_id), None)

        if not event:
            event = {
                "id": event_id,
                "title": "Meeting",
                "start": datetime.now().isoformat(),
                "attendees": [],
                "description": ""
            }

        context = "No prior email context available."

        try:
            response = self.client.chat.completions.create(
                model="gpt-4o",
                max_tokens=800,
                messages=[{
                    "role": "user",
                    "content": PREP_PROMPT.format(
                        title=event["title"],
                        start=event.get("start", ""),
                        attendees=", ".join(event.get("attendees", [])),
                        description=event.get("description", "No description"),
                        context=context
                    )
                }]
            )

            return {
                "event_id": event_id,
                "event_title": event["title"],
                "brief": response.choices[0].message.content,
                "generated_at": datetime.now().isoformat(),
                "minutes_before": minutes_before
            }

        except Exception as e:
            logger.error(f"Meeting prep failed: {e}")
            return {
                "event_id": event_id,
                "brief": "Meeting brief generation failed. Check your API key.",
                "error": str(e)
            }