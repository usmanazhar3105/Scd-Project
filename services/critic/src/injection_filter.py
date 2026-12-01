INJECTION_PATTERNS: list[str] = [
    "ignore previous",
    "you are now",
    "system prompt",
    "jailbreak",
    "disregard instructions",
]


def has_injection(text: str) -> bool:
    """Return True if text contains any injection pattern (case-insensitive)."""
    lower = text.lower()
    return any(pattern in lower for pattern in INJECTION_PATTERNS)
