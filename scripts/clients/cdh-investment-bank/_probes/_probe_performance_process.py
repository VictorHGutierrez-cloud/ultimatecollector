#!/usr/bin/env python3
# -*- coding: utf-8 -*-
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
    page.wait_for_timeout(2000)


def dump(page, name, log):
    text = page.locator("body").inner_text()[:3000]
    log.append({"name": name, "url": page.url, "snip": text[:1200]})
    page.screenshot(path=str(OUT / f"avd_pp_{name}.png"), full_page=True)
    print(name, page.url)


def main():
    log = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        page = browser.new_page(viewport={"width": 1440, "height": 1100})
        login(page)

        urls = [
            f"{APP}/performance_process",
            f"{APP}/performance_process/reviews",
            f"{APP}/performance_process/cycles",
            f"{APP}/tasks",
            f"{APP}/inbox",
            f"{APP}/performance_process/349637",
            f"{APP}/performance_process/review/349637",
            f"{APP}/performance_process/evaluations/13021674",
            f"{APP}/performance_process/evaluation/13021674",
            f"{APP}/performance_process/reviews/349637",
            f"{APP}/performance_process/reviews/349637/manager",
            f"{APP}/performance_process/reviews/349637/evaluations/13021674",
        ]
        for url in urls:
            page.goto(url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(2500)
            dump(page, url.rstrip("/").split("/")[-1] or "root", log)
            body = page.locator("body").inner_text()
            if "AVD 180" in body or "Nqabile Medi" in body or "[Financial] NPL" in body:
                log.append({"FOUND": True, "url": page.url})
                # click into manager review if needed
                for t in ["AVD 180", "Manager review", "Nqabile Medi", "Pending", "Answer"]:
                    loc = page.get_by_text(t, exact=False)
                    if loc.count():
                        try:
                            loc.first.click(timeout=2000)
                            page.wait_for_timeout(2000)
                            dump(page, f"after_{t.replace(' ','_')}", log)
                        except Exception as e:
                            log.append({"click_err": t, "e": str(e)[:120]})

        (OUT / "avd_pp_probe.json").write_text(
            json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        browser.close()


if __name__ == "__main__":
    main()
