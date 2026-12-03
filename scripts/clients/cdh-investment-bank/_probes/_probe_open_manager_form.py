#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Faster path: login, open panel, click Manager review, fill via DOM, capture GraphQL."""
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

RUN = ROOT / "clients" / "cdh-investment-bank" / "run_log"
APP = "https://app.eu2.demo.factorial.dev"
IDH = "https://id.eu2.demo.factorial.dev"
OVERVIEW = f"{APP}/performance_process/reviews/349637/overview/insights"
EMAIL = os.environ["UC_UI_EMAIL"]
PASSWORD = os.environ["UC_UI_PASSWORD"]


def main() -> int:
    RUN.mkdir(parents=True, exist_ok=True)
    log = {"started_at": datetime.now(timezone.utc).isoformat()}
    gql = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1200})
        page.set_default_timeout(15000)

        def on_req(req):
            if "graphql" in req.url.lower() and req.method == "POST":
                body = req.post_data or ""
                if any(k in body.lower() for k in ("mutation", "answer", "evaluation", "review")):
                    gql.append(body[:1200])

        page.on("request", on_req)

        page.goto(f"{IDH}/login", wait_until="domcontentloaded", timeout=60000)
        page.locator("input").first.fill(EMAIL)
        page.get_by_role("button", name="Iniciar").first.click()
        page.wait_for_timeout(2000)
        page.locator('input[type="password"]').first.fill(PASSWORD)
        page.get_by_role("button", name="Iniciar").first.click()
        page.wait_for_timeout(4000)
        page.goto(f"{APP}/dashboard?switchToCompanyId=203284", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2000)
        print("logged", page.url)

        page.goto(OVERVIEW + "?myReviewsPanel=open", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(6000)
        page.screenshot(path=str(RUN / "avd5_panel.png"), full_page=True)

        # Force-open Start if panel empty
        if page.get_by_text("Manager review", exact=False).count() == 0:
            b = page.get_by_role("button", name=re.compile("^Start$", re.I))
            if b.count():
                b.first.click()
                page.wait_for_timeout(3000)

        # Click the review item - use JS to find clickable with text
        clicked = page.evaluate(
            """() => {
              const nodes = Array.from(document.querySelectorAll('button,a,div,li,span'));
              const hit = nodes.find(n => {
                const t = (n.innerText || '').replace(/\\s+/g,' ').trim();
                return t.includes('Manager review') && t.includes('Nqabile');
              }) || nodes.find(n => (n.innerText || '').trim() === 'Manager review');
              if (!hit) return {ok:false, reason:'not found'};
              hit.click();
              return {ok:true, text:(hit.innerText||'').slice(0,120)};
            }"""
        )
        log["js_click"] = clicked
        print("js_click", clicked)
        page.wait_for_timeout(5000)
        page.screenshot(path=str(RUN / "avd5_after_click.png"), full_page=True)
        print("url", page.url)
        body = page.locator("body").inner_text()
        log["snip"] = body[:2000]
        print("has NPL", "[Financial] NPL" in body)
        print("has Add your answer", "Add your answer" in body)

        # If still not, try clicking Nqabile in panel via get_by_text near Manager review
        if "[Financial] NPL" not in body:
            # click all elements containing Nqabile Medi in the right half? 
            for label in ("Nqabile Medi", "Manager review", "Pending"):
                locs = page.get_by_text(label, exact=False)
                print(label, "count", locs.count())
                for i in range(min(locs.count(), 5)):
                    try:
                        locs.nth(i).click(timeout=2000, force=True)
                        page.wait_for_timeout(2500)
                        body = page.locator("body").inner_text()
                        print("after", label, i, "NPL", "[Financial] NPL" in body, "url", page.url)
                        page.screenshot(path=str(RUN / f"avd5_{label.replace(' ','_')}_{i}.png"), full_page=True)
                        if "[Financial] NPL" in body:
                            break
                    except Exception as e:
                        print("err", label, i, e)
                if "[Financial] NPL" in page.locator("body").inner_text():
                    break

        body = page.locator("body").inner_text()
        if "[Financial] NPL" not in body and "FY2025 result" not in body:
            # dump hrefs containing review/eval
            hrefs = page.evaluate(
                """() => Array.from(document.querySelectorAll('a[href]')).map(a => a.href).filter(h => /review|eval|performance/i.test(h)).slice(0,40)"""
            )
            log["hrefs"] = hrefs
            print("hrefs", hrefs)
            for h in hrefs:
                if "349637" in h or "13021674" in h or "evaluation" in h.lower():
                    page.goto(h, wait_until="domcontentloaded", timeout=60000)
                    page.wait_for_timeout(3000)
                    body = page.locator("body").inner_text()
                    print("try href", h, "NPL", "[Financial] NPL" in body)
                    if "[Financial] NPL" in body:
                        break

        body = page.locator("body").inner_text()
        log["final_snip"] = body[:2500]
        log["url"] = page.url
        log["gql_samples"] = gql[-20:]
        (RUN / "avd5_probe.json").write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8")
        page.screenshot(path=str(RUN / "avd5_final.png"), full_page=True)
        browser.close()
        print("DONE", page.url if False else log["url"])
        return 0 if ("[Financial] NPL" in body or "FY2025 result" in body) else 1


if __name__ == "__main__":
    raise SystemExit(main())
