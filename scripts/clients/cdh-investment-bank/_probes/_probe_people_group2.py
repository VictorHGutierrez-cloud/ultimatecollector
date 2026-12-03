#!/usr/bin/env python3
"""Read peopleGroupDefinition fields from existing metrics; create with companyId/employeeIds."""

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
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        login(page)

        # discover fields on peopleGroupDefinition by wrong selections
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
                    roleIds
                    locationIds
                    everyone
                    name
                    id
                  }
                }
              }
            }
            """,
        )
        print("fields probe", json.dumps(body, ensure_ascii=False)[:1500])

        body2 = gql(
            context,
            """
            {
              goals {
                metrics {
                  id
                  title
                  peopleGroupDefinition {
                    __typename
                  }
                }
              }
            }
            """,
        )
        # try create with companyId
        creates = {
            "company": {
                "query": """
                mutation {
                  goalsMutations {
                    createGoalsMetric(
                      title: "[CDH Bank] Stakeholder satisfaction 2026"
                      startOn: "2026-01-01"
                      endOn: "2026-12-31"
                      description: "Cascading parent — Based on sub-goals story"
                      metricType: percentage
                      peopleGroupDefinition: { companyId: "202659" }
                      targets: [
                        { position: 1, targetValue: 100.0 }
                        { position: 2, targetValue: 100.0 }
                        { position: 3, targetValue: 100.0 }
                        { position: 4, targetValue: 100.0 }
                      ]
                    ) {
                      metric { id title parentId assigneeId }
                      errors {
                        __typename
                        ... on SimpleError { message type }
                        ... on StructuredError { field messages }
                      }
                    }
                  }
                }
                """
            },
            "company_int": {
                "query": """
                mutation {
                  goalsMutations {
                    createGoalsMetric(
                      title: "[CDH Bank] Stakeholder satisfaction 2026 b"
                      startOn: "2026-01-01"
                      endOn: "2026-12-31"
                      metricType: percentage
                      peopleGroupDefinition: { companyId: 202659 }
                    ) {
                      metric { id title }
                      errors {
                        __typename
                        ... on SimpleError { message type }
                        ... on StructuredError { field messages }
                      }
                    }
                  }
                }
                """
            },
        }

        for name, spec in creates.items():
            body = gql(context, spec["query"])
            print(name, json.dumps(body, ensure_ascii=False)[:600])

        # find hellen employee id via REST? session may have different API
        # try graphql employees
        for q in [
            "{ employees { collection { id fullName email } } }",
            "{ employees { list { id fullName } } }",
            "{ employees { data { id fullName } } }",
            "{ apiCore { employees { id fullName } } }",
        ]:
            b = gql(context, q)
            print("emp", q[:50], (b.get("errors") or [{}])[0].get("message") if b.get("errors") else json.dumps(b)[:200])

        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
