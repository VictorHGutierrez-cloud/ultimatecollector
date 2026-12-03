#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Probe READ-ONLY: tenta paths REST que possam listar Goals nativos.

Não cria Goals. Documenta 200/404/outro em run_log/goals_api_probe.json.
"""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ultimate_collector.core.client_config import activate_client  # noqa: E402

activate_client("cdh-investment-bank")

CDH_CLIENT_DIR = ROOT / "clients" / "cdh-investment-bank"
sys.path.insert(0, str(CDH_CLIENT_DIR))
from api_helpers import RUN_LOG_DIR, CdhApi, save_json  # noqa: E402

CANDIDATE_PATHS = [
    "goals/goals",
    "goals/metrics",
    "goals/metric_groups",
    "goals_metrics",
    "goals_metric_groups",
    "goals/metric_values",
    "performance/goals",
    "performance/goals/goals",
    "performance/goals/metrics",
    "performance/metric_groups",
    "performance/goals_metrics",
]


def main() -> int:
    api = CdhApi()
    results = []
    print("=== CDH Goals API probe (GET only) ===")
    for path in CANDIDATE_PATHS:
        status, body = api.get(path, params={"limit": 5})
        snippet = None
        if isinstance(body, dict):
            data = body.get("data")
            if isinstance(data, list):
                snippet = f"list len={len(data)}"
            elif isinstance(data, dict):
                snippet = "object"
            else:
                snippet = str(body)[:180]
        else:
            snippet = str(body)[:180]
        row = {"path": path, "status": status, "snippet": snippet}
        results.append(row)
        print(f"  {status}  {path}  ({snippet})")

    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "company_id": 203284,
        "note": "Public OAS has no Goals create resource; UI creates native Goals.",
        "results": results,
        "any_ok": any(r["status"] == 200 for r in results),
    }
    out = RUN_LOG_DIR / "goals_api_probe.json"
    save_json(out, payload)
    print(f"Wrote {out}")
    print(f"any_ok={payload['any_ok']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
