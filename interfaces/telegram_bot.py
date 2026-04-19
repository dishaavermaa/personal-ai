"""
interfaces/telegram_bot.py
--------------------------
Telegram bot — the primary mobile interaction surface.
Fast, simple, works on any phone.

Features:
- Receive agent notifications
- Reply to approve/reject actions
- Send commands to the agent
- Daily briefing delivery
"""

import asyncio
import os
from loguru import logger

try:
    from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
    from telegram.ext import Application, CommandHandler, MessageHandler, CallbackQueryHandler, filters
    TELEGRAM_AVAILABLE = True
except ImportError:
    TELEGRAM_AVAILABLE = False
    logger.warning("python-telegram-bot not installed — Telegram interface unavailable")


class TelegramInterface:
    def __init__(self, brain, config: dict):
        self.brain = brain
        self.config = config
        self.token = config.get("telegram_bot_token", "")
        self.allowed_chat_id = config.get("telegram_chat_id", "")
        self.app = None

    def start(self):
        if not TELEGRAM_AVAILABLE or not self.token:
            logger.warning("Telegram bot not configured — skipping")
            return

        self.app = Application.builder().token(self.token).build()
        
        self.app.add_handler(CommandHandler("start", self._cmd_start))
        self.app.add_handler(CommandHandler("status", self._cmd_status))
        self.app.add_handler(CommandHandler("briefing", self._cmd_briefing))
        self.app.add_handler(CommandHandler("commitments", self._cmd_commitments))
        self.app.add_handler(CommandHandler("cycle", self._cmd_cycle))
        self.app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self._handle_message))
        self.app.add_handler(CallbackQueryHandler(self._handle_callback))

        logger.info("Telegram bot starting...")
        self.app.run_polling(allowed_updates=Update.ALL_TYPES)

    def _is_authorized(self, update: Update) -> bool:
        if not self.allowed_chat_id:
            return True
        return str(update.effective_chat.id) == str(self.allowed_chat_id)

    async def _cmd_start(self, update: Update, context):
        if not self._is_authorized(update):
            return
        chat_id = update.effective_chat.id
        await update.message.reply_text(
            f"*Chief of Staff online* 🤖\n\nYour chat ID: `{chat_id}`\n\n"
            "Commands:\n"
            "/status — agent status\n"
            "/briefing — morning briefing\n"
            "/commitments — pending commitments\n"
            "/cycle — run proactive cycle\n\n"
            "Or just type anything to talk to your agent.",
            parse_mode="Markdown"
        )

    async def _cmd_status(self, update: Update, context):
        if not self._is_authorized(update): return
        try:
            import httpx
            r = httpx.get("http://localhost:8000/api/status", timeout=5)
            data = r.json()
            c = data.get("commitments", {})
            text = (f"*Status: {data.get('status', 'unknown')}*\n\n"
                   f"• Overdue: {c.get('overdue', 0)}\n"
                   f"• Due today: {c.get('due_today', 0)}\n"
                   f"• Total tracked: {c.get('total', 0)}\n"
                   f"• Threshold: {data.get('confidence_threshold', 0.82):.0%}")
            await update.message.reply_text(text, parse_mode="Markdown")
        except Exception as e:
            await update.message.reply_text(f"Could not fetch status: {e}")

    async def _cmd_briefing(self, update: Update, context):
        if not self._is_authorized(update): return
        await update.message.reply_text("Generating briefing...")
        try:
            response = await self.brain.handle_user_message(
                "Give me a concise morning briefing: urgent emails, today's meetings, overdue commitments."
            )
            await update.message.reply_text(response, parse_mode="Markdown")
        except Exception as e:
            await update.message.reply_text(f"Briefing failed: {e}")

    async def _cmd_commitments(self, update: Update, context):
        if not self._is_authorized(update): return
        try:
            import httpx
            r = httpx.get("http://localhost:8000/api/commitments", timeout=5)
            data = r.json()
            commitments = data.get("commitments", [])[:5]
            if not commitments:
                await update.message.reply_text("No pending commitments. 🎉")
                return
            lines = ["*Pending commitments:*\n"]
            for c in commitments:
                overdue = "🔴 " if c.get("overdue") else "🟡 "
                lines.append(f"{overdue}{c['description'][:60]}")
            await update.message.reply_text("\n".join(lines), parse_mode="Markdown")
        except Exception as e:
            await update.message.reply_text(f"Failed: {e}")

    async def _cmd_cycle(self, update: Update, context):
        if not self._is_authorized(update): return
        await update.message.reply_text("Starting proactive cycle...")
        try:
            results = await self.brain.run_proactive_cycle()
            await update.message.reply_text(
                f"Cycle complete:\n"
                f"• {results['emails_triaged']} emails triaged\n"
                f"• {results['commitments_found']} commitments found\n"
                f"• {results['notifications_sent']} notifications sent\n"
                f"• {results['cycle_time_ms']}ms"
            )
        except Exception as e:
            await update.message.reply_text(f"Cycle failed: {e}")

    async def _handle_message(self, update: Update, context):
        if not self._is_authorized(update): return
        msg = update.message.text
        await update.message.chat.send_action("typing")
        try:
            response = await self.brain.handle_user_message(msg)
            await update.message.reply_text(response, parse_mode="Markdown")
        except Exception as e:
            await update.message.reply_text(f"Error: {e}")

    async def _handle_callback(self, update: Update, context):
        query = update.callback_query
        await query.answer()
        data = query.data
        
        if data.startswith("approve_"):
            action_id = data[8:]
            try:
                import httpx
                httpx.post("http://localhost:8000/api/actions/approve",
                          json={"action_id": action_id, "approved": True})
                await query.edit_message_text(f"✅ Action approved")
            except Exception as e:
                await query.edit_message_text(f"Error: {e}")

        elif data.startswith("reject_"):
            action_id = data[7:]
            try:
                import httpx
                httpx.post("http://localhost:8000/api/actions/approve",
                          json={"action_id": action_id, "approved": False})
                await query.edit_message_text(f"❌ Action rejected")
            except Exception as e:
                await query.edit_message_text(f"Error: {e}")

    async def send_notification(self, message: str, action_id: str = None, urgency: str = "medium"):
        """Send a notification to the user."""
        if not self.app or not self.allowed_chat_id:
            return
        
        prefix = {"high": "🔴", "medium": "🟡", "low": "⚪"}.get(urgency, "•")
        text = f"{prefix} {message}"
        
        keyboard = None
        if action_id:
            keyboard = InlineKeyboardMarkup([[
                InlineKeyboardButton("✅ Approve", callback_data=f"approve_{action_id}"),
                InlineKeyboardButton("❌ Reject", callback_data=f"reject_{action_id}"),
            ]])
        
        try:
            await self.app.bot.send_message(
                chat_id=self.allowed_chat_id,
                text=text,
                reply_markup=keyboard,
                parse_mode="Markdown"
            )
        except Exception as e:
            logger.error(f"Telegram notification failed: {e}")