#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Finalize createGoalsMetric shape: payload.metric, targets, assignee, parent."""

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
OUT = ROOT / "clients" / "cdh-investment-bank" / "run_log" / "goals_gql_probe6.json"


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
        return str(body)[:600]
    errs = body.get("errors") or []
    if errs:
        return " | ".join(e.get("message", "") for e in errs[:6])
    return "OK " + json.dumps(body.get("data"), ensure_ascii=False)[:1200]


PROBES = {
    "create_return_metric": """
    mutation {
      goalsMutations {
        createGoalsMetric(
          title: "CDH probe return"
          startOn: "2026-01-01"
          endOn: "2026-12-31"
          description: "probe desc"
        ) {
          metric {
            id
            title
            startOn
            endOn
            type
            assigneeId
            parentId
            quantitativeValue { __typename }
          }
          errors { ... on SimpleError { message type } }
        }
      }
    }
    """,
    "list_metrics": """
    {
      goals {
        metrics {
          id
          title
          startOn
          endOn
          type
          assigneeId
          parentId
          description
          metricGroup { id title }
          quantitativeValue { __typename }
          parent { id title }
          assignee { id fullName }
        }
      }
    }
    """,
    "list_groups": """
    {
      goals {
        metricGroups {
          id
          title
          description
        }
      }
    }
    """,
    "create_with_targets_array": """
    mutation {
      goalsMutations {
        createGoalsMetric(
          title: "CDH % quarterly probe"
          startOn: "2026-01-01"
          endOn: "2026-12-31"
          assigneeId: 7016345
          description: "percentage quarterly"
          targets: [{ target: 100 }, { target: 100 }, { target: 100 }, { target: 100 }]
        ) {
          metric { id title assigneeId type }
          errors { ... on SimpleError { message type } }
        }
      }
    }
    """,
    "create_targets_wrong": """
    mutation {
      goalsMutations {
        createGoalsMetric(
          title: "CDH targets shape"
          startOn: "2026-01-01"
          endOn: "2026-12-31"
          targets: [100, 100, 100, 100]
        ) {
          metric { id }
          errors { ... on SimpleError { message type } }
        }
      }
    }
    """,
    "create_group_return": """
    mutation {
      goalsMutations {
        createGoalsMetricGroup(title: "CDH Bank Parent Probe", description: "parent group") {
          metricGroup { id title description }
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
