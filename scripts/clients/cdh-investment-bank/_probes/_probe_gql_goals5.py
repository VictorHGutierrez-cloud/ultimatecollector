#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Map CreateGoalsMetricPayload + GoalsMetric fields; test percentage/parent args."""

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
OUT = ROOT / "clients" / "cdh-investment-bank" / "run_log" / "goals_gql_probe5.json"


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
        body = {"raw": r.text[:4000]}
    return r.status_code, body


def msg(body):
    if not isinstance(body, dict):
        return str(body)[:500]
    errs = body.get("errors") or []
    if errs:
        return " | ".join(e.get("message", "") for e in errs[:5])
    return "OK " + json.dumps(body.get("data"), ensure_ascii=False)[:800]


PROBES = {
    "payload_wrong_fields": """
    mutation {
      goalsMutations {
        createGoalsMetric(title: "CDH probe2", startOn: "2026-01-01", endOn: "2026-12-31") {
          metric { id }
          goal { id }
          goals_metric { id }
          errors
          success
        }
      }
    }
    """,
    "list_metrics_fields": """
    {
      goals {
        metrics {
          id
          title
          startOn
          endOn
          type
          progress
          assigneeId
          metricGroupId
          parentId
          quantitativeTargetValue
          quantitativeCurrentValue
        }
      }
    }
    """,
    "list_metric_groups": """
    {
      goals {
        metricGroups {
          id
          title
          description
          progress
          needsAttention
        }
      }
    }
    """,
    "create_with_assignee_parent_guess": """
    mutation {
      goalsMutations {
        createGoalsMetric(
          title: "CDH probe assignee"
          startOn: "2026-01-01"
          endOn: "2026-12-31"
          assigneeId: 7016345
          parentId: "1"
          metricGroupId: "1"
          description: "probe"
          targetValue: 100
          startValue: 0
          unit: percentage
          period: quarterly
        ) {
          __typename
        }
      }
    }
    """,
    "wrong_mutation_names": """
    mutation {
      goalsMutations {
        createGoalsMetricValue
        updateGoalsMetricGroup
        deleteGoalsMetric
        setGoalsMetricParent
        createGoalsMetricParent
        linkGoalsMetric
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
