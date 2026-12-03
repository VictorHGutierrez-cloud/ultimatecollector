#!/usr/bin/env python3
# -*- coding: utf-8 -*-
from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from playwright.sync_api import sync_playwright

CLIENT = ROOT / "clients" / "cdh-investment-bank"
RUN = CLIENT / "run_log"
CREDS = CLIENT / "secrets" / "ui_creds.env"
APP = "https://app.eu2.demo.factorial.dev"
IDH = "https://id.eu2.demo.factorial.dev"
OVERVIEW = f"{APP}/performance_process/reviews/349637/overview/insights"
FORM = f"{APP}/performance_process/reviews/349637/my_reviews/13021674"
EVAL = "13021674"


def load_creds():
    for line in CREDS.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())
    return os.environ["UC_UI_EMAIL"].strip(), os.environ["UC_UI_PASSWORD"].strip()


def open_form(page) -> None:
    page.goto(OVERVIEW, wait_until="domcontentloaded", timeout=60000)
    page.get_by_text("1 pending", exact=False).first.wait_for(state="visible", timeout=90000)
    start = page.get_by_role("button", name=re.compile("^Start$", re.I))
    if start.count():
        start.first.click()
        page.wait_for_timeout(3500)
    page.evaluate(
        """() => {
          const all = Array.from(document.querySelectorAll('button,a,div,li,section,article'));
          const hits = all.filter(n => {
            const t = (n.innerText || '').replace(/\\s+/g,' ').trim();
            return t.includes('Manager review') && t.includes('Nqabile') && t.length < 400;
          });
          hits.sort((a,b)=>(a.innerText||'').length-(b.innerText||'').length);
          if (hits[0]) hits[0].click();
        }"""
    )
    page.wait_for_timeout(4000)
    if "[Financial] NPL" not in page.locator("body").inner_text():
        page.goto(FORM, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(5000)
    if "[Financial] NPL" not in page.locator("body").inner_text():
        raise RuntimeError("form not open: " + page.url)


def fill_all(page) -> int:
    page.keyboard.press("Home")
    page.wait_for_timeout(400)
    actions = 0
    stagnant = 0
    for pass_i in range(100):
        before = actions
        for i in range(page.locator("input").count()):
            el = page.locator("input").nth(i)
            try:
                if not el.is_visible():
                    continue
                typ = (el.get_attribute("type") or "text").lower()
                if typ in ("hidden", "checkbox", "radio", "file", "submit", "button", "search"):
                    continue
                ph = (el.get_attribute("placeholder") or "").lower()
                if "search" in ph or "ask" in ph:
                    continue
                if (el.input_value() or "").strip():
                    continue
                el.click()
                el.fill("4")
                actions += 1
                page.wait_for_timeout(35)
            except Exception:
                pass
        for i in range(page.locator("textarea").count()):
            el = page.locator("textarea").nth(i)
            try:
                if el.is_visible() and not (el.input_value() or "").strip():
                    el.fill(
                        "FY2025 manager evidence: on target vs HCD scorecard. Reviewed by Thandiwe Phiri."
                    )
                    actions += 1
            except Exception:
                pass
        for i in range(page.locator('[contenteditable="true"]').count()):
            el = page.locator('[contenteditable="true"]').nth(i)
            try:
                if not el.is_visible():
                    continue
                txt = (el.inner_text() or "").strip().lower()
                if txt and txt not in {"add your answer", "write something…", "write something..."}:
                    continue
                el.click()
                page.keyboard.type("FY2025 manager evidence: met expectations.", delay=1)
                actions += 1
            except Exception:
                pass
        fours = page.get_by_role("button", name=re.compile(r"^4$"))
        for i in range(fours.count()):
            btn = fours.nth(i)
            try:
                if not btn.is_visible():
                    continue
                if btn.get_attribute("aria-pressed") == "true":
                    continue
                btn.click(timeout=500)
                actions += 1
                page.wait_for_timeout(25)
            except Exception:
                pass
        page.mouse.wheel(0, 1100)
        page.wait_for_timeout(200)
        if pass_i % 5 == 0:
            print(f"pass {pass_i} actions {actions}", flush=True)
        if actions == before:
            stagnant += 1
        else:
            stagnant = 0
        if stagnant >= 8:
            page.keyboard.press("End")
            page.wait_for_timeout(400)
            if stagnant >= 14:
                break
    return actions


def submit(page) -> str | None:
    page.keyboard.press("End")
    page.wait_for_timeout(1000)
    for name in ("Submit", "Publish", "Finish", "Complete"):
        btn = page.get_by_role("button", name=re.compile(name, re.I))
        if btn.count():
            btn.last.click()
            page.wait_for_timeout(2500)
            for conf in ("Confirm", "Yes", "Submit", "Publish", "OK"):
                c = page.get_by_role("button", name=re.compile(f"^{conf}$", re.I))
                if c.count():
                    c.first.click()
                    page.wait_for_timeout(1500)
            return name
    return None


def main() -> int:
    email, password = load_creds()
    print("login", email, flush=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1200})
        page.set_default_timeout(25000)
        page.goto(f"{IDH}/login", wait_until="domcontentloaded", timeout=60000)
        page.locator("input").first.fill(email)
        page.get_by_role("button", name="Iniciar").first.click()
        page.wait_for_timeout(2000)
        page.locator('input[type="password"]').first.fill(password)
        page.get_by_role("button", name="Iniciar").first.click()
        page.wait_for_timeout(4000)
        page.goto(
            f"{APP}/dashboard?switchToCompanyId=203284",
            wait_until="domcontentloaded",
            timeout=60000,
        )
        page.wait_for_timeout(1500)
        open_form(page)
        print("form", page.url, flush=True)
        page.screenshot(path=str(RUN / "avd9_open.png"), full_page=True)
        actions = fill_all(page)
        print("filled_actions", actions, flush=True)
        page.screenshot(path=str(RUN / "avd9_filled.png"), full_page=True)
        # wait autosave
        page.wait_for_timeout(3000)
        submitted = submit(page)
        print("submitted", submitted, flush=True)
        page.wait_for_timeout(3000)
        page.screenshot(path=str(RUN / "avd9_done.png"), full_page=True)
        log = {
            "actions": actions,
            "submitted": submitted,
            "url": page.url,
            "at": datetime.now(timezone.utc).isoformat(),
        }
        browser.close()

    from ultimate_collector.core.client_config import activate_client

    activate_client("cdh-investment-bank")
    sys.path.insert(0, str(CLIENT))
    from api_helpers import CdhApi, save_json

    api = CdhApi()
    st, body = api.get(f"performance/review_evaluations/{EVAL}")
    log["evaluation"] = {
        k: (body or {}).get(k)
        for k in ("id", "status", "published", "published_at", "evaluation_type")
    }
    save_json(RUN / "avd_fill_manager_latest.json", log)
    print(json.dumps(log["evaluation"], ensure_ascii=True), flush=True)
    return 0 if (body or {}).get("published") or (body or {}).get("status") == "completed" else 1


if __name__ == "__main__":
    raise SystemExit(main())
