"""
Wakes up the agent on schedule and event triggers.
This is what makes the agent PROACTIVE rather than reactive.

Triggers:
- Cron: 7am daily briefing
- Cron: every 30 min email check
- Event: new email arrives (webhook)
- Event: meeting T-30 minutes
- Event: user message (immediate)
"""

import asyncio
from datetime import datetime
from typing import Callable, Awaitable
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger
from loguru import logger
import pytz


class AgentScheduler:
    def __init__(self, brain, config: dict):
        self.brain = brain
        self.config = config
        self.timezone = pytz.timezone(config.get("timezone", "Asia/Kolkata"))
        self.scheduler = AsyncIOScheduler(timezone=self.timezone)
        self._setup_jobs()

    def _setup_jobs(self):
        wake_hour = self.config.get("agent_wake_hour", 7)

        # Daily morning briefing
        self.scheduler.add_job(
            self._morning_briefing,
            CronTrigger(hour=wake_hour, minute=0, timezone=self.timezone),
            id="morning_briefing",
            name="Morning Briefing",
            replace_existing=True
        )

        # Email check every 30 minutes
        self.scheduler.add_job(
            self._email_check,
            IntervalTrigger(minutes=30),
            id="email_check",
            name="Email Check",
            replace_existing=True
        )

        # Commitment deadline watchdog every hour
        self.scheduler.add_job(
            self._commitment_check,
            IntervalTrigger(hours=1),
            id="commitment_check",
            name="Commitment Watchdog",
            replace_existing=True
        )

        # Meeting prep check every 15 minutes
        self.scheduler.add_job(
            self._meeting_prep_check,
            IntervalTrigger(minutes=15),
            id="meeting_prep",
            name="Meeting Prep Check",
            replace_existing=True
        )

        logger.info("Scheduler jobs configured")

    def start(self):
        self.scheduler.start()
        logger.info("AgentScheduler started")

    def stop(self):
        self.scheduler.shutdown()
        logger.info("AgentScheduler stopped")

    async def _morning_briefing(self):
        logger.info("Trigger: Morning briefing")
        try:
            await self.brain.run_proactive_cycle()
        except Exception as e:
            logger.error(f"Morning briefing failed: {e}")

    async def _email_check(self):
        logger.info("Trigger: Email check")
        try:
            result = await self.brain.handle_user_message(
                "Check for any urgent emails that arrived in the last 30 minutes. "
                "Only notify me if something genuinely needs my attention."
            )
            logger.debug(f"Email check result: {result[:200] if result else 'No action'}")
        except Exception as e:
            logger.error(f"Email check failed: {e}")

    async def _commitment_check(self):
        logger.info("Trigger: Commitment check")
        try:
            result = await self.brain.handle_user_message(
                "Check for any commitments due in the next 24 hours. "
                "Surface them if I haven't already been notified."
            )
        except Exception as e:
            logger.error(f"Commitment check failed: {e}")

    async def _meeting_prep_check(self):
        logger.info("Trigger: Meeting prep check")
        try:
            result = await self.brain.handle_user_message(
                "Is there a meeting starting in the next 30 minutes that I haven't been briefed on yet? "
                "If so, prepare a brief."
            )
        except Exception as e:
            logger.error(f"Meeting prep check failed: {e}")

    async def handle_email_webhook(self, email_data: dict):
        """Called when a new email arrives via Gmail push notification."""
        logger.info(f"Webhook: New email from {email_data.get('from', 'unknown')}")
        try:
            await self.brain.handle_user_message(
                f"A new email just arrived from {email_data.get('from')} "
                f"with subject: '{email_data.get('subject')}'. "
                "Is this urgent? Should I do anything with it?"
            )
        except Exception as e:
            logger.error(f"Email webhook handler failed: {e}")