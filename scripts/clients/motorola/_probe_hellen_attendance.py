"""Probe Hellen employee + attendance shifts on Motorola sandbox."""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ultimate_collector.core.api_client import APIClient
from ultimate_collector.core.client_config import activate_client
from ultimate_collector.core.config import Config

OUT = Path("clients/motorola/run_log/hellen_attendance_probe.json")


class Api:
    def __init__(self) -> None:
        self.config = Config()
        self.client = APIClient()
        self.prefix = f"api/{self.config.API_VERSION}/resources"

    def _url(self, path: str) -> str:
        return self.client._build_url(f"{self.prefix}/{path.lstrip('/')}")

    def get(self, path: str, params: Optional[Dict] = None) -> Tuple[int, Any]:
        r = self.client.session.get(
            self._url(path),
            headers=self.client._get_headers(),
            params=params,
            timeout=self.config.REQUEST_TIMEOUT,
        )
        try:
            body = r.json() if r.content else None
        except Exception:
            body = {"raw": r.text[:1000]}
        return r.status_code, body


def main() -> None:
    activate_client("motorola")
    api = Api()

    emps = []
    cursor = None
    while True:
        params: Dict[str, Any] = {"limit": 100}
        if cursor:
            params["after"] = cursor
        st, r = api.get("employees/employees", params)
        if st != 200:
            print("employees FAIL", st, r)
            break
        emps.extend((r or {}).get("data") or [])
        meta = (r or {}).get("meta") or {}
        if not meta.get("has_next_page"):
            break
        cursor = meta.get("end_cursor")
        if not cursor:
            break

    hellens = [
        e
        for e in emps
        if "hellen" in (e.get("full_name") or "").lower()
        or "hellen" in (e.get("first_name") or "").lower()
    ]
    print("employees_total", len(emps))
    print("hellens", [(e.get("id"), e.get("full_name"), e.get("email")) for e in hellens])
    if not hellens:
        return

    hid = hellens[0]["id"]
    probes = {}
    for label, params in [
        ("by_employee_ids", {"employee_ids[]": hid, "limit": 100}),
        ("by_employees_ids", {"employees_ids[]": hid, "limit": 100}),
        ("by_employee_id", {"employee_id": hid, "limit": 100}),
        ("start_end", {
            "employee_ids[]": hid,
            "start_on": "2026-01-01",
            "end_on": "2026-12-31",
            "limit": 100,
        }),
        ("from_to", {
            "employee_ids[]": hid,
            "from": "2026-01-01",
            "to": "2026-12-31",
            "limit": 100,
        }),
        ("updated_range", {
            "employee_ids[]": hid,
            "updated_after": "2025-01-01T00:00:00Z",
            "limit": 100,
        }),
        ("all_sample", {"limit": 5}),
    ]:
        st, r = api.get("attendance/shifts", params=params)
        data = (r or {}).get("data") or [] if isinstance(r, dict) else []
        mine = [s for s in data if str(s.get("employee_id")) == str(hid)]
        probes[label] = {
            "status": st,
            "params": params,
            "page_count": len(data),
            "hellen_count": len(mine),
            "keys": list(data[0].keys()) if data else [],
            "sample": (mine[:3] or data[:1]),
            "meta": (r or {}).get("meta") if isinstance(r, dict) else None,
            "error_body": None if st == 200 else r,
        }
        print(label, "status", st, "page", len(data), "hellen", len(mine))

    # Work schedule endpoints
    for path in [
        "attendance/work_schedules",
        "attendance/employee_work_schedules",
        "attendance/schedules",
        "attendance/time_settings",
    ]:
        st, r = api.get(path, {"limit": 5})
        print("endpoint", path, st, type(r).__name__, (list((r or {}).get("data", [{}])[0].keys()) if isinstance(r, dict) and (r or {}).get("data") else r))
        probes[f"ep_{path}"] = {"status": st, "body_preview": r if st != 200 else {"count": len((r or {}).get("data") or []), "sample": ((r or {}).get("data") or [])[:1]}}

    OUT.parent.mkdir(parents=True, exist_ok=True)
    payload = {"hellen": hellens[0], "probes": probes}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print("Wrote", OUT)


if __name__ == "__main__":
    main()
