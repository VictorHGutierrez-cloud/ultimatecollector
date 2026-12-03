#!/usr/bin/env python3
"""Create a real CDH goal once frequency is accepted."""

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
COMPANY = "202659"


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


def gql(context, query, variables=None):
    r = context.request.post(
        "https://api.eu2.demo.factorial.dev/graphql",
        data=json.dumps({"query": query, "variables": variables or {}}),
        headers={"Content-Type": "application/json"},
    )
    return r.json()


def main() -> int:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        login(page)

        # discover frequency enum / arg
        for freq in [
            "frequency: quarterly",
            "frequency: Quarterly",
            "frequency: QUARTERLY",
            "frequency: quarter",
            "frequency: month",
            "frequency: monthly",
            "frequency: year",
            "frequency: yearly",
            "frequency: annual",
            "frequency: none",
            'frequency: "quarterly"',
            "targetFrequency: quarterly",
            "periodFrequency: quarterly",
        ]:
            q = f"""
            mutation {{
              goalsMutations {{
                createGoalsMetric(
                  title: "freq probe {freq.split(':')[0]}"
                  startOn: "2026-01-01"
                  endOn: "2026-12-31"
                  metricType: percentage
                  peopleGroupDefinition: {{ companyId: "{COMPANY}" }}
                  {freq}
                  targets: [
                    {{ position: 1, targetValue: 100.0 }}
                    {{ position: 2, targetValue: 100.0 }}
                    {{ position: 3, targetValue: 100.0 }}
                    {{ position: 4, targetValue: 100.0 }}
                  ]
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
            if body.get("errors"):
                print(freq, "=>", body["errors"][0]["message"][:220])
            else:
                print(freq, "=>", body["data"]["goalsMutations"]["createGoalsMetric"])

        # read peopleGroupDefinition fields that exist
        body = gql(
            context,
            """
            {
              goals {
                metrics {
                  id
                  title
                  peopleGroupDefinition {
                    companyId
                    employeeIds
                    teamIds
                    legalEntityIds
                  }
                  targetPeriods { __typename }
                }
              }
            }
            """,
        )
        print("read pgd", json.dumps(body, ensure_ascii=False)[:1200])
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
