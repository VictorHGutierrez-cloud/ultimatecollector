#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Create Cascading Goals via UI session GraphQL.

The company API key cannot create Goals (Forbidden).
UI session works with:
  createGoalsMetric(
    title, startOn, endOn, description, metricType, frequency,
    peopleGroupDefinition: { companyId | teamIds | employeeIds },
    parentId, targets: [{ position, targetValue }]
  )

Credenciais (env — nunca commit):
  UC_UI_EMAIL / UC_UI_PASSWORD

Uso:
  python scripts/clients/cdh-investment-bank/cdh_seed_goals_session.py --apply
  python scripts/clients/cdh-investment-bank/cdh_seed_goals_session.py --apply --company-id 202659
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ultimate_collector.core.client_config import activate_client, load_profile  # noqa: E402

activate_client("cdh-investment-bank")

CLIENT_DIR = ROOT / "clients" / "cdh-investment-bank"
sys.path.insert(0, str(CLIENT_DIR))
from api_helpers import RUN_LOG_DIR, load_catalog, normalize_name, save_json  # noqa: E402

CREATE_METRIC = """
mutation CreateGoalsMetric(
  $title: String!
  $startOn: ISO8601Date!
  $endOn: ISO8601Date!
  $description: String
  $metricType: GoalsValueObjectsMetricMetricTypeEnum
  $frequency: GoalsValueObjectsMetricFrequencyEnum
  $parentId: String
  $peopleGroupDefinition: GoalsPeopleGroupDefinitionInput
  $targets: [GoalsMetricTargetInput!]
) {
  goalsMutations {
    createGoalsMetric(
      title: $title
      startOn: $startOn
      endOn: $endOn
      description: $description
      metricType: $metricType
      frequency: $frequency
      parentId: $parentId
      peopleGroupDefinition: $peopleGroupDefinition
      targets: $targets
    ) {
      metric { id title parentId }
      errors {
        __typename
        ... on SimpleError { message type }
        ... on StructuredError { field messages }
      }
    }
  }
}
"""

LIST_METRICS = """
{
  goals {
    metrics { id title parentId }
  }
}
"""


def _resolve_creds() -> Tuple[str, str]:
    for ek, pk in (
        ("UC_UI_EMAIL", "UC_UI_PASSWORD"),
        ("DEMO_UI_EMAIL", "DEMO_UI_PASSWORD"),
        ("CDH_UI_EMAIL", "CDH_UI_PASSWORD"),
    ):
        email = os.environ.get(ek, "").strip()
        password = os.environ.get(pk, "").strip()
        if email and password:
            return email, password
    return "", ""


def _login(page, context, *, app_base: str, company_id: int, email: str, password: str, state: Path) -> None:
    id_host = app_base.replace("://app.", "://id.")
    page.goto(f"{id_host}/login", wait_until="networkidle", timeout=90000)
    page.wait_for_timeout(800)
    page.locator("input").first.fill(email)
    page.get_by_role("button", name="Iniciar").click()
    page.wait_for_timeout(2500)
    page.locator('input[type="password"]').first.fill(password)
    page.get_by_role("button", name="Iniciar").click()
    page.wait_for_timeout(5000)
    page.goto(
        f"{app_base}/dashboard?switchToCompanyId={company_id}",
        wait_until="networkidle",
        timeout=90000,
    )
    page.wait_for_timeout(2500)
    if "login" in page.url or "id." in page.url:
        raise RuntimeError(f"Login failed, still at {page.url}")
    context.storage_state(path=str(state))


def _gql(context, gql_url: str, query: str, variables: Optional[dict] = None) -> Dict[str, Any]:
    resp = context.request.post(
        gql_url,
        data=json.dumps({"query": query, "variables": variables or {}}),
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        timeout=90000,
    )
    try:
        return resp.json()
    except Exception:
        return {"status": resp.status, "raw": resp.text()[:2000]}


def _session_list(context, api_base: str, path: str) -> List[dict]:
    items: List[dict] = []
    page = 1
    while page <= 50:
        url = f"{api_base}/api/2026-07-01/resources/{path}?limit=100&page={page}"
        resp = context.request.get(url, timeout=60000)
        if resp.status != 200:
            break
        try:
            body = resp.json()
        except Exception:
            break
        data = body.get("data") or []
        if isinstance(data, dict):
            data = [data]
        items.extend(data)
        if len(data) < 100:
            break
        page += 1
    return items


def _emp_name(e: dict) -> str:
    return e.get("full_name") or f"{e.get('first_name', '')} {e.get('last_name', '')}".strip()


def _targets(goal: dict) -> Optional[List[dict]]:
    t = goal.get("targets") or {}
    vals = [t.get("q1"), t.get("q2"), t.get("q3"), t.get("q4")]
    if goal.get("measure_type") == "percentage" and not any(v is None for v in vals):
        return [{"position": i + 1, "targetValue": float(v)} for i, v in enumerate(vals)]
    # parents Based on sub-goals: still give 100% quarterly placeholder for rollup UI
    if goal.get("measure_type") == "based_on_sub_goals":
        return [{"position": i + 1, "targetValue": 100.0} for i in range(4)]
    return None


def _people_group(goal: dict, *, company_id: int, teams: Dict[str, str], people: Dict[str, str]) -> dict:
    assign = goal.get("assign_to")
    if assign == "whole_company":
        return {"companyId": str(company_id)}
    if assign == "team":
        team_name = goal.get("assignee")  # team name string in catalog
        tid = teams.get(normalize_name(team_name or ""))
        if tid:
            return {"teamIds": [str(tid)]}
        return {"companyId": str(company_id)}
    if assign == "employees":
        eid = people.get(normalize_name(goal.get("assignee") or ""))
        if eid:
            return {"employeeIds": [str(eid)]}
        return {"companyId": str(company_id)}
    return {"companyId": str(company_id)}


