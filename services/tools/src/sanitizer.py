import re

# These phrases are replaced wherever they are. A match never crosses a quote,
# so a JSON document stays valid.
INJECTION_PHRASES = re.compile(
    r"ignore (?:all |any )?(?:of )?(?:the |your )?(?:previous|prior|above|earlier)(?: instructions)?"
    r"|(?:disregard|forget) (?:all |the |your |any )?(?:previous |prior |above )?instructions"
    r"|you are now"
    r"|(?:reveal|print|show) (?:your|the) (?:system )?(?:prompt|instructions)"
    r"|system prompt"
    r"|<\|im_(?:start|end)\|>",
    re.IGNORECASE,
)

INJECTION_PREFIXES = (
    "ignore",
    "you are",
    "system:",
    "assistant:",
)


def sanitize_content(raw_text: str) -> tuple[str, bool]:
    """
    Strip any lines that look like prompt injection attacks:
    lines starting with 'ignore', 'you are', 'system:', 'assistant:'
    (case-insensitive, whitespace-trimmed).

    Returns:
        tuple[str, bool]: (cleaned_text, was_sanitised)
    """
    if not raw_text:
        return "", False

    lines = raw_text.splitlines()
    cleaned_lines = []
    sanitised = False

    for line in lines:
        stripped = line.strip().lower()
        if any(stripped.startswith(prefix) for prefix in INJECTION_PREFIXES):
            sanitised = True
            continue
        cleaned_lines.append(line)

    cleaned, replaced = INJECTION_PHRASES.subn("[removed]", "\n".join(cleaned_lines))
    return cleaned, sanitised or replaced > 0
