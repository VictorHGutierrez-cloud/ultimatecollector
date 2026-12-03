#!/usr/bin/env python3
"""Find audience-related args; capture Network while opening Goals UI create."""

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
CAPTURE = OUT / "goals_network_capture.json"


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


def gql(context, query):
    r = context.request.post(
        "https://api.eu2.demo.factorial.dev/graphql",
        data=json.dumps({"query": query}),
        headers={"Content-Type": "application/json"},
    )
    return r.json()


def main() -> int:
    extras = [
        "assigneeId: 1",
        'groupId: "1"',
        'peopleGroupId: "1"',
        'assigneeGroupId: "1"',
        'targetGroupId: "1"',
        'policyId: "1"',
        'legalEntityId: "1"',
        'roleId: "1"',
        'jobId: "1"',
        'workspaceId: "1"',
        "assigneeType: company",
        "assigneeType: Company",
        "assigneeType: COMPANY",
        "assigneeType: whole_company",
        "assigneeType: team",
        "assigneeType: employee",
        "assigneeType: employees",
        'assigneeType: "company"',
        "visibility: company",
        "visibility: public",
        "visibility: restricted",
        "scope: company",
        "scopeType: company",
        "ownerType: company",
        'parentId: "3305675"',
        "metricType: percentage",
        "metricType: currency",
        "metricType: number",
        "metricType: numeric",
        "metricType: qualitative",
        "metricType: boolean",
        "metricType: achieved",
        "metricType: sub_goals",
        "metricType: based_on_sub_goals",
        "metricType: basedOnSubGoals",
    ]

    captured = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()

        def on_request(req):
            if "graphql" in req.url and req.method == "POST":
                try:
                    data = req.post_data or ""
                except Exception:
                    data = ""
                if "Goal" in data or "goal" in data or "Metric" in data or "metric" in data:
                    captured.append({"url": req.url, "data": data[:4000]})

        page.on("request", on_request)
        login(page)

        print("--- arg probes ---")
        for extra in extras:
            q = f"""
            mutation {{
              goalsMutations {{
                createGoalsMetric(
                  title: "aud2"
                  startOn: "2026-01-01"
                  endOn: "2026-12-31"
                  {extra}
                ) {{
                  metric {{ id }}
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
                print(extra, "=>", body["errors"][0]["message"][:180])
            else:
                print(extra, "=>", body["data"]["goalsMutations"]["createGoalsMetric"])

        # Open Goals UI and try Add goal to capture mutations from frontend bundle/network
        for path in (
            "/performance/goals",
            "/goals",
            "/performance/cycles",
        ):
            page.goto(
                f"https://app.eu2.demo.factorial.dev{path}",
                wait_until="domcontentloaded",
                timeout=60000,
            )
            page.wait_for_timeout(3000)
            print("UI", path, page.url)
            page.screenshot(path=str(OUT / f"goals_ui_{path.strip('/').replace('/', '_')}.png"))
            # click possible add buttons
            for name in ("Add goal", "+ Add goal", "New goal", "Add", "Create"):
                btn = page.get_by_role("button", name=name)
                if btn.count():
                    print("click", name)
                    btn.first.click()
                    page.wait_for_timeout(2000)
                    page.screenshot(
                        path=str(OUT / f"goals_ui_add_{name.replace(' ', '_')}.png"),
                        full_page=True,
                    )
                    break

        # scrape JS for createGoalsMetric argument names
        hits = page.evaluate(
            """() => {
              const out = [];
              for (const s of document.scripts) {
                const t = s.src || '';
                if (t) out.push(t);
              }
              return out.slice(0, 40);
            }"""
        )
        print("script srcs", len(hits))
        CAPTURE.write_text(json.dumps({"captured": captured, "scripts": hits}, indent=2) + "\n", encoding="utf-8")

        # Fetch a few JS bundles looking for createGoalsMetric
        found = []
        for src in hits:
            if not src or "http" not in src:
                continue
            if any(k in src for k in ("goal", "performance", "main", "app", "chunk")):
                try:
                    text = context.request.get(src).text()
                except Exception:
                    continue
                idx = text.find("createGoalsMetric")
                if idx >= 0:
                    snippet = text[max(0, idx - 200) : idx + 800]
                    found.append({"src": src, "snippet": snippet})
                    print("FOUND in", src)
        (OUT / "goals_js_createGoalsMetric.json").write_text(
            json.dumps(found, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print("bundle hits", len(found))
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
