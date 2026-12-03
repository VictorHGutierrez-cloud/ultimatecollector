#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Fill Manager AVD evaluation for Nqabile Medi as Thandiwe (hellen@...).

Requires:
  UC_UI_EMAIL / UC_UI_PASSWORD

Uso:
  python scripts/clients/cdh-investment-bank/cdh_fill_avd_manager.py --apply
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from playwright.sync_api import sync_playwright  # noqa: E402

CLIENT_DIR = ROOT / "clients" / "cdh-investment-bank"
RUN_LOG = CLIENT_DIR / "run_log"
PROCESS_ID = "349637"
EVAL_ID = "13021674"
COMPANY_ID = 203284
APP = "https://app.eu2.demo.factorial.dev"
IDH = "https://id.eu2.demo.factorial.dev"


def _resolve_creds() -> Tuple[str, str]:
    for ek, pk in (
        ("UC_UI_EMAIL", "UC_UI_PASSWORD"),
        ("CDH_UI_EMAIL", "CDH_UI_PASSWORD"),
    ):
        email = os.environ.get(ek, "").strip()
        password = os.environ.get(pk, "").strip()
        if email and password:
            return email, password
    return "", ""


def _login(page, *, email: str, password: str) -> None:
    page.goto(f"{IDH}/login", wait_until="networkidle", timeout=90000)
    page.locator("input").first.fill(email)
    for name in ("Iniciar", "Continue", "Continuar", "Next"):
        b = page.get_by_role("button", name=name)
        if b.count():
            b.first.click()
            break
    page.wait_for_timeout(2500)
    page.locator('input[type="password"]').first.fill(password)
    for name in ("Iniciar", "Continuar", "Entrar", "Log in", "Login", "Continue", "Sign in"):
        b = page.get_by_role("button", name=name)
        if b.count():
            b.first.click()
            break
    page.wait_for_timeout(5000)
    page.goto(
        f"{APP}/dashboard?switchToCompanyId={COMPANY_ID}",
        wait_until="networkidle",
        timeout=90000,
    )
    page.wait_for_timeout(2500)
    if "login" in page.url or "id." in page.url:
        raise RuntimeError(f"Login failed at {page.url}")


def _open_manager_review(page) -> None:
    # Sidebar "Performance" points to /performance_process (not /performance)
    candidates = [
        f"{APP}/performance_process",
        f"{APP}/performance_process/reviews",
        f"{APP}/tasks",
        f"{APP}/inbox",
        f"{APP}/performance_process/reviews/{PROCESS_ID}",
        f"{APP}/performance_process/evaluations/{EVAL_ID}",
        f"{APP}/performance_process/{PROCESS_ID}",
        f"{APP}/performance/reviews/{PROCESS_ID}",
        f"{APP}/performance",
    ]
    for url in candidates:
        page.goto(url, wait_until="domcontentloaded", timeout=90000)
        page.wait_for_timeout(2500)
        # click review name if list
        title = page.get_by_text("AVD 180 | HCD Scorecard closeout | FY 2025", exact=False)
        if title.count():
            title.first.click()
            page.wait_for_timeout(2000)
        # Manager review entry points
        for label in (
            "Manager review",
            "Manager Review",
            "Nqabile Medi - Manager review",
            "Nqabile Medi",
            "Pending",
            "Answer",
            "Start",
            "Continue",
        ):
            loc = page.get_by_text(label, exact=False)
            if loc.count():
                # Prefer manager review link near Nqabile
                try:
                    loc.first.click(timeout=2000)
                    page.wait_for_timeout(1500)
                except Exception:
                    pass
        if page.get_by_text("[Financial] NPL", exact=False).count():
            return
        if page.get_by_text("Manager review", exact=False).count() and page.get_by_text(
            "Nqabile", exact=False
        ).count():
            # click into the questionnaire
            nq = page.get_by_text("Nqabile Medi", exact=False)
            if nq.count():
                nq.first.click()
                page.wait_for_timeout(2000)
            if page.get_by_text("[Financial] NPL", exact=False).count():
                return

    page.screenshot(path=str(RUN_LOG / "avd_fill_nav_fail.png"), full_page=True)
    raise RuntimeError(f"Could not open manager questionnaire. url={page.url}")


