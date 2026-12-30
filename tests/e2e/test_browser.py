"""The whole app in a real browser. Needs: pip install -r requirements-dev.txt && playwright install chromium"""
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import pytest

sync_api = pytest.importorskip("playwright.sync_api")
expect = sync_api.expect
ROOT = Path(__file__).parents[2]


@pytest.fixture(scope="module")
def url():
    """A real server on its own throwaway database."""
    if not (ROOT / "frontend" / "dist" / "index.html").is_file():
        pytest.skip("Build the frontend first: cd frontend && npm run build")
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    env = os.environ | {
        "DATABASE_URL": f"sqlite:///{tempfile.mkdtemp()}/e2e.db", "DB_SSL": "false",
        "SECRET_KEY": "browser-test-secret-key-long-enough-12345", "HTTPS_ONLY": "false",
        "RESEND_API_KEY": "",
    }
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(port)], cwd=ROOT, env=env)
    address = f"http://127.0.0.1:{port}"
    for _ in range(100):
        try:
            urllib.request.urlopen(f"{address}/api/me", timeout=1)
            break
        except OSError:
            time.sleep(0.2)
    else:
        server.kill()
        pytest.fail("The server did not start.")
    yield address
    server.terminate()
    server.wait(timeout=10)


@pytest.fixture
def page(url):
    with sync_api.sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page(base_url=url)
        errors = []
        page.on("pageerror", lambda error: errors.append(str(error)))
        yield page
        browser.close()
        assert errors == []


def register(page, name):
    page.goto("/register")
    page.get_by_label("Username").fill(name)
    page.get_by_label("Email").fill(f"{name}@example.com")
    page.get_by_label("Password").fill("password123")
    page.get_by_role("button", name="Register").click()
    expect(page.get_by_text("Save your first bug")).to_be_visible()


def go(page, name):
    page.get_by_role("navigation").get_by_role("link", name=name, exact=True).click()


def add_bug(page, error):
    go(page, "Journal")
    page.get_by_role("button", name="Add bug").click()
    page.get_by_label("Error").fill(error)
    page.get_by_label("Fix").fill("use a default")
    page.get_by_role("button", name="Save bug").click()
    expect(page.get_by_text("Bug saved.")).to_be_visible()


def test_add_search_review_and_delete(page):
    register(page, "journey")
    add_bug(page, "KeyError in loader")
    search = page.get_by_role("searchbox")
    search.fill("zzz")
    expect(page.get_by_text("No bugs match these filters.")).to_be_visible()
    go(page, "Journal")
    expect(search).to_have_value("")

    page.get_by_role("link", name="Review now").click()
    page.get_by_role("button", name="Reveal solution").click()
    page.get_by_role("button", name="Remembered").click()
    expect(page.get_by_text("Moved to box 2")).to_be_visible()

    go(page, "Journal")
    page.on("dialog", lambda dialog: dialog.accept())
    page.get_by_role("button", name="Delete").click()
    expect(page.get_by_text("Bug deleted.")).to_be_visible()


def test_unsaved_bug_survives_switching_screens(page):
    register(page, "drafter")
    go(page, "Journal")
    page.get_by_role("button", name="Add bug").click()
    page.get_by_label("Error").fill("half typed")
    go(page, "Dashboard")
    go(page, "Journal")
    expect(page.get_by_label("Error")).to_have_value("half typed")


def test_saved_screens_appear_before_the_server_answers(page):
    register(page, "cached")
    add_bug(page, "slow network bug")
    go(page, "Dashboard")
    expect(page.get_by_text("Totals")).to_be_visible()
    page.route("**/api/**", lambda route: None)  # the server never answers from here on
    go(page, "Journal")
    expect(page.get_by_text("slow network bug")).to_be_visible()
    go(page, "Dashboard")
    expect(page.get_by_text("Totals")).to_be_visible()
    page.unroute_all(behavior="ignoreErrors")


def test_account_changes_and_logout(page):
    register(page, "owner")
    go(page, "Account")
    page.get_by_role("button", name="Edit username").click()
    page.get_by_label("New username").fill("renamed")
    page.get_by_label("Current password").fill("password123")
    page.get_by_role("button", name="Save username").click()
    expect(page.get_by_text("Username saved.")).to_be_visible()
    page.get_by_role("main").get_by_role("button", name="Log out").click()
    expect(page.get_by_role("button", name="Log in")).to_be_visible()
