"""Run the built frontend and API together on loopback with disposable demo data."""
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import secrets
import socket
import threading
import time

import uvicorn
from fastapi.staticfiles import StaticFiles
from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[2]


def check(flavor, browser, port, pin, width, target):
    page = browser.new_page(viewport={"width": width, "height": 900},
                            locale="en-US", service_workers="block")
    page.set_default_timeout(6000)
    page.goto(f"http://127.0.0.1:{port}/")
    expect(page.locator("#worker-pin")).to_have_value("")
    if flavor == "lead":
        page.get_by_role("button", name="Supervisor").click()
    page.locator("#worker-id").fill(flavor)
    page.locator("#worker-pin").fill(pin)
    page.get_by_text("Enter SahAI").click()
    expect(page.locator(".record")).to_have_count(12)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    assert page.evaluate("localStorage.getItem('sahai.session') === null && sessionStorage.length === 0")
    expect(page.get_by_text("Start encounter")).to_have_count(1 if flavor == "worker" else 0)
    if width >= 1024:
        assert page.locator(".records").bounding_box()["width"] >= 900
    page.mouse.move(0, 0)
    page.screenshot(path=target / f"{flavor}-{width}.png")
    page.get_by_label("Risk level").select_option("high")
    expect(page.locator(".record")).to_have_count(2)
    search = page.get_by_label("Search encounters")
    search.fill("record 10")
    expect(page.locator(".record")).to_have_count(0)
    page.get_by_label("Risk level").select_option("all")
    expect(page.locator(".record")).to_have_count(1)
    page.locator(".record").click()
    expect(page.get_by_text("Demo record 10")).to_be_visible()
    with page.expect_response("**/api/auth/logout") as signout:
        page.get_by_text("Sign out", exact=True).click()
    assert signout.value.status == 204
    expect(page.locator("#worker-pin")).to_be_visible()
    page.close()
    print(f"Passed {flavor} at {width}px")


def main():
    dist = ROOT / "frontend/dist"
    if not (dist / "index.html").exists():
        raise SystemExit("Build the frontend first with npm run build")
    target = ROOT / "docs/screens"
    target.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as tmp, socket.socket() as sock:
        folder = Path(tmp)
        os.environ.update(AUTH_SECRET=secrets.token_urlsafe(48), AUTH_TOKEN_HOURS="1",
                          DATABASE_URL="sqlite:///" + (folder / "test.db").as_posix(),
                          MODEL_PATH=str(folder / "absent.joblib"), GEMINI_API_KEY="",
                          WHO_CHUNKS_PATH=str(folder / "absent.json"), SIMULATE_SMS="true")
        from app.main import app
        from app.models.database import get_session_factory, init_db, User, get_engine
        from app.utils.auth import hash_pin
        from app.utils.time import utcnow
        from checks.fixtures import seed_cases

        init_db()
        pin = str(secrets.randbelow(90000000) + 10000000)
        with get_session_factory()() as db:
            for name, role in [("worker", "ASHA"), ("lead", "SUPERVISOR")]:
                db.add(User(id=name, role=role, display_name=f"Demo {name}",
                            pin_hash=hash_pin(pin), created_at=utcnow()))
            db.commit()
            seed_cases(db, "worker", 12)
        # Serve the release on one origin in this short-lived verification process.
        app.router.routes[:] = [r for r in app.routes if r.path != "/"]
        app.mount("/", StaticFiles(directory=dist, html=True), name="site")
        sock.bind(("127.0.0.1", 0))
        server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        thread = threading.Thread(target=lambda: server.run(sockets=[sock]), daemon=True)
        thread.start()
        try:
            for _ in range(120):
                if server.started:
                    break
                time.sleep(.05)
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
                for flavor in ["worker", "lead"]:
                    for width in [390, 1280]:
                        check(flavor, browser, sock.getsockname()[1], pin, width, target)
                browser.close()
        finally:
            server.should_exit = True
            thread.join(timeout=5)
            get_engine().dispose()


if __name__ == "__main__":
    main()
