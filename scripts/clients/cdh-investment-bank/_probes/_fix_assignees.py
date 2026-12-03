#!/usr/bin/env python3
"""Inspect employees on 202659; rename cast; update goal peopleGroupDefinition if possible."""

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
COMPANY = 202659
OUT = ROOT / "clients" / "cdh-investment-bank" / "run_log"

RENAMES = [
    ("Hellen Howard", "Thandiwe", "Phiri"),
    ("Charles Carter", "Chisomo", "Banda"),
    ("Daisy Dawson", "Kondwani", "Chirwa"),
    ("Laura Lewis", "Nqabile", "Medi"),
    ("James Jones", "Yamikani", "Phiri"),
]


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
    page.goto(f"{app}/dashboard?switchToCompanyId={COMPANY}", wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(2000)


def main() -> int:
    api = "https://api.eu2.demo.factorial.dev"
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        login(page)
        r = context.request.get(f"{api}/api/2026-07-01/resources/employees/employees?limit=100")
        print("status", r.status)
        data = (r.json() or {}).get("data") or []
        print("count", len(data))
        for e in data[:15]:
            print(
                e.get("id"),
                e.get("first_name"),
                e.get("last_name"),
                e.get("full_name"),
                e.get("email") or e.get("login_email"),
            )
        # dump keys
        if data:
            print("keys", sorted(data[0].keys())[:40])

        # try rename
        by_full = {}
        for e in data:
            fn = f"{e.get('first_name','')} {e.get('last_name','')}".strip()
            by_full[fn.lower()] = e
            if e.get("full_name"):
                by_full[e["full_name"].lower()] = e

        renames_done = []
        for old, first, last in RENAMES:
            src = by_full.get(old.lower())
            if not src:
                print("missing", old)
                continue
            payload = {"id": str(src["id"]), "first_name": first, "last_name": last}
            resp = context.request.put(
                f"{api}/api/2026-07-01/resources/employees/employees/{src['id']}",
                data=json.dumps(payload),
                headers={"Content-Type": "application/json"},
            )
            print("rename", old, "->", first, last, resp.status, resp.text()[:200])
            renames_done.append({"from": old, "to": f"{first} {last}", "status": resp.status, "id": src["id"]})

        # check updateGoalsMetric peopleGroupDefinition
        body = context.request.post(
            f"{api}/graphql",
            data=json.dumps(
                {
                    "query": """
                    mutation {
                      goalsMutations {
                        updateGoalsMetric(
                          id: "3365162"
                          peopleGroupDefinition: { employeeIds: ["1"] }
                        ) {
                          metric { id title peopleGroupDefinition { employeeIds companyId } }
                          errors {
                            __typename
                            ... on SimpleError { message type }
                            ... on StructuredError { field messages }
                          }
                        }
                      }
                    }
                    """
                }
            ),
            headers={"Content-Type": "application/json"},
        ).json()
        print("update probe", json.dumps(body, ensure_ascii=False)[:500])

        (OUT / "fix_assignees_202659.json").write_text(
            json.dumps({"renames": renames_done}, indent=2) + "\n", encoding="utf-8"
        )
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
