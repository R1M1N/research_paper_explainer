"""
Zenith Browser Agent — Action Guards
======================================
From magentic-ui: Block or pause on dangerous actions.

Guards prevent the agent from:
  - Clicking "Delete", "Remove", "Confirm Order" without permission
  - Submitting forms on sensitive pages (banking, email)
  - Navigating to URLs that look like admin panels
  - Typing passwords or credit card numbers

Usage:
    guard = ActionGuard()
    result = guard.check(action, current_url)
    if result.blocked:
        print(f"BLOCKED: {result.reason}")
    elif result.needs_approval:
        user_says_ok = input(f"Allow '{result.description}'? (y/n) ")
"""

import re
from dataclasses import dataclass
from typing import Optional, List
from .actions import ParsedAction, ActionType


@dataclass
class GuardResult:
    """Result of a guard check."""
    allowed: bool = True
    blocked: bool = False
    needs_approval: bool = False
    reason: str = ""
    description: str = ""


class ActionGuard:
    """
    Safety layer that checks actions before execution.
    """

    # Words that indicate dangerous actions
    DANGEROUS_BUTTON_TEXTS = [
        "delete", "remove", "cancel subscription", "close account",
        "confirm order", "place order", "checkout", "pay now",
        "submit payment", "deactivate", "unsubscribe", "terminate",
        "send money", "transfer funds", "approve transaction",
        "captcha", "verify you are human", "verify identity", "i'm not a robot",
    ]

    # URL patterns that require extra caution
    SENSITIVE_URL_PATTERNS = [
        r".*admin.*", r".*dashboard.*", r".*settings.*",
        r".*account.*delete.*", r".*billing.*",
        r".*payment.*", r".*checkout.*",
        r".*bank.*", r".*paypal.*",
    ]

    # Never type these patterns (looks like sensitive data)
    SENSITIVE_INPUT_PATTERNS = [
        r"\b\d{16}\b",           # Credit card numbers
        r"\b\d{3,4}\b",          # CVV (only if near a card field)
        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",  # Email (warning only)
        r"password",             # Literal word "password"
        r"\b\d{9,11}\b",        # Phone/SSN-like numbers
    ]

    def __init__(self, interactive: bool = True):
        """
        Args:
            interactive: If True, prompt user for approval on risky actions.
                        If False, auto-block risky actions.
        """
        self.interactive = interactive
        self._approved_patterns: List[str] = []  # User pre-approved patterns

    def check(
        self,
        action: ParsedAction,
        current_url: str = "",
        element_text: str = "",
    ) -> GuardResult:
        """
        Check if an action is safe to execute.
        
        Args:
            action: The parsed action to check
            current_url: Current page URL
            element_text: Text of the element being interacted with
            
        Returns:
            GuardResult indicating if the action is allowed
        """
        # 1. Check for dangerous button clicks
        if action.action_type == ActionType.CLICK and element_text:
            text_lower = element_text.lower()
            for danger_word in self.DANGEROUS_BUTTON_TEXTS:
                if danger_word in text_lower:
                    return GuardResult(
                        allowed=False,
                        needs_approval=True,
                        reason=f"Clicking '{element_text}' looks dangerous",
                        description=f"CLICK on '{element_text}' at {action.coordinates}",
                    )

        # 2. Check for sensitive URLs
        if current_url:
            for pattern in self.SENSITIVE_URL_PATTERNS:
                if re.match(pattern, current_url, re.IGNORECASE):
                    if action.action_type in (ActionType.CLICK, ActionType.TYPE):
                        return GuardResult(
                            allowed=False,
                            needs_approval=True,
                            reason=f"Interacting on sensitive page: {current_url}",
                            description=f"{action.action_type.value} on {current_url}",
                        )

        # 3. Check for sensitive text input
        if action.action_type == ActionType.TYPE and action.text:
            for pattern in self.SENSITIVE_INPUT_PATTERNS:
                if re.search(pattern, action.text, re.IGNORECASE):
                    return GuardResult(
                        allowed=False,
                        blocked=True,
                        reason=f"Typing sensitive data: '{action.text[:20]}...'",
                        description=f"TYPE '{action.text[:30]}' (looks like sensitive data)",
                    )

        # 4. Check for navigation to suspicious URLs
        if action.action_type == ActionType.NAVIGATE and action.text:
            url = action.text.lower()
            if any(x in url for x in ["admin", "delete", "payment", "bank"]):
                return GuardResult(
                    allowed=False,
                    needs_approval=True,
                    reason=f"Navigating to suspicious URL: {action.text}",
                    description=f"NAVIGATE to {action.text}",
                )

        # All clear
        return GuardResult(allowed=True)

    async def request_approval(self, result: GuardResult) -> bool:
        """
        Ask the user for approval on a risky action.
        Returns True if approved.
        """
        if not self.interactive:
            print(f"🛡️ AUTO-BLOCKED: {result.reason}")
            return False

        print(f"\n🛡️ ACTION GUARD — Approval Required:")
        print(f"   Action: {result.description}")
        print(f"   Reason: {result.reason}")

        try:
            response = input("   Allow this action? (y/n): ").strip().lower()
            return response in ("y", "yes")
        except EOFError:
            return False