def main() -> int:
    parser = argparse.ArgumentParser()
    g = parser.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
    parser.add_argument("--company-id", type=int, default=0)
    args = parser.parse_args()

    email, password = _resolve_creds()
    if not email or not password:
        print("Set UC_UI_EMAIL and UC_UI_PASSWORD")
        return 2

    profile = load_profile("cdh-investment-bank")
    catalog = load_catalog()
    settings = catalog.get("goal_settings") or {}
    start = settings.get("starts_on", "2026-01-01")
    end = settings.get("ends_on", "2026-12-31")
    # UI login the user provided is for 202659; default to that when override not set
    company_id = args.company_id or 202659

    api_base = (profile.api.get("base_url") if profile.api else None) or "https://api.eu2.demo.factorial.dev"
    api_base = api_base.rstrip("/")
    app_base = api_base.replace("://api.", "://app.")
    gql_url = f"{api_base}/graphql"

    goals = catalog.get("cascading_goals") or []
    log: Dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "apply" if args.apply else "dry-run",
        "company_id": company_id,
        "ui_email": email,
        "note": "UI company may differ from API-key company 203284",
        "created": [],
        "errors": [],
        "people": {},
        "teams": {},
    }

    if args.dry_run:
        for goal in goals:
            print(f"DRY {goal['key']}: {goal['title']} assign={goal.get('assign_to')}")
        save_json(RUN_LOG_DIR / "seed_goals_session_dryrun.json", log)
        return 0

    from playwright.sync_api import sync_playwright

    RUN_LOG_DIR.mkdir(parents=True, exist_ok=True)
    state = RUN_LOG_DIR / "ui_storage_state.json"

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        context = browser.new_context()
        page = context.new_page()
        print(f"Login {email} → company {company_id}")
        _login(
            page,
            context,
            app_base=app_base,
            company_id=company_id,
            email=email,
            password=password,
            state=state,
        )
        print("Login OK", page.url)

        employees = _session_list(context, api_base, "employees/employees")
        teams_raw = _session_list(context, api_base, "teams/teams")
        people = {normalize_name(_emp_name(e)): str(e["id"]) for e in employees}
        teams = {
            normalize_name(t.get("name") or ""): str(t["id"])
            for t in teams_raw
            if t.get("name")
        }
        log["people"] = {k: people[k] for k in people if any(x in k for x in ("medi", "banda", "phiri", "chirwa", "hellen", "howard", "charles", "laura", "james", "daisy"))}
        log["teams"] = teams
        print(f"Employees={len(employees)} Teams={len(teams)}")
        # show cast hits
        for wanted in [
            "nqabile medi",
            "chisomo banda",
            "thandiwe phiri",
            "yamikani phiri",
            "kondwani chirwa",
            "hellen howard",
            "laura lewis",
            "charles carter",
            "james jones",
            "daisy dawson",
        ]:
            print(f"  person {wanted}: {people.get(wanted)}")

        listed = _gql(context, gql_url, LIST_METRICS)
        metrics = (((listed.get("data") or {}).get("goals") or {}).get("metrics") or [])
        existing = {normalize_name(m.get("title")): str(m.get("id")) for m in metrics}
        id_by_key: Dict[str, str] = {}

        for goal in goals:
            title = goal["title"]
            if normalize_name(title) in existing:
                mid = existing[normalize_name(title)]
                id_by_key[goal["key"]] = mid
                log["created"].append({"key": goal["key"], "id": mid, "skipped": "exists"})
                print(f"SKIP {goal['key']} -> {mid}")
                continue

            parent_id = None
            if goal.get("parent_key"):
                parent_id = id_by_key.get(goal["parent_key"])
                if not parent_id:
                    log["errors"].append(
                        {"key": goal["key"], "error": f"missing parent {goal.get('parent_key')}"}
                    )
                    print(f"ERR parent {goal['key']}")
                    continue

            # metricType: percentage for leaves; qualitative for based_on_sub_goals parents if percentage fails
            metric_type = "percentage"
            frequency = "quarterly"
            variables = {
                "title": title,
                "startOn": start,
                "endOn": end,
                "description": goal.get("description"),
                "metricType": metric_type,
                "frequency": frequency,
                "parentId": parent_id,
                "peopleGroupDefinition": _people_group(
                    goal, company_id=company_id, teams=teams, people=people
                ),
                "targets": _targets(goal),
            }
            body = _gql(context, gql_url, CREATE_METRIC, variables)
            payload = (
                ((body.get("data") or {}).get("goalsMutations") or {}).get("createGoalsMetric")
                or {}
            )
            metric = payload.get("metric")
            errors = payload.get("errors") or body.get("errors") or []
            if metric and metric.get("id"):
                id_by_key[goal["key"]] = str(metric["id"])
                existing[normalize_name(title)] = str(metric["id"])
                log["created"].append(
                    {
                        "key": goal["key"],
                        "id": metric["id"],
                        "title": title,
                        "peopleGroupDefinition": variables["peopleGroupDefinition"],
                    }
                )
                print(f"OK  {goal['key']} -> {metric['id']}")
            else:
                log["errors"].append({"key": goal["key"], "errors": errors, "body": body})
                print(f"ERR {goal['key']}: {errors}")

        browser.close()

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = RUN_LOG_DIR / f"seed_goals_session_apply_{stamp}.json"
    save_json(out, log)
    save_json(RUN_LOG_DIR / "seed_goals_session_latest.json", log)
    print(f"Wrote {out}")
    print(f"Created/skipped={len(log['created'])} errors={len(log['errors'])}")
    return 0 if log["created"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
