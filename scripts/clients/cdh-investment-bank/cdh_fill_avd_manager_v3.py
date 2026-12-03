#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Open AVD overview, click Start on pending manager review, fill all answers, submit."""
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
    page.wait_for_timeout(2000)


def has_q(page) -> bool:
    t = page.locator("body").inner_text()
    return "[Financial] NPL" in t or "FY2025 result vs target" in t or "Add your answer" in t


def open_form(page, log: Dict[str, Any]) -> None:
    page.goto(OVERVIEW, wait_until="networkidle", timeout=120000)
    page.wait_for_timeout(5000)
    # wait for pending card / Start
    for _ in range(20):
        if page.get_by_text("1 pending", exact=False).count() or page.get_by_role("button", name=re.compile("^Start$", re.I)).count():
            break
        page.wait_for_timeout(1000)
    page.screenshot(path=str(RUN / "avd3_overview.png"), full_page=True)
    log["overview_url"] = page.url

    # Prefer Start button on Reviews pending card
    started = False
    start_btns = page.get_by_role("button", name=re.compile("^Start$", re.I))
    if start_btns.count():
        try:
            start_btns.first.click(timeout=5000)
            started = True
            log["clicked"] = "Start"
            page.wait_for_timeout(4000)
        except Exception as e:
            log["start_err"] = str(e)[:200]

    if not has_q(page):
        # open my reviews panel
        page.goto(OVERVIEW + "?myReviewsPanel=open", wait_until="networkidle", timeout=90000)
        page.wait_for_timeout(3000)
        for label in ("Start", "Pending", "Nqabile Medi", "Manager review", "Answer"):
            loc = page.get_by_role("button", name=re.compile(label, re.I))
            if not loc.count():
                loc = page.get_by_text(label, exact=False)
            if loc.count():
                try:
                    loc.first.click(timeout=3000)
                    page.wait_for_timeout(3000)
                    log.setdefault("extra_clicks", []).append(label)
                    if has_q(page):
                        break
                except Exception:
                    pass

    if not has_q(page):
        # click Pending status in table row for Nqabile
        row = page.get_by_text("Nqabile Medi", exact=False)
        if row.count():
            try:
                row.first.click(timeout=3000)
                page.wait_for_timeout(2000)
            except Exception:
                pass
        pending = page.get_by_text("Pending", exact=True)
        for i in range(min(pending.count(), 5)):
            try:
                pending.nth(i).click(timeout=2000)
                page.wait_for_timeout(3000)
                if has_q(page):
                    log["clicked"] = f"Pending#{i}"
                    break
            except Exception:
                continue

    page.screenshot(path=str(RUN / "avd3_after_start.png"), full_page=True)
    log["form_url"] = page.url
    log["form_snip"] = page.locator("body").inner_text()[:2000]
    if not has_q(page):
        raise RuntimeError(f"Form not open. url={page.url}")


