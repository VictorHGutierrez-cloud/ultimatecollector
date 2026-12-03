#!/usr/bin/env python3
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


def login(page):
    app = "https://app.eu2.demo.factorial.dev"
    idh = "https://id.eu2.demo.factorial.dev"
    page.goto(f"{idh}/login", wait_until="networkidle", timeout=90000)
    page.locator("input").first.fill(EMAIL)
    page.get_by_role("button", name="Iniciar").click()
    page.wait_for_timeout(2500)
    page.locator('input[type="password"]').first.fill(PASSWORD)
    page.get_by_role("button", name="Iniciar").click()
    page.wait_for_timeout(5000)
    page.goto(f"{app}/dashboard?switchToCompanyId=203284", wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(2000)


def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        login(page)
        body = context.request.post(
            "https://api.eu2.demo.factorial.dev/graphql",
            data=json.dumps(
                {
                    "query": """
                    {
                      goals {
                        metrics {
                          id
                          title
                          parentId
                          peopleGroupDefinition { companyId employeeIds teamIds }
                        }
                      }
                    }
                    """
                }
            ),
            headers={"Content-Type": "application/json"},
        ).json()
        metrics = (((body.get("data") or {}).get("goals") or {}).get("metrics") or [])
        cdh = [m for m in metrics if m.get("title", "").startswith("[")]
        print("CDH-tagged metrics", len(cdh))
        for m in cdh:
            pgd = m.get("peopleGroupDefinition") or {}
            print(
                m["id"],
                "|",
                m["title"][:70],
                "| parent=",
                m.get("parentId"),
                "| company=",
                pgd.get("companyId"),
                "| teams=",
                pgd.get("teamIds"),
                "| emps=",
                pgd.get("employeeIds"),
            )
        (OUT / "verify_goals_203284.json").write_text(
            json.dumps(cdh, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
