import random
from datetime import UTC, datetime, timedelta
from typing import Any

DOMAINS = [
    "devtools",
    "b2b-saas",
    "fintech",
    "ai-agents",
    "database",
    "cybersecurity",
    "edtech",
    "healthtech",
]
SOURCES = ["hackernews", "github", "reddit"]
STAGES = ["idea", "mvp", "early_traction", "growth", "validation"]

TEMPLATES = [
    {
        "title_pattern": "{tool_name} – Automated {domain_term} Guardian for {target_user}",
        "problem_pattern": "{target_user} lose 15+ hours weekly struggling with manual {problem_term}. Current solutions like {competitor} are overly complex and expensive.",
        "one_liner_pattern": "An autonomous {domain_term} agent that prevents {problem_term} in production.",
    },
    {
        "title_pattern": "Show HN: {tool_name} – Zero-configuration {domain_term} Platform",
        "problem_pattern": "Deploying and monitoring {problem_term} requires fragmented tools. Developers waste sprint bandwidth configuring pipelines.",
        "one_liner_pattern": "Next-generation developer infrastructure for painless {domain_term}.",
    },
    {
        "title_pattern": "How we built {tool_name} to solve {problem_term} for {target_user}",
        "problem_pattern": "We interviewed 40 engineering leads who dread {problem_term}. No existing tool provided real-time alerts without high false-positives.",
        "one_liner_pattern": "The easiest way for {target_user} to eliminate {problem_term}.",
    },
]

TOOL_NAMES = [
    "QueryShield",
    "TraceGuard",
    "PostgresPulse",
    "AgentAudit",
    "APIPatrol",
    "CacheWatch",
    "InfraWeave",
    "SchemaSync",
    "FastBench",
    "LogSynthesizer",
    "VectorSentry",
    "MetricForge",
    "CloudCostGuard",
    "DiffLens",
    "DevOpsRelay",
]

TARGET_USERS = [
    "PostgreSQL DBAs",
    "DevOps Engineers",
    "Platform Engineers",
    "B2B SaaS Founders",
    "Backend Leads",
    "MLOps Teams",
    "Site Reliability Engineers",
]

DOMAIN_TERMS = [
    "query optimization",
    "slow query interceptor",
    "CI/CD schema validator",
    "agentic evaluation harness",
    "distributed tracing",
    "incident postmortem generator",
]

PROBLEM_TERMS = [
    "slow unindexed table joins",
    "cascading cloud cost overruns",
    "unobserved LLM hallucinations in production",
    "flaky integration tests",
]


def generate_seed_raw_items(count: int = 1500) -> list[dict[str, Any]]:
    """
    Generate synthetic yet realistic raw items distributed across
    the 3 required sources: hackernews, github, and reddit.
    """
    items: list[dict[str, Any]] = []
    base_time = datetime.now(UTC)

    for i in range(count):
        source = SOURCES[i % len(SOURCES)]
        tool = f"{random.choice(TOOL_NAMES)}-{i + 1}"
        user = random.choice(TARGET_USERS)
        domain = random.choice(DOMAIN_TERMS)
        problem = random.choice(PROBLEM_TERMS)
        tpl = random.choice(TEMPLATES)

        title = tpl["title_pattern"].format(
            tool_name=tool, domain_term=domain, target_user=user, problem_term=problem
        )
        problem_desc = tpl["problem_pattern"].format(
            target_user=user,
            problem_term=problem,
            competitor="Datadog",
            domain_term=domain,
        )
        one_liner = tpl["one_liner_pattern"].format(
            domain_term=domain, problem_term=problem, target_user=user
        )

        if source == "hackernews":
            url = f"https://news.ycombinator.com/item?id=38000000{i}"
            body = (
                f"{title}\n\n{problem_desc}\n\n"
                f"<p>We built this because our own engineering team was suffering from {problem}.</p>"
                f"<p>Check out the live sandbox at https://{tool.lower()}.io</p>\n\n"
                f"Score: {random.randint(25, 450)} | Comments: {random.randint(5, 120)}"
            )
        elif source == "github":
            url = f"https://github.com/scouted-repos/{tool.lower()}-{i}"
            body = (
                f"<h1>{tool}</h1>\n<p>{one_liner}</p>\n\n"
                f"## Problem Statement\n{problem_desc}\n\n"
                f"Stars: {random.randint(80, 5200)}\nLanguage: Python/Rust\nTopics: devtools, {random.choice(DOMAINS)}"
            )
        else:  # reddit
            url = f"https://reddit.com/r/startups/comments/idea_{i}_{tool.lower()}"
            body = (
                f"{title}\n\n"
                f"Hey r/startups,\n\n{problem_desc}\n\n"
                f"We launched our MVP last month. Would love feedback from fellow founders!\n\n"
                f"Subreddit: r/startups | Upvotes: {random.randint(30, 680)}"
            )

        pub_date = (
            base_time
            - timedelta(days=random.randint(1, 90), hours=random.randint(0, 23))
        ).isoformat()

        items.append(
            {
                "source": source,
                "url": url,
                "title": title,
                "raw_text": body,
                "published_at": pub_date,
                "fetched_at": base_time.isoformat(),
            }
        )

    return items
