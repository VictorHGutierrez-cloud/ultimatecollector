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
EVAL = "13021674"


def load_creds():
    if CREDS.exists():
        for line in CREDS.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
    return os.environ["UC_UI_EMAIL"].strip(), os.environ["UC_UI_PASSWORD"].strip()


def wait_text(page, text: str, timeout_ms: int = 60000) -> bool:
    try:
        page.get_by_text(text, exact=False).first.wait_for(state="visible", timeout=timeout_ms)
        return True
    except Exception:
        return False


def main() -> int:
    email, password = load_creds()
    print("login", email, flush=True)
    log = {"started": datetime.now(timezone.utc).isoformat()}
    gql = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1200})
        page.set_default_timeout(30000)

        def on_req(req):
            if req.method == "POST" and "graphql" in req.url.lower():
                b = req.post_data or ""
                if "mutation" in b.lower() or "answer" in b.lower() or "publish" in b.lower():
                    gql.append(b[:2000])

        page.on("request", on_req)

        page.goto(f"{IDH}/login", wait_until="domcontentloaded", timeout=60000)
        page.locator("input").first.fill(email)
        page.get_by_role("button", name="Iniciar").first.click()
        page.wait_for_timeout(2000)
        page.locator('input[type="password"]').first.fill(password)
        page.get_by_role("button", name="Iniciar").first.click()
        page.wait_for_timeout(4000)
        page.goto(f"{APP}/dashboard?switchToCompanyId=203284", wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(2000)

        page.goto(OVERVIEW, wait_until="domcontentloaded", timeout=60000)
        ok = wait_text(page, "1 pending", 90000)
        print("pending visible", ok, flush=True)
        page.screenshot(path=str(RUN / "avd7_loaded.png"), full_page=True)

        # Click Start
        start = page.get_by_role("button", name=re.compile("^Start$", re.I))
        print("start buttons", start.count(), flush=True)
        if start.count():
            start.first.click()
            page.wait_for_timeout(4000)
        page.screenshot(path=str(RUN / "avd7_panel.png"), full_page=True)
        print("after start url", page.url, flush=True)
        print("body has Manager review", "Manager review" in page.locator("body").inner_text(), flush=True)

        # Click in panel via JS — prefer smallest card containing both strings
        info = page.evaluate(
            """() => {
              const all = Array.from(document.querySelectorAll('button,a,div,li,section,article'));
              const hits = all.filter(n => {
                const t = (n.innerText || '').replace(/\\s+/g,' ').trim();
                return t.includes('Manager review') && t.includes('Nqabile') && t.length < 400;
              });
              hits.sort((a,b)=>(a.innerText||'').length - (b.innerText||'').length);
              if (!hits.length) {
                const mr = all.filter(n => (n.innerText||'').trim() === 'Manager review');
                if (!mr.length) return {ok:false, counts: {managerReview: all.filter(n=>(n.innerText||'').includes('Manager review')).length}};
                mr[0].click();
                return {ok:true, mode:'exact-manager-review'};
              }
              hits[0].click();
              return {ok:true, mode:'card', text:(hits[0].innerText||'').slice(0,200)};
            }"""
        )
        print("js click", info, flush=True)
        page.wait_for_timeout(5000)
        page.screenshot(path=str(RUN / "avd7_after_card.png"), full_page=True)
        body = page.locator("body").inner_text()
        print("url", page.url, flush=True)
        print("NPL", "[Financial] NPL" in body, flush=True)

        # Try Answers tab + evaluation deep links
        if "[Financial] NPL" not in body:
            # Answers tab
            ans = page.get_by_role("tab", name=re.compile("Answers", re.I))
            if not ans.count():
                ans = page.get_by_text("Answers", exact=True)
            if ans.count():
                ans.first.click()
                page.wait_for_timeout(4000)
                page.screenshot(path=str(RUN / "avd7_answers_tab.png"), full_page=True)
                print("answers tab", page.url, flush=True)

            for url in [
                f"{APP}/performance_process/reviews/349637/evaluations/{EVAL}",
                f"{APP}/performance_process/reviews/349637/evaluations/{EVAL}/answer",
                f"{APP}/performance_process/reviews/349637/my_reviews/{EVAL}",
                f"{APP}/performance_process/evaluations/{EVAL}/edit",
                f"{APP}/performance_process/reviews/349637/overview/answers",
            ]:
                page.goto(url, wait_until="domcontentloaded", timeout=60000)
                page.wait_for_timeout(3500)
                body = page.locator("body").inner_text()
                print("try", url, "NPL", "[Financial] NPL" in body, "title", page.title(), flush=True)
                page.screenshot(path=str(RUN / f"avd7_try_{url.rstrip('/').split('/')[-1]}.png"), full_page=True)
                if "[Financial] NPL" in body:
                    break

        body = page.locator("body").inner_text()
        opened = "[Financial] NPL" in body or "FY2025 result vs target" in body
        log.update({"opened": opened, "url": page.url, "snip": body[:2000], "js": info, "gql": gql[-20:]})

        if opened:
            filled = 0
            for pass_i in range(55):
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
                page.mouse.wheel(0, 1600)
                page.wait_for_timeout(250)
                print("fill pass", pass_i, filled, flush=True)
                if pass_i > 12 and filled == before:
                    break
            log["filled"] = filled
            page.screenshot(path=str(RUN / "avd7_filled.png"), full_page=True)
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
            page.screenshot(path=str(RUN / "avd7_done.png"), full_page=True)

        (RUN / "avd7_log.json").write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8")
        browser.close()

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
        "status": (body or {}).get("status") if isinstance(body, dict) else None,
        "published": (body or {}).get("published") if isinstance(body, dict) else None,
        "url": log.get("url"),
    }
    save_json(RUN / "avd_fill_manager_latest.json", {**log, "evaluation_after": body, "result": result})
    print(json.dumps(result, ensure_ascii=True), flush=True)
    return 0 if log.get("opened") else 1


if __name__ == "__main__":
    raise SystemExit(main())
