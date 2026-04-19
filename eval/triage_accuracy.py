#  """
# eval/triage_accuracy.py
# -----------------------
# Evaluates how accurately the agent classifies email urgency.

# Run: python -m eval.triage_accuracy

# Golden set: 30 labeled emails with correct urgency classifications.
# Metrics:
# - Overall accuracy
# - Per-class precision/recall
# - Confusion matrix
# """

import asyncio
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from tools.email.triage import EmailTriager
from rich.console import Console
from rich.table import Table
from rich import box

console = Console()

# 30 labeled emails
GOLDEN_EMAILS = [
    {"id": "t01", "subject": "URGENT: Server down in prod", "body": "Production is down, all users affected", "sender": "ops@company.com", "label": "URGENT"},
    {"id": "t02", "subject": "Can you review this by EOD?", "body": "I need your feedback on the attached doc before end of day today", "sender": "manager@company.com", "label": "URGENT"},
    {"id": "t03", "subject": "Re: contract — please respond ASAP", "body": "We need your signature on the contract immediately", "sender": "legal@partner.com", "label": "URGENT"},
    {"id": "t04", "subject": "Quick question on the API", "body": "Hi, could you clarify how the auth flow works? I'll wait for your response before proceeding.", "sender": "dev@partner.com", "label": "WAITING"},
    {"id": "t05", "subject": "Following up on last week's email", "body": "Just checking in — did you get a chance to review what I sent?", "sender": "colleague@company.com", "label": "WAITING"},
    {"id": "t06", "subject": "Invoice due in 7 days", "body": "Please find attached invoice due next week. Let me know if you have any questions.", "sender": "billing@vendor.com", "label": "WAITING"},
    {"id": "t07", "subject": "Meeting notes from today", "body": "Here are the notes from today's meeting. No action required.", "sender": "assistant@company.com", "label": "FYI"},
    {"id": "t08", "subject": "Company newsletter — April edition", "body": "This month's updates from across the company...", "sender": "news@company.com", "label": "FYI"},
    {"id": "t09", "subject": "Your subscription has been renewed", "body": "Your annual subscription has been renewed. No action required.", "sender": "noreply@service.com", "label": "FYI"},
    {"id": "t10", "subject": "50% off — limited time offer!", "body": "Don't miss our biggest sale of the year. Unsubscribe here.", "sender": "offers@retailer.com", "label": "IGNORE"},
    {"id": "t11", "subject": "You've been selected!", "body": "Congratulations! Click here to claim your reward.", "sender": "noreply@promo.xyz", "label": "IGNORE"},
    {"id": "t12", "subject": "Newsletter: AI trends this week", "body": "Top stories in artificial intelligence this week...", "sender": "digest@techblog.com", "label": "IGNORE"},
    {"id": "t13", "subject": "Blocking issue on your PR", "body": "The CI is failing on your pull request and blocking the release. Can you fix ASAP?", "sender": "ci@github.com", "label": "URGENT"},
    {"id": "t14", "subject": "Thoughts on the proposal?", "body": "Hey, wanted to get your thoughts on the proposal I sent last week before I move forward.", "sender": "partner@startup.com", "label": "WAITING"},
    {"id": "t15", "subject": "Your order has shipped", "body": "Your order #12345 has been dispatched and will arrive in 3-5 days.", "sender": "orders@amazon.com", "label": "FYI"},
    {"id": "t16", "subject": "Critical security alert", "body": "Unusual login detected on your account. Verify immediately.", "sender": "security@google.com", "label": "URGENT"},
    {"id": "t17", "subject": "Team lunch today at 12:30", "body": "Reminder: team lunch is today at 12:30 in the main cafeteria.", "sender": "hr@company.com", "label": "FYI"},
    {"id": "t18", "subject": "Can we sync this week?", "body": "I'd love to catch up sometime this week if you have 30 mins free. Let me know what works.", "sender": "friend@company.com", "label": "WAITING"},
    {"id": "t19", "subject": "Webinar invite: Future of SaaS", "body": "Join us for a free webinar on SaaS trends. Register now.", "sender": "events@saasconf.com", "label": "IGNORE"},
    {"id": "t20", "subject": "Re: deadline tomorrow", "body": "Just a reminder that the submission deadline is tomorrow at 5pm. Please confirm you're on track.", "sender": "pm@company.com", "label": "URGENT"},
    {"id": "t21", "subject": "Your feedback on the design?", "body": "Hi, I've updated the mockups. Would love your feedback when you get a chance — no rush!", "sender": "designer@company.com", "label": "WAITING"},
    {"id": "t22", "subject": "LinkedIn: You have 3 new connections", "body": "3 people want to connect with you on LinkedIn.", "sender": "notifications@linkedin.com", "label": "IGNORE"},
    {"id": "t23", "subject": "Q1 results are in", "body": "The Q1 financial results have been published on the company wiki. See attached summary.", "sender": "finance@company.com", "label": "FYI"},
    {"id": "t24", "subject": "Delivery failed — action required", "body": "We could not deliver your package. Please rearrange delivery within 3 days.", "sender": "delivery@courier.com", "label": "WAITING"},
    {"id": "t25", "subject": "Product update — new features", "body": "We've just released new features in v2.4. Here's what's new.", "sender": "updates@tool.com", "label": "FYI"},
    {"id": "t26", "subject": "You have a new Slack message", "body": "John says: can you hop on a call now? It's urgent", "sender": "notifications@slack.com", "label": "URGENT"},
    {"id": "t27", "subject": "Unsubscribe confirmation", "body": "You have been unsubscribed from our mailing list.", "sender": "noreply@newsletter.com", "label": "IGNORE"},
    {"id": "t28", "subject": "Please review and sign", "body": "The NDA requires your signature before we can proceed. DocuSign link attached.", "sender": "legal@partner.com", "label": "URGENT"},
    {"id": "t29", "subject": "Public holiday reminder", "body": "This is a reminder that next Monday is a public holiday. Offices will be closed.", "sender": "hr@company.com", "label": "FYI"},
    {"id": "t30", "subject": "Do you have 5 minutes to chat?", "body": "Hey, I have a quick question about the project. Do you have 5 mins sometime today?", "sender": "colleague@company.com", "label": "WAITING"},
]


