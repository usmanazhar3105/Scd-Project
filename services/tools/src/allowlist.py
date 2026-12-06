import urllib.parse

ALLOWED_DOMAINS = [
    "news.ycombinator.com",
    "hacker-news.firebaseio.com",
    "hn.algolia.com",
    "github.com",
    "reddit.com",
    "producthunt.com",
    "api.stackexchange.com",
    "dev.to",
]


def extract_domain(url: str) -> str:
    """Extract lowercase hostname from URL."""
    parsed = urllib.parse.urlparse(url)
    hostname = (parsed.hostname or "").lower()
    return hostname


def is_domain_allowed(url: str) -> bool:
    """
    A URL is allowed when its host is a listed domain or a subdomain of one.
    """
    hostname = extract_domain(url)
    if not hostname:
        return False

    for allowed in ALLOWED_DOMAINS:
        if hostname == allowed or hostname.endswith("." + allowed):
            return True
    return False
