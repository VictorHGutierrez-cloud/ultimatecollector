#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Login as Thandiwe, open manager AVD via /performance_process, fill + submit.

Env: UC_UI_EMAIL / UC_UI_PASSWORD
"""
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
    for name in ("Next", "Skip", "Got it", "Close"):
        b = page.get_by_role("button", name=re.compile(f"^{name}$", re.I))
        if b.count():
            try:
                b.first.click(timeout=800)
            except Exception:
                pass


def body_has_questionnaire(page) -> bool:
    t = page.locator("body").inner_text()
    return "[Financial] NPL" in t or "FY2025 result vs target" in t


def open_questionnaire(page, log: Dict[str, Any]) -> None:
    # Primary route from sidebar
    page.goto(f"{APP}/performance_process", wait_until="domcontentloaded", timeout=90000)
    page.wait_for_timeout(3000)
    page.screenshot(path=str(RUN / "avd2_perf_home.png"), full_page=True)
    log["perf_home_url"] = page.url
    log["perf_home_snip"] = page.locator("body").inner_text()[:1500]

    # Click through likely UI labels
    click_order = [
        "Reviews",
        "Review cycles",
        "Cycles",
        "AVD 180 | HCD Scorecard closeout | FY 2025",
        "AVD 180",
        "HCD Scorecard",
        "Manager review",
        "Nqabile Medi - Manager review",
        "Nqabile Medi",
        "Pending",
        "Answer review",
        "Start review",
        "Continue",
    ]
    for label in click_order:
        if body_has_questionnaire(page):
            return
        loc = page.get_by_text(label, exact=False)
        if not loc.count():
            continue
        try:
            loc.first.click(timeout=2500)
            page.wait_for_timeout(2000)
            log.setdefault("clicks", []).append({"label": label, "url": page.url})
            page.screenshot(path=str(RUN / f"avd2_after_{re.sub(r'[^a-zA-Z0-9]+','_',label)[:40]}.png"), full_page=True)
        except Exception as e:
            log.setdefault("click_errors", []).append({"label": label, "err": str(e)[:160]})

    # Tasks / Inbox fallback
    for path in ("/tasks", "/inbox"):
        if body_has_questionnaire(page):
            return
        page.goto(f"{APP}{path}", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2000)
        for label in ("AVD 180", "Nqabile", "Manager review", "HCD Scorecard", "Performance review"):
            loc = page.get_by_text(label, exact=False)
            if loc.count():
                try:
                    loc.first.click(timeout=2000)
                    page.wait_for_timeout(2000)
                except Exception:
                    pass
        if body_has_questionnaire(page):
            return

    # Deep links guessed from SPA patterns
    for url in [
        f"{APP}/performance_process/reviews/{PROCESS}",
        f"{APP}/performance_process/{PROCESS}",
        f"{APP}/performance_process/evaluations/{EVAL}",
        f"{APP}/performance_process/evaluation/{EVAL}",
        f"{APP}/performance_process/reviews/{PROCESS}/evaluations/{EVAL}",
    ]:
        page.goto(url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2000)
        if body_has_questionnaire(page):
            log["deep_link"] = page.url
            return

    page.screenshot(path=str(RUN / "avd2_nav_fail.png"), full_page=True)
    raise RuntimeError(f"Questionnaire not found. last={page.url}")


def answer_number_for_section(title: str) -> str:
    t = title.lower()
    if "npl" in t:
        return "1.8"
    if "cost to income" in t or "cir" in t:
        return "32.1"
    if "roa" in t:
        return "6.2"
    if "roe" in t:
        return "61"
    if "reduce cost" in t:
        return "11"
    if "npat" in t:
        return "36.2"
    if "deposit" in t:
        return "105"
    if "90%" in t or "100%" in t or "%" in t:
        return "94"
    return "4"


def fill_all(page, log: Dict[str, Any]) -> int:
    filled = 0
    # Multiple scroll passes over long form
    for pass_i in range(50):
        before = filled
        # numbers
        for sel in ('input[type="number"]', 'input[inputmode="decimal"]', 'input[inputmode="numeric"]', 'input[type="text"]'):
            locs = page.locator(sel)
            for i in range(locs.count()):
                el = locs.nth(i)
                try:
                    if not el.is_visible():
                        continue
                    cur = (el.input_value() or "").strip()
                    if cur:
                        continue
                    # skip search boxes etc
                    ph = (el.get_attribute("placeholder") or "").lower()
                    if any(x in ph for x in ("search", "ask", "filter", "email")):
                        continue
                    # only fill if near questionnaire markers
                    parent_text = ""
                    try:
                        parent_text = el.locator("xpath=ancestor::*[self::section or self::div][1]").inner_text(timeout=300)[:300]
                    except Exception:
                        parent_text = ""
                    if "FY2025" not in parent_text and "weight" not in parent_text.lower() and "result vs target" not in parent_text.lower():
                        # still allow empty "Add your answer" number fields on review page
                        if "add your answer" not in ph and el.get_attribute("type") != "number":
                            continue
                    val = answer_number_for_section(parent_text)
                    el.click()
                    el.fill(val)
                    filled += 1
                    page.wait_for_timeout(80)
                except Exception:
                    continue

        # textareas
        tas = page.locator("textarea")
        for i in range(tas.count()):
            el = tas.nth(i)
            try:
                if not el.is_visible():
                    continue
                if (el.input_value() or "").strip():
                    continue
                el.fill(
                    "FY2025 manager closeout: evidence reviewed. Indicator achieved "
                    "against HCD scorecard expectations with Q1–Q4 notes on file."
                )
                filled += 1
                page.wait_for_timeout(80)
            except Exception:
                continue

        # contenteditable
        eds = page.locator('[contenteditable="true"]')
        for i in range(eds.count()):
            el = eds.nth(i)
            try:
                if not el.is_visible():
                    continue
                txt = (el.inner_text() or "").strip().lower()
                if txt and txt not in {"add your answer", "write something…", "write something...", ""}:
                    continue
                el.click()
                page.keyboard.type(
                    "Manager evidence for FY2025: met expectations on this indicator.",
                    delay=5,
                )
                filled += 1
                page.wait_for_timeout(80)
            except Exception:
                continue

        # ratings: click 4
        fours = page.get_by_role("button", name=re.compile(r"^4$"))
        for i in range(fours.count()):
            btn = fours.nth(i)
            try:
                if not btn.is_visible():
                    continue
                if btn.get_attribute("aria-pressed") == "true":
                    continue
                btn.click(timeout=1000)
                filled += 1
                page.wait_for_timeout(60)
            except Exception:
                continue

        log.setdefault("passes", []).append({"i": pass_i, "filled_delta": filled - before, "total": filled})
        page.mouse.wheel(0, 1600)
        page.wait_for_timeout(350)
        if pass_i > 8 and filled == before:
            page.keyboard.press("PageDown")
            page.wait_for_timeout(300)
            # stop after several empty passes near end
            empty = sum(1 for p in log["passes"][-5:] if p["filled_delta"] == 0)
            if empty >= 5:
                page.keyboard.press("End")
                page.wait_for_timeout(400)
                # one last fill attempt at bottom
                continue_empty = True
                break
    return filled


def submit(page, log: Dict[str, Any]) -> None:
    page.keyboard.press("End")
    page.wait_for_timeout(1000)
    for name in ("Submit", "Publish", "Finish", "Complete", "Send", "Enviar", "Publicar", "Finalizar"):
        btn = page.get_by_role("button", name=re.compile(name, re.I))
        if btn.count():
            try:
                btn.last.click(timeout=3000)
                log["submit"] = name
                page.wait_for_timeout(1500)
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
        print("missing UC_UI_EMAIL/UC_UI_PASSWORD")
        return 2
    RUN.mkdir(parents=True, exist_ok=True)
    log: Dict[str, Any] = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "email": email,
        "process": PROCESS,
        "eval": EVAL,
    }
    gql: List[dict] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 1100})
        page = context.new_page()

        def on_resp(resp):
            try:
                if "graphql" in resp.url.lower() and resp.request.method == "POST":
                    body = resp.request.post_data or ""
                    if any(k in body.lower() for k in ("review", "evaluation", "answer", "questionnaire")):
                        gql.append({"status": resp.status, "snip": body[:600]})
            except Exception:
                pass

        page.on("response", on_resp)
        login(page, email, password)
        open_questionnaire(page, log)
        log["opened_url"] = page.url
        page.screenshot(path=str(RUN / "avd2_opened.png"), full_page=True)
        filled = fill_all(page, log)
        log["filled"] = filled
        page.screenshot(path=str(RUN / "avd2_filled.png"), full_page=True)
        submit(page, log)
        page.wait_for_timeout(2500)
        page.screenshot(path=str(RUN / "avd2_submitted.png"), full_page=True)
        log["final_url"] = page.url
        log["gql"] = gql[-40:]
        context.storage_state(path=str(RUN / "ui_storage_state.json"))
        browser.close()

    # API verify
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
                "eval_status": (body or {}).get("status") if isinstance(body, dict) else None,
                "published": (body or {}).get("published") if isinstance(body, dict) else None,
                "url": log.get("opened_url"),
            },
            ensure_ascii=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
