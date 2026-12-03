"""Pull Hellen Howard attendance shifts (Sep 2026) from Motorola API."""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ultimate_collector.core.api_client import APIClient
from ultimate_collector.core.client_config import activate_client
from ultimate_collector.core.config import Config

HELLEN_ID = "7629134"
OUT = ROOT / "clients" / "motorola" / "run_log" / "hellen_sept_pull.json"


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


def hours_between(cin: str, cout: str) -> Optional[float]:
    if not cin or not cout:
        return None
    try:
        a = datetime.fromisoformat(cin.replace("Z", "+00:00"))
        b = datetime.fromisoformat(cout.replace("Z", "+00:00"))
        return round((b - a).total_seconds() / 3600, 2)
    except Exception:
        return None


def main() -> None:
    activate_client("motorola")
    api = Api()

    shifts: List[Dict[str, Any]] = []
    cursor = None
    seen = set()
    while True:
        params: Dict[str, Any] = {"employee_ids[]": HELLEN_ID, "limit": 100}
        if cursor:
            params["after"] = cursor
        st, body = api.get("attendance/shifts", params=params)
        if st != 200:
            raise SystemExit(f"FAIL {st} {body}")
        data = (body or {}).get("data") or []
        for s in data:
            sid = str(s.get("id"))
            if sid in seen:
                continue
            if str(s.get("employee_id")) != HELLEN_ID:
                continue
            seen.add(sid)
            shifts.append(s)
        meta = (body or {}).get("meta") or {}
        nxt = meta.get("end_cursor")
        if not meta.get("has_next_page") or not nxt or nxt == cursor:
            # also break if API dumped everything in one page
            if len(data) < 100 or not nxt or nxt == cursor:
                break
            cursor = nxt
        else:
            cursor = nxt
        if len(shifts) > 20000:
            break

    sept = []
    for s in shifts:
        d = s.get("date") or s.get("reference_date") or ""
        if str(d).startswith("2026-09"):
            sept.append(s)

    sept.sort(key=lambda x: (str(x.get("date") or ""), str(x.get("clock_in") or "")))

    by_day: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    rows = []
    for s in sept:
        h = hours_between(s.get("clock_in") or "", s.get("clock_out") or "")
        row = {
            "id": s.get("id"),
            "date": s.get("date"),
            "reference_date": s.get("reference_date"),
            "clock_in": s.get("clock_in"),
            "clock_out": s.get("clock_out"),
            "hours": h,
            "workable": s.get("workable"),
            "observations": s.get("observations"),
            "half_day": s.get("half_day"),
            "location_type": s.get("location_type"),
        }
        rows.append(row)
        by_day[str(s.get("date"))].append(row)

    day_summary = []
    for d in sorted(by_day.keys()):
        items = by_day[d]
        total = round(sum(i["hours"] or 0 for i in items), 2)
        weekday = date.fromisoformat(d).strftime("%A")
        day_summary.append(
            {
                "date": d,
                "weekday": weekday,
                "shifts": len(items),
                "total_hours": total,
                "observations": [i.get("observations") for i in items if i.get("observations")],
                "clocks": [
                    {"in": i["clock_in"], "out": i["clock_out"], "hours": i["hours"]}
                    for i in items
                ],
            }
        )

    payload = {
        "hellen_id": HELLEN_ID,
        "total_shifts_all": len(shifts),
        "sept_shifts": len(sept),
        "day_summary": day_summary,
        "rows": rows,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"Total shifts Hellen: {len(shifts)}")
    print(f"September 2026 shifts: {len(sept)}")
    print("--- by day ---")
    for d in day_summary:
        tags = ""
        obs = d["observations"]
        if obs:
            tags = " | " + " || ".join(str(o)[:80] for o in obs)
        print(
            f"{d['date']} ({d['weekday'][:3]})  "
            f"shifts={d['shifts']}  hours={d['total_hours']}{tags}"
        )
        for c in d["clocks"]:
            print(f"    {c['in']} -> {c['out']}  ({c['hours']}h)")
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()