def _fill_visible_answers(page, log: Dict[str, Any]) -> int:
    """Fill all currently rendered number/text/rating questions on the page."""
    filled = 0

    # Number inputs
    number_inputs = page.locator(
        'input[type="number"], input[inputmode="decimal"], input[inputmode="numeric"]'
    )
    for i in range(number_inputs.count()):
        el = number_inputs.nth(i)
        try:
            if not el.is_visible():
                continue
            val = el.input_value()
            if val and val.strip():
                continue
            # Default strong demo values; NPL-like % use ~1.8, others ~95/4
            placeholder_ctx = ""
            try:
                placeholder_ctx = (el.get_attribute("placeholder") or "") + " " + (el.get_attribute("aria-label") or "")
            except Exception:
                pass
            answer = "4"
            # Prefer values that look like % KPIs when nearby text mentions %
            section = page.locator("section, [data-testid], form, div").filter(has=el)
            nearby = ""
            try:
                nearby = section.first.inner_text(timeout=500)[:400].lower()
            except Exception:
                nearby = placeholder_ctx.lower()
            if "npl" in nearby:
                answer = "1.8"
            elif "cir" in nearby or "cost to income" in nearby:
                answer = "32.1"
            elif "roa" in nearby:
                answer = "6.2"
            elif "roe" in nearby:
                answer = "61.0"
            elif "cost by 10" in nearby or "reduce cost" in nearby:
                answer = "11"
            elif "npat" in nearby or "k35" in nearby:
                answer = "36.2"
            elif "deposit" in nearby or "k100" in nearby:
                answer = "105"
            elif "%" in nearby or "90%" in nearby or "100%" in nearby:
                answer = "92"
            el.click()
            el.fill(answer)
            filled += 1
            page.wait_for_timeout(120)
        except Exception as exc:
            log.setdefault("number_errors", []).append(str(exc)[:200])

    # Textareas / rich text
    text_areas = page.locator("textarea")
    for i in range(text_areas.count()):
        el = text_areas.nth(i)
        try:
            if not el.is_visible():
                continue
            val = el.input_value()
            if val and val.strip():
                continue
            el.click()
            el.fill(
                "FY2025 manager assessment: on-target delivery with documented evidence "
                "across quarters. HCD Administration Manager contribution confirmed by "
                "Chisomo/Thandiwe review pack. Ready for FY2026 cascade."
            )
            filled += 1
            page.wait_for_timeout(120)
        except Exception as exc:
            log.setdefault("text_errors", []).append(str(exc)[:200])

    # contenteditable / TipTap style
    editables = page.locator('[contenteditable="true"]')
    for i in range(editables.count()):
        el = editables.nth(i)
        try:
            if not el.is_visible():
                continue
            txt = (el.inner_text() or "").strip()
            if txt and txt.lower() not in {"add your answer", "write something…", "write something..."}:
                continue
            el.click()
            el.fill(
                "Evidence logged for FY2025 closeout. Indicator met expectations with "
                "clear Q1–Q4 trail for the HCD scorecard."
            )
            filled += 1
            page.wait_for_timeout(120)
        except Exception as exc:
            log.setdefault("editable_errors", []).append(str(exc)[:200])

    # Rating buttons 1-5: pick 4 (Exceeded) as default demo score
    # Prefer buttons that are exactly "4" within rating groups still unanswered
    rating_fours = page.get_by_role("button", name=re.compile(r"^4$"))
    for i in range(rating_fours.count()):
        btn = rating_fours.nth(i)
        try:
            if not btn.is_visible():
                continue
            # Skip if already pressed/selected
            pressed = btn.get_attribute("aria-pressed")
            cls = btn.get_attribute("class") or ""
            if pressed == "true" or "selected" in cls.lower() or "active" in cls.lower():
                continue
            btn.click(timeout=1500)
            filled += 1
            page.wait_for_timeout(100)
        except Exception:
            continue

    # Fallback: click visible "4" text nodes that look like rating chips
    if filled < 5:
        chips = page.locator('button:has-text("4"), [role="radio"]:has-text("4"), [role="option"]:has-text("4")')
        for i in range(min(chips.count(), 80)):
            chip = chips.nth(i)
            try:
                if chip.is_visible():
                    chip.click(timeout=800)
                    filled += 1
                    page.wait_for_timeout(80)
            except Exception:
                continue

    return filled


def _scroll_and_fill(page, log: Dict[str, Any]) -> int:
    total = 0
    # Scroll through long questionnaire multiple passes
    for pass_i in range(40):
        filled = _fill_visible_answers(page, log)
        total += filled
        log.setdefault("passes", []).append({"pass": pass_i, "filled": filled, "url": page.url})
        # Scroll down
        page.mouse.wheel(0, 1400)
        page.wait_for_timeout(400)
        # If little progress late, try PageDown
        if pass_i > 5 and filled == 0:
            page.keyboard.press("PageDown")
            page.wait_for_timeout(300)
            filled2 = _fill_visible_answers(page, log)
            total += filled2
            if filled2 == 0 and pass_i > 12:
                # try End then back a bit then stop if still empty
                page.keyboard.press("End")
                page.wait_for_timeout(500)
                filled3 = _fill_visible_answers(page, log)
                total += filled3
                if filled3 == 0:
                    break
    return total


