"""
Shekara Audit Logger — logs every tool call with risk classification.

In-memory store for MVP. Every action is logged with:
- Timestamp, user, tool, service, tier, scopes, result, approval status
- PII redaction at write time (emails partially masked, no raw tokens)
"""

import re
import uuid
from datetime import datetime, timezone
from dataclasses import dataclass, field, asdict

from app.core.risk_engine import classify, TOOL_SERVICE


@dataclass
class AuditEntry:
    """Single audit log entry."""
    id: str
    timestamp: str
    user_id: str
    tool: str
    service: str
    action_severity: int
    context_multiplier: float
    risk_score: float
    tier: str
    scopes_used: list[str]
    agent: str
    auth_method: str
    user_approved: bool
    params: dict
    result: str
    escalation_triggers: list[str]
    duration_ms: int


# ── PII Redaction ──

EMAIL_PATTERN = re.compile(r"([a-zA-Z0-9._%+-])([a-zA-Z0-9._%+-]*)(@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})")
PHONE_PATTERN = re.compile(r"\b(\d{3})[-.]?(\d{3})[-.]?(\d{4})\b")


def redact_pii(text: str) -> str:
    """Redact PII from text — partially mask emails and phones."""
    text = EMAIL_PATTERN.sub(r"\1***\3", text)
    text = PHONE_PATTERN.sub(r"\1-***-****", text)
    # Remove anything that looks like a token
    text = re.sub(r"(eyJ[a-zA-Z0-9_-]{20,})", "[REDACTED_TOKEN]", text)
    text = re.sub(r"(sk-[a-zA-Z0-9]{20,})", "[REDACTED_KEY]", text)
    return text


def redact_params(params: dict) -> dict:
    """Redact PII from tool parameters."""
    redacted = {}
    for key, value in params.items():
        if isinstance(value, str):
            redacted[key] = redact_pii(value)
        elif isinstance(value, dict):
            redacted[key] = redact_params(value)
        else:
            redacted[key] = value
    return redacted


# ── Agent type from tier ──

TIER_TO_AGENT = {
    "C": "reader",
    "B": "writer",
    "A": "writer",
    "S": "admin",
}

TIER_TO_AUTH = {
    "C": "token_vault_silent",
    "B": "token_vault_consent",
    "A": "step_up",
    "S": "ciba",
}


class AuditLogger:
    """In-memory audit logger for MVP."""

    def __init__(self):
        self._entries: list[AuditEntry] = []

    def log(
        self,
        tool: str,
        user_id: str = "anonymous",
        params: dict | None = None,
        result: str = "success",
        user_approved: bool = True,
        duration_ms: int = 0,
        history: list[dict] | None = None,
    ) -> AuditEntry:
        """Log a tool call with risk classification.

        Args:
            tool: Name of the tool called.
            user_id: Auth0 user ID.
            params: Tool parameters (will be PII-redacted).
            result: "success" or "error".
            user_approved: Whether user approved the action.
            duration_ms: Execution time in milliseconds.
            history: Recent action history for context analysis.

        Returns:
            The created AuditEntry.
        """
        params = params or {}
        risk = classify(tool, params, history or [])

        # Determine scopes used based on tool
        scopes_map = {
            "list_upcoming_events": ["calendar.readonly"],
            "calendar_create_event": ["calendar.events"],
            "gmail_search": ["gmail.readonly"],
            "gmail_read_message": ["gmail.readonly"],
            "gmail_send": ["gmail.send"],
            "github_list_repos": ["repo:read"],
            "github_list_issues": ["repo:read"],
            "github_list_prs": ["repo:read"],
            "github_create_issue": ["repo:write"],
        }

        entry = AuditEntry(
            id=str(uuid.uuid4()),
            timestamp=datetime.now(timezone.utc).isoformat(),
            user_id=user_id,
            tool=tool,
            service=risk.service,
            action_severity=risk.severity,
            context_multiplier=risk.multiplier,
            risk_score=risk.score,
            tier=risk.tier,
            scopes_used=scopes_map.get(tool, []),
            agent=TIER_TO_AGENT.get(risk.tier, "reader"),
            auth_method=TIER_TO_AUTH.get(risk.tier, "token_vault_silent"),
            user_approved=user_approved,
            params=redact_params(params),
            result=result,
            escalation_triggers=risk.escalation_triggers,
            duration_ms=duration_ms,
        )

        self._entries.append(entry)
        return entry

    def get_entries(
        self,
        tier: str | None = None,
        service: str | None = None,
        limit: int = 50,
    ) -> list[dict]:
        """Get audit entries with optional filters.

        Args:
            tier: Filter by tier (C, B, A, S).
            service: Filter by service (google, github).
            limit: Maximum entries to return.

        Returns:
            List of audit entry dicts.
        """
        filtered = self._entries

        if tier:
            filtered = [e for e in filtered if e.tier == tier.upper()]
        if service:
            filtered = [e for e in filtered if e.service == service.lower()]

        # Return most recent first
        return [asdict(e) for e in reversed(filtered[:limit])]

    def get_stats(self) -> dict:
        """Get summary statistics."""
        total = len(self._entries)
        by_tier = {"C": 0, "B": 0, "A": 0, "S": 0}
        by_service = {}

        for e in self._entries:
            by_tier[e.tier] = by_tier.get(e.tier, 0) + 1
            by_service[e.service] = by_service.get(e.service, 0) + 1

        return {
            "total_actions": total,
            "by_tier": by_tier,
            "by_service": by_service,
        }

    @property
    def count(self) -> int:
        return len(self._entries)


# Global singleton
audit_logger = AuditLogger()
