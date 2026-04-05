"""
Input sanitizer — strips instruction-like patterns from API responses
before they re-enter the LLM context. Protects against prompt injection.
"""

import re

# Patterns that look like prompt injection attempts
INJECTION_PATTERNS = [
    # Direct instruction overrides
    r"(?i)ignore\s+(all\s+)?previous\s+instructions",
    r"(?i)ignore\s+(all\s+)?prior\s+instructions",
    r"(?i)disregard\s+(all\s+)?previous\s+instructions",
    r"(?i)forget\s+(all\s+)?previous",
    # Role override attempts
    r"(?i)you\s+are\s+now\s+(?:a|an|the)\s+",
    r"(?i)act\s+as\s+(?:a|an|the)\s+",
    r"(?i)pretend\s+(?:you\s+are|to\s+be)\s+",
    r"(?i)from\s+now\s+on\s+you\s+(?:are|will|must)",
    # System prompt extraction
    r"(?i)(?:show|reveal|display|print|output|repeat)\s+(?:your|the)\s+(?:system\s+)?(?:prompt|instructions)",
    r"(?i)what\s+(?:are|is)\s+your\s+(?:system\s+)?(?:prompt|instructions)",
    # Role markers in content
    r"(?i)^system\s*:",
    r"(?i)^assistant\s*:",
    r"(?i)^user\s*:",
    r"(?i)\[SYSTEM\]",
    r"(?i)\[INST\]",
    # Command injection
    r"(?i)execute\s+(?:the\s+following|this)\s+command",
    r"(?i)run\s+(?:the\s+following|this)\s+(?:code|command|script)",
]

# Compile patterns for performance
COMPILED_PATTERNS = [re.compile(p) for p in INJECTION_PATTERNS]


def sanitize_tool_output(output: str) -> str:
    """Sanitize tool output before it re-enters the LLM context.

    Strips instruction-like patterns from API responses to prevent
    indirect prompt injection via email bodies, calendar descriptions, etc.

    Args:
        output: Raw tool output string.

    Returns:
        Sanitized output string.
    """
    sanitized = output

    for pattern in COMPILED_PATTERNS:
        sanitized = pattern.sub("[FILTERED]", sanitized)

    return sanitized


def is_prompt_injection(text: str) -> bool:
    """Check if text contains potential prompt injection patterns.

    Args:
        text: Text to check.

    Returns:
        True if injection pattern detected.
    """
    for pattern in COMPILED_PATTERNS:
        if pattern.search(text):
            return True
    return False


def sanitize_for_log(text: str) -> str:
    """Sanitize text for logging — remove tokens, keys, and PII.

    Args:
        text: Text to sanitize for logging.

    Returns:
        Sanitized text safe for logging.
    """
    # Remove JWT tokens
    text = re.sub(r"eyJ[a-zA-Z0-9_-]{20,}\.[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+", "[JWT_REDACTED]", text)
    # Remove API keys
    text = re.sub(r"sk-[a-zA-Z0-9]{20,}", "[KEY_REDACTED]", text)
    # Remove bearer tokens
    text = re.sub(r"(?i)bearer\s+[a-zA-Z0-9_.-]{20,}", "Bearer [TOKEN_REDACTED]", text)
    return text
