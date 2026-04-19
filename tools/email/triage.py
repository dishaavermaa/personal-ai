"""
tools/email/triage.py
---------------------
Classifies email urgency: URGENT / WAITING / FYI / IGNORE

v3 fixes (73.3% -> target 90%+):
- IGNORE sender "notifications?@" was too broad — caught Slack (legitimate URGENT)
- IGNORE subject "public holiday", "subscription renewed", "order shipped" = FYI not IGNORE
- "action required" removed from URGENT subject — too broad, caught delivery notices
- Slack "new message" needs body confirmation before firing as URGENT
- Added "has shipped", "has been renewed", "reminder" to FYI subject patterns
"""

import re
from dataclasses import dataclass
from loguru import logger


@dataclass
class TriageResult:
    email_id: str
    urgency: str
    confidence: float
    reasoning: str
    suggested_action: str
    time_to_respond: str


# ── IGNORE ─────────────────────────────────────────────────────────────────────
# Tightened sender patterns — no longer catches notifications@ (too broad for Slack/GitHub)

IGNORE_SENDER_PATTERNS = [
    r"no.?reply@", r"noreply@", r"donotreply@",
    r"newsletter@", r"digest@", r"mailer@",
    r"@linkedin\.com", r"@twitter\.com", r"@facebook\.com",
    r"offers@", r"promo@", r"deals@", r"marketing@",
]

IGNORE_SUBJECT_PATTERNS = [
    r"\bnewsletter\b",
    r"\bunsubscribe\b",
    r"\b50% off\b", r"\blimited time offer\b",
    r"\bdon't miss\b",
    r"\byou've been selected\b",
    r"\byou have \d+ new connection",
    r"\bwebinar\b", r"\bjoin us for a (free|live)\b",
    r"\bthank you for your (order|purchase)\b",
]

IGNORE_BODY_PATTERNS = [
    r"\bclick here to claim\b",
    r"\bcongratulations.{0,30}(selected|winner|prize)\b",
    r"\bthis is an automated (email|message|notification)\b",
    r"\bto unsubscribe.{0,60}click\b",
]

# ── FYI ─────────────────────────────────────────────────────────────────────────
# Runs BEFORE URGENT to prevent "today"/"action" false positives
# Includes order shipped, subscription renewed, public holiday, reminders

FYI_SUBJECT_PATTERNS = [
    r"\bmeeting notes\b", r"\brecap\b", r"\bsummary\b",
    r"\bfyi\b",
    r"\bfor your (information|reference|records)\b",
    r"\bteam (lunch|outing|event|meeting)\b",
    r"\bQ[1-4] (results|update|review)\b",
    r"\bproduct update\b", r"\bnew features?\b", r"\brelease notes\b",
    r"\bannouncement\b",
    r"\bpublic holiday\b", r"\boffice (will be )?closed\b",
    r"\bhas (shipped|been dispatched|been sent)\b",
    r"\bhas been renewed\b",
    r"\breminder\b",
    r"\bcompany newsletter\b",
]

STRONG_URGENT_OVERRIDE = [
    r"\burgent\b", r"\bASAP\b", r"\bcritical\b", r"\bblocking\b",
    r"\bserver down\b", r"\bsecurity alert\b",
    r"\bCI (is )?failing\b", r"\bproduction (is )?down\b",
]

# ── URGENT ─────────────────────────────────────────────────────────────────────
# Removed bare "action required" — too broad, delivery notices use it
# Slack subject needs body confirmation

URGENT_SUBJECT_PATTERNS = [
    r"\burgent\b", r"\bASAP\b", r"\bcritical\b", r"\bblocking\b",
    r"\bimmediate(ly)?\b",
    r"\bby end of day\b", r"\bby EOD\b", r"\bby COB\b",
    r"\bdeadline (is |approaching )?(today|tomorrow)\b",
    r"\bplease (review and )?sign\b",
    r"\bsecurity alert\b", r"\bunusual (login|activity|sign.in)\b",
    r"\bserver (is )?down\b", r"\bproduction (is )?down\b",
    r"\bCI (is )?failing\b", r"\bbuild (is )?failing\b",
    r"\bnew slack message\b",  # confirmed by body check below
]

URGENT_BODY_PATTERNS = [
    r"\bneed(s)? (your )?(response|reply|input|approval|signature).{0,30}(immediately|ASAP|urgently|today|now)\b",
    r"\bplease (respond|reply|sign|approve).{0,30}(today|ASAP|immediately|urgently)\b",
    r"\bdeadline (is )?(today|tomorrow|tonight)\b",
    r"\bblocking (the )?(release|deploy|team|project)\b",
    r"\bverify (immediately|now|your account)\b",
    r"\bcan you hop on.{0,20}(call|now|urgent)\b",
    r"\bit'?s urgent\b",
]

# ── WAITING ─────────────────────────────────────────────────────────────────────

WAITING_SUBJECT_PATTERNS = [
    r"\bquick (question|call|chat|sync)\b",
    r"\bfollowing up\b", r"\bfollow.up\b", r"\bjust checking\b",
    r"\bthoughts\b", r"\bfeedback\b", r"\byour (input|review|opinion)\b",
    r"\bcan we (sync|chat|connect|meet|talk)\b",
    r"\binvoice\b", r"\bpayment (due|overdue|reminder)\b",
    r"\bdelivery failed\b", r"\bdelivery (notice|update)\b",
]

