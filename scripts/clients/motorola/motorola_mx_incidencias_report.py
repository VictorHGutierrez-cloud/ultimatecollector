#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Motorola / MX — relatório de incidências (dobles/triples/prima/festivo) via API.

Fonte de verdade (não hardcode de jornada/feriado/cast):
  - employees/employees
  - contracts/contract_versions  → working_hours, working_week_days, bank_holiday_treatment
  - work_schedule/schedules + day_configurations → dias e duração de escala
  - holidays/company_holidays   → feriados por location_id
  - attendance/shifts           → batidas (minutes / clock_in-out)

Uso (raiz do repo):
  python scripts/clients/motorola/motorola_mx_incidencias_report.py \\
    --date-init 2026-09-10 --date-end 2026-09-25

  # só o cast MX (company_identifier dos exemplos)
  python ... --only-codes 13020981,13022755,13024765,13019424,13004783,13030723,13021892,13028172

  # exporta SQL AGNÓSTICO (lê employees/contracts/holidays/shifts do warehouse)
  python ... --date-init 2026-09-10 --date-end 2026-09-25 --export-sql

  # --only-codes filtra SÓ o relatório API (CSV/JSON). Nunca entra no SQL.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from ultimate_collector.core.api_client import APIClient
from ultimate_collector.core.client_config import activate_client
from ultimate_collector.core.config import Config

CLIENT_ID = "motorola"
RUN_LOG = ROOT / "clients" / CLIENT_ID / "run_log"
SQL_OUT_DAILY = RUN_LOG / "sql_incidencias_mexico_quincena.sql"
SQL_OUT_TOTALS = RUN_LOG / "sql_incidencias_mexico_totais.sql"

WEEKDAY_MAP = {
    "monday": 0,
    "tuesday": 1,
    "wednesday": 2,
    "thursday": 3,
    "friday": 4,
    "saturday": 5,
    "sunday": 6,
}


class Api:
    def __init__(self) -> None:
        self.config = Config()
        self.client = APIClient()
        self.prefix = f"api/{self.config.API_VERSION}/resources"

    def _url(self, path: str) -> str:
        return self.client._build_url(f"{self.prefix}/{path.lstrip('/')}")

    def get_all(self, path: str, params: Optional[Dict] = None, page_limit: int = 100) -> List[Dict]:
        out: List[Dict] = []
        cursor = None
        base = dict(params or {})
        while True:
            p = dict(base)
            p["limit"] = page_limit
            if cursor:
                p["after"] = cursor
            r = self.client.session.get(
                self._url(path),
                headers=self.client._get_headers(),
                params=p,
                timeout=self.config.REQUEST_TIMEOUT,
            )
            if r.status_code != 200:
                raise RuntimeError(f"GET {path} -> {r.status_code} {r.text[:400]}")
            body = r.json() if r.content else {}
            data = body.get("data") or []
            out.extend(data)
            meta = body.get("meta") or {}
            nxt = meta.get("end_cursor")
            if not meta.get("has_next_page") or not nxt or nxt == cursor:
                break
            cursor = nxt
            if len(out) > 200000:
                break
        return out


def parse_hm(s: str) -> Tuple[int, int]:
    parts = str(s).split(":")
    return int(parts[0]), int(parts[1])


def hours_from_shift(s: Dict[str, Any]) -> float:
    """Prefer API minutes; fallback clock_in/out with overnight support."""
    mins = s.get("minutes")
    if mins is not None:
        try:
            return float(mins) / 60.0
        except Exception:
            pass
    cin, cout = s.get("clock_in"), s.get("clock_out")
    d = s.get("date") or s.get("reference_date")
    if not cin or not cout or not d:
        return 0.0
    if "T" in str(cin):
        a = datetime.fromisoformat(str(cin).replace("Z", "+00:00"))
        b = datetime.fromisoformat(str(cout).replace("Z", "+00:00"))
        return max(0.0, (b - a).total_seconds() / 3600.0)
    ah, am = parse_hm(cin)
    bh, bm = parse_hm(cout)
    a = datetime.fromisoformat(f"{d}T00:00:00") + timedelta(hours=ah, minutes=am)
    b = datetime.fromisoformat(f"{d}T00:00:00") + timedelta(hours=bh, minutes=bm)
    if b <= a:
        b += timedelta(days=1)  # overnight
    return (b - a).total_seconds() / 3600.0


