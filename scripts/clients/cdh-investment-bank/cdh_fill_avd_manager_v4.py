#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Click My reviews > Manager review for Nqabile, fill, submit."""
from __future__ import annotations

import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from playwright.sync_api import sync_playwright

CLIENT = ROOT / "clients" / "cdh-investment-bank"
RUN = CLIENT / "run_log"
APP = "https://app.eu2.demo.factorial.dev"
IDH = "https://id.eu2.demo.factorial.dev"
COMPANY = 203284
PROCESS = "349637"
EVAL = "13021674"
OVERVIEW = f"{APP}/performance_process/reviews/{PROCESS}/overview/insights"


def creds() -> Tuple[str, str]:
    return os.environ.get("UC_UI_EMAIL", "").strip(), os.environ.get("UC_UI_PASSWORD", "").strip()


def login(page, email: str, password: str) -> None:
    page.goto(f"{IDH}/login", wait_until="networkidle", timeout=90000)
    page.locator("input").first.fill(email)
    page.get_by_role("button", name="Iniciar").first.click()
    page.wait_for_timeout(2500)
    page.locator('input[type="password"]').first.fill(password)
    page.get_by_role("button", name="Iniciar").first.click()
    page.wait_for_timeout(5000)
    page.goto(f"{APP}/dashboard?switchToCompanyId={COMPANY}", wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(1500)


def has_q(page) -> bool:
    t = page.locator("body").inner_text()
    return "[Financial] NPL" in t or "FY2025 result vs target" in t


def open_form(page, log: Dict[str, Any]) -> None:
    page.goto(OVERVIEW + "?myReviewsPanel=open", wait_until="networkidle", timeout=120000)
    page.wait_for_timeout(4000)
    # ensure panel open via Start if needed
    if not page.get_by_text("My reviews", exact=False).count():
        st = page.get_by_role("button", name=re.compile("^Start$", re.I))
        if st.count():
            st.first.click()
            page.wait_for_timeout(3000)

    page.screenshot(path=str(RUN / "avd4_panel.png"), full_page=True)

    # Click the pending Manager review card for Nqabile inside the panel
    candidates = [
        page.locator("text=Manager review").filter(has=page.locator("text=Nqabile")),
        page.get_by_text("Manager review", exact=False),
        page.get_by_text("Nqabile Medi", exact=False),
        page.locator('[class*="review"]').filter(has_text="Nqabile"),
        page.locator("button, a, div, li").filter(has_text=re.compile("Manager review", re.I)),
    ]
    for loc in candidates:
        if not loc.count():
            continue
        for i in range(min(loc.count(), 6)):
            try:
                el = loc.nth(i)
                if not el.is_visible():
                    continue
                el.click(timeout=3000)
                page.wait_for_timeout(4000)
                log.setdefault("clicks", []).append({"i": i, "url": page.url})
                page.screenshot(path=str(RUN / f"avd4_click_{i}.png"), full_page=True)
                if has_q(page):
                    log["opened"] = page.url
                    return
                # maybe need a nested Start / Answer
                for lab in ("Start", "Answer", "Continue", "Open"):
                    b = page.get_by_role("button", name=re.compile(f"^{lab}$", re.I))
                    if b.count():
                        b.first.click(timeout=2000)
                        page.wait_for_timeout(3000)
                        if has_q(page):
                            log["opened"] = page.url
                            return
            except Exception as e:
                log.setdefault("click_err", []).append(str(e)[:160])

    # Try row arrow / Pending cell
    page.goto(OVERVIEW, wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(3000)
    # click right-arrow near Nqabile row if present
    row = page.locator("tr, [role='row'], div").filter(has_text="Nqabile Medi")
    if row.count():
        try:
            row.first.click(timeout=3000)
            page.wait_for_timeout(2000)
        except Exception:
            pass
        arrow = row.first.locator("button, a, [aria-label*='arrow'], svg")
        for i in range(min(arrow.count(), 8)):
            try:
                arrow.nth(i).click(timeout=1500)
                page.wait_for_timeout(3000)
                if has_q(page):
                    log["opened"] = page.url
                    return
            except Exception:
                continue

    page.screenshot(path=str(RUN / "avd4_fail.png"), full_page=True)
    log["fail_snip"] = page.locator("body").inner_text()[:2500]
    raise RuntimeError(f"Could not open questionnaire. url={page.url}")


def fill(page, log: Dict[str, Any]) -> int:
    filled = 0
    for pass_i in range(70):
        before = filled
        # numbers
        for el_i in range(page.locator('input[type="number"]').count()):
            el = page.locator('input[type="number"]').nth(el_i)
            try:
                if el.is_visible() and not (el.input_value() or "").strip():
                    ctx = ""
                    try:
                        ctx = el.locator("xpath=ancestor::div[3]").inner_text(timeout=200)[:200].lower()
                    except Exception:
                        pass
                    val = "1.8" if "npl" in ctx else ("32.1" if "cost to income" in ctx else ("6.2" if "roa" in ctx else ("61" if "roe" in ctx else ("11" if "reduce cost" in ctx else ("36.2" if "npat" in ctx else ("105" if "deposit" in ctx else ("94" if "%" in ctx else "4")))))))
                    el.fill(val)
                    filled += 1
            except Exception:
                pass
        # text inputs Add your answer
        for el_i in range(page.locator("input").count()):
            el = page.locator("input").nth(el_i)
            try:
                if not el.is_visible():
                    continue
                ph = (el.get_attribute("placeholder") or "").lower()
                typ = (el.get_attribute("type") or "").lower()
                if typ in ("hidden", "checkbox", "radio", "search"):
                    continue
                if (el.input_value() or "").strip():
                    continue
                if "add your answer" in ph:
                    el.fill("4")
                    filled += 1
            except Exception:
                pass
        for el_i in range(page.locator("textarea").count()):
            el = page.locator("textarea").nth(el_i)
            try:
                if el.is_visible() and not (el.input_value() or "").strip():
                    el.fill("FY2025 manager evidence: on target vs HCD scorecard. Reviewed by Thandiwe Phiri.")
                    filled += 1
            except Exception:
                pass
        for el_i in range(page.locator('[contenteditable="true"]').count()):
            el = page.locator('[contenteditable="true"]').nth(el_i)
            try:
                if not el.is_visible():
                    continue
                txt = (el.inner_text() or "").strip().lower()
                if txt and txt not in {"add your answer", "write something…", "write something..."}:
                    continue
                el.click()
                page.keyboard.type("FY2025 manager evidence: met expectations.", delay=1)
                filled += 1
            except Exception:
                pass
        fours = page.get_by_role("button", name=re.compile(r"^4$"))
        for i in range(fours.count()):
            btn = fours.nth(i)
            try:
                if btn.is_visible() and btn.get_attribute("aria-pressed") != "true":
                    btn.click(timeout=700)
                    filled += 1
            except Exception:
                pass
        log.setdefault("passes", []).append({"i": pass_i, "delta": filled - before, "total": filled})
        page.mouse.wheel(0, 1400)
        page.wait_for_timeout(280)
        if pass_i > 12 and sum(1 for p in log["passes"][-7:] if p["delta"] == 0) >= 7:
            break
    return filled


def submit(page, log: Dict[str, Any]) -> None:
    page.keyboard.press("End")
    page.wait_for_timeout(800)
    for name in ("Submit", "Publish", "Finish", "Complete", "Submit review", "Publish review"):
        btn = page.get_by_role("button", name=re.compile(name, re.I))
        if btn.count():
            try:
                btn.last.click(timeout=4000)
                log["submit"] = name
                page.wait_for_timeout(2000)
                for conf in ("Confirm", "Yes", "Submit", "Publish", "OK"):
                    c = page.get_by_role("button", name=re.compile(f"^{conf}$", re.I))
                    if c.count():
                        c.first.click(timeout=2000)
                        log["confirm"] = conf
                        page.wait_for_timeout(1500)
                return
            except Exception as e:
                log.setdefault("submit_err", []).append(f"{name}:{e}")
    log["submit"] = None


def main() -> int:
    email, password = creds()
    if not email or not password:
        print("missing creds")
        return 2
    log: Dict[str, Any] = {"started_at": datetime.now(timezone.utc).isoformat()}
    gql: List[dict] = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 1200})
        page = context.new_page()

        def on_resp(resp):
            try:
                if "graphql" in resp.url.lower() and resp.request.method == "POST":
                    body = resp.request.post_data or ""
                    if any(k in body.lower() for k in ("answer", "evaluation", "review", "publish", "questionnaire")):
                        gql.append({"status": resp.status, "snip": body[:900]})
            except Exception:
                pass

        page.on("response", on_resp)
        login(page, email, password)
        open_form(page, log)
        filled = fill(page, log)
        log["filled"] = filled
        page.screenshot(path=str(RUN / "avd4_filled.png"), full_page=True)
        submit(page, log)
        page.wait_for_timeout(3000)
        page.screenshot(path=str(RUN / "avd4_done.png"), full_page=True)
        log["final_url"] = page.url
        log["gql"] = gql[-60:]
        context.storage_state(path=str(RUN / "ui_storage_state.json"))
        browser.close()

    from ultimate_collector.core.client_config import activate_client

    activate_client("cdh-investment-bank")
    sys.path.insert(0, str(CLIENT))
    from api_helpers import CdhApi, save_json

    api = CdhApi()
    st, body = api.get(f"performance/review_evaluations/{EVAL}")
    log["evaluation_after"] = body
    log["finished_at"] = datetime.now(timezone.utc).isoformat()
    save_json(RUN / "avd_fill_manager_latest.json", log)
    print(
        json.dumps(
            {
                "filled": filled,
                "submit": log.get("submit"),
                "status": (body or {}).get("status") if isinstance(body, dict) else None,
                "published": (body or {}).get("published") if isinstance(body, dict) else None,
                "opened": log.get("opened"),
            },
            ensure_ascii=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
