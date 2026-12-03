#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Click through UI: Performance / Tasks / Inbox to find AVD."""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
from playwright.sync_api import sync_playwright

EMAIL = os.environ["UC_UI_EMAIL"]
PASSWORD = os.environ["UC_UI_PASSWORD"]
OUT = ROOT / "clients" / "cdh-investment-bank" / "run_log"
APP = "https://app.eu2.demo.factorial.dev"
IDH = "https://id.eu2.demo.factorial.dev"
COMPANY = 203284


def login(page):
    page.goto(f"{IDH}/login", wait_until="networkidle", timeout=90000)
    page.locator("input").first.fill(EMAIL)
    page.get_by_role("button", name="Iniciar").first.click()
    page.wait_for_timeout(2500)
    page.locator('input[type="password"]').first.fill(PASSWORD)
    page.get_by_role("button", name="Iniciar").first.click()
    page.wait_for_timeout(5000)
    page.goto(f"{APP}/dashboard?switchToCompanyId={COMPANY}", wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(2500)
    # dismiss onboarding
    for name in ("Next", "Skip", "Got it", "Close", "Not now"):
        b = page.get_by_role("button", name=re.compile(name, re.I))
        if b.count():
            try:
                b.first.click(timeout=1000)
                page.wait_for_timeout(500)
            except Exception:
                pass


def dump(page, name, log):
    text = page.locator("body").inner_text()[:2500]
    hrefs = []
    for a in page.locator("a").all()[:100]:
        try:
            hrefs.append({"t": (a.inner_text() or "")[:60], "h": a.get_attribute("href")})
        except Exception:
            pass
    log.append({"name": name, "url": page.url, "snip": text[:800], "hrefs": hrefs[:40]})
    page.screenshot(path=str(OUT / f"avd_ui_{name}.png"), full_page=True)


def main():
    log = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1100})
        login(page)
        dump(page, "dash", log)

        # Click Performance in sidebar
        for label in ("Performance", "Tasks", "Inbox", "Reviews", "Talent"):
            loc = page.get_by_role("link", name=re.compile(f"^{label}$", re.I))
            if not loc.count():
                loc = page.get_by_text(label, exact=True)
            if loc.count():
                try:
                    loc.first.click(timeout=3000)
                    page.wait_for_timeout(2500)
                    dump(page, f"click_{label}", log)
                except Exception as e:
                    log.append({"click_fail": label, "err": str(e)[:200]})

        # After Performance, look for Reviews / Cycles / Evaluations tabs
        for label in (
            "Reviews",
            "Review cycles",
            "Performance reviews",
            "Cycles",
            "Evaluations",
            "My tasks",
            "To do",
            "Pending",
            "AVD 180",
            "HCD Scorecard",
            "Manager review",
            "Nqabile",
        ):
            loc = page.get_by_text(label, exact=False)
            if loc.count():
                try:
                    loc.first.click(timeout=2500)
                    page.wait_for_timeout(2000)
                    dump(page, f"text_{label.replace(' ', '_')}", log)
                except Exception as e:
                    log.append({"text_fail": label, "err": str(e)[:160]})

        # Search box
        search = page.get_by_placeholder(re.compile("Search|Ask|Find", re.I))
        if search.count():
            search.first.fill("AVD 180 HCD Scorecard")
            page.keyboard.press("Enter")
            page.wait_for_timeout(2500)
            dump(page, "search", log)

        (OUT / "avd_ui_click_probe.json").write_text(
            json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print("steps", len(log), "last url", page.url)
        print(json.dumps([{k: v for k, v in x.items() if k != "hrefs"} for x in log], indent=2, ensure_ascii=False)[:5000])
        browser.close()


if __name__ == "__main__":
    main()
