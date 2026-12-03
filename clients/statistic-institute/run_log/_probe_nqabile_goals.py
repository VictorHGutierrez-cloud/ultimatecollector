#!/usr/bin/env python3
from __future__ import annotations

import json
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TOKEN = (ROOT / "clients/statistic-institute/secrets/seutoken.txt").read_text(encoding="utf-8").strip()
BASE = "https://api.eu2.demo.factorial.dev"
OUT = Path(__file__).resolve().parent / "nqabile_goals_statin_probe.json"


def get_json(path: str):
    req = urllib.request.Request(
        BASE + path,
        headers={"x-api-key": TOKEN, "Accept": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def gql(query: str):
    req = urllib.request.Request(
        BASE + "/graphql",
        data=json.dumps({"query": query}).encode(),
        headers={
            "x-api-key": TOKEN,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def main() -> int:
    result: dict = {"company": 191864, "employee_hits": [], "metrics": [], "errors": []}

    try:
        emps_raw = get_json("/api/2026-07-01/resources/employees/employees?limit=200")
    except urllib.error.HTTPError as e:
        result["errors"].append(f"employees HTTP {e.code}: {e.read()[:300]!r}")
        emps_raw = {}

    data = emps_raw.get("data") or emps_raw
    if isinstance(data, dict):
        data = data.get("employees") or data.get("data") or []
    if not isinstance(data, list):
        data = []

    for e in data:
        fn = (e.get("full_name") or f"{e.get('first_name', '')} {e.get('last_name', '')}").strip()
        blob = f"{fn} {e.get('first_name', '')} {e.get('last_name', '')}".lower()
        if "nqabile" in blob or "medi" in blob:
            result["employee_hits"].append({"id": e.get("id"), "name": fn})

    queries = [
        """
        {
          goals {
            metrics {
              id
              title
              progress
              quantitativeTargetValue
              assigneeId
              parentId
              peopleGroupDefinition { companyId employeeIds teamIds }
            }
          }
        }
        """,
        """
        {
          goals {
            metrics {
              id
              title
              progress
              assigneeId
              parentId
            }
          }
        }
        """,
    ]

    body = {}
    for q in queries:
        try:
            body = gql(q)
            if body.get("data"):
                break
            result["errors"].append({"gql": body.get("errors")})
        except urllib.error.HTTPError as e:
            result["errors"].append(f"gql HTTP {e.code}: {e.read()[:400]!r}")

    metrics = (((body.get("data") or {}).get("goals") or {}).get("metrics") or [])
    hit_ids = {str(h["id"]) for h in result["employee_hits"]}

    selected = []
    for m in metrics:
        title = m.get("title") or ""
        pgd = m.get("peopleGroupDefinition") or {}
        emp_ids = [str(x) for x in (pgd.get("employeeIds") or [])]
        assignee = str(m.get("assigneeId") or "")
        if (
            title.startswith("[")
            or "nqabile" in title.lower()
            or assignee in hit_ids
            or any(i in hit_ids for i in emp_ids)
        ):
            selected.append(m)

    result["metrics_total"] = len(metrics)
    result["metrics"] = selected or metrics[:50]
    result["selected_mode"] = "filtered" if selected else "first_50_fallback"

    OUT.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"employee_hits={len(result['employee_hits'])} metrics_total={len(metrics)} selected={len(result['metrics'])}")
    print(f"wrote {OUT}")
    for h in result["employee_hits"]:
        print("EMP", h)
    for m in result["metrics"][:40]:
        pgd = m.get("peopleGroupDefinition") or {}
        print(
            m.get("id"),
            "|",
            (m.get("title") or "")[:90],
            "| assignee=",
            m.get("assigneeId"),
            "| emps=",
            pgd.get("employeeIds"),
            "| progress=",
            m.get("progress"),
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