def fill(page, log: Dict[str, Any]) -> int:
    filled = 0
    for pass_i in range(60):
        before = filled

        # Number / text inputs that say Add your answer
        inputs = page.locator("input")
        for i in range(inputs.count()):
            el = inputs.nth(i)
            try:
                if not el.is_visible():
                    continue
                typ = (el.get_attribute("type") or "text").lower()
                if typ in ("hidden", "checkbox", "radio", "file", "submit", "button"):
                    continue
                ph = (el.get_attribute("placeholder") or "").lower()
                cur = (el.input_value() or "").strip()
                if cur:
                    continue
                if typ == "number" or "add your answer" in ph or typ == "text":
                    # avoid global search
                    if "search" in ph or "ask" in ph:
                        continue
                    # contextual value
                    ctx = ""
                    try:
                        ctx = el.locator("xpath=ancestor::div[contains(@class,'') or true][1]").inner_text(timeout=200)[:250]
                    except Exception:
                        ctx = ph
                    val = "4"
                    cl = ctx.lower()
                    if "npl" in cl:
                        val = "1.8"
                    elif "cost to income" in cl:
                        val = "32.1"
                    elif "roa" in cl:
                        val = "6.2"
                    elif "roe" in cl:
                        val = "61"
                    elif "reduce cost" in cl:
                        val = "11"
                    elif "npat" in cl:
                        val = "36.2"
                    elif "deposit" in cl:
                        val = "105"
                    elif "%" in cl:
                        val = "94"
                    elif typ != "number" and "add your answer" not in ph:
                        continue
                    el.click()
                    el.fill(val)
                    filled += 1
                    page.wait_for_timeout(50)
            except Exception:
                continue

        for sel in ("textarea", '[contenteditable="true"]'):
            locs = page.locator(sel)
            for i in range(locs.count()):
                el = locs.nth(i)
                try:
                    if not el.is_visible():
                        continue
                    if sel == "textarea":
                        if (el.input_value() or "").strip():
                            continue
                        el.fill(
                            "FY2025 manager evidence: indicator delivered vs HCD scorecard. "
                            "Q1–Q4 trail reviewed by Thandiwe Phiri."
                        )
                    else:
                        txt = (el.inner_text() or "").strip().lower()
                        if txt and txt not in {"add your answer", "write something…", "write something..."}:
                            continue
                        el.click()
                        page.keyboard.type(
                            "FY2025 manager evidence: met expectations on this indicator.",
                            delay=2,
                        )
                    filled += 1
                    page.wait_for_timeout(50)
                except Exception:
                    continue

        fours = page.get_by_role("button", name=re.compile(r"^4$"))
        for i in range(fours.count()):
            btn = fours.nth(i)
            try:
                if not btn.is_visible():
                    continue
                if btn.get_attribute("aria-pressed") == "true":
                    continue
                btn.click(timeout=800)
                filled += 1
                page.wait_for_timeout(40)
            except Exception:
                continue

        log.setdefault("passes", []).append({"i": pass_i, "delta": filled - before, "total": filled})
        page.mouse.wheel(0, 1500)
        page.wait_for_timeout(300)
        if pass_i > 10 and filled == before:
            page.keyboard.press("PageDown")
            page.wait_for_timeout(250)
            empty = sum(1 for p in log["passes"][-6:] if p["delta"] == 0)
            if empty >= 6:
                break
    return filled


def submit(page, log: Dict[str, Any]) -> None:
    page.keyboard.press("End")
    page.wait_for_timeout(1000)
    for name in ("Submit", "Publish", "Finish", "Complete", "Send review", "Submit review"):
        btn = page.get_by_role("button", name=re.compile(name, re.I))
        if btn.count():
            try:
                btn.last.click(timeout=4000)
                log["submit"] = name
                page.wait_for_timeout(2000)
                for conf in ("Confirm", "Yes", "Submit", "Publish", "OK", "Continue"):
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
    RUN.mkdir(parents=True, exist_ok=True)
    log: Dict[str, Any] = {"started_at": datetime.now(timezone.utc).isoformat(), "email": email}
    gql: List[dict] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 1200})
        page = context.new_page()

        def on_resp(resp):
            try:
                if "graphql" in resp.url.lower() and resp.request.method == "POST":
                    body = resp.request.post_data or ""
                    low = body.lower()
                    if any(k in low for k in ("answer", "evaluation", "review", "questionnaire", "publish")):
                        gql.append({"status": resp.status, "snip": body[:800]})
            except Exception:
                pass

        page.on("response", on_resp)
        login(page, email, password)
        open_form(page, log)
        filled = fill(page, log)
        log["filled"] = filled
        page.screenshot(path=str(RUN / "avd3_filled.png"), full_page=True)
        submit(page, log)
        page.wait_for_timeout(3000)
        page.screenshot(path=str(RUN / "avd3_done.png"), full_page=True)
        log["final_url"] = page.url
        log["gql"] = gql[-50:]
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
                "form_url": log.get("form_url"),
            },
            ensure_ascii=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
