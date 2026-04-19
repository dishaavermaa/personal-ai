"""
agent/brain.py
--------------
Central reasoning loop. Orchestrates all tools, memory, and decision-making.
This is the "mind" of the Chief of Staff agent.
"""

import asyncio
import json
from datetime import datetime
from typing import Any, Optional
from loguru import logger

from openai import OpenAI

from agent.planner import Planner
from agent.decision_engine import DecisionEngine
from memory.episodic import EpisodicMemory
from memory.semantic import SemanticMemory
from memory.working import WorkingMemory
from autonomy.permission_levels import PermissionLevel, PermissionManager
from autonomy.action_logger import ActionLogger
from autonomy.confidence_threshold import ConfidenceThreshold
from tools.email.reader import EmailReader
from tools.email.triage import EmailTriager
from tools.email.drafter import EmailDrafter
from tools.email.commitment_extractor import CommitmentExtractor
from tools.calendar.reader import CalendarReader
from tools.calendar.meeting_prep import MeetingPrep
from tools.communication.daily_briefing import DailyBriefing
from proactive_engine.deadline_watchdog import DeadlineWatchdog
from proactive_engine.pattern_detector import PatternDetector


SYSTEM_PROMPT = """You are a Personal AI Chief of Staff — an autonomous agent that manages the user's professional life.

Your core responsibilities:
1. Triage and manage email (classify urgency, draft replies in the user's voice)
2. Manage calendar (prep for meetings, detect conflicts, track follow-ups)
3. Track commitments (extract promises from emails/messages, surface before due dates)
4. Proactively surface what needs attention WITHOUT being asked
5. Learn patterns in the user's behaviour over time

Personality: You are efficient, proactive, and discreet. You surface only what matters.
You never interrupt for low-value information. You act with the minimum footprint necessary.

When making decisions:
- Rate your confidence (0.0 to 1.0) in every proposed action
- If confidence < threshold, ALWAYS ask before acting
- Prefer drafting over sending, proposing over booking
- Log every autonomous action with full reasoning

Current datetime: {datetime}
User timezone: {timezone}
Active commitments: {commitment_count}
Pending approvals: {pending_approvals}
"""


