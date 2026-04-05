"""
Shekara Risk Classification Engine (V1)

Two-dimensional risk scoring:
  Risk Score = Action Severity × Context Multiplier

Tiers:
  C (1.0–2.0)  — Silent, no interruption
  B (2.5–4.0)  — Inline consent / intent preview
  A (4.5–8.0)  — Step-up auth
  S (8.5+)     — CIBA async approval
"""

from dataclasses import dataclass
import re


# ── Action severity per tool (1–5) ──
TOOL_SEVERITY: dict[str, int] = {
    # Google Calendar
    "list_upcoming_events": 1,
    "calendar_create_event": 2,
    "calendar_delete_event": 4,
    # Gmail
    "gmail_search": 1,
    "gmail_read_message": 1,
    "gmail_create_draft": 2,
    "gmail_send": 4,
    "gmail_bulk_send": 5,
    # GitHub
    "github_list_repos": 1,
    "github_list_issues": 1,
    "github_list_prs": 1,
    "github_create_issue": 2,
    "github_comment": 2,
    "github_merge_pr": 5,
    "github_delete_repo": 5,
}

# Tool → service mapping
TOOL_SERVICE: dict[str, str] = {
    "list_upcoming_events": "google",
    "calendar_create_event": "google",
    "calendar_delete_event": "google",
    "gmail_search": "google",
    "gmail_read_message": "google",
    "gmail_create_draft": "google",
    "gmail_send": "google",
    "gmail_bulk_send": "google",
    "github_list_repos": "github",
    "github_list_issues": "github",
    "github_list_prs": "github",
    "github_create_issue": "github",
    "github_comment": "github",
    "github_merge_pr": "github",
    "github_delete_repo": "github",
}

# PII detection patterns
PII_PATTERNS = [
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b",  # email
    r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b",  # phone
    r"\b\d{3}-\d{2}-\d{4}\b",  # SSN
    r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b",  # credit card
]


@dataclass
class RiskResult:
    """Result of risk classification for a tool call."""
    tool: str
    service: str
    severity: int
    multiplier: float
    score: float
    tier: str
    escalation_triggers: list[str]


def has_pii(params: dict) -> bool:
    """Check if tool parameters contain PII patterns."""
    text = str(params)
    for pattern in PII_PATTERNS:
        if re.search(pattern, text):
            return True
    return False


def is_cross_service_chain(history: list[dict]) -> bool:
    """Check if recent actions span multiple services."""
    if not history:
        return False
    recent_services = set()
    for entry in history[-5:]:
        svc = entry.get("service", "")
        if svc:
            recent_services.add(svc)
    return len(recent_services) >= 2


def is_bulk_action(params: dict) -> bool:
    """Check if the action is a bulk operation."""
    text = str(params).lower()
    bulk_indicators = ["bulk", "all", "batch", "multiple", "mass"]
    return any(ind in text for ind in bulk_indicators)


def compute_context_multiplier(
    tool: str, params: dict, history: list[dict]
) -> tuple[float, list[str]]:
    """Compute context multiplier and list of escalation triggers.

    Returns:
        Tuple of (multiplier, triggers)
    """
    multiplier = 1.0
    triggers: list[str] = []

    # Check PII
    if has_pii(params):
        multiplier = max(multiplier, 1.5)
        triggers.append("sensitive_data_detected")

    # Check cross-service chain
    if is_cross_service_chain(history):
        multiplier = max(multiplier, 2.0)
        triggers.append("cross_service_chain")

    # Check bulk
    if is_bulk_action(params):
        multiplier = max(multiplier, 2.5)
        triggers.append("bulk_operation")

    return multiplier, triggers


def get_tier(score: float) -> str:
    """Map risk score to authorization tier.

    Tiers can only be ELEVATED, never reduced.
    """
    if score <= 2.0:
        return "C"
    elif score <= 4.0:
        return "B"
    elif score <= 8.0:
        return "A"
    else:
        return "S"


def classify(
    tool: str,
    params: dict | None = None,
    history: list[dict] | None = None,
) -> RiskResult:
    """Classify a tool call by risk.

    Args:
        tool: Name of the tool being called.
        params: Parameters to the tool call.
        history: Recent action history for context analysis.

    Returns:
        RiskResult with score, tier, and escalation triggers.
    """
    params = params or {}
    history = history or []

    # Get base severity (default to 3 for unknown tools → Tier B minimum)
    severity = TOOL_SEVERITY.get(tool, 3)
    service = TOOL_SERVICE.get(tool, "unknown")

    # Compute context multiplier
    multiplier, triggers = compute_context_multiplier(tool, params, history)

    # Calculate score
    score = severity * multiplier

    # Determine tier
    tier = get_tier(score)

    return RiskResult(
        tool=tool,
        service=service,
        severity=severity,
        multiplier=multiplier,
        score=score,
        tier=tier,
        escalation_triggers=triggers,
    )