WAITING_BODY_PATTERNS = [
    r"\bcan you\b", r"\bcould you\b", r"\bwould you\b",
    r"\bdo you (have|think|know|want)\b",
    r"\blet me know\b",
    r"\bplease (let me know|advise|confirm|respond|reply)\b",
    r"\blooking forward to (hearing|your response|your thoughts)\b",
    r"\bwaiting (for|on) (your|a)\b",
    r"\bwhen (can|will|do) you\b",
    r"\bare you (available|free|able)\b",
    r"\bwhat (do you think|are your thoughts)\b",
    r"\bhave you (had a chance|been able|reviewed|seen)\b",
    r"\bwanted to get your (thoughts|feedback|input|opinion)\b",
    r"\bif you (have|get) a (minute|moment|chance|second)\b",
    r"\bwould (love|appreciate) (your|a)\b",
    r"\bdue (in \d+ days|next week|by [a-z]+day)\b",
    r"\bpayment (due|required|needed)\b",
    r"\bplease rearrange\b", r"\brearrange (delivery|your)\b",
    r"\bplease (contact|get in touch|respond) within\b",
]


class EmailTriager:
    """
    Six-pass triage:
    1. IGNORE  — promotional senders/subjects/body
    2. FYI     — informational subjects (runs BEFORE urgent to prevent false positives)
    3. URGENT  — strong urgency signals
    4. WAITING — sender waiting for response
    5. FYI     — informational body language
    6. FYI     — default fallback
    """

    async def triage(self, email_id, subject, body, sender) -> dict:
        subject_lower = subject.lower()
        body_lower = body.lower()
        sender_lower = sender.lower()
        full_text = f"{subject_lower}\n{body_lower}"

        # ── Pass 1: IGNORE ───────────────────────────────────────────────────
        for pattern in IGNORE_SENDER_PATTERNS:
            if re.search(pattern, sender_lower):
                return self._result(email_id, "IGNORE", 0.93,
                    "Sender matches automated/promotional pattern",
                    "Archive", "no response needed")

        for pattern in IGNORE_SUBJECT_PATTERNS:
            if re.search(pattern, subject_lower, re.IGNORECASE):
                return self._result(email_id, "IGNORE", 0.91,
                    "Subject matches ignore pattern",
                    "Archive", "no response needed")

        for pattern in IGNORE_BODY_PATTERNS:
            if re.search(pattern, body_lower, re.IGNORECASE):
                return self._result(email_id, "IGNORE", 0.88,
                    "Body matches ignore pattern",
                    "Archive", "no response needed")

        # ── Pass 2: FYI before URGENT ────────────────────────────────────────
        for pattern in FYI_SUBJECT_PATTERNS:
            if re.search(pattern, subject_lower, re.IGNORECASE):
                has_strong_urgent = any(
                    re.search(p, subject_lower, re.IGNORECASE)
                    for p in STRONG_URGENT_OVERRIDE
                )
                if not has_strong_urgent:
                    return self._result(email_id, "FYI", 0.85,
                        "Subject matches known informational pattern",
                        "Read when convenient", "no response needed")

        # ── Pass 3: URGENT ───────────────────────────────────────────────────
        urgent_reasons = []
        for pattern in URGENT_SUBJECT_PATTERNS:
            if re.search(pattern, subject_lower, re.IGNORECASE):
                if "slack" in pattern:
                    # Slack notifications only urgent if body confirms it
                    if any(re.search(p, body_lower, re.IGNORECASE)
                           for p in [r"\bit'?s urgent\b", r"\bcan you hop on\b",
                                     r"\bnow\b", r"\basap\b"]):
                        urgent_reasons.append("urgent Slack message")
                else:
                    urgent_reasons.append("subject signal")
                break

        for pattern in URGENT_BODY_PATTERNS:
            if re.search(pattern, body_lower, re.IGNORECASE):
                urgent_reasons.append("body signal")
                break

        if urgent_reasons:
            return self._result(email_id, "URGENT", 0.89,
                f"Strong urgency signals found ({', '.join(urgent_reasons)})",
                "Reply promptly", "now")

        # ── Pass 4: WAITING ──────────────────────────────────────────────────
        waiting_reasons = []
        for pattern in WAITING_SUBJECT_PATTERNS:
            if re.search(pattern, subject_lower, re.IGNORECASE):
                waiting_reasons.append("subject")
                break
        for pattern in WAITING_BODY_PATTERNS:
            if re.search(pattern, body_lower, re.IGNORECASE):
                waiting_reasons.append("body")
                break

        if waiting_reasons:
            confidence = 0.86 if len(waiting_reasons) >= 2 else 0.78
            respond_by = "today" if len(waiting_reasons) >= 2 else "this week"
            return self._result(email_id, "WAITING", confidence,
                f"Sender waiting for response ({', '.join(waiting_reasons)} signals)",
                "Draft reply", respond_by)

        # ── Pass 5: FYI body signals ─────────────────────────────────────────
        for pattern in [r"\bfor your (information|reference)\b",
                        r"\bjust (letting you know|sharing)\b",
                        r"\bno action (required|needed)\b", r"\bfyi\b"]:
            if re.search(pattern, full_text, re.IGNORECASE):
                return self._result(email_id, "FYI", 0.82,
                    "Informational content", "Read when convenient", "no response needed")

        # ── Pass 6: Default FYI ───────────────────────────────────────────────
        return self._result(email_id, "FYI", 0.70,
            "No signals detected — defaulting to FYI",
            "Read when convenient", "no response needed")

    def _result(self, email_id, urgency, confidence, reasoning,
                suggested_action, time_to_respond) -> dict:
        return TriageResult(
            email_id=email_id, urgency=urgency, confidence=confidence,
            reasoning=reasoning, suggested_action=suggested_action,
            time_to_respond=time_to_respond
        ).__dict__