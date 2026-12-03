#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Seed Cascading Goals via Factorial GraphQL (goalsMutations.createGoalsMetric).

IMPORTANT:
  The company API key can READ goals but CREATE returns Forbidden access.
  This script tries the API key first; if forbidden, exits with instructions
  to provide UC_UI_EMAIL / UC_UI_PASSWORD for a session-based follow-up.

Uso:
  python scripts/clients/cdh-investment-bank/cdh_seed_goals_gql.py --dry-run
  python scripts/clients/cdh-investment-bank/cdh_seed_goals_gql.py --apply
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ultimate_collector.core.api_client import APIClient  # noqa: E402
from ultimate_collector.core.client_config import activate_client  # noqa: E402
from ultimate_collector.core.config import Config  # noqa: E402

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
  $assigneeId: Int
  $parentId: String
  $targets: [GoalsMetricTargetInput!]
) {
  goalsMutations {
    createGoalsMetric(
      title: $title
      startOn: $startOn
      endOn: $endOn
      description: $description
      assigneeId: $assigneeId
      parentId: $parentId
      targets: $targets
    ) {
      metric { id title parentId assigneeId }
      errors { ... on SimpleError { message type } }
    }
  }
}
"""

LIST_METRICS = """
{
  goals {
    metrics { id title parentId assigneeId }
  }
}
"""


def gql(query: str, variables: Optional[dict] = None) -> Tuple[int, Any]:
    cfg = Config()
    api = APIClient()
    url = (cfg.BASE_URL or "").rstrip("/") + "/graphql"
    headers = {**api._get_headers(), "Content-Type": "application/json"}
    r = api.session.post(
        url, headers=headers, json={"query": query, "variables": variables or {}}, timeout=60
    )
    try:
        body = r.json()
    except Exception:
        body = {"raw": r.text[:2000]}
    return r.status_code, body


def emp_ids() -> Dict[str, int]:
    cfg = Config()
    api = APIClient()
    version = cfg.API_VERSION or "2026-07-01"
    out: Dict[str, int] = {}
    page = 1
    while page <= 50:
        url = api._build_url(f"api/{version}/resources/employees/employees")
        r = api.session.get(
            url, headers=api._get_headers(), params={"limit": 100, "page": page}, timeout=60
        )
        if r.status_code != 200:
            break
        data = (r.json() or {}).get("data") or []
        for e in data:
            name = e.get("full_name") or f"{e.get('first_name','')} {e.get('last_name','')}".strip()
            out[normalize_name(name)] = int(e["id"])
        if len(data) < 100:
            break
        page += 1
    return out


def targets_from_goal(goal: dict) -> Optional[List[dict]]:
    if goal.get("measure_type") != "percentage":
        return None
    t = goal.get("targets") or {}
    vals = [t.get("q1"), t.get("q2"), t.get("q3"), t.get("q4")]
    if any(v is None for v in vals):
        return None
    return [{"position": i + 1, "targetValue": float(v)} for i, v in enumerate(vals)]


def main() -> int:
    parser = argparse.ArgumentParser()
    g = parser.add_mutually_exclusive_group(required=True)
    g.add_argument("--dry-run", action="store_true")
    g.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    catalog = load_catalog()
    settings = catalog.get("goal_settings") or {}
    start = settings.get("starts_on", "2026-01-01")
    end = settings.get("ends_on", "2026-12-31")
    people = emp_ids()
    goals = catalog.get("cascading_goals") or []

    # permission probe
    st, body = gql(
        CREATE_METRIC,
        {
            "title": "[CDH probe] permission check — delete me",
            "startOn": start,
            "endOn": end,
            "description": "permission probe",
            "assigneeId": people.get(normalize_name("Nqabile Medi")),
            "targets": [
                {"position": 1, "targetValue": 1.0},
                {"position": 2, "targetValue": 1.0},
                {"position": 3, "targetValue": 1.0},
                {"position": 4, "targetValue": 1.0},
            ],
        },
    )
    payload = (((body or {}).get("data") or {}).get("goalsMutations") or {}).get(
        "createGoalsMetric"
    ) or {}
    errors = payload.get("errors") or []
    forbidden = any((e or {}).get("type") == "forbidden" for e in errors)

    log: Dict[str, Any] = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": "apply" if args.apply else "dry-run",
        "permission_probe_status": st,
        "permission_probe_errors": errors,
        "forbidden_with_api_key": forbidden,
        "planned": [],
        "created": [],
        "errors": [],
    }

    id_by_key: Dict[str, str] = {}
    for goal in goals:
        assignee_name = goal.get("assignee")
        assignee_id = None
        if goal.get("assign_to") == "employees" and assignee_name:
            assignee_id = people.get(normalize_name(assignee_name))
        parent_key = goal.get("parent_key")
        parent_id = id_by_key.get(parent_key) if parent_key else None
        variables = {
            "title": goal["title"],
            "startOn": start,
            "endOn": end,
            "description": goal.get("description"),
            "assigneeId": assignee_id,
            "parentId": parent_id,
            "targets": targets_from_goal(goal),
        }
        log["planned"].append({"key": goal["key"], "variables": variables})

        if args.dry_run:
            print(f"DRY {goal['key']}: {goal['title']}")
            continue

        if forbidden:
            log["errors"].append(
                {
                    "key": goal["key"],
                    "error": "Skipped — API key Forbidden on createGoalsMetric. Need UI session.",
                }
            )
            continue

        st2, body2 = gql(CREATE_METRIC, variables)
        p2 = (((body2 or {}).get("data") or {}).get("goalsMutations") or {}).get(
            "createGoalsMetric"
        ) or {}
        metric = p2.get("metric")
        errs = p2.get("errors") or []
        if metric and metric.get("id"):
            id_by_key[goal["key"]] = str(metric["id"])
            log["created"].append({"key": goal["key"], "id": metric["id"]})
            print(f"OK  {goal['key']} -> {metric['id']}")
        else:
            log["errors"].append({"key": goal["key"], "status": st2, "errors": errs, "body": body2})
            print(f"ERR {goal['key']}: {errs}")

    out = RUN_LOG_DIR / (
        f"seed_goals_{'apply' if args.apply else 'dryrun'}_"
        f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    )
    save_json(out, log)
    save_json(RUN_LOG_DIR / "seed_goals_latest.json", log)
    print(f"Wrote {out}")

    if forbidden:
        print(
            "\nBLOCKED: API key cannot create Goals (Forbidden access).\n"
            "Provide UC_UI_EMAIL + UC_UI_PASSWORD so we can login and call "
            "createGoalsMetric with a browser session (same pattern as avatar upload).\n"
            "See clients/cdh-investment-bank/run_log/goals_create_blocker.md"
        )
        return 2
    return 1 if log["errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
