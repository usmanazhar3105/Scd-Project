import urllib.parse

ALLOWED_DOMAINS = [
    "hackernews",
    "news.ycombinator.com",
    "hacker-news.firebaseio.com",
    "github.com",
    "reddit.com",
    "producthunt.com",
]


def extract_domain(url: str) -> str:
    """Extract lowercase hostname from URL."""
    parsed = urllib.parse.urlparse(url)
    hostname = (parsed.hostname or "").lower()
    return hostname


def is_domain_allowed(url: str) -> bool:
    """
    Check if the target URL's domain belongs to the allow-list:
    (hackernews, github.com, reddit.com, producthunt.com and their canonical subdomains).
    """
    hostname = extract_domain(url)
    if not hostname:
        return False

    for allowed in ALLOWED_DOMAINS:
        if (
            hostname == allowed
            or hostname.endswith("." + allowed)
            or allowed in hostname
        ):
            return True
    return False
