/*
  MX incidências — SQL AGNÓSTICO (Presto Analytics)
  Tabelas: employees + contracts + company_holidays + shifts
  Horas efectivas: MAX(shifts.worked) por employee×date (NÃO SUM; NÃO soma clock_in/out).
  Jornada: working_hours decodificado ÷ dias válidos em working_week_days
           (sem ÷5 fixo; sem daily_workschedule_hours).
  Flags: worked_missing, working_days_missing — NÃO converter em 0h / seg–sex / jornada 8.
  LIMITAÇÃO contrato: current_contract=true → jornada histórica as-of work_date NÃO garantida.
  LIMITAÇÃO feriados: DISTINCT date global; calendário MX por location ainda por fechar.
  NÃO está fechado para uso definitivo em folha (dobles/triples/prima/festivo por validar).
  Filtros: {{Date_init}} / {{Date_end}}
  Teto dobles/semana: 9.0
  Regenere:
    python scripts/clients/motorola/motorola_mx_incidencias_report.py \
      --date-init 2026-09-10 --date-end 2026-09-25 --export-sql
*/

/* TOTAIS POR COLABORADOR — 1 linha por pessoa com batida no período */
WITH params AS (
    SELECT
        try_cast(substr(trim('{{Date_init}}'), 1, 10) AS date) AS date_init,
        try_cast(substr(trim('{{Date_end}}'), 1, 10) AS date) AS date_end,
        date_add(
            'day',
            -6,
            try_cast(substr(trim('{{Date_init}}'), 1, 10) AS date)
        ) AS lookback_start,
        CAST(9.0 AS DOUBLE) AS max_dobles_semana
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
)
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
