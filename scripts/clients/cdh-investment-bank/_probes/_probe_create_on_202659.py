#!/usr/bin/env python3
"""Probe createGoalsMetric shapes on company 202659 with UI session."""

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
OUT = ROOT / "clients" / "cdh-investment-bank" / "run_log" / "goals_create_202659_probe.json"
COMPANY = 202659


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
    page.goto(
        f"{app}/dashboard?switchToCompanyId={COMPANY}",
        wait_until="networkidle",
        timeout=90000,
    )
    page.wait_for_timeout(2000)


def gql(context, query, variables=None):
    r = context.request.post(
        "https://api.eu2.demo.factorial.dev/graphql",
        data=json.dumps({"query": query, "variables": variables or {}}),
        headers={"Content-Type": "application/json"},
    )
    try:
        return r.status, r.json()
    except Exception:
        return r.status, {"raw": r.text[:2000]}


def main() -> int:
    report = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        login(page, context)
        print("url", page.url)

        probes = {
            "min": {
                "query": """
                mutation($title: String!, $startOn: ISO8601Date!, $endOn: ISO8601Date!) {
                  goalsMutations {
                    createGoalsMetric(title: $title, startOn: $startOn, endOn: $endOn) {
                      metric { id title }
                      errors {
                        __typename
                        ... on SimpleError { message type }
                        ... on StructuredError { field messages }
                      }
                    }
                  }
                }
                """,
                "variables": {
                    "title": "[CDH] Bank Stakeholder satisfaction 2026",
                    "startOn": "2026-01-01",
                    "endOn": "2026-12-31",
                },
            },
            "with_desc_targets": {
                "query": """
                mutation(
                  $title: String!
                  $startOn: ISO8601Date!
                  $endOn: ISO8601Date!
                  $description: String
                  $targets: [GoalsMetricTargetInput!]
                ) {
                  goalsMutations {
                    createGoalsMetric(
                      title: $title
                      startOn: $startOn
                      endOn: $endOn
                      description: $description
                      targets: $targets
                    ) {
                      metric { id title type parentId assigneeId }
                      errors {
                        __typename
                        ... on SimpleError { message type }
                        ... on StructuredError { field messages }
                      }
                    }
                  }
                }
                """,
                "variables": {
                    "title": "[CDH] Facilities milestones Nqabile",
                    "startOn": "2026-01-01",
                    "endOn": "2026-12-31",
                    "description": "Percentage quarterly from Excel",
                    "targets": [
                        {"position": 1, "targetValue": 25.0},
                        {"position": 2, "targetValue": 50.0},
                        {"position": 3, "targetValue": 75.0},
                        {"position": 4, "targetValue": 100.0},
                    ],
                },
            },
            "wrong_extra_args": {
                "query": """
                mutation {
                  goalsMutations {
                    createGoalsMetric(
                      title: "x"
                      startOn: "2026-01-01"
                      endOn: "2026-12-31"
                      measurement: percentage
                      measureType: percentage
                      metricType: quantitative
                      type: quantitative
                      visibility: public
                      accessType: company
                      assigneeType: company
                      ownerId: 1
                      teamId: 1
                      companyWide: true
                    ) {
                      metric { id }
                      errors { __typename ... on SimpleError { message type } }
                    }
                  }
                }
                """,
                "variables": {},
            },
            "list_metric_detail": {
                "query": """
                {
                  goals {
                    metrics {
                      id
                      title
                      type
                      description
                      startOn
                      endOn
                      assigneeId
                      parentId
                      quantitativeValue {
                        __typename
                        startValue
                        targetValue
                        currentValue
                      }
                    }
                  }
                }
                """,
                "variables": {},
            },
        }

        for name, spec in probes.items():
            st, body = gql(context, spec["query"], spec["variables"])
            report[name] = {"status": st, "body": body}
            print("\n===", name, "===")
            print(json.dumps(body, ensure_ascii=False)[:900])

        # Discover createGoalsMetric args via wrong names
        st, body = gql(
            context,
            """
            mutation {
              goalsMutations {
                createGoalsMetric(
                  title: "argdiscover"
                  startOn: "2026-01-01"
                  endOn: "2026-12-31"
                  fooBarBaz: 1
                ) { metric { id } errors { __typename } }
              }
            }
            """,
        )
        report["arg_discover"] = body
        print("\n=== arg_discover ===")
        print(json.dumps(body, ensure_ascii=False)[:500])

        browser.close()

    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
