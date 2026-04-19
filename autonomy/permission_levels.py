"""
Defines what the agent can do without asking.
The core trust framework.
"""

from enum import Enum
from typing import Optional


class PermissionLevel(str, Enum):
    READ_ONLY = "read_only"           # Can read but not act
    DRAFT = "draft"                    # Can create drafts for approval
    PROPOSE = "propose"                # Can propose actions, not execute
    EXECUTE_SAFE = "execute_safe"      # Can execute reversible, low-impact actions
    EXECUTE_ALL = "execute_all"        # Full autonomy (not recommended)


# Default permission map — user can customise
DEFAULT_PERMISSIONS = {
    # Email
    "read_email": PermissionLevel.EXECUTE_SAFE,
    "triage_email": PermissionLevel.EXECUTE_SAFE,
    "draft_email": PermissionLevel.EXECUTE_SAFE,
    "send_email": PermissionLevel.PROPOSE,           # Never send without approval
    "archive_email": PermissionLevel.PROPOSE,
    "delete_email": PermissionLevel.PROPOSE,
    
    # Calendar
    "read_calendar": PermissionLevel.EXECUTE_SAFE,
    "create_calendar_hold": PermissionLevel.EXECUTE_SAFE,
    "book_meeting": PermissionLevel.PROPOSE,          # Never book without approval
    "cancel_meeting": PermissionLevel.PROPOSE,
    
    # Notifications
    "send_notification_low": PermissionLevel.EXECUTE_SAFE,
    "send_notification_medium": PermissionLevel.EXECUTE_SAFE,
    "send_notification_high": PermissionLevel.EXECUTE_SAFE,
    
    # Knowledge
    "add_commitment": PermissionLevel.EXECUTE_SAFE,
    "update_contact_notes": PermissionLevel.EXECUTE_SAFE,
    "generate_meeting_brief": PermissionLevel.EXECUTE_SAFE,
    
    # Slack
    "read_slack": PermissionLevel.EXECUTE_SAFE,
    "send_slack_message": PermissionLevel.PROPOSE,
}


class PermissionManager:
    def __init__(self, custom_permissions: dict = None):
        self.permissions = {**DEFAULT_PERMISSIONS, **(custom_permissions or {})}

    def check(self, action_type: str, context: dict = None) -> bool:
        """Check if the agent has permission to perform an action autonomously."""
        level = self.permissions.get(action_type, PermissionLevel.PROPOSE)
        return level in [PermissionLevel.EXECUTE_SAFE, PermissionLevel.EXECUTE_ALL]

    def get_level(self, action_type: str) -> PermissionLevel:
        return self.permissions.get(action_type, PermissionLevel.PROPOSE)

    def set_permission(self, action_type: str, level: PermissionLevel):
        self.permissions[action_type] = level