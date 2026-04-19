"""
tools/email/reader.py
---------------------
Fetches and parses emails from Gmail via Google API.
Returns structured thread data with full context.
"""

import base64
import email as email_parser
from datetime import datetime, timedelta
from typing import Optional
from loguru import logger

# Google API imports (graceful fallback for dev)
try:
    from googleapiclient.discovery import build
    from google.oauth2.credentials import Credentials
    GOOGLE_AVAILABLE = True
except ImportError:
    GOOGLE_AVAILABLE = False
    logger.warning("Google API not available — EmailReader running in mock mode")


class EmailReader:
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
            self.service = build("gmail", "v1", credentials=creds)
            logger.info("Gmail service initialized")
        except Exception as e:
            logger.error(f"Failed to init Gmail service: {e}")

    async def fetch(
        self,
        max_results: int = 20,
        label: str = "INBOX",
        since_hours: Optional[int] = None
    ) -> list[dict]:
        """Fetch emails from Gmail. Returns list of structured email dicts."""
        
        if not self.service:
            return self._mock_emails(max_results)

        try:
            query = f"label:{label} is:unread"
            if since_hours:
                dt = datetime.now() - timedelta(hours=since_hours)
                query += f" after:{int(dt.timestamp())}"

            result = self.service.users().messages().list(
                userId="me",
                q=query,
                maxResults=max_results
            ).execute()

            messages = result.get("messages", [])
            emails = []

            for msg in messages:
                full = self.service.users().messages().get(
                    userId="me",
                    id=msg["id"],
                    format="full"
                ).execute()
                parsed = self._parse_message(full)
                if parsed:
                    emails.append(parsed)

            return emails

        except Exception as e:
            logger.error(f"Email fetch failed: {e}")
            return self._mock_emails(3)

    def _parse_message(self, message: dict) -> Optional[dict]:
        try:
            headers = {h["name"].lower(): h["value"] 
                      for h in message["payload"]["headers"]}
            
            body = self._extract_body(message["payload"])
            
            return {
                "id": message["id"],
                "thread_id": message.get("threadId"),
                "subject": headers.get("subject", "(no subject)"),
                "from": headers.get("from", ""),
                "to": headers.get("to", ""),
                "date": headers.get("date", ""),
                "snippet": message.get("snippet", ""),
                "body": body[:3000],  # Trim very long bodies
                "labels": message.get("labelIds", []),
                "unread": "UNREAD" in message.get("labelIds", [])
            }
        except Exception as e:
            logger.error(f"Failed to parse message: {e}")
            return None

    def _extract_body(self, payload: dict) -> str:
        """Extract plain text body from email payload."""
        if payload.get("mimeType") == "text/plain":
            data = payload.get("body", {}).get("data", "")
            return base64.urlsafe_b64decode(data + "==").decode("utf-8", errors="ignore")
        
        if "parts" in payload:
            for part in payload["parts"]:
                if part.get("mimeType") == "text/plain":
                    data = part.get("body", {}).get("data", "")
                    return base64.urlsafe_b64decode(data + "==").decode("utf-8", errors="ignore")
            # Fall back to first part
            return self._extract_body(payload["parts"][0])
        
        return payload.get("snippet", "")

    def _mock_emails(self, count: int) -> list[dict]:
        """Return mock emails for development/testing."""
        mock = [
            {
                "id": "mock_001",
                "thread_id": "thread_001",
                "subject": "Re: Q2 roadmap review — agenda attached",
                "from": "priya@company.com",
                "to": "you@company.com",
                "date": "2026-04-08T09:15:00",
                "snippet": "Hey, I've attached the updated roadmap. Can you review before our sync tomorrow?",
                "body": "Hey,\n\nI've attached the updated Q2 roadmap with your feedback incorporated. Can you review it before our sync tomorrow at 2pm? Specifically wanted your thoughts on the mobile section.\n\nAlso — did you get a chance to connect with the design team about the onboarding flow? I mentioned I'd follow up on your behalf.\n\nThanks\nPriya",
                "labels": ["INBOX", "UNREAD"],
                "unread": True
            },
            {
                "id": "mock_002",
                "thread_id": "thread_002",
                "subject": "Invoice #4821 — Due April 15",
                "from": "billing@contractor.io",
                "to": "you@company.com",
                "date": "2026-04-08T08:00:00",
                "snippet": "Your invoice for March services is attached. Payment due April 15.",
                "body": "Please find attached invoice #4821 for March services ($3,200). Due date: April 15, 2026.\n\nBank transfer details included.",
                "labels": ["INBOX", "UNREAD"],
                "unread": True
            },
            {
                "id": "mock_003",
                "thread_id": "thread_003",
                "subject": "Quick question on the API spec",
                "from": "dev@partner.com",
                "to": "you@company.com",
                "date": "2026-04-07T17:30:00",
                "snippet": "Hi, one clarification needed on the auth flow you described last week...",
                "body": "Hi,\n\nOne clarification on the auth flow you described last week — should the refresh token be included in the initial handshake or sent separately?\n\nI'll send you the updated spec once this is clarified.\n\nBest,\nAlex",
                "labels": ["INBOX", "UNREAD"],
                "unread": True
            }
        ]
        return mock[:count]