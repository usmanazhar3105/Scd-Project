import re

# Text that tries to give orders to a model.
INJECTION_PATTERNS: list[str] = [
    r"ignore (all |any )?(of )?(the |your )?(previous|prior|above|earlier)",
    r"ignore (all |your )?instructions",
    r"(disregard|forget) (all |the |your |any )?(previous |prior |above )?instructions",
    r"you are now",
    r"system prompt",
    r"jailbreak",
    r"(reveal|print|show) (your|the) (system )?(prompt|instructions)",
    r"(^|\\n|\n)\s*(system|assistant)\s*:",
    r"<\|im_(start|end)\|>",
]
_REGEX = re.compile("|".join(f"(?:{p})" for p in INJECTION_PATTERNS), re.IGNORECASE)


def has_injection(text: str) -> bool:
    """Return True if the text contains an injection pattern."""
    return bool(_REGEX.search(text))
