#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Try common Goal GraphQL operation names against Factorial demo GraphQL."""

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

OUT = ROOT / "clients" / "cdh-investment-bank" / "run_log" / "goals_gql_probe2.json"

QUERIES = {
    "root_fields_via_error": "{ __typename }",
    "goals": "{ goals { id title } }",
    "goalMetrics": "{ goalMetrics { id title } }",
    "metrics": "{ metrics { id title } }",
    "apiCoreGoals": "{ apiCoreQueries { goals { id } } }",
    "performanceGoals": "{ performanceQueries { goals { id } } }",
}

MUTATIONS = {
    "createGoal_min": """
mutation {
  createGoal(title: "probe", description: "probe") {
    id
  }
}
""",
    "goalsMutations_create": """
mutation {
  goalsMutations {
    createGoal(input: { title: "probe" }) {
      goal { id }
      errors { message }
    }
  }
}
""",
    "apiCore_createGoal": """
mutation {
  apiCoreMutations {
    createGoal(title: "probe CDH") {
      goal { id title }
      errors { ... on SimpleError { message } }
    }
  }
}
""",
    "performance_createGoal": """
mutation {
  performanceMutations {
    createGoal(title: "probe CDH") {
      id
    }
  }
}
""",
    "createMetric": """
mutation {
  createMetric(title: "probe", type: quantitative) {
    id
  }
}
""",
}


def post(url: str, headers: dict, query: str):
    r = APIClient().session.post(
        url, headers=headers, json={"query": query}, timeout=60
    )
    try:
        body = r.json()
    except Exception:
        body = {"raw": r.text[:1500]}
    return r.status_code, body


def main() -> int:
    cfg = Config()
    api = APIClient()
    headers = {
        **api._get_headers(),
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    url = (cfg.BASE_URL or "https://api.eu2.demo.factorial.dev").rstrip("/") + "/graphql"
    report = {"url": url, "queries": {}, "mutations": {}}

    for name, q in QUERIES.items():
        st, body = post(url, headers, q)
        msg = None
        if isinstance(body, dict):
            errs = body.get("errors") or []
            msg = errs[0].get("message") if errs else "OK_DATA" if body.get("data") is not None else str(body)[:200]
        report["queries"][name] = {"status": st, "message": msg, "body": body}
        print(f"Q {name}: {st} {msg}")

    for name, q in MUTATIONS.items():
        st, body = post(url, headers, q)
        msg = None
        if isinstance(body, dict):
            errs = body.get("errors") or []
            msg = errs[0].get("message") if errs else "OK_DATA" if body.get("data") is not None else str(body)[:200]
        report["mutations"][name] = {"status": st, "message": msg, "body": body}
        print(f"M {name}: {st} {msg}")

    OUT.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print("Wrote", OUT)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
