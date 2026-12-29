"""Playwright smoke test against the built Next.js app and synthetic API."""
import os
import json
import re
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from urllib.request import urlopen

import fitz
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BROWSER = os.getenv("PAGETRACE_BROWSER", "chromium")
ARTIFACTS = ROOT / "test-artifacts" / BROWSER


def pdf_bytes(text):
    with fitz.open() as doc:
        doc.new_page().insert_text((72, 80), text)
        doc.new_page().insert_text((72, 80), "Page two: fictional verification fixture.")
        return doc.tobytes()


def wait_ready(url, proc):
    for _ in range(100):
        if proc.poll() is not None:
            raise RuntimeError(f"Service exited while waiting for {url}")
        try:
            with urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except OSError:
            time.sleep(0.3)
    raise RuntimeError(f"Service never became ready: {url}")


def upload(page, data):
    page.get_by_role("navigation").get_by_role("button", name="Upload PDF").click()
    page.locator('input[type="file"]').set_input_files({
        "name": "Guide.pdf", "mimeType": "application/pdf", "buffer": data,
    })


def verify_no_overflow(page):
    assert page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1"), "Page-level horizontal overflow"


def accessibility(page, name):
    script = ROOT / "frontend/node_modules/axe-core/axe.min.js"
    if not script.exists():
        raise RuntimeError("Install frontend dependencies, including axe-core")
    page.add_script_tag(path=str(script))
    violations = page.evaluate("""async () => (await axe.run(document, {
        runOnly: {type: 'tag', values: ['wcag2a','wcag2aa','wcag21a','wcag21aa']}
    })).violations.map(v => ({id: v.id, impact: v.impact, nodes: v.nodes.map(n => n.target)}))""")
    (ARTIFACTS / (name + "-axe.json")).write_text(json.dumps(violations, indent=2))
    assert not violations, f"Accessibility violations on {name}: {violations}"
    print(f"PASS: axe WCAG A/AA automated rules ({name})", flush=True)


