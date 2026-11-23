#!/usr/bin/env python3
"""Screenshot bukti UI SplitBill ke evidence/.

    /home/wipiii/.hermes/hermes-agent/venv/bin/python tools/shot.py

Cookie sesi ditandatangani di dalam container, jadi tidak butuh password.
Viewport 390x844 karena bug layout yang pernah kejadian muncul di lebar itu.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://localhost:3200"
OUT = Path("evidence")
CONTAINER = "splitbill-api"


def sign_cookie() -> str:
    code = (
        "import os,itsdangerous;"
        "print(itsdangerous.TimestampSigner(os.environ['SECRET_KEY'])"
        ".sign(os.environ['APP_USERNAME'].encode()).decode())"
    )
    res = subprocess.run(
        ["docker", "exec", CONTAINER, "python", "-c", code],
        capture_output=True, text=True, timeout=30,
    )
    return res.stdout.strip() if res.returncode == 0 else ""


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    problems: list[str] = []
    token = sign_cookie()

    with sync_playwright() as pw:
        browser = pw.chromium.launch()

        anon = browser.new_context(viewport={"width": 390, "height": 844})
        page = anon.new_page()
        page.on("pageerror", lambda exc: problems.append(f"pageerror(anon): {exc}"))
        page.goto(f"{BASE}/login", wait_until="networkidle")
        page.screenshot(path=str(OUT / "login-mobile.png"), full_page=True)
        anon.close()

        if not token:
            problems.append("cookie gagal ditandatangani: hanya login yang diambil")
        else:
            ctx = browser.new_context(viewport={"width": 390, "height": 844})
            ctx.add_cookies([{"name": "sb_session", "value": token, "domain": "localhost", "path": "/"}])
            page = ctx.new_page()
            page.on("pageerror", lambda exc: problems.append(f"pageerror: {exc}"))
            page.on(
                "console",
                lambda msg: problems.append(f"console.error: {msg.text}") if msg.type == "error" else None,
            )
            page.goto(f"{BASE}/", wait_until="networkidle")
            page.wait_for_timeout(800)
            page.screenshot(path=str(OUT / "bills-mobile.png"), full_page=True)
            ctx.close()

        browser.close()

    (OUT / "console.txt").write_text(("\n".join(problems) or "bersih") + "\n", encoding="utf-8")
    for item in problems:
        print(f"  {item}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
