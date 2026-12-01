import html
import re

from src.config import settings

# Regex to strip script and style tags along with their inner content
SCRIPT_STYLE_PATTERN = re.compile(r"<(script|style)[^>]*>.*?</\1>", re.IGNORECASE | re.DOTALL)
# Regex to strip all other HTML tags
HTML_TAG_PATTERN = re.compile(r"<[^>]+>")
# Regex to normalize whitespace
WHITESPACE_PATTERN = re.compile(r"[ \t]+")
MULTIPLE_NEWLINES_PATTERN = re.compile(r"\n{3,}")


def strip_html(text: str) -> str:
    """Strip script/style tags, all other HTML tags, and unescape HTML entities."""
    if not text:
        return ""
    unescaped = html.unescape(text)
    without_scripts = SCRIPT_STYLE_PATTERN.sub("", unescaped)
    clean = HTML_TAG_PATTERN.sub("", without_scripts)
    return clean


def normalize_whitespace(text: str) -> str:
    """Normalize internal spacing and clean redundant blank lines."""
    if not text:
        return ""
    # Collapse multiple inline spaces
    lines = [WHITESPACE_PATTERN.sub(" ", line).strip() for line in text.splitlines()]
    joined = "\n".join(lines)
    # Collapse 3+ newlines into 2
    return MULTIPLE_NEWLINES_PATTERN.sub("\n\n", joined).strip()


def truncate_text(text: str, max_chars: int = settings.MAX_TEXT_LENGTH) -> str:
    """Truncate text to max_chars cleanly at the nearest word boundary."""
    if len(text) <= max_chars:
        return text

    truncated = text[:max_chars]
    # Find last space to avoid cutting mid-word
    last_space = truncated.rfind(" ")
    if last_space > int(max_chars * 0.8):
        truncated = truncated[:last_space]

    return truncated.rstrip() + "..."


def clean_raw_text(text: str, max_chars: int = settings.MAX_TEXT_LENGTH) -> str:
    """Full cleaning pipeline: strip HTML -> normalize whitespace -> truncate to 2000 chars."""
    no_html = strip_html(text)
    normalized = normalize_whitespace(no_html)
    return truncate_text(normalized, max_chars=max_chars)
