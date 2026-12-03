#!/usr/bin/env python3
"""Discover createGoalsMetric audience + metricType args."""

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
OUT = ROOT / "clients" / "cdh-investment-bank" / "run_log" / "goals_audience_probe.json"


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
    page.goto(f"{app}/dashboard?switchToCompanyId=202659", wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(2000)


def gql(context, query, variables=None):
    r = context.request.post(
        "https://api.eu2.demo.factorial.dev/graphql",
        data=json.dumps({"query": query, "variables": variables or {}}),
        headers={"Content-Type": "application/json"},
    )
    return r.json()


def main() -> int:
    report = {}
    # Each probe injects one extra arg name to learn accepted names / enums
    extra_args = [
        "targetAudience: company",
        "audience: company",
        "audienceType: company",
        'assigneeIds: [1]',
        'accessIds: [1]',
        'employeeIds: [1]',
        'teamIds: ["1"]',
        "companyId: 202659",
        "wholeCompany: true",
        "isCompanyWide: true",
        "assignToCompany: true",
        'strategy: "company"',
        'targetStrategy: "company"',
        'assignees: [{ type: company }]',
        'owners: [{ type: company }]',
        "metricType: percentage",
        "metricType: quantitative",
        "metricType: QUANTITATIVE",
        "metricType: Percentage",
        'metricType: "percentage"',
    ]

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        login(page)
        print("logged", page.url)

        for extra in extra_args:
            q = f"""
            mutation {{
              goalsMutations {{
                createGoalsMetric(
                  title: "audience probe"
                  startOn: "2026-01-01"
                  endOn: "2026-12-31"
                  {extra}
                ) {{
                  metric {{ id title }}
                  errors {{
                    __typename
                    ... on SimpleError {{ message type }}
                    ... on StructuredError {{ field messages }}
                  }}
                }}
              }}
            }}
            """
            body = gql(context, q)
            key = extra[:80]
            report[key] = body
            if body.get("errors"):
                print(extra, "=>", body["errors"][0]["message"][:200])
            else:
                payload = body["data"]["goalsMutations"]["createGoalsMetric"]
                print(extra, "=>", payload)

        # Also try discovering enum via invalid metricType
        body = gql(
            context,
            """
            mutation {
              goalsMutations {
                createGoalsMetric(
                  title: "enum probe"
                  startOn: "2026-01-01"
                  endOn: "2026-12-31"
                  metricType: NOT_A_REAL_ENUM
                ) { metric { id } errors { __typename } }
              }
            }
            """,
        )
        report["enum"] = body
        print("ENUM", json.dumps(body, ensure_ascii=False)[:500])

        browser.close()

    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