def decode_working_hours(raw: Any, freq: Optional[str]) -> Optional[float]:
    """Factorial often stores hours*100 (4000 = 40.00h)."""
    if raw is None:
        return None
    try:
        v = float(raw)
    except Exception:
        return None
    if v > 200:  # almost certainly hundredths
        v = v / 100.0
    return v


def latest_contract(versions: List[Dict], employee_id: str, on: date) -> Optional[Dict]:
    mine = [v for v in versions if str(v.get("employee_id")) == str(employee_id)]
    if not mine:
        return None
    eligible = []
    for v in mine:
        eff = v.get("effective_on") or v.get("starts_on")
        if not eff:
            continue
        try:
            ed = date.fromisoformat(str(eff)[:10])
        except Exception:
            continue
        ends = v.get("ends_on")
        end_d = date.fromisoformat(str(ends)[:10]) if ends else None
        if ed <= on and (end_d is None or end_d >= on):
            eligible.append((ed, v))
    if not eligible:
        # fallback: most recent by effective_on
        mine_sorted = sorted(mine, key=lambda x: str(x.get("effective_on") or ""), reverse=True)
        return mine_sorted[0]
    eligible.sort(key=lambda x: x[0], reverse=True)
    return eligible[0][1]


def build_schedule_index(schedules: List[Dict], day_cfgs: List[Dict]) -> Dict[str, Dict[str, Any]]:
    """employee_id -> {workdays:set[int], day_hours: {weekday_int: hours}}"""
    period_days: Dict[str, Dict[int, float]] = defaultdict(dict)
    for dc in day_cfgs:
        pid = str(dc.get("overlap_period_id"))
        wd = WEEKDAY_MAP.get(str(dc.get("weekday") or "").lower())
        if wd is None:
            continue
        dur = float(dc.get("duration_in_seconds") or 0) / 3600.0
        period_days[pid][wd] = dur

    emp_idx: Dict[str, Dict[str, Any]] = {}
    for sch in schedules:
        periods = sch.get("periods") or []
        # pick default / first period
        period = None
        for p in periods:
            if p.get("default"):
                period = p
                break
        if period is None and periods:
            period = periods[0]
        if not period:
            continue
        pid = str(period.get("id"))
        days = period_days.get(pid) or {}
        for eid in sch.get("employee_ids") or []:
            emp_idx[str(eid)] = {
                "schedule_id": sch.get("id"),
                "schedule_name": sch.get("name"),
                "workdays": set(days.keys()),
                "day_hours": dict(days),
            }
    return emp_idx


def expected_daily_hours(contract: Optional[Dict], schedule: Optional[Dict], weekday: int) -> float:
    """Jornada esperada naquele dia (0 se não é dia de trabalho)."""
    workdays: Set[int] = set()
    daily_from_contract: Optional[float] = None

    if contract:
        days_raw = str(contract.get("working_week_days") or "")
        for part in days_raw.split(","):
            w = WEEKDAY_MAP.get(part.strip().lower())
            if w is not None:
                workdays.add(w)
        wh = decode_working_hours(contract.get("working_hours"), contract.get("working_hours_frequency"))
        freq = (contract.get("working_hours_frequency") or "week").lower()
        if wh is not None and workdays:
            if freq.startswith("week"):
                daily_from_contract = wh / len(workdays)
            elif freq.startswith("day"):
                daily_from_contract = wh
            else:
                daily_from_contract = wh / max(len(workdays), 1)

    if schedule:
        if not workdays:
            workdays = set(schedule.get("workdays") or [])
        sch_hours = (schedule.get("day_hours") or {}).get(weekday)
    else:
        sch_hours = None

    if weekday not in workdays:
        # not a contracted/scheduled workday
        return 0.0

    # Prefer contract daily hours (legal agreement). Schedule wall-clock may include unpaid lunch.
    if daily_from_contract is not None:
        return float(daily_from_contract)
    if sch_hours is not None:
        return float(sch_hours)
    return 8.0  # last-resort only when API returned nothing useful


def week_start(d: date) -> date:
    return d - timedelta(days=d.weekday())  # Monday