def _submit(page, log: Dict[str, Any]) -> None:
    page.keyboard.press("End")
    page.wait_for_timeout(800)
    for name in (
        "Submit",
        "Publish",
        "Send",
        "Finish",
        "Complete",
        "Submit review",
        "Publish review",
        "Save and submit",
        "Save & submit",
        "Enviar",
        "Publicar",
        "Finalizar",
    ):
        btn = page.get_by_role("button", name=re.compile(name, re.I))
        if btn.count():
            try:
                btn.last.click(timeout=3000)
                page.wait_for_timeout(2000)
                log["submit_clicked"] = name
                # confirm dialogs
                for conf in ("Confirm", "Yes", "Submit", "Publish", "OK", "Continue"):
                    c = page.get_by_role("button", name=re.compile(f"^{conf}$", re.I))
                    if c.count():
                        c.first.click(timeout=2000)
                        page.wait_for_timeout(1500)
                        log["confirm_clicked"] = conf
                return
            except Exception as exc:
                log.setdefault("submit_errors", []).append(f"{name}: {exc}")
    # fallback text match
    for name in ("Submit", "Publish", "Finish"):
        loc = page.get_by_text(name, exact=False)
        if loc.count():
            try:
                loc.last.click(timeout=2000)
                log["submit_clicked_text"] = name
                page.wait_for_timeout(2000)
                return
            except Exception:
                pass
    log["submit_clicked"] = None


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    apply = bool(args.apply)

    email, password = _resolve_creds()
    log: Dict[str, Any] = {
        "started_at": datetime.now(timezone.utc).isoformat(),
        "apply": apply,
        "company_id": COMPANY_ID,
        "process_id": PROCESS_ID,
        "evaluation_id": EVAL_ID,
        "ui_email": email,
    }
    if not email or not password:
        print("Set UC_UI_EMAIL and UC_UI_PASSWORD")
        return 2
    if not apply:
        print("dry-run only — pass --apply to fill")
        return 0

    RUN_LOG.mkdir(parents=True, exist_ok=True)
    gql_hits: List[dict] = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 1100})
        page = context.new_page()

        def on_response(resp):
            try:
                url = resp.url
                if "graphql" in url.lower() and resp.request.method == "POST":
                    body = resp.request.post_data or ""
                    if any(
                        k in body.lower()
                        for k in ("review", "evaluation", "answer", "questionnaire", "performance")
                    ):
                        gql_hits.append(
                            {
                                "url": url[:120],
                                "status": resp.status,
                                "body_snip": body[:500],
                            }
                        )
            except Exception:
                pass

        page.on("response", on_response)

        _login(page, email=email, password=password)
        page.screenshot(path=str(RUN_LOG / "avd_fill_logged_in.png"), full_page=True)
        _open_manager_review(page)
        page.screenshot(path=str(RUN_LOG / "avd_fill_opened.png"), full_page=True)
        log["opened_url"] = page.url

        total = _scroll_and_fill(page, log)
        log["filled_actions"] = total
        page.screenshot(path=str(RUN_LOG / "avd_fill_before_submit.png"), full_page=True)
        _submit(page, log)
        page.wait_for_timeout(3000)
        page.screenshot(path=str(RUN_LOG / "avd_fill_after_submit.png"), full_page=True)
        log["final_url"] = page.url
        log["gql_hits"] = gql_hits[-30:]
        context.storage_state(path=str(RUN_LOG / "ui_storage_state.json"))
        browser.close()

    # Verify via API
    sys.path.insert(0, str(CLIENT_DIR))
    from ultimate_collector.core.client_config import activate_client  # noqa: E402

    activate_client("cdh-investment-bank")
    from api_helpers import CdhApi, save_json  # noqa: E402

    api = CdhApi()
    st, body = api.get(f"performance/review_evaluations/{EVAL_ID}")
    log["evaluation_after"] = body if isinstance(body, dict) else {"status": st, "body": body}
    ans = api.list_all(
        "performance/review_evaluation_answers",
        params={"performance_review_evaluation_ids[]": EVAL_ID},
    )
    answered = 0
    total_q = 0
    if ans:
        for sec in (ans[0].get("answered_questionnaire_with_sections") or {}).get("content") or []:
            for q in sec.get("questions") or []:
                total_q += 1
                if q.get("answer") is not None or q.get("value") is not None or q.get("rating") is not None:
                    answered += 1
                # common shapes
                for k in ("answer", "answers", "value", "comment", "number_value", "text_value"):
                    if q.get(k) not in (None, "", [], {}):
                        answered += 1
                        break
    log["answer_stats"] = {"sections_payload": len(ans), "heuristic_answered": answered, "total_q": total_q}
    log["finished_at"] = datetime.now(timezone.utc).isoformat()
    out = RUN_LOG / "avd_fill_manager_latest.json"
    save_json(out, log)
    print(json.dumps({"filled": total, "submit": log.get("submit_clicked"), "eval": log.get("evaluation_after")}, indent=2)[:1500])
    print("Wrote", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
