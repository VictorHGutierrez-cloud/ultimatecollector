#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Open manager form and fill. Loads creds from secrets/ui_creds.env."""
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
EVAL = "13021674"


def load_creds():
    if CREDS.exists():
        for line in CREDS.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
    return os.environ.get("UC_UI_EMAIL", "").strip(), os.environ.get("UC_UI_PASSWORD", "").strip()


def main() -> int:
    email, password = load_creds()
    print("email", email, "pass_len", len(password), flush=True)
    if not email or not password:
        return 2
    RUN.mkdir(parents=True, exist_ok=True)
    log = {"started": datetime.now(timezone.utc).isoformat()}
    gql = []

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context(viewport={"width": 1440, "height": 1200})
        page = context.new_page()
        page.set_default_timeout(20000)

        def on_req(req):
            if req.method == "POST" and "graphql" in req.url.lower():
                b = req.post_data or ""
                if any(x in b.lower() for x in ("mutation", "answer", "evaluation", "publish")):
                    gql.append(b[:1500])

        page.on("request", on_req)

        print("login...", flush=True)
        page.goto(f"{IDH}/login", wait_until="domcontentloaded", timeout=60000)
        page.locator("input").first.fill(email)
        page.get_by_role("button", name="Iniciar").first.click()
        page.wait_for_timeout(2000)
        page.locator('input[type="password"]').first.fill(password)
        page.get_by_role("button", name="Iniciar").first.click()
        page.wait_for_timeout(4500)
        page.goto(f"{APP}/dashboard?switchToCompanyId=203284", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2500)
        print("dash", page.url, flush=True)
        page.screenshot(path=str(RUN / "avd6_dash.png"))

        print("overview...", flush=True)
        page.goto(OVERVIEW + "?myReviewsPanel=open", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(7000)
        page.screenshot(path=str(RUN / "avd6_panel.png"), full_page=True)

        # Start to ensure panel
        st = page.get_by_role("button", name=re.compile("^Start$", re.I))
        if st.count():
            print("click Start", flush=True)
            st.first.click()
            page.wait_for_timeout(3000)
            page.screenshot(path=str(RUN / "avd6_after_start.png"), full_page=True)

        # JS click Manager review card
        info = page.evaluate(
            """() => {
              const all = Array.from(document.querySelectorAll('*'));
              const cards = all.filter(n => {
                const t = (n.innerText || '').replace(/\\s+/g,' ').trim();
                return n.children && n.childElementCount < 12 && t.includes('Manager review') && t.includes('Nqabile');
              });
              const el = cards.sort((a,b)=>a.innerText.length-b.innerText.length)[0]
                || all.find(n => (n.innerText||'').trim()==='Manager review');
              if (!el) return {ok:false, sample: all.filter(n=>(n.innerText||'').includes('Manager review')).slice(0,5).map(n=>(n.innerText||'').slice(0,80))};
              el.dispatchEvent(new MouseEvent('click', {bubbles:true, cancelable:true, view:window}));
              return {ok:true, text:(el.innerText||'').slice(0,160), tag: el.tagName};
            }"""
        )
        print("js", info, flush=True)
        log["js"] = info
        page.wait_for_timeout(5000)
        page.screenshot(path=str(RUN / "avd6_after_js.png"), full_page=True)
        print("url", page.url, flush=True)

        body = page.locator("body").inner_text()
        print("NPL?", "[Financial] NPL" in body, "Add answer?", "Add your answer" in body, flush=True)

        # Try double-click / Enter on focused
        if "[Financial] NPL" not in body:
            page.keyboard.press("Enter")
            page.wait_for_timeout(2000)
            # click Nqabile texts in panel
            for i in range(page.get_by_text("Nqabile Medi", exact=False).count()):
                try:
                    page.get_by_text("Nqabile Medi", exact=False).nth(i).click(force=True, timeout=2000)
                    page.wait_for_timeout(3000)
                    body = page.locator("body").inner_text()
                    print("nq click", i, "NPL", "[Financial] NPL" in body, "url", page.url, flush=True)
                    page.screenshot(path=str(RUN / f"avd6_nq_{i}.png"), full_page=True)
                    if "[Financial] NPL" in body:
                        break
                except Exception as e:
                    print("nq err", e, flush=True)

        body = page.locator("body").inner_text()
        opened = "[Financial] NPL" in body or "FY2025 result vs target" in body
        log["opened"] = opened
        log["url"] = page.url
        log["snip"] = body[:2500]
        log["gql"] = gql[-30:]

        if opened:
            print("FILLING...", flush=True)
            filled = 0
            for pass_i in range(50):
                before = filled
                for i in range(page.locator('input[type="number"]').count()):
                    el = page.locator('input[type="number"]').nth(i)
                    try:
                        if el.is_visible() and not (el.input_value() or "").strip():
                            el.fill("4")
                            filled += 1
                    except Exception:
                        pass
                for i in range(page.locator("input").count()):
                    el = page.locator("input").nth(i)
                    try:
                        ph = (el.get_attribute("placeholder") or "").lower()
                        if el.is_visible() and "add your answer" in ph and not (el.input_value() or "").strip():
                            el.fill("4")
                            filled += 1
                    except Exception:
                        pass
                for i in range(page.locator("textarea").count()):
                    el = page.locator("textarea").nth(i)
                    try:
                        if el.is_visible() and not (el.input_value() or "").strip():
                            el.fill("FY2025 manager evidence: on target. Reviewed by Thandiwe Phiri.")
                            filled += 1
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
                        filled += 1
                    except Exception:
                        pass
                fours = page.get_by_role("button", name=re.compile(r"^4$"))
                for i in range(fours.count()):
                    try:
                        btn = fours.nth(i)
                        if btn.is_visible() and btn.get_attribute("aria-pressed") != "true":
                            btn.click(timeout=500)
                            filled += 1
                    except Exception:
                        pass
                page.mouse.wheel(0, 1500)
                page.wait_for_timeout(250)
                if pass_i > 10 and filled == before:
                    empty_streak = empty_streak + 1 if "empty_streak" in dir() else 1
                else:
                    empty_streak = 0
                if pass_i > 10 and filled == before:
                    # track consecutive
                    pass
                print("pass", pass_i, "filled", filled, flush=True)
                if pass_i > 15 and filled == before:
                    # check last few
                    break
            log["filled"] = filled
            page.screenshot(path=str(RUN / "avd6_filled.png"), full_page=True)
            page.keyboard.press("End")
            page.wait_for_timeout(800)
            for name in ("Submit", "Publish", "Finish", "Complete"):
                btn = page.get_by_role("button", name=re.compile(name, re.I))
                if btn.count():
                    btn.last.click()
                    log["submit"] = name
                    page.wait_for_timeout(2000)
                    for conf in ("Confirm", "Yes", "Submit", "Publish"):
                        c = page.get_by_role("button", name=re.compile(f"^{conf}$", re.I))
                        if c.count():
                            c.first.click()
                            page.wait_for_timeout(1500)
                    break
            page.screenshot(path=str(RUN / "avd6_done.png"), full_page=True)

        (RUN / "avd6_log.json").write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8")
        context.storage_state(path=str(RUN / "ui_storage_state.json"))
        browser.close()

    # API check
    from ultimate_collector.core.client_config import activate_client

    activate_client("cdh-investment-bank")
    sys.path.insert(0, str(CLIENT))
    from api_helpers import CdhApi, save_json

    api = CdhApi()
    st, body = api.get(f"performance/review_evaluations/{EVAL}")
    result = {
        "opened": log.get("opened"),
        "filled": log.get("filled"),
        "submit": log.get("submit"),
        "eval_status": (body or {}).get("status") if isinstance(body, dict) else None,
        "published": (body or {}).get("published") if isinstance(body, dict) else None,
        "url": log.get("url"),
    }
    save_json(RUN / "avd_fill_manager_latest.json", {**log, "evaluation_after": body, "result": result})
    print(json.dumps(result, ensure_ascii=True), flush=True)
    return 0 if log.get("opened") else 1


if __name__ == "__main__":
    raise SystemExit(main())