def daterange(a: date, b: date) -> Iterable[date]:
    cur = a
    while cur <= b:
        yield cur
        cur += timedelta(days=1)


def compute_report(
    employees: List[Dict],
    contracts: List[Dict],
    schedules_idx: Dict[str, Dict],
    holidays_by_loc: Dict[str, Set[date]],
    shifts: List[Dict],
    date_init: date,
    date_end: date,
    max_dobles_semana: float,
    only_codes: Optional[Set[str]] = None,
) -> Tuple[List[Dict], List[Dict]]:
    lookback = date_init - timedelta(days=6)

    # filter employees
    emps = []
    for e in employees:
        if not e.get("active", True):
            continue
        code = str(e.get("company_identifier") or "")
        if only_codes and code not in only_codes:
            continue
        emps.append(e)
    emp_by_id = {str(e["id"]): e for e in emps}

    # aggregate shift hours by employee/date
    hours: Dict[Tuple[str, str], float] = defaultdict(float)
    for s in shifts:
        eid = str(s.get("employee_id"))
        if eid not in emp_by_id:
            continue
        d = s.get("date") or s.get("reference_date")
        if not d:
            continue
        try:
            dd = date.fromisoformat(str(d)[:10])
        except Exception:
            continue
        if dd < lookback or dd > date_end:
            continue
        if s.get("workable") is False:
            continue
        hours[(eid, dd.isoformat())] += hours_from_shift(s)

    daily_rows: List[Dict] = []
    # per employee: build day classification then weekly split
    for eid, emp in emp_by_id.items():
        contract = latest_contract(contracts, eid, date_init)
        schedule = schedules_idx.get(eid)
        loc = str(emp.get("location_id") or "")
        hols = holidays_by_loc.get(loc, set())
        bh_treatment = (contract or {}).get("bank_holiday_treatment") or "non_workable"

        day_ot: List[Dict] = []
        for d in daterange(lookback, date_end):
            key = d.isoformat()
            worked = float(hours.get((eid, key), 0.0))
            expected = expected_daily_hours(contract, schedule, d.weekday())
            is_holiday = d in hols
            is_sunday = d.weekday() == 6
            prima = 1 if is_sunday and worked > 0 else 0

            festivo_h = 0.0
            ot = 0.0
            if is_holiday and bh_treatment != "workable":
                festivo_h = worked  # all holiday hours → festivo laborado
                ot = 0.0
            elif expected <= 0:
                # rest day (weekend / off): all worked hours are OT
                ot = worked
            else:
                ot = max(0.0, worked - expected)

            day_ot.append(
                {
                    "employee_id": eid,
                    "date": d,
                    "worked": worked,
                    "expected": expected,
                    "ot": ot,
                    "festivo": festivo_h,
                    "prima": prima,
                    "is_holiday": is_holiday,
                    "week": week_start(d),
                    "company_id": emp.get("company_id"),
                    "location_id": loc,
                    "employee_code": emp.get("company_identifier"),
                    "full_name": emp.get("full_name"),
                    "legal_entity_id": emp.get("legal_entity_id"),
                    "jornada_source": "contract"
                    if contract and decode_working_hours(contract.get("working_hours"), contract.get("working_hours_frequency"))
                    else ("schedule" if schedule else "fallback"),
                    "contract_working_hours": (contract or {}).get("working_hours"),
                    "contract_working_week_days": (contract or {}).get("working_week_days"),
                    "schedule_name": (schedule or {}).get("schedule_name"),
                }
            )

        # weekly cumulative split
        acum: Dict[date, float] = {}
        for row in day_ot:
            wk = row["week"]
            before = acum.get(wk, 0.0)
            after = before + row["ot"]
            dobles = max(0.0, min(max_dobles_semana, after) - min(max_dobles_semana, before))
            triples = row["ot"] - dobles
            acum[wk] = after
            row["dobles"] = dobles
            row["triples"] = triples
            row["ot_acum_week"] = after

            if date_init <= row["date"] <= date_end:
                daily_rows.append(row)

    # employee summary in period
    by_emp: Dict[str, List[Dict]] = defaultdict(list)
    for r in daily_rows:
        by_emp[r["employee_id"]].append(r)

    summaries = []
    for eid, rows in by_emp.items():
        emp = emp_by_id[eid]
        summaries.append(
            {
                "company_id": emp.get("company_id"),
                "legal_entity_id": emp.get("legal_entity_id"),
                "location_id": emp.get("location_id"),
                "employee_id": eid,
                "employee_code": emp.get("company_identifier"),
                "full_name": emp.get("full_name"),
                "jornada_diaria_ref": next((r["expected"] for r in rows if r["expected"] > 0), 0.0),
                "jornada_source": rows[0].get("jornada_source") if rows else None,
                "schedule_name": rows[0].get("schedule_name") if rows else None,
                "working_week_days": rows[0].get("contract_working_week_days")
                or "monday,tuesday,wednesday,thursday,friday",
                "total_worked": round(sum(r["worked"] for r in rows), 4),
                "total_horas_extras": round(sum(r["ot"] for r in rows), 4),
                "horas_extras_dobles_2x": round(sum(r["dobles"] for r in rows), 4),
                "horas_extras_triples_3x": round(sum(r["triples"] for r in rows), 4),
                "dias_horas_dobles": sum(1 for r in rows if r["dobles"] > 0),
                "dias_horas_triples": sum(1 for r in rows if r["triples"] > 0),
                "semanas_con_dobles": len({r["week"] for r in rows if r["dobles"] > 0}),
                "dias_prima_dominical_25": sum(r["prima"] for r in rows),
                "horas_festivo_laborado": round(sum(r["festivo"] for r in rows), 4),
            }
        )
    summaries.sort(key=lambda x: (str(x.get("employee_code") or ""), str(x.get("full_name") or "")))
    return summaries, daily_rows