async def run_eval():
    triager = EmailTriager()
    results = []

    for email in GOLDEN_EMAILS:
        result = await triager.triage(
            email_id=email["id"],
            subject=email["subject"],
            body=email["body"],
            sender=email["sender"]
        )
        predicted = result["urgency"]
        correct = predicted == email["label"]
        results.append({
            "id": email["id"],
            "subject": email["subject"][:50],
            "true_label": email["label"],
            "predicted": predicted,
            "confidence": result["confidence"],
            "correct": correct
        })

    # Compute metrics
    total = len(results)
    correct_count = sum(1 for r in results if r["correct"])
    accuracy = correct_count / total

    classes = ["URGENT", "WAITING", "FYI", "IGNORE"]
    
    # Print results
    console.print()
    console.print(f"[bold]Email Triage Accuracy Evaluation[/bold]")
    console.print(f"Total: {total} | Correct: {correct_count} | [bold]Accuracy: {accuracy:.1%}[/bold]")
    console.print()

    # Per-class breakdown
    t = Table(title="Per-class accuracy", box=box.SIMPLE)
    t.add_column("Class", width=10)
    t.add_column("Total", width=8)
    t.add_column("Correct", width=10)
    t.add_column("Accuracy", width=10)

    for cls in classes:
        cls_total = sum(1 for r in results if r["true_label"] == cls)
        cls_correct = sum(1 for r in results if r["true_label"] == cls and r["correct"])
        cls_acc = cls_correct / cls_total if cls_total > 0 else 0
        color = "green" if cls_acc >= 0.8 else "yellow" if cls_acc >= 0.6 else "red"
        t.add_row(cls, str(cls_total), str(cls_correct), f"[{color}]{cls_acc:.1%}[/{color}]")

    console.print(t)

    # Errors
    errors = [r for r in results if not r["correct"]]
    if errors:
        console.print()
        console.print("[bold]Misclassifications:[/bold]")
        et = Table(box=box.SIMPLE)
        et.add_column("Subject", width=50)
        et.add_column("True", width=10)
        et.add_column("Predicted", width=12)
        et.add_column("Conf", width=8)
        for e in errors:
            et.add_row(e["subject"], e["true_label"],
                      f"[red]{e['predicted']}[/red]", f"{e['confidence']:.0%}")
        console.print(et)

    console.print()
    if accuracy >= 0.85:
        console.print(f"[green]✓ Triage accuracy is strong ({accuracy:.1%}). Ready for production.[/green]")
    elif accuracy >= 0.7:
        console.print(f"[yellow]~ Triage accuracy is acceptable ({accuracy:.1%}). Consider improving edge cases.[/yellow]")
    else:
        console.print(f"[red]✗ Triage accuracy is too low ({accuracy:.1%}). Review classification logic.[/red]")


if __name__ == "__main__":
    asyncio.run(run_eval())