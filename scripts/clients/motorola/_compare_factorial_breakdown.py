"""Compare Factorial compensation breakdown vs expected MX OT rules."""
from __future__ import annotations

from datetime import date, timedelta

DAYS = {
    "2026-09-01": 8.5,
    "2026-09-02": 8.5,
    "2026-09-03": 8.5,
    "2026-09-04": 8.5,
    "2026-09-07": 8.5,
    "2026-09-08": 8.5,
    "2026-09-09": 12,
    "2026-09-10": 12,
    "2026-09-11": 11,
    "2026-09-12": 20,
    "2026-09-13": 8,
    "2026-09-14": 13,
    "2026-09-15": 12,
    "2026-09-16": 12,
    "2026-09-17": 8.5,
    "2026-09-18": 20,
    "2026-09-19": 20,
    "2026-09-20": 12,
    "2026-09-21": 8.5,
    "2026-09-22": 8.5,
    "2026-09-23": 8.5,
    "2026-09-24": 8.5,
    "2026-09-25": 20,
    "2026-09-28": 8.5,
    "2026-09-29": 8.5,
    "2026-09-30": 8.5,
}
HOLIDAY = {"2026-09-16"}


def week_start(d: str) -> str:
    dt = date.fromisoformat(d)
    return str(dt - timedelta(days=dt.weekday()))


def main() -> None:
    ot_by_week = {}
    for d, h in DAYS.items():
        dt = date.fromisoformat(d)
        wd = dt.weekday()
        if d in HOLIDAY or wd >= 5:
            ot = h
        else:
            ot = max(0.0, h - 8.0)
        wk = week_start(d)
        ot_by_week[wk] = ot_by_week.get(wk, 0.0) + ot

    print("OT por semana (est.: base 8h seg-sex; sab/dom/festivo = tudo OT)")
    total_ot = exp_d = exp_t = 0.0
    for wk in sorted(ot_by_week):
        ot = ot_by_week[wk]
        total_ot += ot
        d = min(9.0, ot)
        t = max(0.0, ot - 9.0)
        exp_d += d
        exp_t += t
        print(f"  week {wk}: OT={ot:.1f}h -> dobles={d:.1f} triples={t:.1f}")
    print(f"TOTAL OT est. {total_ot:.1f}h | dobles {exp_d:.1f}h | triples {exp_t:.1f}h")
    print("Factorial: dobles=8 triples=94 (OT cat total=102)")
    print()
    for d, h in [("2026-09-13", 8.0), ("2026-09-20", 12.0)]:
        for brk in (0.0, 0.5):
            prim = (h - brk) * 0.25
            mins = round(prim * 60)
            print(f"prima {d} worked={h} break={brk} -> {mins // 60}h {mins % 60}m")


if __name__ == "__main__":
    main()