def _sql_shared_ctes(max_dobles: float) -> str:
    """
    SQL AGNÓSTICO — Presto Analytics:
      employees / contracts (current_contract) / company_holidays / shifts.worked
    Horas efectivas: MAX(worked) por employee×date (não SUM; não soma de clocks).
    Jornada: working_hours decodificado ÷ nº dias válidos em working_week_days.
    Flags: worked_missing, working_days_missing (sem fallback silencioso).
    LIMITAÇÃO: current_contract=true → jornada histórica as-of work_date NÃO garantida.
    LIMITAÇÃO: feriados ainda por DISTINCT date (calendário MX / location por fechar).
    """
    return f"""WITH params AS (
    SELECT
        try_cast(substr(trim('{{{{Date_init}}}}'), 1, 10) AS date) AS date_init,
        try_cast(substr(trim('{{{{Date_end}}}}'), 1, 10) AS date) AS date_end,
        date_add(
            'day',
            -6,
            try_cast(substr(trim('{{{{Date_init}}}}'), 1, 10) AS date)
        ) AS lookback_start,
        CAST({max_dobles} AS DOUBLE) AS max_dobles_semana
),

employees_base AS (
    SELECT
        CAST(e.id AS BIGINT) AS employee_id,
        CAST(e.legal_entity_id AS BIGINT) AS legal_entity_id,
        CAST(e.company_identifier AS VARCHAR) AS employee_code,
        CAST(e.full_name AS VARCHAR) AS full_name
    FROM employees e
    WHERE e.status = 'active'
),

-- LIMITAÇÃO: current_contract = true (contrato atual). NÃO é o contrato vigente em work_date.
contracts_current AS (
    SELECT
        CAST(c.employee_id AS BIGINT) AS employee_id,
        NULLIF(trim(CAST(c.working_week_days AS VARCHAR)), '') AS working_week_days_raw,
        CASE
            WHEN CAST(c.working_hours AS DOUBLE) IS NULL THEN NULL
            WHEN CAST(c.working_hours AS DOUBLE) > 200
                THEN CAST(c.working_hours AS DOUBLE) / 100.0
            ELSE CAST(c.working_hours AS DOUBLE)
        END AS working_hours_decoded,
        lower(CAST(COALESCE(c.working_hours_frequency, 'week') AS VARCHAR)) AS working_hours_frequency
    FROM contracts c
    WHERE c.current_contract = true
),

contracts_enriched AS (
    SELECT
        employee_id,
        working_week_days_raw AS working_week_days,
        working_hours_decoded,
        working_hours_frequency,
        filter(
            split(lower(COALESCE(working_week_days_raw, '')), ','),
            x -> trim(x) IN (
                'monday', 'tuesday', 'wednesday', 'thursday',
                'friday', 'saturday', 'sunday'
            )
        ) AS working_days_list
    FROM contracts_current
),

contracts_policy AS (
    SELECT
        employee_id,
        working_week_days,
        working_hours_decoded,
        working_hours_frequency,
        working_days_list,
        CAST(cardinality(working_days_list) AS INTEGER) AS working_days_count,
        CASE
            WHEN working_week_days IS NULL
              OR cardinality(working_days_list) = 0
            THEN 1
            ELSE 0
        END AS working_days_missing,
        CASE
            WHEN working_week_days IS NULL
              OR cardinality(working_days_list) = 0
              OR working_hours_decoded IS NULL
            THEN CAST(NULL AS DOUBLE)
            WHEN working_hours_frequency LIKE 'day%'
            THEN working_hours_decoded
            ELSE working_hours_decoded
                / CAST(cardinality(working_days_list) AS DOUBLE)
        END AS jornada_diaria
    FROM contracts_enriched
),

employee_policy AS (
    SELECT
        e.employee_id,
        e.legal_entity_id,
        e.employee_code,
        e.full_name,
        c.working_week_days,
        c.jornada_diaria,
        COALESCE(c.working_days_missing, 1) AS working_days_missing
    FROM employees_base e
    LEFT JOIN contracts_policy c ON c.employee_id = e.employee_id
),

-- LIMITAÇÃO: DISTINCT date global — não filtra por location/calendário MX.
holidays_wh AS (
    SELECT DISTINCT CAST(h.date AS DATE) AS festivo_on
    FROM company_holidays h
    CROSS JOIN params p
    WHERE CAST(h.date AS DATE) BETWEEN p.lookback_start AND p.date_end
),

shifts_raw AS (
    SELECT
        CAST(s.employee_id AS BIGINT) AS employee_id,
        CAST(s.date AS DATE) AS date,
        CAST(s.worked AS DOUBLE) AS worked
    FROM shifts s
    CROSS JOIN params p
    WHERE s.date BETWEEN p.lookback_start AND p.date_end
      AND CAST(s.employee_id AS BIGINT) IN (SELECT employee_id FROM employee_policy)
),

-- Probe validado: SUM(worked)=MAX(worked) → total diário num segmento; NÃO usar SUM.
daily_hours AS (
    SELECT
        employee_id,
        date,
        MAX(worked) AS horas_dia,
        CASE WHEN MAX(worked) IS NULL THEN 1 ELSE 0 END AS worked_missing
    FROM shifts_raw
    GROUP BY employee_id, date
),

daily_classified AS (
    SELECT
        d.employee_id,
        d.date,
        d.horas_dia,
        d.worked_missing,
        pol.working_days_missing,
        pol.legal_entity_id,
        pol.employee_code,
        pol.full_name,
        pol.jornada_diaria,
        pol.working_week_days,
        date_trunc('week', d.date) AS week_start,
        day_of_week(d.date) AS dow,
        CASE WHEN h.festivo_on IS NOT NULL THEN 1 ELSE 0 END AS is_festivo,
        CASE
            WHEN d.worked_missing = 1 THEN CAST(NULL AS INTEGER)
            WHEN day_of_week(d.date) = 7 AND d.horas_dia > 0 THEN 1
            ELSE 0
        END AS is_prima_domingo,
        CASE
            WHEN d.worked_missing = 1 THEN CAST(NULL AS DOUBLE)
            WHEN h.festivo_on IS NOT NULL THEN d.horas_dia
            ELSE 0.0
        END AS horas_festivo,
        -- OT pendente se faltam horas efectivas, dias contratuais ou jornada
        CASE
            WHEN d.worked_missing = 1 THEN CAST(NULL AS DOUBLE)
            WHEN pol.working_days_missing = 1 THEN CAST(NULL AS DOUBLE)
            WHEN pol.jornada_diaria IS NULL THEN CAST(NULL AS DOUBLE)
            WHEN h.festivo_on IS NOT NULL THEN 0.0
            WHEN strpos(
                ',' || lower(COALESCE(pol.working_week_days, '')) || ',',
                ',' || CASE day_of_week(d.date)
                    WHEN 1 THEN 'monday'
                    WHEN 2 THEN 'tuesday'
                    WHEN 3 THEN 'wednesday'
                    WHEN 4 THEN 'thursday'
                    WHEN 5 THEN 'friday'
                    WHEN 6 THEN 'saturday'
                    WHEN 7 THEN 'sunday'
                END || ','
            ) = 0 THEN d.horas_dia
            ELSE GREATEST(0.0, d.horas_dia - pol.jornada_diaria)
        END AS ot_hours_day
    FROM daily_hours d
    JOIN employee_policy pol ON pol.employee_id = d.employee_id
    LEFT JOIN holidays_wh h ON h.festivo_on = d.date
),

weekly_accum AS (
    SELECT
        c.*,
        SUM(c.ot_hours_day) OVER (
            PARTITION BY c.employee_id, c.week_start
            ORDER BY c.date
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS ot_acum_semana,
        SUM(c.ot_hours_day) OVER (
            PARTITION BY c.employee_id, c.week_start
            ORDER BY c.date
            ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
        ) AS ot_acum_antes
    FROM daily_classified c
),

daily_split AS (
    SELECT
        w.*,
        p.date_init,
        p.date_end,
        CASE
            WHEN w.ot_hours_day IS NULL THEN CAST(NULL AS DOUBLE)
            ELSE GREATEST(
                0.0,
                LEAST(p.max_dobles_semana, COALESCE(w.ot_acum_semana, 0.0))
                - LEAST(p.max_dobles_semana, COALESCE(w.ot_acum_antes, 0.0))
            )
        END AS dobles_dia,
        CASE
            WHEN w.ot_hours_day IS NULL THEN CAST(NULL AS DOUBLE)
            ELSE w.ot_hours_day - GREATEST(
                0.0,
                LEAST(p.max_dobles_semana, COALESCE(w.ot_acum_semana, 0.0))
                - LEAST(p.max_dobles_semana, COALESCE(w.ot_acum_antes, 0.0))
            )
        END AS triples_dia
    FROM weekly_accum w
    CROSS JOIN params p
)"""


