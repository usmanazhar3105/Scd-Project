"""Take the submission screenshots at the end of the Jenkins workflow.

Runs in the Playwright container on the runner's network. Jenkins is on :8080 and the
agentops service is port-forwarded to :8001. Text evidence (kubectl output) is read
from the evidence folder and shown as a terminal page.

    python screenshots.py <evidence-dir>
"""

import html
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

JENKINS = "http://localhost:8080/job/idea-validator"
AGENTOPS = "http://localhost:8001"

TERMINAL = """<!doctype html><html><head><meta charset="utf-8"><style>
body {{ margin: 0; background: #1e1e1e; }}
pre {{ margin: 0; padding: 18px 22px; color: #e6e6e6; font: 14px/1.45 Consolas, 'DejaVu Sans Mono', monospace;
       white-space: pre-wrap; }}
.title {{ color: #9cdcfe; }}
</style></head><body><pre><span class="title">{title}</span>
{body}</pre></body></html>"""


def shot(page, url, out, wait_ms=4000, bottom=False, full=False):
    try:
        page.goto(url, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(wait_ms)
        if bottom:
            page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
            page.wait_for_timeout(500)
        page.screenshot(path=str(out), full_page=full)
        print("saved", out.name)
    except Exception as exc:  # one missing page should not lose the others
        print("could not capture", url, exc)


def click_shot(page, url, link_text, out, wait_ms=6000):
    """Open a Jenkins page, follow a side-menu link, then take the screenshot."""
    try:
        page.goto(url, wait_until="networkidle", timeout=60000)
        page.get_by_role("link", name=link_text).first.click()
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(wait_ms)
        page.screenshot(path=str(out), full_page=True)
        print("saved", out.name)
    except Exception as exc:
        print("could not capture", link_text, "on", url, exc)


def console_at(page, url, needle, out):
    """Console output scrolled to the first line that contains needle."""
    try:
        page.goto(url, wait_until="networkidle", timeout=60000)
        page.wait_for_timeout(2000)
        line = page.get_by_text(needle).first
        line.scroll_into_view_if_needed()
        page.evaluate("window.scrollBy(0, -350)")
        page.wait_for_timeout(500)
        page.screenshot(path=str(out))
        print("saved", out.name)
    except Exception as exc:
        print("could not find", needle, "in", url, exc)


def terminal(browser, title, text_file, out):
    if not text_file.exists():
        print("missing", text_file.name)
        return
    body = html.escape(text_file.read_text(encoding="utf-8", errors="replace"))
    page = browser.new_page(viewport={"width": 1200, "height": 800})  # a fresh tab for each page
    try:
        page.set_content(TERMINAL.format(title=html.escape(title), body=body))
        page.locator("pre").screenshot(path=str(out))
        print("saved", out.name)
    except Exception as exc:
        print("could not render", text_file.name, exc)
    finally:
        page.close()


def main():
    ev = Path(sys.argv[1])
    out = ev / "screenshots"
    out.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": 1440, "height": 900})
        shot(page, f"{JENKINS}/", out / "jenkins_job.png")
        click_shot(page, f"{JENKINS}/", "Full Stage View", out / "jenkins_stage_view.png")
        click_shot(page, f"{JENKINS}/1/", "Pipeline Overview", out / "jenkins_build1_failed_overview.png")
        click_shot(page, f"{JENKINS}/2/", "Pipeline Overview", out / "jenkins_build2_green_overview.png")
        console_at(page, f"{JENKINS}/1/console", "denied", out / "jenkins_build1_failed_console.png")
        shot(page, f"{JENKINS}/2/console", out / "jenkins_build2_green_console.png", bottom=True)
        shot(page, f"{AGENTOPS}/dashboard", out / "agentops_dashboard.png", full=True)
        terminal(browser, "Drift report: POST /drift (agentops, Kubernetes test cluster)", ev / "drift.json",
                 out / "drift_report.png")
        terminal(browser, "All pods running: kubectl get pods -n idea-validator", ev / "pods.txt",
                 out / "pods_running.png")
        terminal(browser, "NetworkPolicy test: internet only from the tools service", ev / "netpol.txt",
                 out / "networkpolicy_test.png")
        terminal(browser, "kubectl top: measured CPU and memory of every pod", ev / "top.txt",
                 out / "kubectl_top.png")
        browser.close()


if __name__ == "__main__":
    main()
