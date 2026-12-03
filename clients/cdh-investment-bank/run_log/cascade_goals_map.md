# CDH Cascading Goals Map — create in Factorial UI

Company UI (Goals live): **203284** · Year: **2026-01-01 → 2026-12-31**  
Leaves: **Percentage** + **Quarterly** · Parents: company/team/employee audience  
Cascade order: **Whole company → Team → Employees**

**Status:** 19 goals on **203284** (`seed_goals_session_latest.json`, `verify_goals_203284.json`).  
Open: [dashboard?switchToCompanyId=203284](https://app.eu2.demo.factorial.dev/dashboard?switchToCompanyId=203284) → **Performance → Goals**.

## 1) Whole company parents (Based on sub-goals)

Create these first. **Assign to = Whole company**. Measure = **Based on sub-goals**.

| # | Key | Goal name |
|---|-----|-----------|
| 1 | bank_financial | `[Bank / Financial] Sustain effective financial performance 2026` |
| 2 | bank_deposits | `[Bank / Financial] Grow deposits 2026` |
| 3 | bank_stakeholder | `[Bank / Customer] Stakeholder satisfaction 2026` |
| 4 | bank_ops | `[Bank / Internal] Operational excellence, compliance and risk 2026` |
| 5 | bank_culture | `[Bank / Learning] High-performance culture and values 2026` |

## 2) Team HCD parents (Based on sub-goals)

Open the bank parent → **Add sub-goal**. **Assign to = Team** → **CDH Human Capital Development**.

| # | Key | Goal name | Parent |
|---|-----|-----------|--------|
| 6 | hcd_stakeholder | `[HCD / Customer] HCD stakeholder satisfaction at 90%` | bank_stakeholder |
| 7 | hcd_retention | `[HCD / Internal] Staff retention at 90%` | bank_ops |
| 8 | hcd_welfare | `[HCD / Learning] Staff welfare programme` | bank_culture |
| 9 | hcd_cascade_bsc | `[HCD / Learning] Cascade BSC scorecards across business units` | bank_culture |

## 3) Employee leaves — Percentage + Quarterly targets

**Assign to = Employees**. Measure = **Percentage**. Frequency = **Quarterly**.

### Nqabile Medi (star — from Excel)

| Key | Goal name | Parent | Q1 | Q2 | Q3 | Q4 |
|-----|-----------|--------|----|----|----|-----|
| nqabile_cost | `[Individual / Financial] Reduce admin cost by 10%` | bank_financial | 10 | 10 | 10 | 10 |
| nqabile_facilities | `[Individual / Customer] Facilities milestones (LBC / CCBC / CDH House)` | hcd_stakeholder | 25 | 50 | 75 | 100 |
| nqabile_compliance | `[Individual / Internal] Regulatory, insurance and audit readiness 100%` | bank_ops | 100 | 100 | 100 | 100 |
| nqabile_suppliers | `[Individual / Internal] Supplier prequalification list renewal` | bank_ops | 25 | 50 | 75 | 100 |
| nqabile_appraisals | `[Individual / Learning] Appraisals on time (self + reportees) 100%` | hcd_welfare | 100 | 100 | 100 | 100 |
| nqabile_leadership | `[Individual / Learning] Leadership training and job evaluation support` | hcd_cascade_bsc | 0 | 50 | 100 | 100 |

### Kondwani Chirwa (Finance)

| Key | Goal name | Parent | Q1 | Q2 | Q3 | Q4 |
|-----|-----------|--------|----|----|----|-----|
| kondwani_deposits | `[Individual / Financial] Deposit and NPAT contribution (Finance)` | bank_deposits | 20 | 45 | 70 | 100 |

### Yamikani Phiri (under Nqabile / HCD)

Open Nqabile’s goal → **Add sub-goal** (or Add parent from Yamikani’s goal).

| Key | Goal name | Parent | Q1 | Q2 | Q3 | Q4 |
|-----|-----------|--------|----|----|----|-----|
| yamikani_welfare | `[Individual / Learning] Deliver staff welfare activities` | nqabile_appraisals | 100 | 100 | 100 | 100 |
| yamikani_appraisal_admin | `[Individual / Learning] Appraisal admin support 100%` | nqabile_appraisals | 100 | 100 | 100 | 100 |
| yamikani_compliance | `[Individual / Internal] Compliance checklist support 100%` | nqabile_compliance | 100 | 100 | 100 | 100 |

## 4) Demo walk (open on screen)

1. Open `[Bank / Customer] Stakeholder satisfaction 2026`  
2. Sub-goals → `[HCD / Customer] HCD stakeholder satisfaction at 90%`  
3. Sub-goals → `[Individual / Customer] Facilities milestones…` (**Nqabile Medi**)  
4. Say: “Whole company → Team HCD → Employee — cascading goals with % by quarter.”

## 5) SQL verify (after UI create)

Paste in Factorial Analytics / Legacy SQL UI:

```sql
-- Parent groups
SELECT id, title, progress, needs_attention
FROM goals_metric_groups
ORDER BY id DESC
LIMIT 50;
```

```sql
-- Metrics for people (join employees)
SELECT
  m.id,
  m.title,
  m.starts_on,
  m.ends_on,
  m.type,
  m.quantitative_target_value,
  m.quantitative_current_value,
  m.progress,
  m.progress_status,
  m.metric_group_id,
  e.first_name,
  e.last_name
FROM goals_metrics m
LEFT JOIN employees e ON e.id = m.assignee_id
WHERE lower(e.last_name) IN ('medi', 'banda', 'phiri', 'chirwa')
ORDER BY e.last_name, m.title;
```

```sql
-- Recent value updates
SELECT
  v.id,
  v.metric_id,
  v.quantitative_target_value,
  v.quantitative_current_value,
  v.created_at
FROM goals_metric_values v
ORDER BY v.created_at DESC
LIMIT 50;
```