def export_sql_agnostic(max_dobles: float) -> Tuple[str, str]:
    """Returns (sql_diario, sql_totais) — warehouse agnóstico com flags de validação."""
    shared = _sql_shared_ctes(max_dobles)
    header = f"""/*
  MX incidências — SQL AGNÓSTICO (Presto Analytics)
  Tabelas: employees + contracts + company_holidays + shifts
  Horas efectivas: MAX(shifts.worked) por employee×date (NÃO SUM; NÃO soma clock_in/out).
  Jornada: working_hours decodificado ÷ dias válidos em working_week_days
           (sem ÷5 fixo; sem daily_workschedule_hours).
  Flags: worked_missing, working_days_missing — NÃO converter em 0h / seg–sex / jornada 8.
  LIMITAÇÃO contrato: current_contract=true → jornada histórica as-of work_date NÃO garantida.
  LIMITAÇÃO feriados: DISTINCT date global; calendário MX por location ainda por fechar.
  NÃO está fechado para uso definitivo em folha (dobles/triples/prima/festivo por validar).
  Filtros: {{{{Date_init}}}} / {{{{Date_end}}}}
  Teto dobles/semana: {max_dobles}
  Regenere:
    python scripts/clients/motorola/motorola_mx_incidencias_report.py \\
      --date-init 2026-09-10 --date-end 2026-09-25 --export-sql
*/

"""
    sql_diario = (
        header
        + "/* DETALHE DIÁRIO — 1 linha por colaborador × dia */\n"
        + shared
        + """
SELECT
    legal_entity_id,
    employee_code,
    full_name,
    CAST(employee_id AS VARCHAR) AS employee_id,
    date AS work_date,
    jornada_diaria AS jornada_diaria_ref,
    horas_dia AS horas_trabalhadas,
    worked_missing,
    working_days_missing,
    ot_hours_day AS horas_extras,
    dobles_dia AS horas_dobles_2x,
    triples_dia AS horas_triples_3x,
    is_prima_domingo AS prima_dominical_dia,
    horas_festivo AS horas_festivo_laborado,
    CAST(week_start AS DATE) AS semana_inicio
FROM daily_split
WHERE date BETWEEN date_init AND date_end
ORDER BY employee_code, full_name, date
"""
    )
    sql_totais = (
        header
        + "/* TOTAIS POR COLABORADOR — 1 linha por pessoa com batida no período */\n"
        + shared
        + """
SELECT
    legal_entity_id,
    employee_code,
    full_name,
    CAST(employee_id AS VARCHAR) AS employee_id,
    MAX(jornada_diaria) AS jornada_diaria_ref,
    SUM(horas_dia) AS total_horas_trabalhadas,
    SUM(worked_missing) AS dias_worked_missing,
    MAX(working_days_missing) AS working_days_missing,
    SUM(ot_hours_day) AS total_horas_extras,
    SUM(dobles_dia) AS horas_extras_dobles_2x,
    SUM(CASE WHEN dobles_dia > 0 THEN 1 ELSE 0 END) AS dias_horas_dobles,
    COUNT(DISTINCT CASE WHEN dobles_dia > 0 THEN week_start END) AS semanas_con_dobles,
    SUM(triples_dia) AS horas_extras_triples_3x,
    SUM(CASE WHEN triples_dia > 0 THEN 1 ELSE 0 END) AS dias_horas_triples,
    SUM(is_prima_domingo) AS dias_prima_dominical_25,
    SUM(horas_festivo) AS horas_festivo_laborado
FROM daily_split
WHERE date BETWEEN date_init AND date_end
GROUP BY legal_entity_id, employee_code, full_name, employee_id
ORDER BY employee_code, full_name
"""
    )
    return sql_diario, sql_totais


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--date-init", required=True, help="YYYY-MM-DD")
    parser.add_argument("--date-end", required=True, help="YYYY-MM-DD")
    parser.add_argument("--max-dobles-semana", type=float, default=None, help="Override teto dobles/semana")
    parser.add_argument("--only-codes", default="", help="CSV de company_identifier (opcional)")
    parser.add_argument("--company-id", default="", help="Filtrar company_id (opcional)")
    parser.add_argument("--extra-holidays", default="", help="CSV YYYY-MM-DD extras (além da API)")
    parser.add_argument("--policy-json", default="", help="Path mx_policy.json (default clients/{id}/mx_policy.json)")
    parser.add_argument("--export-sql", action="store_true", help="Regenera SQL Analytics dinâmico")
    parser.add_argument("--client", default=CLIENT_ID)
    args = parser.parse_args()

    date_init = date.fromisoformat(args.date_init)
    date_end = date.fromisoformat(args.date_end)
    only_codes = {c.strip() for c in args.only_codes.split(",") if c.strip()} or None

    policy_path = Path(args.policy_json) if args.policy_json else (
        ROOT / "clients" / args.client / "mx_policy.json"
    )
    file_policy: Dict[str, Any] = {}
    if policy_path.exists():
        file_policy = json.loads(policy_path.read_text(encoding="utf-8"))
        print(f"Policy file: {policy_path}")

    max_dobles = (
        args.max_dobles_semana
        if args.max_dobles_semana is not None
        else float(file_policy.get("max_dobles_semana") or 9.0)
    )
    extra_holidays: Set[date] = set()
    for item in file_policy.get("extra_holidays") or []:
        if isinstance(item, dict) and item.get("date"):
            extra_holidays.add(date.fromisoformat(str(item["date"])[:10]))
        elif isinstance(item, str):
            extra_holidays.add(date.fromisoformat(item[:10]))
    for part in args.extra_holidays.split(","):
        part = part.strip()
        if part:
            extra_holidays.add(date.fromisoformat(part[:10]))

    activate_client(args.client)
    api = Api()

    print("API: employees…")
    employees = api.get_all("employees/employees")
    if args.company_id:
        employees = [e for e in employees if str(e.get("company_id")) == str(args.company_id)]

    print("API: contract_versions…")
    contracts = api.get_all("contracts/contract_versions")

    print("API: work_schedule/schedules + day_configurations…")
    schedules = api.get_all(
        "work_schedule/schedules",
        {"with_periods": "true", "with_employee_ids": "true"},
    )
    day_cfgs = api.get_all("work_schedule/day_configurations")
    schedules_idx = build_schedule_index(schedules, day_cfgs)

    print("API: holidays/company_holidays…")
    holidays = api.get_all("holidays/company_holidays")
    holidays_by_loc: Dict[str, Set[date]] = defaultdict(set)
    all_hol_dates: List[date] = []
    for h in holidays:
        try:
            hd = date.fromisoformat(str(h.get("date"))[:10])
        except Exception:
            continue
        # keep holidays that can affect lookback..end
        if hd < date_init - timedelta(days=6) or hd > date_end:
            continue
        loc = str(h.get("location_id") or "")
        holidays_by_loc[loc].add(hd)
        all_hol_dates.append(hd)

    # Extra holidays (policy file / CLI) apply to ALL locations in scope
    if extra_holidays:
        locs = {str(e.get("location_id") or "") for e in employees if e.get("location_id")}
        for hd in extra_holidays:
            if hd < date_init - timedelta(days=6) or hd > date_end:
                continue
            for loc in locs:
                holidays_by_loc[loc].add(hd)
            all_hol_dates.append(hd)
        print(f"Extra holidays merged: {sorted(extra_holidays)}")

    print("API: attendance/shifts…")
    # Pull shifts broadly then filter in compute (API filter by date varies)
    shifts = api.get_all("attendance/shifts", page_limit=100)
    # If too many, still ok — compute filters by date

    print("Computing…")
    summaries, daily_rows = compute_report(
        employees=employees,
        contracts=contracts,
        schedules_idx=schedules_idx,
        holidays_by_loc=holidays_by_loc,
        shifts=shifts,
        date_init=date_init,
        date_end=date_end,
        max_dobles_semana=max_dobles,
        only_codes=only_codes,
    )

    RUN_LOG.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "date_init": date_init.isoformat(),
        "date_end": date_end.isoformat(),
        "max_dobles_semana": max_dobles,
        "extra_holidays": [d.isoformat() for d in sorted(extra_holidays)],
        "policy_file": str(policy_path) if policy_path.exists() else None,
        "only_codes": sorted(only_codes) if only_codes else None,
        "sources": {
            "employees": len(employees),
            "contracts": len(contracts),
            "schedules": len(schedules),
            "day_configurations": len(day_cfgs),
            "holidays_in_window": len(set(all_hol_dates)),
            "shifts": len(shifts),
        },
        "summaries": summaries,
        "daily_count": len(daily_rows),
    }
    out_json = RUN_LOG / f"mx_incidencias_{stamp}.json"
    latest = RUN_LOG / "mx_incidencias_latest.json"
    out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    latest.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    out_csv = RUN_LOG / f"mx_incidencias_summary_{stamp}.csv"
    if summaries:
        with out_csv.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(summaries[0].keys()))
            w.writeheader()
            w.writerows(summaries)

    print(f"Employees in report: {len(summaries)}")
    print(f"Daily rows: {len(daily_rows)}")
    print(f"JSON: {out_json}")
    print(f"CSV:  {out_csv}")
    for s in summaries[:20]:
        print(
            f"  {s.get('employee_code')} | {s.get('full_name')} | "
            f"jornada={s.get('jornada_diaria_ref')}({s.get('jornada_source')}) | "
            f"OT={s.get('total_horas_extras')} dobles={s.get('horas_extras_dobles_2x')} "
            f"triples={s.get('horas_extras_triples_3x')} prima={s.get('dias_prima_dominical_25')} "
            f"festivo={s.get('horas_festivo_laborado')}"
        )
    if len(summaries) > 20:
        print(f"  … +{len(summaries) - 20} more")

    if args.export_sql:
        # SQL agnóstico: warehouse only. --only-codes NÃO entra no SQL.
        sql_diario, sql_totais = export_sql_agnostic(max_dobles=max_dobles)
        SQL_OUT_DAILY.write_text(sql_diario, encoding="utf-8")
        SQL_OUT_TOTALS.write_text(sql_totais, encoding="utf-8")
        print(f"SQL diário (agnóstico):  {SQL_OUT_DAILY}")
        print(f"SQL totais (agnóstico):  {SQL_OUT_TOTALS}")
        if only_codes:
            print("Nota: --only-codes afetou só o CSV/JSON da API, não o SQL.")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
