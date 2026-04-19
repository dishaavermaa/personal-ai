"""
Fetches calendar events from Google Calendar.
"""

from datetime import datetime, timedelta
from typing import Optional
from loguru import logger

try:
    from googleapiclient.discovery import build
    from google.oauth2.credentials import Credentials
    GOOGLE_AVAILABLE = True
except ImportError:
    GOOGLE_AVAILABLE = False


class CalendarReader:
    def __init__(self, config: dict):
        self.config = config
        self.service = None
        if GOOGLE_AVAILABLE and config.get("google_credentials"):
            self._init_service(config["google_credentials"])

    def _init_service(self, credentials_dict: dict):
        try:
            creds = Credentials(
                token=credentials_dict.get("token"),
                refresh_token=credentials_dict.get("refresh_token"),
                token_uri="https://oauth2.googleapis.com/token",
                client_id=self.config.get("google_client_id"),
                client_secret=self.config.get("google_client_secret")
            )
            self.service = build("calendar", "v3", credentials=creds)
            logger.info("Google Calendar service initialized")
        except Exception as e:
            logger.error(f"Failed to init Calendar service: {e}")

    async def get_events(
        self,
        days_ahead: int = 7,
        include_past_hours: int = 2
    ) -> list[dict]:
        if not self.service:
            return self._mock_events()

        now = datetime.utcnow()
        time_min = (now - timedelta(hours=include_past_hours)).isoformat() + "Z"
        time_max = (now + timedelta(days=days_ahead)).isoformat() + "Z"

        try:
            result = self.service.events().list(
                calendarId="primary",
                timeMin=time_min,
                timeMax=time_max,
                maxResults=50,
                singleEvents=True,
                orderBy="startTime"
            ).execute()

            events = []
            for item in result.get("items", []):
                start = item["start"].get("dateTime", item["start"].get("date"))
                end = item["end"].get("dateTime", item["end"].get("date"))
                
                events.append({
                    "id": item["id"],
                    "title": item.get("summary", "(No title)"),
                    "start": start,
                    "end": end,
                    "start_datetime": datetime.fromisoformat(start.replace("Z", "+00:00")) if "T" in start else None,
                    "end_datetime": datetime.fromisoformat(end.replace("Z", "+00:00")) if "T" in end else None,
                    "attendees": [a.get("email") for a in item.get("attendees", [])],
                    "description": item.get("description", ""),
                    "location": item.get("location", ""),
                    "video_link": self._extract_video_link(item),
                    "organizer": item.get("organizer", {}).get("email", ""),
                    "status": item.get("status", "confirmed")
                })
            return events

        except Exception as e:
            logger.error(f"Calendar fetch failed: {e}")
            return self._mock_events()

    def _extract_video_link(self, event: dict) -> Optional[str]:
        for ep in event.get("conferenceData", {}).get("entryPoints", []):
            if ep.get("entryPointType") == "video":
                return ep.get("uri")
        desc = event.get("description", "")
        if "meet.google.com" in desc:
            import re
            match = re.search(r"https://meet\.google\.com/\S+", desc)
            return match.group(0) if match else None
        return None

    def _mock_events(self) -> list[dict]:
        now = datetime.now()
        return [
            {
                "id": "evt_001",
                "title": "Q2 Roadmap Review",
                "start": (now.replace(hour=14, minute=0, second=0)).isoformat(),
                "end": (now.replace(hour=15, minute=0, second=0)).isoformat(),
                "start_datetime": now.replace(hour=14, minute=0, second=0),
                "end_datetime": now.replace(hour=15, minute=0, second=0),
                "attendees": ["priya@company.com", "you@company.com", "boss@company.com"],
                "description": "Review Q2 roadmap and priorities",
                "location": "",
                "video_link": "https://meet.google.com/abc-defg-hij",
                "organizer": "priya@company.com",
                "status": "confirmed"
            },
            {
                "id": "evt_002",
                "title": "1:1 with Manager",
                "start": (now + timedelta(days=1)).replace(hour=10, minute=0, second=0).isoformat(),
                "end": (now + timedelta(days=1)).replace(hour=10, minute=30, second=0).isoformat(),
                "start_datetime": (now + timedelta(days=1)).replace(hour=10, minute=0, second=0),
                "end_datetime": (now + timedelta(days=1)).replace(hour=10, minute=30, second=0),
                "attendees": ["manager@company.com", "you@company.com"],
                "description": "Weekly 1:1 check-in",
                "location": "",
                "video_link": None,
                "organizer": "manager@company.com",
                "status": "confirmed"
            }
        ]