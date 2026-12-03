/*
  CDH Investment Bank (company 203284)
  Relatório AVD (Self / Manager) — pronto para colar no SQL editor

  COMO USAR (uma query de cada vez)
  1. Login: dashboard?switchToCompanyId=203284
  2. Analytics → Advanced reports → SQL editor
  3. Cole APENAS o bloco "QUERY ATIVA" abaixo (do WITH até o ORDER BY) e rode

  POR QUE goals_metrics falhou
  No teu sandbox o Legacy Analytics não tem a tabela goals_metrics.
  Goals existem na UI/GraphQL, mas ainda não entram no warehouse SQL.
  Por isso este arquivo roda só AVD. Goals ficam no bloco opcional no fim.

  DESCOBERTA (rode à parte, se quiser procurar Goals):
  SELECT table_schema, table_name
  FROM information_schema.tables
  WHERE lower(table_name) LIKE '%goal%'
     OR lower(table_name) LIKE '%metric%'
  ORDER BY table_name;

  Ou olhe a lista da ESQUERDA do SQL editor e procure "goal".
  Se achar outro nome (ex. goals__metrics), avise — ajustamos o consolidado.

  LIMITES
  - Sem coluna "nota final ponderada"; usamos média das ratings 1–5.
  - AVD sem respostas preenchidas → avg_rating fica NULL (normal em draft).
*/

-- =============================================================================
-- QUERY ATIVA — AVD consolidado (cole daqui até o final do SELECT)
-- =============================================================================
WITH avd_evals AS (
    SELECT
        ev.target_employee_id AS employee_id,
        p.id AS process_id,
        p.name AS avd_process_name,
        p.status AS process_status,
        MAX(CASE
            WHEN lower(ev.evaluation_type) IN ('self', 'auto') THEN ev.status
        END) AS avd_self_status,
        MAX(CASE
            WHEN lower(ev.evaluation_type) IN ('manager', 'managers') THEN ev.status
        END) AS avd_manager_status,
        MAX(CASE
            WHEN lower(ev.evaluation_type) IN ('manager', 'managers') THEN ev.reviewer_full_name
        END) AS avd_manager_name,
        MAX(CASE
            WHEN lower(ev.evaluation_type) IN ('self', 'auto') THEN ev.id
        END) AS self_evaluation_id,
        MAX(CASE
            WHEN lower(ev.evaluation_type) IN ('manager', 'managers') THEN ev.id
        END) AS manager_evaluation_id
    FROM performance_review_evaluations ev
    JOIN performance_review_processes p
      ON p.id = ev.review_process_id
    WHERE ev.target_employee_id IS NOT NULL
    GROUP BY
        ev.target_employee_id,
        p.id,
        p.name,
        p.status
),

avd_primary AS (
    SELECT
        employee_id,
        process_id,
        avd_process_name,
        process_status,
        avd_self_status,
        avd_manager_status,
        avd_manager_name,
        self_evaluation_id,
        manager_evaluation_id
    FROM (
        SELECT
            a.*,
            ROW_NUMBER() OVER (
                PARTITION BY a.employee_id
                ORDER BY a.process_id DESC
            ) AS rn
        FROM avd_evals a
    ) ranked
    WHERE rn = 1
),

rating_answers AS (
    SELECT
        a.evaluation_id,
        TRY_CAST(a.answer AS DOUBLE) AS rating_value
    FROM performance_review_evaluation_answers a
    LEFT JOIN performance_review_questions q
      ON q.uuid = a.question_uuid
    WHERE a.answer IS NOT NULL
      AND (
            lower(COALESCE(q.question_type, '')) LIKE '%rating%'
            OR q.scale IS NOT NULL
            OR TRY_CAST(a.answer AS DOUBLE) BETWEEN 1 AND 5
      )
),

avd_ratings AS (
    SELECT
        ap.employee_id,
        ROUND(AVG(CASE
            WHEN ra.evaluation_id = ap.self_evaluation_id THEN ra.rating_value
        END), 2) AS avd_self_avg_rating,
        ROUND(AVG(CASE
            WHEN ra.evaluation_id = ap.manager_evaluation_id THEN ra.rating_value
        END), 2) AS avd_manager_avg_rating,
        COUNT(CASE
            WHEN ra.evaluation_id = ap.self_evaluation_id AND ra.rating_value IS NOT NULL THEN 1
        END) AS avd_self_rating_count,
        COUNT(CASE
            WHEN ra.evaluation_id = ap.manager_evaluation_id AND ra.rating_value IS NOT NULL THEN 1
        END) AS avd_manager_rating_count
    FROM avd_primary ap
    LEFT JOIN rating_answers ra
      ON ra.evaluation_id IN (ap.self_evaluation_id, ap.manager_evaluation_id)
    GROUP BY ap.employee_id
)

SELECT
    e.id AS employee_id,
    e.full_name AS employee_name,
    e.first_name,
    e.last_name,
    a.avd_process_name,
    a.process_status AS avd_process_status,
    a.avd_self_status,
    a.avd_manager_status,
    a.avd_manager_name,
    r.avd_self_avg_rating,
    r.avd_manager_avg_rating,
    COALESCE(r.avd_self_rating_count, 0) AS avd_self_rating_count,
    COALESCE(r.avd_manager_rating_count, 0) AS avd_manager_rating_count
FROM avd_primary a
JOIN employees e
  ON e.id = a.employee_id
LEFT JOIN avd_ratings r
  ON r.employee_id = a.employee_id
WHERE
    lower(e.last_name) IN ('medi', 'banda', 'phiri', 'chirwa')
    OR a.employee_id IS NOT NULL
ORDER BY
    CASE
        WHEN lower(e.last_name) = 'medi' THEN 0
        WHEN lower(e.last_name) = 'banda' THEN 1
        WHEN lower(e.last_name) = 'phiri' THEN 2
        WHEN lower(e.last_name) = 'chirwa' THEN 3
        ELSE 9
    END,
    e.full_name;

/*
-- =============================================================================
-- OPCIONAL — Goals (só se a descoberta achar a tabela)
-- Troque goals_metrics pelo nome real se for diferente
-- =============================================================================
SELECT
    e.id AS employee_id,
    e.full_name AS employee_name,
    COUNT(m.id) AS goals_count,
    ROUND(AVG(m.progress), 1) AS goals_avg_progress,
    ROUND(SUM(m.quantitative_target_value), 1) AS goals_sum_target_weight
FROM goals_metrics m
JOIN employees e ON e.id = m.assignee_id
WHERE m.assignee_id IS NOT NULL
GROUP BY e.id, e.full_name
ORDER BY e.full_name;
*/
