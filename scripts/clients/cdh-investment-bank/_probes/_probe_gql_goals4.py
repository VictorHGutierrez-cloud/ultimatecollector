#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Discover full createGoalsMetric / createGoalsMetricGroup / parent linking args."""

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
OUT = ROOT / "clients" / "cdh-investment-bank" / "run_log" / "goals_gql_probe4.json"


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
        body = {"raw": r.text[:3000]}
    return r.status_code, body


def msg(body):
    if not isinstance(body, dict):
        return str(body)[:400]
    errs = body.get("errors") or []
    if errs:
        # join first 2
        return " | ".join(e.get("message", "") for e in errs[:3])
    return "OK " + json.dumps(body.get("data"), ensure_ascii=False)[:500]


PROBES = {
    "createMetric_min_dates": """
    mutation {
      goalsMutations {
        createGoalsMetric(title: "CDH probe metric", startOn: "2026-01-01", endOn: "2026-12-31") {
          __typename
        }
      }
    }
    """,
    "createMetric_with_payload_fields": """
    mutation {
      goalsMutations {
        createGoalsMetric(title: "CDH probe metric", startOn: "2026-01-01", endOn: "2026-12-31") {
          goalsMetric { id title }
          errors { ... on SimpleError { message type } }
        }
      }
    }
    """,
    "createMetric_wrong_extra": """
    mutation {
      goalsMutations {
        createGoalsMetric(
          title: "CDH probe"
          startOn: "2026-01-01"
          endOn: "2026-12-31"
          assigneeId: 1
          measurementType: percentage
          parentId: 1
          metricGroupId: 1
          targetValue: 100
          frequency: quarterly
        ) {
          __typename
        }
      }
    }
    """,
    "createGroup_empty": """
    mutation {
      goalsMutations {
        createGoalsMetricGroup {
          __typename
        }
      }
    }
    """,
    "createGroup_title": """
    mutation {
      goalsMutations {
        createGoalsMetricGroup(title: "CDH probe group") {
          __typename
        }
      }
    }
    """,
    "wrong_fields_goalsMutations": """
    mutation {
      goalsMutations {
        linkParent
        setParent
        updateParent
        createParent
        assignGoal
        createGoalsTarget
      }
    }
    """,
    "goals_wrong_fields": """
    {
      goals {
        metrics
        metricGroups
        list
        all
        get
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
