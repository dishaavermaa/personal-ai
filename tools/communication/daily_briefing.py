"""
Generates the morning daily briefing pushed to the user.
"""

from datetime import datetime


class DailyBriefing:
    def generate(self, context: dict) -> str:
        now = datetime.now()
        emails = context.get("urgent_emails", [])
        events = context.get("todays_events", [])
        commitments = context.get("due_today", [])
        overdue = context.get("overdue", [])

        lines = [
            f"**Good morning — {now.strftime('%A, %B %d')}**\n",
        ]

        if overdue:
            lines.append(f"⚠️ **{len(overdue)} overdue commitment(s):**")
            for c in overdue[:3]:
                lines.append(f"  - {c.get('description', '')}")
            lines.append("")

        if emails:
            lines.append(f"📬 **{len(emails)} urgent email(s) need attention**")
            for e in emails[:3]:
                lines.append(f"  - From {e.get('from', '')} — {e.get('subject', '')}")
            lines.append("")

        if events:
            lines.append(f"📅 **{len(events)} meeting(s) today:**")
            for e in events:
                lines.append(f"  - {e.get('start', '')[11:16]} — {e.get('title', '')}")
            lines.append("")

        if commitments:
            lines.append(f"✅ **{len(commitments)} commitment(s) due today:**")
            for c in commitments[:3]:
                lines.append(f"  - {c.get('description', '')}")
            lines.append("")

        if not emails and not overdue and not commitments:
            lines.append("✨ Inbox clear. No urgent commitments. Have a focused day.")

        return "\n".join(lines)