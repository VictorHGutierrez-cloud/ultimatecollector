#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Confirm create forbidden + try update existing; map quantitativeValue."""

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
OUT = ROOT / "clients" / "cdh-investment-bank" / "run_log" / "goals_gql_probe7.json"


def post(url, headers, query, variables=None):
    r = APIClient().session.post(
        url,
        headers=headers,
        json={"query": query, "variables": variables or {}},
        timeout=60,
    )
    try:
        body = r.json()
    except Exception:
        body = {"raw": r.text[:5000]}
    return r.status_code, body


def msg(body):
    if not isinstance(body, dict):
        return str(body)[:700]
    errs = body.get("errors") or []
    if errs:
        return " | ".join(e.get("message", "") or str(e) for e in errs[:6])
    return "OK " + json.dumps(body.get("data"), ensure_ascii=False)[:1500]


PROBES = {
    "create_proper_targets": """
    mutation {
      goalsMutations {
        createGoalsMetric(
          title: "[Bank / Customer] Stakeholder satisfaction 2026"
          startOn: "2026-01-01"
          endOn: "2026-12-31"
          description: "CDH parent probe"
          assigneeId: 7016345
          targets: [
            { position: 1, targetValue: 25.0 }
            { position: 2, targetValue: 50.0 }
            { position: 3, targetValue: 75.0 }
            { position: 4, targetValue: 100.0 }
          ]
        ) {
          metric { id title }
          errors { ... on SimpleError { message type } }
        }
      }
    }
    """,
    "qv_fields": """
    {
      goals {
        metrics {
          id
          title
          type
          quantitativeValue {
            startValue
            targetValue
            currentValue
            unit
            frequency
            __typename
          }
        }
      }
    }
    """,
    "update_wrong_args": """
    mutation {
      goalsMutations {
        updateGoalsMetric(id: "3316198", title: "x") {
          metric { id title }
          errors { ... on SimpleError { message type } }
        }
      }
    }
    """,
    "delete_probe_wrong": """
    mutation {
      goalsMutations {
        deleteGoalsMetric(id: "999999999") {
          success
          errors { ... on SimpleError { message type } }
        }
      }
    }
    """,
}


def main() -> int:
    cfg = Config()
    api = APIClient()
    headers = {**api._get_headers(), "Content-Type": "application/json"}
    url = (cfg.BASE_URL or "").rstrip("/") + "/graphql"
    report = {}
    for name, q in PROBES.items():
        st, body = post(url, headers, q)
        m = msg(body)
        report[name] = {"status": st, "message": m, "body": body}
        print(f"\n=== {name} ===\n{m}")

    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("\nWrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