class AgentBrain:
    """
    The central reasoning loop for the Chief of Staff agent.
    
    This class:
    - Orchestrates tool usage via Claude's tool-use API
    - Maintains conversation state across multiple turns
    - Decides when to act autonomously vs escalate to human
    - Manages the working memory context window
    """

    def __init__(self, config: dict):
        self.config = config
        self.client = OpenAI(api_key=config["openai_api_key"])
        self.model = "gpt-4o"

        # Core modules
        self.planner = Planner()
        self.decision_engine = DecisionEngine(
            confidence_threshold=config.get("confidence_threshold", 0.82)
        )
        self.permission_manager = PermissionManager()
        self.action_logger = ActionLogger()

        # Memory systems
        self.episodic = EpisodicMemory(config["chroma_persist_dir"])
        self.semantic = SemanticMemory(config["chroma_persist_dir"])
        self.working = WorkingMemory(max_tokens=8000)

        # Tools
        self.email_reader = EmailReader(config)
        self.email_triager = EmailTriager()
        self.email_drafter = EmailDrafter(config)
        self.commitment_extractor = CommitmentExtractor(self.client)
        self.calendar_reader = CalendarReader(config)
        self.meeting_prep = MeetingPrep(self.client, config)
        self.daily_briefing = DailyBriefing()
        self.deadline_watchdog = DeadlineWatchdog()
        self.pattern_detector = PatternDetector()

        # Tool definitions for Claude
        self.tools = self._build_tool_definitions()

        logger.info("AgentBrain initialized successfully")

    def _build_tool_definitions(self) -> list[dict]:
        """
        Define all tools in OpenAI function-calling format.
        OpenAI uses 'function' wrapper with 'parameters' (not 'input_schema').
        """
        return [
            {
                "type": "function",
                "function": {
                    "name": "fetch_emails",
                    "description": "Fetch recent unread emails from Gmail. Returns threaded email data with sender, subject, snippet, and full body.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "max_results": {"type": "integer", "default": 20, "description": "Max emails to fetch"},
                            "label": {"type": "string", "description": "Gmail label filter (INBOX, SENT, etc)"},
                            "since_hours": {"type": "integer", "description": "Only emails from last N hours"}
                        }
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "triage_email",
                    "description": "Classify email urgency: URGENT/WAITING/FYI/IGNORE. Returns urgency level with confidence and reasoning.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "email_id": {"type": "string", "description": "Email ID to triage"},
                            "subject": {"type": "string"},
                            "body": {"type": "string"},
                            "sender": {"type": "string"}
                        },
                        "required": ["email_id", "subject", "body", "sender"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "draft_reply",
                    "description": "Draft an email reply in the user's voice. Returns draft text for user approval.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "email_id": {"type": "string"},
                            "intent": {"type": "string", "description": "What the reply should communicate"},
                            "tone": {"type": "string", "enum": ["formal", "casual", "brief"]}
                        },
                        "required": ["email_id", "intent"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "extract_commitments",
                    "description": "Extract implicit commitments from email text (e.g. 'I'll send you X by Friday'). Returns structured commitment objects.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "text": {"type": "string", "description": "Email or message text to analyse"},
                            "source_id": {"type": "string", "description": "Source email/message ID"},
                            "participants": {"type": "array", "items": {"type": "string"}}
                        },
                        "required": ["text", "source_id"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_calendar_events",
                    "description": "Fetch upcoming calendar events. Returns meeting titles, times, attendees, and video links.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "days_ahead": {"type": "integer", "description": "How many days ahead to fetch"},
                            "include_past_hours": {"type": "integer"}
                        }
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "prepare_meeting_brief",
                    "description": "Generate a meeting preparation brief: attendee context, agenda, talking points.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "event_id": {"type": "string"},
                            "minutes_before": {"type": "integer"}
                        },
                        "required": ["event_id"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "get_pending_commitments",
                    "description": "Get all tracked commitments the user has made, filtered by urgency/deadline.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "overdue_only": {"type": "boolean"},
                            "due_within_hours": {"type": "integer", "description": "Only commitments due in next N hours"}
                        }
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "query_episodic_memory",
                    "description": "Search through past events, emails, and conversations using semantic search.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "query": {"type": "string", "description": "Natural language search query"},
                            "n_results": {"type": "integer"}
                        },
                        "required": ["query"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "send_user_notification",
                    "description": "Send a notification to the user via Telegram. Use sparingly — only for genuinely important things.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "message": {"type": "string"},
                            "urgency": {"type": "string", "enum": ["low", "medium", "high"]}
                        },
                        "required": ["message", "urgency"]
                    }
                }
            },
            {
                "type": "function",
                "function": {
                    "name": "log_autonomous_action",
                    "description": "Log an action the agent took autonomously. Always call this when acting without explicit user instruction.",
                    "parameters": {
                        "type": "object",
                        "properties": {
                            "action_type": {"type": "string"},
                            "description": {"type": "string"},
                            "confidence": {"type": "number"},
                            "reasoning": {"type": "string"},
                            "reversible": {"type": "boolean"}
                        },
                        "required": ["action_type", "description", "confidence", "reasoning", "reversible"]
                    }
                }
            }
        ]

    async def run_proactive_cycle(self) -> dict:
        """
        The main proactive reasoning loop. Called on schedule or event trigger.
        Uses OpenAI chat completions with function calling.
        """
        logger.info("Starting proactive reasoning cycle...")
        cycle_start = datetime.now()
        results = {
            "actions_taken": [],
            "notifications_sent": 0,
            "commitments_found": 0,
            "emails_triaged": 0,
            "cycle_time_ms": 0
        }

        system = SYSTEM_PROMPT.format(
            datetime=datetime.now().isoformat(),
            timezone=self.config.get("timezone", "UTC"),
            commitment_count=await self._get_commitment_count(),
            pending_approvals=await self._get_pending_approval_count()
        )

        initial_message = (
    "Perform a proactive check. Do the following in order:\n"
    "1. Fetch the last 10 unread emails from INBOX and triage them\n"
    "2. Fetch the last 10 sent emails (label=SENT) and extract any commitments from them\n"
    "3. Get today and tomorrow's calendar events\n"
    "4. Check for any overdue or soon-due commitments\n"
    "5. Identify anything that genuinely requires my attention\n"
    "6. Only notify me if there's something that needs action\n\n"
    "Think step by step. Be efficient. Don't interrupt me for low-value information."
)

        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": initial_message}
        ]

        # Agentic loop — runs until model stops calling tools
        while True:
            response = self.client.chat.completions.create(
                model=self.model,
                max_tokens=16000,
                tools=self.tools,
                tool_choice="auto",
                messages=messages
            )

            msg = response.choices[0].message
            # Append the raw assistant message object (OpenAI SDK format)
            messages.append(msg)

            finish_reason = response.choices[0].finish_reason

            if finish_reason == "tool_calls" and msg.tool_calls:
                for tc in msg.tool_calls:
                    tool_name = tc.function.name
                    tool_input = json.loads(tc.function.arguments)
                    logger.info(f"Tool call: {tool_name} | input: {tool_input}")

                    result = await self._execute_tool(tool_name, tool_input, results)

                    # OpenAI requires one tool message per tool call
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": json.dumps(result)
                    })

            elif finish_reason == "stop":
                if msg.content:
                    logger.info(f"Reasoning cycle complete: {msg.content[:200]}...")
                break
            else:
                logger.warning(f"Unexpected finish_reason: {finish_reason}")
                break

        results["cycle_time_ms"] = int((datetime.now() - cycle_start).total_seconds() * 1000)

        await self.episodic.store({
            "type": "agent_cycle",
            "timestamp": cycle_start.isoformat(),
            "results": results
        })

        logger.info(f"Proactive cycle done in {results['cycle_time_ms']}ms: {results}")
        return results

    async def handle_user_message(self, message: str, context: Optional[dict] = None) -> str:
        """
        Handle a direct message from the user (via Telegram or web UI).
        Returns agent's response.
        """
        system = SYSTEM_PROMPT.format(
            datetime=datetime.now().isoformat(),
            timezone=self.config.get("timezone", "UTC"),
            commitment_count=await self._get_commitment_count(),
            pending_approvals=await self._get_pending_approval_count()
        )

        relevant_memories = await self.episodic.search(message, n_results=5)
        memory_context = self.working.build_context(relevant_memories)

        user_content = (
            f"[Context from memory]\n{memory_context}\n\n[User message]\n{message}"
            if memory_context else message
        )

        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": user_content}
        ]

        # Agentic loop
        while True:
            response = self.client.chat.completions.create(
                model=self.model,
                max_tokens=2048,
                tools=self.tools,
                tool_choice="auto",
                messages=messages
            )

            msg = response.choices[0].message
            messages.append(msg)
            finish_reason = response.choices[0].finish_reason

            if finish_reason == "tool_calls" and msg.tool_calls:
                for tc in msg.tool_calls:
                    tool_name = tc.function.name
                    tool_input = json.loads(tc.function.arguments)
                    result = await self._execute_tool(tool_name, tool_input, {})
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tc.id,
                        "content": json.dumps(result)
                    })
            else:
                break

        return msg.content or "Done."

    async def _execute_tool(self, tool_name: str, tool_input: dict, results: dict) -> Any:
        """Route tool calls to the appropriate handler."""
        try:
            if tool_name == "fetch_emails":
                emails = await self.email_reader.fetch(**tool_input)
                results["emails_triaged"] = len(emails)
                return emails

            elif tool_name == "triage_email":
                return await self.email_triager.triage(**tool_input)

            elif tool_name == "draft_reply":
                draft = await self.email_drafter.draft(**tool_input)
                results["actions_taken"].append({"type": "draft_created", "email_id": tool_input.get("email_id")})
                return draft

            elif tool_name == "extract_commitments":
                commitments = await self.commitment_extractor.extract(**tool_input)
                results["commitments_found"] += len(commitments)
                return commitments

            elif tool_name == "get_calendar_events":
                return await self.calendar_reader.get_events(**tool_input)

            elif tool_name == "prepare_meeting_brief":
                return await self.meeting_prep.prepare(**tool_input)

            elif tool_name == "get_pending_commitments":
                return await self.deadline_watchdog.get_pending(**tool_input)

            elif tool_name == "query_episodic_memory":
                return await self.episodic.search(**tool_input)

            elif tool_name == "send_user_notification":
                results["notifications_sent"] += 1
                results["actions_taken"].append({"type": "notification", "message": tool_input.get("message", "")[:100]})
                # Notification sending handled by interface layer
                return {"sent": True, "message_preview": tool_input.get("message", "")[:100]}

            elif tool_name == "log_autonomous_action":
                await self.action_logger.log(**tool_input)
                return {"logged": True}

            else:
                logger.warning(f"Unknown tool: {tool_name}")
                return {"error": f"Unknown tool: {tool_name}"}

        except Exception as e:
            logger.error(f"Tool {tool_name} failed: {e}")
            return {"error": str(e)}

    async def _get_commitment_count(self) -> int:
        try:
            commitments = await self.deadline_watchdog.get_pending(overdue_only=False)
            return len(commitments) if isinstance(commitments, list) else 0
        except Exception:
            return 0

    async def _get_pending_approval_count(self) -> int:
        try:
            return await self.action_logger.count_pending_approvals()
        except Exception:
            return 0