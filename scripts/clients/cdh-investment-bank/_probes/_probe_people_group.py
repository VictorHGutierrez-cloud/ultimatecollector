#!/usr/bin/env python3
"""Discover peopleGroupDefinition input shape for createGoalsMetric."""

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
OUT = ROOT / "clients" / "cdh-investment-bank" / "run_log" / "goals_people_group_probe.json"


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


PROBES = [
    # wrong types to learn expected type name
    ('peopleGroupDefinition: "company"', None),
    ("peopleGroupDefinition: 1", None),
    ("peopleGroupDefinition: true", None),
    ("peopleGroupDefinition: {}", None),
    ("peopleGroupDefinition: { type: company }", None),
    ("peopleGroupDefinition: { type: Company }", None),
    ('peopleGroupDefinition: { type: "company" }', None),
    ("peopleGroupDefinition: { strategy: company }", None),
    ("peopleGroupDefinition: { everyone: true }", None),
    ("peopleGroupDefinition: { company: true }", None),
    ("peopleGroupDefinition: { wholeCompany: true }", None),
    ("peopleGroupDefinition: { allCompany: true }", None),
    ("peopleGroupDefinition: { includeEveryone: true }", None),
    ('peopleGroupDefinition: { kind: company }', None),
    ('peopleGroupDefinition: { name: "all" }', None),
    ("peopleGroupDefinition: { employeeIds: [1] }", None),
    ("peopleGroupDefinition: { accessIds: [1] }", None),
    ('peopleGroupDefinition: { teamIds: ["1"] }', None),
    ("peopleGroupDefinition: { ids: [1] }", None),
]


def main() -> int:
    report = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        login(page)

        for extra, _ in PROBES:
            q = f"""
            mutation {{
              goalsMutations {{
                createGoalsMetric(
                  title: "pg probe"
                  startOn: "2026-01-01"
                  endOn: "2026-12-31"
                  metricType: percentage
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
            report[extra] = body
            if body.get("errors"):
                print(extra, "=>", body["errors"][0]["message"][:250])
            else:
                print(extra, "=>", body["data"]["goalsMutations"]["createGoalsMetric"])

        # Try to find PeopleGroup types via query mistakes
        for q in [
            "{ peopleGroups { id name } }",
            "{ peopleGroupDefinitions { id } }",
            "{ goals { peopleGroups { id } } }",
            "{ goals { metrics { peopleGroupDefinition { __typename } } } }",
            "{ goals { metrics { peopleGroup { __typename id } } } }",
            "{ goals { metrics { targetAudience { __typename } } } }",
            "{ goals { metrics { assignees { __typename } } } }",
        ]:
            body = gql(context, q)
            msg = (
                body["errors"][0]["message"]
                if body.get("errors")
                else json.dumps(body.get("data"), ensure_ascii=False)[:300]
            )
            report[f"Q:{q}"] = body
            print("Q", q, "=>", msg[:220])

        browser.close()

    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
