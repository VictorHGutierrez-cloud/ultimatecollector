#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Probe GraphQL for Goal-related types/mutations (READ-ONLY introspection + trial)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))

from ultimate_collector.core.api_client import APIClient  # noqa: E402
from ultimate_collector.core.client_config import activate_client  # noqa: E402
from ultimate_collector.core.config import Config  # noqa: E402

activate_client("cdh-investment-bank")

OUT = (
    ROOT
    / "clients"
    / "cdh-investment-bank"
    / "run_log"
    / "goals_gql_probe.json"
)

INTROSPECTION = """
query IntrospectGoals {
  __schema {
    mutationType { name fields { name } }
    queryType { name fields { name } }
    types { name kind }
  }
}
"""

SEARCH_TYPES = """
query SearchGoalTypes {
  goalMetrics: __type(name: "GoalMetric") {
    name
    kind
    fields { name type { name kind ofType { name kind } } }
  }
  goalMetricGroup: __type(name: "GoalMetricGroup") {
    name
    kind
    fields { name type { name kind ofType { name kind } } }
  }
  metric: __type(name: "Metric") {
    name
    kind
    fields { name }
  }
  goal: __type(name: "Goal") {
    name
    kind
    fields { name }
  }
  goalsMutations: __type(name: "GoalsMutations") {
    name
    fields { name args { name type { name kind ofType { name } } } }
  }
  performanceMutations: __type(name: "PerformanceMutations") {
    name
    fields { name }
  }
}
"""


def gql(session_headers, url: str, query: str, variables=None):
    r = APIClient().session.post(
        url,
        headers=session_headers,
        json={"query": query, "variables": variables or {}},
        timeout=60,
    )
    try:
        body = r.json()
    except Exception:
        body = {"raw": r.text[:2000]}
    return r.status_code, body


def main() -> int:
    cfg = Config()
    api = APIClient()
    headers = api._get_headers()
    # GraphQL often wants content-type json; may need cookie session — try API key first
    headers = {**headers, "Content-Type": "application/json", "Accept": "application/json"}
    base = (cfg.BASE_URL or "https://api.eu2.demo.factorial.dev").rstrip("/")
    urls = [
        f"{base}/graphql",
        f"{base}/graphql?",
    ]

    report = {"urls": [], "mutation_names_with_goal": [], "type_hits": {}}

    for url in urls:
        st, body = gql(headers, url, INTROSPECTION)
        entry = {"url": url, "status": st}
        if st == 200 and isinstance(body, dict) and body.get("data"):
            muts = (
                (((body.get("data") or {}).get("__schema") or {}).get("mutationType") or {}).get(
                    "fields"
                )
                or []
            )
            qfields = (
                (((body.get("data") or {}).get("__schema") or {}).get("queryType") or {}).get(
                    "fields"
                )
                or []
            )
            types = (((body.get("data") or {}).get("__schema") or {}).get("types") or [])
            goalish_mut = [
                f.get("name")
                for f in muts
                if f.get("name")
                and ("goal" in f["name"].lower() or "metric" in f["name"].lower())
            ]
            goalish_q = [
                f.get("name")
                for f in qfields
                if f.get("name")
                and ("goal" in f["name"].lower() or "metric" in f["name"].lower())
            ]
            goalish_types = [
                t.get("name")
                for t in types
                if t.get("name")
                and ("goal" in t["name"].lower() or ("metric" in t["name"].lower() and "time" not in t["name"].lower()))
            ]
            entry.update(
                {
                    "mutation_goalish": goalish_mut,
                    "query_goalish": goalish_q,
                    "types_goalish_sample": goalish_types[:80],
                    "mutation_count": len(muts),
                    "query_count": len(qfields),
                }
            )
            report["mutation_names_with_goal"].extend(goalish_mut)
        else:
            entry["body"] = str(body)[:500]
        report["urls"].append(entry)
        print(url, st, entry.get("mutation_goalish") or entry.get("body", "")[:120])

        st2, body2 = gql(headers, url, SEARCH_TYPES)
        report["type_hits"][url] = {"status": st2, "data": (body2.get("data") if isinstance(body2, dict) else None)}

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
