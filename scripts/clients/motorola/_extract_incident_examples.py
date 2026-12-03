"""Extract target-employee daily incident hours from Motorola Excel (Sept sheets)."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, time
from pathlib import Path

import openpyxl

XLSX = Path("clients/motorola/motorolaasset/Ejemplo reporte incidencias.xlsx")
OUT = Path("clients/motorola/run_log/incident_examples_sept.json")
TARGETS = {
    13020981,
    13022755,
    13024765,
    13019424,
    13004783,
    13030723,
    13021892,
    13028172,
}
SHEETS = [
    "27 Aug - 09 Sep 1q Sep 2026",
    "10 Sep - 25 Sep 2q Sep 2026",
]


def cell_hours(v):
    if v is None:
        return None
    if isinstance(v, str):
        s = v.strip().strip('"')
        if not s or s in ("0",):
            return None
        return s
    if isinstance(v, timedelta):
        h = v.total_seconds() / 3600
        return None if abs(h) < 1e-9 else round(h, 4)
    if isinstance(v, time):
        h = v.hour + v.minute / 60 + v.second / 3600
        return None if abs(h) < 1e-9 else round(h, 4)
    if isinstance(v, (int, float)):
        return None if abs(float(v)) < 1e-9 else float(v)
    return str(v)


def main() -> None:
    wb = openpyxl.load_workbook(XLSX, data_only=True)
    result = {"sheets": {}, "by_employee": {str(t): {"name": None, "days": {}} for t in TARGETS}}

    for sheet in SHEETS:
        ws = wb[sheet]
        header = None
        header_row = None
        for i, row in enumerate(ws.iter_rows(min_row=1, max_row=20, values_only=True), 1):
            vals = list(row)
            if any(str(c).strip().lower() == "employee id" for c in vals if c is not None):
                header = vals
                header_row = i
                break
        if not header:
            continue
        date_cols = [(idx, c.date()) for idx, c in enumerate(header) if isinstance(c, datetime)]
        sheet_rows = []
        for row in ws.iter_rows(min_row=header_row + 1, max_row=ws.max_row, values_only=True):
            vals = list(row)
            loc = vals[3] if len(vals) > 3 else None
            if loc not in ("Reynosa", "Juarez"):
                continue
            try:
                eid = int(vals[1]) if vals[1] is not None else None
            except Exception:
                continue
            if eid not in TARGETS:
                continue
            daily = {}
            for idx, d in date_cols:
                h = cell_hours(vals[idx] if idx < len(vals) else None)
                if h is not None:
                    daily[d.isoformat()] = h
            name = str(vals[0]).strip()
            sheet_rows.append({"employee_id": eid, "name": name, "location": loc, "days": daily})
            bucket = result["by_employee"][str(eid)]
            bucket["name"] = name
            bucket["location"] = loc
            bucket["days"].update(daily)
        result["sheets"][sheet] = sheet_rows

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {OUT}")
    for eid, info in result["by_employee"].items():
        print(eid, info.get("name"), info.get("days"))


if __name__ == "__main__":
    main()
