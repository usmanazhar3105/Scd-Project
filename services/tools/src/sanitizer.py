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

    return "\n".join(cleaned_lines), sanitised