def main():
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as tmp:
        env = dict(os.environ, PAGETRACE_FIXTURE_DIR=tmp, NEXT_TELEMETRY_DISABLED="1", PAGETRACE_FIXTURE_ACCESS_TOKEN="fictional-browser-test-token-only-123456")
        with (ARTIFACTS / "backend.log").open("w") as api_log, (ARTIFACTS / "frontend.log").open("w") as site_log:
            api = subprocess.Popen([sys.executable, "tests/browser_fixture.py"], cwd=ROOT, env=env,
                                   stdout=api_log, stderr=subprocess.STDOUT)
            site = subprocess.Popen(["npm", "run", "start"], cwd=ROOT / "frontend", env=env,
                                    stdout=site_log, stderr=subprocess.STDOUT)
            try:
                wait_ready("http://127.0.0.1:8000/session/", api)
                wait_ready("http://localhost:3000", site)
                with sync_playwright() as playwright:
                    browser_type = getattr(playwright, BROWSER)
                    executable = os.getenv("PAGETRACE_BROWSER_EXECUTABLE")
                    browser = browser_type.launch(**({"executable_path": executable} if executable else {}))
                    context = browser.new_context(viewport={"width": 1440, "height": 900}, accept_downloads=True)
                    page = context.new_page()
                    errors = []
                    page.on("pageerror", lambda error: errors.append(str(error)))
                    page.set_default_timeout(10000)

                    first = pdf_bytes("Inspection interval: 30 days.")
                    second = pdf_bytes("Inspection interval: 60 days.")
                    page.goto("http://localhost:3000")
                    expect(page.get_by_role("heading", name="Sign in to PageTrace")).to_be_visible()
                    accessibility(page, "sign-in")
                    assert context.request.get("http://localhost:8000/documents/").status == 401
                    page.get_by_label("Access token").fill("invalid-token")
                    page.get_by_role("button", name="Sign in", exact=True).click()
                    expect(page.get_by_text("Access token not accepted.")).to_be_visible()
                    page.get_by_label("Access token").fill(env["PAGETRACE_FIXTURE_ACCESS_TOKEN"])
                    page.get_by_role("button", name="Sign in", exact=True).click()
                    expect(page.get_by_text("No registered documents")).to_be_visible()
                    assert context.request.get("http://localhost:8000/documents/").status == 200
                    print("PASS: protected workspace, invalid credential and authenticated session", flush=True)
                    accessibility(page, "empty-library")
                    upload(page, first)
                    expect(page.get_by_text("Guide.pdf — Indexed · revision 1", exact=True)).to_be_visible()
                    page.get_by_role("button", name="Open document library").click()
                    expect(page.get_by_role("button", name="Guide.pdf")).to_be_visible()
                    search = page.get_by_role("searchbox", name="Search filenames")
                    search.fill("no-match")
                    expect(page.get_by_text("No documents match these filters.")).to_be_visible()
                    search.fill("Guide")
                    expect(page.get_by_role("button", name="Guide.pdf")).to_be_visible()
                    page.get_by_role("combobox", name="Status", exact=True).select_option("failed")
                    expect(page.get_by_text("No documents match these filters.")).to_be_visible()
                    page.get_by_role("combobox", name="Status", exact=True).select_option("all")
                    verify_no_overflow(page)
                    page.screenshot(path=str(ARTIFACTS / "desktop-library.png"), full_page=True)
                    accessibility(page, "desktop-library")
                    print("PASS: real upload, catalogue, filename search and status filters", flush=True)

                    page.get_by_role("navigation").get_by_role("button", name="Research").click()
                    skip = page.get_by_role("link", name="Skip to workspace")
                    skip.focus()
                    page.keyboard.press("Enter")
                    expect(page.locator("#workspace-content")).to_be_focused()
                    conversation = page.get_by_role("log", name="Conversation")
                    conversation.focus()
                    expect(conversation).to_be_focused()
                    expect(page.locator("#workspace-content").get_by_text("This conversation stays in memory and is cleared when you sign out.", exact=False)).to_be_visible()
                    page.get_by_role("textbox", name="Question").fill("What is the inspection interval?")
                    page.get_by_role("button", name="Send question").click()
                    expect(page.get_by_text("Inspection interval: 30 days.", exact=False).first).to_be_visible()
                    citation = page.get_by_role("button", name="Open citation 1: Guide.pdf, page 1")
                    expect(citation).to_be_visible()
                    accessibility(page, "research")
                    citation.click()
                    dialog = page.get_by_role("dialog")
                    expect(dialog).to_be_visible()
                    expect(dialog.get_by_text("Revision 1", exact=True)).to_be_visible()
                    expect(dialog.get_by_role("img", name=re.compile(r"^Page \d+ of "))).to_be_visible()
                    page.wait_for_function("document.querySelector('.viewer-canvas img')?.naturalWidth > 0")
                    expect(dialog.get_by_role("button", name="Previous page")).to_be_disabled()
                    accessibility(page, "viewer")
                    dialog.get_by_role("button", name="Read text").click()
                    expect(dialog.get_by_text("Inspection interval: 30 days.", exact=True)).to_be_visible()
                    dialog.get_by_role("button", name="Read text").click()
                    dialog.get_by_role("button", name="Zoom in").click()
                    expect(dialog.get_by_text("125%", exact=True)).to_be_visible()
                    dialog.get_by_role("button", name="Fit page").click()
                    dialog.get_by_role("button", name="Next page").click()
                    expect(dialog.get_by_text("Page 2 of 2")).to_be_visible()
                    expect(dialog.get_by_role("button", name="Next page")).to_be_disabled()
                    page.keyboard.press("Escape")
                    expect(dialog).to_have_count(0)
                    expect(citation).to_be_focused()
                    print("PASS: citation viewer, page controls and Escape/focus restoration", flush=True)

                    upload(page, second)
                    expect(page.get_by_text("Guide.pdf — Indexed · revision 2", exact=True)).to_be_visible()
                    page.get_by_role("navigation").get_by_role("button", name="Research").click()
                    citation.click()
                    expect(dialog.get_by_text("Revision 1", exact=True)).to_be_visible()
                    expect(dialog.get_by_role("img", name=re.compile(r"^Page \d+ of "))).to_be_visible()
                    with page.expect_download() as event:
                        dialog.get_by_role("link", name="Original PDF").click()
                    assert Path(event.value.path()).read_bytes() == first, "Citation downloaded the wrong PDF revision"
                    page.screenshot(path=str(ARTIFACTS / "desktop-citation-viewer.png"), full_page=True)
                    dialog.get_by_role("button", name="Close document viewer").click()
                    print("PASS: historic citation downloads exact original after replacement", flush=True)

                    page.get_by_role("navigation").get_by_role("button", name="Library").click()
                    expect(page.get_by_text("Rev 2", exact=False).first).to_be_visible()
                    page.get_by_role("button", name="Guide.pdf").click()
                    expect(page.get_by_role("button", name="View PDF")).to_have_count(2)
                    page.set_viewport_size({"width": 390, "height": 844})
                    verify_no_overflow(page)
                    page.screenshot(path=str(ARTIFACTS / "mobile-library.png"), full_page=True)
                    accessibility(page, "mobile-library")
                    assert page.locator(".library-table-scroll").evaluate("(el) => el.scrollWidth <= el.clientWidth + 1"), "Mobile catalogue scrolls horizontally"
                    page.get_by_role("button", name="View PDF").first.click()
                    expect(dialog).to_be_visible()
                    expect(dialog.get_by_role("img", name=re.compile(r"^Page \d+ of "))).to_be_visible()
                    assert dialog.evaluate("(el) => el.getBoundingClientRect().width <= window.innerWidth"), "Mobile dialog overflow"
                    page.screenshot(path=str(ARTIFACTS / "mobile-viewer.png"), full_page=True)
                    accessibility(page, "mobile-viewer")
                    page.keyboard.press("Escape")
                    expect(dialog).to_have_count(0)
                    verify_no_overflow(page)
                    assert not errors, f"Unhandled browser errors: {errors}"
                    print("PASS: mobile library, viewer, layout bounds and no uncaught browser errors", flush=True)
                    page.get_by_role("navigation").get_by_role("button", name="Research").click()
                    for width, height in [(390, 844), (320, 568)]:
                        page.set_viewport_size({"width": width, "height": height})
                        verify_no_overflow(page)
                        question = page.get_by_role("textbox", name="Question")
                        question.fill("What is the inspection interval?")
                        send = page.get_by_role("button", name="Send question")
                        box = send.bounding_box()
                        assert box and min(box["width"], box["height"]) >= 44, "Research send target too small"
                        assert box["x"] >= 0 and box["x"] + box["width"] <= width + 1
                        assert question.evaluate("el => parseFloat(getComputedStyle(el).fontSize) >= 16")
                        page.screenshot(path=str(ARTIFACTS / f"research-{width}px.png"), full_page=True)
                        accessibility(page, f"research-{width}px")
                        question.fill("")
                    print("PASS: mobile research reflow at 390px and 320px, keyboard skip and focus, protected history notice", flush=True)
                    assert not errors, f"Unhandled browser errors: {errors}"
                    page.get_by_role("button", name="Sign out").click()
                    expect(page.get_by_role("heading", name="Sign in to PageTrace")).to_be_visible()
                    assert context.request.get("http://localhost:8000/documents/").status == 401
                    assert page.evaluate("localStorage.getItem('rag-chatbot-history') === null")
                    print("PASS: logout revokes browser access and protected conversations remain in memory", flush=True)
                    browser.close()
            finally:
                for process in (site, api):
                    process.terminate()
                    try:
                        process.wait(timeout=8)
                    except subprocess.TimeoutExpired:
                        process.kill()
                        process.wait()


if __name__ == "__main__":
    main()
