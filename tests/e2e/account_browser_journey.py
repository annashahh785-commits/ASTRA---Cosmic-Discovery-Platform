"""Real Chromium account journey against FastAPI, PostgreSQL, and captured SMTP."""

import os
import re
import smtplib
import threading
import time
import sys
from pathlib import Path
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from email import policy
from email.parser import BytesParser

from aiosmtpd.controller import Controller
from playwright.sync_api import sync_playwright
import uvicorn


API_URL = "http://127.0.0.1:8000"
FRONTEND_URL = "http://127.0.0.1:8765"
REPO_ROOT = Path(__file__).resolve().parents[2]
FRONTEND_DIR = REPO_ROOT / "frontend-claude" / "ASTRA_NASA_frontend"
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))


class MailCapture:
    def __init__(self):
        self.messages = []

    async def handle_DATA(self, server, session, envelope):
        self.messages.append(envelope.content)
        return "250 Message accepted for test capture"


def wait_for_message(capture, index, timeout=10):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if len(capture.messages) > index:
            parsed = BytesParser(policy=policy.default).parsebytes(capture.messages[index])
            body = parsed.get_body(preferencelist=("plain",))
            return parsed, body.get_content() if body else ""
        time.sleep(0.1)
    raise AssertionError(f"Expected email message {index + 1} was not delivered.")


def extract_link(body, route):
    match = re.search(r"https?://[^\s<>]+/" + re.escape(route) + r"#token=[^\s<>]+", body)
    assert match, f"Expected {route} link in captured email."
    return match.group(0).rstrip(".,)")


