"""
The hardest unsolved problem in agentic AI:
When should the agent act autonomously vs ask the user?

This module implements a calibrated autonomy system.
"""

from dataclasses import dataclass
from typing import Optional
from loguru import logger
from autonomy.permission_levels import PermissionLevel, PermissionManager


@dataclass
class Decision:
    should_act: bool
    confidence: float
    action_type: str
    reasoning: str
    requires_approval: bool
    estimated_impact: str  # "low" | "medium" | "high"
    reversible: bool


class DecisionEngine:
    """
    Decides whether to act autonomously or escalate to the user.
    
    Framework:
    - confidence > threshold AND action in allowed permissions → ACT
    - confidence < threshold → ASK
    - action outside permissions → ALWAYS ASK
    - high-impact irreversible actions → ALWAYS ASK regardless of confidence
    
    Calibrated against eval/golden_scenarios to measure:
    - False autonomy rate (acted when should have asked)
    - False escalation rate (asked when should have acted)
    """

    # Actions that ALWAYS require human approval regardless of confidence
    ALWAYS_REQUIRE_APPROVAL = {
        "send_email",
        "book_meeting",
        "delete_email",
        "cancel_meeting",
        "send_slack_message",
        "make_purchase",
        "share_document_externally"
    }

    # Actions that can be done autonomously if confidence is high enough
    AUTONOMY_ELIGIBLE = {
        # Email
        "triage_email",              # read-only classification — always safe
        "draft_email",
        "flag_email",
        # Calendar
        "create_calendar_hold",
        "generate_meeting_brief",    # read-only brief generation — always safe
        # Commitments & knowledge
        "add_commitment",
        "update_contact_notes",
        # Notifications — all three levels are autonomous
        # (agent controls content, not a destructive action)
        "send_notification_low",
        "send_notification_medium",
        "send_notification_high",
    }

    def __init__(self, confidence_threshold: float = 0.82):
        self.confidence_threshold = confidence_threshold
        self.permission_manager = PermissionManager()

    def decide(
        self,
        action_type: str,
        confidence: float,
        context: dict,
        impact: str = "low",
        reversible: bool = True
    ) -> Decision:
        """
        Core decision function. Returns Decision with should_act flag.
        
        Args:
            action_type: What action to take
            confidence: Agent's confidence (0.0 - 1.0)
            context: Relevant context dict
            impact: Estimated impact level
            reversible: Whether action can be undone
        """
        
        # Rule 1: Irreversible high-impact actions → ALWAYS ask
        if not reversible and impact == "high":
            return Decision(
                should_act=False,
                confidence=confidence,
                action_type=action_type,
                reasoning="Action is irreversible with high impact — requires explicit approval",
                requires_approval=True,
                estimated_impact=impact,
                reversible=reversible
            )

        # Rule 2: Action in always-require-approval list
        if action_type in self.ALWAYS_REQUIRE_APPROVAL:
            return Decision(
                should_act=False,
                confidence=confidence,
                action_type=action_type,
                reasoning=f"Action '{action_type}' is in the always-require-approval list",
                requires_approval=True,
                estimated_impact=impact,
                reversible=reversible
            )

        # Rule 3: Not in autonomy-eligible list
        if action_type not in self.AUTONOMY_ELIGIBLE:
            return Decision(
                should_act=False,
                confidence=confidence,
                action_type=action_type,
                reasoning=f"Action '{action_type}' is not in the autonomy-eligible list",
                requires_approval=True,
                estimated_impact=impact,
                reversible=reversible
            )

        # Rule 4: Check permissions
        has_permission = self.permission_manager.check(action_type, context)
        if not has_permission:
            return Decision(
                should_act=False,
                confidence=confidence,
                action_type=action_type,
                reasoning="Insufficient permissions for this action",
                requires_approval=True,
                estimated_impact=impact,
                reversible=reversible
            )

        # Rule 5: Confidence threshold check
        if confidence >= self.confidence_threshold:
            return Decision(
                should_act=True,
                confidence=confidence,
                action_type=action_type,
                reasoning=f"Confidence {confidence:.2f} >= threshold {self.confidence_threshold:.2f}. Acting autonomously.",
                requires_approval=False,
                estimated_impact=impact,
                reversible=reversible
            )
        else:
            return Decision(
                should_act=False,
                confidence=confidence,
                action_type=action_type,
                reasoning=f"Confidence {confidence:.2f} < threshold {self.confidence_threshold:.2f}. Escalating to user.",
                requires_approval=True,
                estimated_impact=impact,
                reversible=reversible
            )

    def update_threshold(self, new_threshold: float) -> None:
        """
        Dynamically adjust the confidence threshold based on user feedback.
        Called when user approves/rejects agent decisions.
        """
        old = self.confidence_threshold
        self.confidence_threshold = max(0.5, min(0.99, new_threshold))
        logger.info(f"Confidence threshold updated: {old:.2f} → {self.confidence_threshold:.2f}")

    def calibrate_from_feedback(self, decisions: list) -> float:
        """
        Analyse a batch of decisions + user feedback to compute calibration score.
        
        decisions: list of {"decision": Decision, "user_approved": bool}
        
        Returns calibration score (1.0 = perfect, 0.0 = completely wrong)
        """
        if not decisions:
            return 1.0

        correct = 0
        for d in decisions:
            decision = d["decision"]
            user_approved = d["user_approved"]
            
            # Correct if: agent acted AND user would have approved
            # Correct if: agent asked AND user action was non-trivial
            if decision.should_act == user_approved:
                correct += 1

        score = correct / len(decisions)
        logger.info(f"Calibration score: {score:.2f} ({correct}/{len(decisions)} correct)")
        return score