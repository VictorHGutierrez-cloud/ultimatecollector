#!/usr/bin/env python3
"""After login, check company 202659 vs 203284 for CDH cast names."""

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
STATE = OUT / "ui_storage_state.json"
NAMES = [
    "nqabile medi",
    "chisomo banda",
    "thandiwe phiri",
    "yamikani phiri",
    "kondwani chirwa",
    "hellen howard",
]


def login(page, context):
    app = "https://app.eu2.demo.factorial.dev"
    idh = "https://id.eu2.demo.factorial.dev"
    page.goto(f"{idh}/login", wait_until="networkidle", timeout=90000)
    page.locator("input").first.fill(EMAIL)
    page.get_by_role("button", name="Iniciar").click()
    page.wait_for_timeout(2500)
    page.locator('input[type="password"]').first.fill(PASSWORD)
    page.get_by_role("button", name="Iniciar").click()
    page.wait_for_timeout(5000)
    page.goto(f"{app}/dashboard", wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(2000)
    context.storage_state(path=str(STATE))


def gql(context, query: str, variables=None):
    r = context.request.post(
        "https://api.eu2.demo.factorial.dev/graphql",
        data=json.dumps({"query": query, "variables": variables or {}}),
        headers={"Content-Type": "application/json"},
    )
    return r.json()


EMP_Q = """
{
  apiCoreQueries {
    __typename
  }
}
"""

# try employees via graphql common patterns
EMP_GUESSES = [
    "{ employees { id fullName email } }",
    "{ employees { nodes { id fullName } } }",
    "{ company { id name } }",
    "{ currentCompany { id name } }",
    "{ me { id company { id name } companies { id name } } }",
]


def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        login(page, context)
        print("logged", page.url)
        for q in EMP_GUESSES:
            body = gql(context, q)
            errs = body.get("errors")
            print("Q", q[:60], "->", (errs[0]["message"] if errs else "OK")[:160])
            if not errs:
                print(json.dumps(body.get("data"), ensure_ascii=False)[:400])

        for cid in (202659, 203284):
            page.goto(
                f"https://app.eu2.demo.factorial.dev/dashboard?switchToCompanyId={cid}",
                wait_until="networkidle",
                timeout=90000,
            )
            page.wait_for_timeout(2500)
            print("\n=== company switch", cid, "url", page.url)
            body = gql(context, "{ goals { metrics { id title assigneeId } } }")
            metrics = (((body.get("data") or {}).get("goals") or {}).get("metrics") or [])
            print("metrics", len(metrics))
            # also try create permission probe
            create = gql(
                context,
                """
                mutation {
                  goalsMutations {
                    createGoalsMetric(
                      title: "[CDH permission probe] delete me"
                      startOn: "2026-01-01"
                      endOn: "2026-12-31"
                    ) {
                      metric { id title }
                      errors { ... on SimpleError { message type } }
                    }
                  }
                }
                """,
            )
            print("create probe", json.dumps(create, ensure_ascii=False)[:400])
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
