"""
Capture real Streamlit screenshots for the portfolio README.

Boots each app on a local Streamlit server, navigates a Chromium browser via
Playwright, and takes high-resolution PNG screenshots. Used to populate the
images/ folders for each sub-project.

Run from streamlit-databricks-apps root:
    python scripts/capture_screenshots.py
"""
import subprocess
import time
import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PYTHON_EXE = r"C:\Users\jchoi\Documents\streamlit\streamlit-env\Scripts\python.exe"
STREAMLIT_EXE = r"C:\Users\jchoi\Documents\streamlit\streamlit-env\Scripts\streamlit.exe"

VIEWPORT = {"width": 1600, "height": 1100}


def start_streamlit(app_path: Path, port: int) -> subprocess.Popen:
    """Launch streamlit in headless mode on the given port."""
    proc = subprocess.Popen(
        [STREAMLIT_EXE, "run", str(app_path),
         "--server.port", str(port),
         "--server.headless", "true",
         "--browser.gatherUsageStats", "false",
         "--server.runOnSave", "false"],
        cwd=str(app_path.parent),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return proc


def wait_for_streamlit_server(port: int, timeout: int = 60):
    """Poll the streamlit server until it accepts connections (before browser navigation)."""
    import socket
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            with socket.create_connection(("localhost", port), timeout=2):
                # Server accepting connections — give it 2 more seconds to be ready
                time.sleep(2)
                return
        except OSError:
            time.sleep(0.5)
    raise TimeoutError(f"Streamlit server on port {port} never came up")


def wait_for_streamlit(page, port: int, timeout: int = 60):
    """Navigate and wait for content (not just the container) to render."""
    wait_for_streamlit_server(port, timeout)
    page.goto(f"http://localhost:{port}", timeout=timeout * 1000)
    page.wait_for_selector("[data-testid='stAppViewContainer']", timeout=timeout * 1000)
    # Wait until at least one piece of real content is rendered (heading, metric, etc.)
    try:
        page.wait_for_selector(
            "h1, h2, h3, [data-testid='stMetricValue'], [data-testid='stHeading']",
            timeout=timeout * 1000,
        )
    except Exception:
        pass
    # Trigger lazy-loaded content by scrolling, then wait long enough for
    # Altair / Plotly / dataframe rendering to settle.
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    page.wait_for_timeout(2000)
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(10000)


# ---------------------------------------------------------------------------
# App 1 — Plan Review Triage
# ---------------------------------------------------------------------------
def capture_plan_review_triage(playwright):
    print("\n=== Plan Review Triage ===")
    app_path = ROOT / "plan-review-triage" / "PlanReviewTriage.py"
    out_dir = ROOT / "plan-review-triage" / "images"
    out_dir.mkdir(exist_ok=True, parents=True)

    proc = start_streamlit(app_path, 8501)
    try:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(viewport=VIEWPORT, device_scale_factor=1.5)
        page = context.new_page()

        wait_for_streamlit(page, 8501)
        print("  app loaded — capturing tabs...")

        # Tab 1 — Worklist (default tab)
        page.screenshot(path=str(out_dir / "01-worklist.png"), full_page=True)
        print("    saved 01-worklist.png")

        # Tab 2 — Team Ops
        page.click("button[role='tab']:has-text('Team Ops')")
        # tab-click settle: scroll trigger + wait for charts
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.wait_for_timeout(2000)
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(8000)
        page.screenshot(path=str(out_dir / "02-team-ops.png"), full_page=True)
        print("    saved 02-team-ops.png")

        # Tab 3 — Rules & Intake
        page.click("button[role='tab']:has-text('Rules & Intake')")
        # tab-click settle: scroll trigger + wait for charts
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.wait_for_timeout(2000)
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(8000)
        page.screenshot(path=str(out_dir / "03-rules-intake.png"), full_page=True)
        print("    saved 03-rules-intake.png")

        browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)


# ---------------------------------------------------------------------------
# App 2 — Multi-Sheet Joiner
# ---------------------------------------------------------------------------
def capture_multisheet_joiner(playwright):
    print("\n=== Multi-Sheet Joiner ===")
    app_path = ROOT / "analyst-toolkit" / "multisheetjoin.py"
    out_dir = ROOT / "analyst-toolkit" / "images"
    out_dir.mkdir(exist_ok=True, parents=True)

    proc = start_streamlit(app_path, 8502)
    try:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(viewport=VIEWPORT, device_scale_factor=1.5)
        page = context.new_page()

        wait_for_streamlit(page, 8502)
        print("  app loaded — capturing initial state...")

        page.screenshot(path=str(out_dir / "01-multisheet-joiner-intro.png"), full_page=True)
        print("    saved 01-multisheet-joiner-intro.png")

        browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)


# ---------------------------------------------------------------------------
# App 3 — CSV / Excel Explorer
# ---------------------------------------------------------------------------
def capture_csv_explorer(playwright):
    print("\n=== CSV / Excel Explorer ===")
    app_path = ROOT / "analyst-toolkit" / "docuploader.py"
    out_dir = ROOT / "analyst-toolkit" / "images"
    out_dir.mkdir(exist_ok=True, parents=True)

    proc = start_streamlit(app_path, 8503)
    try:
        browser = playwright.chromium.launch(headless=True)
        context = browser.new_context(viewport=VIEWPORT, device_scale_factor=1.5)
        page = context.new_page()

        wait_for_streamlit(page, 8503)
        print("  app loaded — capturing initial state...")

        page.screenshot(path=str(out_dir / "02-csv-explorer-intro.png"), full_page=True)
        print("    saved 02-csv-explorer-intro.png")

        browser.close()
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def main():
    with sync_playwright() as p:
        capture_plan_review_triage(p)
        capture_multisheet_joiner(p)
        capture_csv_explorer(p)
    print("\nAll screenshots captured.")


if __name__ == "__main__":
    main()
