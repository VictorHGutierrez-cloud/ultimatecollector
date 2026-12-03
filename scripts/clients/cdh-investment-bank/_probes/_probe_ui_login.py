#!/usr/bin/env python3
"""Debug Factorial demo UI login for CDH goals seed."""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright

EMAIL = os.environ.get("UC_UI_EMAIL", "").strip()
PASSWORD = os.environ.get("UC_UI_PASSWORD", "").strip()
COMPANY = int(os.environ.get("UC_UI_COMPANY", "202659"))
OUT = ROOT / "clients" / "cdh-investment-bank" / "run_log"
OUT.mkdir(parents=True, exist_ok=True)


def main() -> int:
    if not EMAIL or not PASSWORD:
        print("missing creds")
        return 2
    app = "https://app.eu2.demo.factorial.dev"
    idh = "https://id.eu2.demo.factorial.dev"
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        page.goto(f"{idh}/login", wait_until="networkidle", timeout=90000)
        page.wait_for_timeout(2000)
        page.screenshot(path=str(OUT / "login_step1.png"), full_page=True)
        print("step1", page.url, page.title())
        for sel in [
            'input[type="email"]',
            'input[name="email"]',
            'input[autocomplete="username"]',
            "input",
        ]:
            loc = page.locator(sel)
            print(sel, "count", loc.count())
        # fill email
        page.locator("input").first.fill(EMAIL)
        page.screenshot(path=str(OUT / "login_step1b.png"), full_page=True)
        # click first primary button
        buttons = page.locator("button")
        print("buttons", buttons.count())
        for i in range(min(buttons.count(), 8)):
            print(" btn", i, buttons.nth(i).inner_text())
        buttons.first.click()
        page.wait_for_timeout(3000)
        page.screenshot(path=str(OUT / "login_step2.png"), full_page=True)
        print("step2", page.url)
        pw = page.locator('input[type="password"]')
        print("password inputs", pw.count())
        if pw.count():
            pw.first.fill(PASSWORD)
            # click continue-like
            clicked = False
            for name in ("Continuar", "Continue", "Entrar", "Log in", "Login", "Sign in", "Iniciar"):
                b = page.get_by_role("button", name=name)
                if b.count():
                    print("click", name)
                    b.first.click()
                    clicked = True
                    break
            if not clicked:
                page.locator("button").first.click()
            page.wait_for_timeout(6000)
        page.screenshot(path=str(OUT / "login_step3.png"), full_page=True)
        print("step3", page.url)
        page.goto(
            f"{app}/dashboard?switchToCompanyId={COMPANY}",
            wait_until="networkidle",
            timeout=90000,
        )
        page.wait_for_timeout(3000)
        page.screenshot(path=str(OUT / "login_dash.png"), full_page=True)
        print("dash", page.url)
        context.storage_state(path=str(OUT / "ui_storage_state.json"))
        # try graphql
        r = context.request.post(
            "https://api.eu2.demo.factorial.dev/graphql",
            data='{"query":"{ goals { metrics { id title } } }"}',
            headers={"Content-Type": "application/json"},
        )
        print("gql status", r.status)
        print("gql body", r.text()[:500])
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
