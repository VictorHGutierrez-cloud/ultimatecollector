#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Probe navigation to manager AVD questionnaire."""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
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
    page.wait_for_timeout(2000)


def main():
    urls_tried = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1100})
        login(page)

        # Collect sidebar links
        links = []
        for a in page.locator("a").all()[:80]:
            try:
                href = a.get_attribute("href") or ""
                text = (a.inner_text() or "").strip()[:80]
                if href or text:
                    links.append({"text": text, "href": href})
            except Exception:
                pass
        (OUT / "avd_nav_links.json").write_text(json.dumps(links, indent=2), encoding="utf-8")

        candidates = [
            f"{APP}/performance/reviews",
            f"{APP}/performance/review_processes",
            f"{APP}/performance/evaluations",
            f"{APP}/performance/my_reviews",
            f"{APP}/performance/reviews/349637",
            f"{APP}/performance/reviews/processes/349637",
            f"{APP}/performance/review_processes/349637",
            f"{APP}/performance/evaluations/13021674",
            f"{APP}/performance/review_evaluations/13021674",
            f"{APP}/reviews/349637",
            f"{APP}/soft/performance/reviews",
        ]
        for url in candidates:
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(2000)
            title = page.title()
            body = page.locator("body").inner_text()[:1500]
            hit = "AVD 180" in body or "Nqabile" in body or "Manager review" in body or "HCD Scorecard" in body
            urls_tried.append({"url": page.url, "title": title, "hit": hit, "snip": body[:400]})
            safe = url.rstrip("/").split("/")[-1] or "root"
            page.screenshot(path=str(OUT / f"avd_nav_{safe}.png"), full_page=True)
            if hit:
                # try click AVD
                for t in ["AVD 180", "HCD Scorecard", "Manager review", "Nqabile Medi", "Pending"]:
                    loc = page.get_by_text(t, exact=False)
                    if loc.count():
                        try:
                            loc.first.click(timeout=2000)
                            page.wait_for_timeout(2000)
                            urls_tried.append({"clicked": t, "url": page.url, "snip": page.locator("body").inner_text()[:500]})
                            page.screenshot(path=str(OUT / f"avd_nav_after_{t.replace(' ','_')}.png"), full_page=True)
                        except Exception as e:
                            urls_tried.append({"click_fail": t, "err": str(e)[:200]})

        (OUT / "avd_nav_probe.json").write_text(json.dumps(urls_tried, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps(urls_tried, indent=2, ensure_ascii=False)[:4000])
        browser.close()


if __name__ == "__main__":
    main()
