#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Discover goalsMutations.createGoalsMetric args and goals query shape."""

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
OUT = ROOT / "clients" / "cdh-investment-bank" / "run_log" / "goals_gql_probe3.json"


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
        body = {"raw": r.text[:2000]}
    return r.status_code, body


def msg(body):
    if not isinstance(body, dict):
        return str(body)[:300]
    errs = body.get("errors") or []
    if errs:
        return errs[0].get("message")
    return "OK " + str(body.get("data"))[:300]


PROBES = {
    "goals_typename": "{ goals { __typename } }",
    "goals_fields_guess": "{ goals { nodes { id title } } }",
    "goals_edges": "{ goals { edges { node { id } } } }",
    "goals_collection": "{ goals { collection { id title } } }",
    "goalsMutations_fields": """
    mutation {
      goalsMutations {
        __typename
      }
    }
    """,
    "createGoalsMetric_empty": """
    mutation {
      goalsMutations {
        createGoalsMetric {
          __typename
        }
      }
    }
    """,
    "createGoalsMetric_title": """
    mutation {
      goalsMutations {
        createGoalsMetric(title: "probe") {
          __typename
        }
      }
    }
    """,
    "createGoalsMetric_input": """
    mutation {
      goalsMutations {
        createGoalsMetric(input: { title: "probe" }) {
          __typename
        }
      }
    }
    """,
    "list_goalsMutations_via_wrong": """
    mutation {
      goalsMutations {
        createGoalsMetricXXXX
      }
    }
    """,
    "updateGoalsMetric_wrong": """
    mutation {
      goalsMutations {
        updateGoalsMetric
      }
    }
    """,
    "linkParent_wrong": """
    mutation {
      goalsMutations {
        addParentGoal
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
        print(f"{name}: {m}")

    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