def main():
    os.chdir(REPO_ROOT)
    os.environ["ASTRA_ENVIRONMENT"] = "development"
    os.environ["ASTRA_ALLOWED_ORIGINS"] = FRONTEND_URL
    os.environ["ASTRA_API_PUBLIC_URL"] = API_URL
    os.environ.setdefault("SMTP_HOST", "127.0.0.1")
    os.environ.setdefault("SMTP_PORT", "1025")
    os.environ.setdefault("SMTP_FROM_EMAIL", "no-reply@astra.test")
    os.environ.setdefault("SESSION_COOKIE_SECURE", "false")
    os.environ.setdefault("SESSION_COOKIE_SAMESITE", "lax")

    # The local capture server is loopback-only. Keep production SMTP STARTTLS
    # behaviour unchanged; bypass the handshake only in this isolated test process.
    smtplib.SMTP.starttls = lambda self, *args, **kwargs: (220, b"local test SMTP")

    mail = MailCapture()
    smtp = Controller(mail, hostname="127.0.0.1", port=1025)
    smtp.start()

    # Mirror production's separated origins: static browser assets on 8765,
    # FastAPI/API/WebSockets on 8000. The frontend must never use same-origin
    # fallbacks to reach backend routes.
    frontend_server = ThreadingHTTPServer(
        ("127.0.0.1", 8765),
        partial(SimpleHTTPRequestHandler, directory=str(FRONTEND_DIR)),
    )
    frontend_thread = threading.Thread(target=frontend_server.serve_forever, daemon=True)
    frontend_thread.start()

    server = uvicorn.Server(
        uvicorn.Config("app.main:app", host="127.0.0.1", port=8000, log_level="error")
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    try:
        deadline = time.time() + 20
        while time.time() < deadline:
            try:
                import urllib.request
                with urllib.request.urlopen(API_URL + "/health", timeout=1) as response:
                    if response.status == 200:
                        break
            except Exception:
                time.sleep(0.2)
        else:
            raise AssertionError("ASTRA API did not start in time.")

        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            page = browser.new_page(accept_downloads=True)
            page.add_init_script("window.ASTRA_API_BASE = " + repr(API_URL) + ";")

            # Verify the public static frontend is served independently from
            # FastAPI. Authenticated features must call only the configured API.
            page.goto(FRONTEND_URL + "/index.html")
            page.locator("body").wait_for(state="visible")
            assert "ASTRA" in page.title().upper()

            # Registration and email verification through the separate API.
            page.goto(FRONTEND_URL + "/account.html")
            page.locator('[data-auth-view="register"]').click()
            page.locator('#register-form [name="display_name"]').fill("Browser Scientist")
            page.locator('#register-form [name="email"]').fill("browser.scientist@example.com")
            page.locator('#register-form [name="password"]').fill("browser-journey-password-123")
            page.locator('#register-form button[type="submit"]').click()
            page.get_by_text("Check your inbox", exact=False).wait_for(timeout=15000)
            registration_status = page.locator("#account-status").inner_text()
            assert "Check your inbox" in registration_status, f"Registration UI reported: {registration_status}"

            verification_email, verification_body = wait_for_message(mail, 0)
            assert verification_email["To"] == "browser.scientist@example.com"
            verification_url = extract_link(verification_body, "auth/verify-email")
            page.goto(verification_url)
            page.locator("#verify").click()
            page.get_by_text("Email verified. You can now sign in to ASTRA.").wait_for(timeout=10000)

            # Login and account dashboard.
            page.goto(FRONTEND_URL + "/account.html")
            page.locator('#login-form [name="email"]').fill("browser.scientist@example.com")
            page.locator('#login-form [name="password"]').fill("browser-journey-password-123")
            page.locator('#login-form button[type="submit"]').click()
            page.locator("#account-panel").wait_for(state="visible", timeout=10000)
            assert "browser.scientist@example.com" in page.locator("#account-email").inner_text()

            # Save NASA discovery and astronomy event through the real frontend API.
            page.evaluate("""async () => {
              await window.ASTRA_API.saveDiscovery({
                source: "NASA",
                source_url: "https://apod.nasa.gov/apod/ap260101.html",
                title: "Browser Journey Nebula",
                snapshot: { date: "2026-01-01" }
              });
              await window.ASTRA_API.saveEvent({
                event_key: "browser-journey-meteor-shower",
                event_name: "Browser Journey Meteor Shower",
                starts_at: "2027-08-12T21:00:00Z"
              });
            }""")

            # Create a stored investigation and message through authenticated API.
            page.evaluate("""async () => {
              const cookie = document.cookie.split("; ").find(item => item.startsWith("astra_csrf="));
              const csrf = decodeURIComponent(cookie.slice("astra_csrf=".length));
              const headers = {"Content-Type": "application/json", "X-CSRF-Token": csrf};
              const apiBase = window.ASTRA_API_BASE;
              const created = await fetch(apiBase + "/account/conversations", {
                method: "POST", credentials: "include", headers,
                body: JSON.stringify({title: "Browser Journey Investigation"})
              });
              if (!created.ok) throw new Error("Conversation creation failed: " + created.status);
              const conversation = await created.json();
              const added = await fetch(apiBase + "/account/conversations/" + conversation.id + "/messages", {
                method: "POST", credentials: "include", headers,
                body: JSON.stringify({role: "user", content: "Explain a nebula."})
              });
              if (!added.ok) throw new Error("Conversation message failed: " + added.status);
            }""")
            page.reload()
            page.locator("#saved-discoveries").get_by_text("Browser Journey Nebula", exact=True).wait_for(timeout=10000)
            page.locator("#saved-events").get_by_text("Browser Journey Meteor Shower", exact=True).wait_for(timeout=10000)
            page.get_by_text("Browser Journey Investigation").wait_for(timeout=10000)
            page.locator('[data-open-conversation]').click()
            page.get_by_text("Explain a nebula.").wait_for(timeout=10000)

            # Update and verify account preferences.
            page.locator('#preferences-form [name="language"]').select_option("ur")
            page.locator('#preferences-form [name="discovery_source"]').select_option("NASA")
            page.locator('#preferences-form button[type="submit"]').click()
            page.get_by_text("Your preferences have been saved.").wait_for(timeout=10000)
            preferences = page.evaluate("() => window.ASTRA_API.preferences()")
            assert preferences["settings"]["language"] == "ur"
            assert preferences["settings"]["discovery_source"] == "NASA"

            # Personal-data export is a real browser download.
            with page.expect_download(timeout=10000) as download_info:
                page.locator("#export-button").click()
            download = download_info.value
            assert download.suggested_filename == "astra-account-export.json"

            # Logout, request a reset, and consume the reset link.
            page.locator("#logout-button").click()
            page.locator("#auth-panel").wait_for(state="visible")
            page.locator("[data-show-reset]").click()
            page.locator('#reset-form [name="email"]').fill("browser.scientist@example.com")
            page.locator('#reset-form button[type="submit"]').click()
            page.get_by_text("If an eligible account exists", exact=False).wait_for(timeout=10000)

            reset_email, reset_body = wait_for_message(mail, 1)
            assert reset_email["To"] == "browser.scientist@example.com"
            reset_url = extract_link(reset_body, "auth/password-reset")
            page.goto(reset_url)
            page.locator("#new-password").fill("browser-journey-replacement-456")
            page.locator("#reset-form button[type='submit']").click()
            page.get_by_text("Password updated. You can now sign in.").wait_for(timeout=10000)

            # New password works; account deletion requires re-authentication and confirmation.
            page.goto(FRONTEND_URL + "/account.html")
            page.locator('#login-form [name="email"]').fill("browser.scientist@example.com")
            page.locator('#login-form [name="password"]').fill("browser-journey-replacement-456")
            page.locator('#login-form button[type="submit"]').click()
            page.locator("#account-panel").wait_for(state="visible", timeout=10000)
            page.locator("#show-delete-button").click()
            page.locator('#delete-form [name="password"]').fill("browser-journey-replacement-456")
            page.locator('#delete-form [name="confirmation"]').fill("DELETE MY ACCOUNT")
            page.once("dialog", lambda dialog: dialog.accept())
            page.locator('#delete-form button[type="submit"]').click()
            page.locator("#auth-panel").wait_for(state="visible", timeout=10000)
            assert "deletion was completed" in page.locator("#account-status").inner_text()

            browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        frontend_server.shutdown()
        frontend_server.server_close()
        frontend_thread.join(timeout=10)
        smtp.stop()


if __name__ == "__main__":
    main()
