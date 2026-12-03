# DEMO SCRIPT — CDH Investment Bank Cascading Goals (10–15 min)

Keep open: `clients/cdh-investment-bank/run_log/cascade_goals_map.md`

## Terms (say these in English — they match the UI)

| Term | Meaning |
|------|---------|
| **Goals** | Performance → Goals |
| **Parent goal** | Higher goal |
| **Sub-goal** | Child under a parent |
| **Based on sub-goals** | Parent progress rolls up from children |
| **Percentage** | How leaf KPIs are measured |
| **Quarterly** | Targets by Q1–Q4 inside one annual goal |
| **Assign to** | Whole company / Team / Employees |

## Cast already in the sandbox

| Person | Role |
|--------|------|
| Thandiwe Phiri | Managing Director |
| Chisomo Banda | Chief HCD Officer (appraiser) |
| Nqabile Medi | Administration Manager (star scorecard) |
| Yamikani Phiri | HR Officer (reports to Nqabile) |
| Kondwani Chirwa | CFO |

Teams: **CDH Executive Leadership**, **CDH Human Capital Development**, **CDH Finance & Treasury**  
Workplace: **CDH House — Lilongwe Head Office**

## Story opening (30 sec)

> “CDH Investment Bank runs a Full Balanced Scorecard. Today we show **Cascading Goals** in Factorial: company parents, HCD team goals, then Nqabile Medi’s individual percentage targets by quarter — from her real HCD scorecard.”

## Part A — Create / show the cascade (UI)

### A1. Create a bank parent

1. Sidebar → **Performance** → **Goals**  
2. Year **2026** if asked  
3. **+ Add goal**  
4. Name: `[Bank / Customer] Stakeholder satisfaction 2026`  
5. **Assign to** = **Whole company**  
6. How it’s measured = **Based on sub-goals**  
7. Dates: 2026-01-01 → 2026-12-31 → **Save**

### A2. Add Team HCD sub-goal

1. Open that parent  
2. **Sub-goals** → **Add sub-goal**  
3. Name: `[HCD / Customer] HCD stakeholder satisfaction at 90%`  
4. **Assign to** = **Team** → **CDH Human Capital Development**  
5. Measured = **Based on sub-goals** → **Save**

### A3. Add Nqabile employee goal (Percentage + Quarterly)

1. Open the **HCD** team goal  
2. **Add sub-goal**  
3. Name: `[Individual / Customer] Facilities milestones (LBC / CCBC / CDH House)`  
4. **Assign to** = **Employees** → **Nqabile Medi**  
5. Measured = **Percentage**  
6. Target frequency = **Quarterly**  
7. Targets: Q1 **25** · Q2 **50** · Q3 **75** · Q4 **100** → **Save**

### A4. Optional staff sub-goal

1. Open Nqabile’s appraisals / compliance goal (after you create it from the map)  
2. **Add sub-goal** for **Yamikani Phiri** (Percentage 100 each quarter)

### A5. Walk the tree on screen

Say out loud: **Whole company → Team → Employee**.  
Do **not** cascade employee → employee as the main story (LIAT rule; same here for BSC).

Full list with all Q1–Q4 numbers: `run_log/cascade_goals_map.md`.

## Part B — Why this matches the Excel

Show Nqabile’s measures from the client BSC:

- Cost reduction 10%  
- Facilities (LBC / CCBC / CDH House)  
- Regulatory / insurance / audit 100%  
- Appraisals on time  
- Leadership + job evaluation  

Explain: the Excel was **one person’s scorecard**; Factorial cascading shows how those KPIs sit under bank and HCD parents.

## Part C — SQL proof (optional, 2 min)

In Factorial Analytics / Legacy SQL, run the queries at the bottom of `cascade_goals_map.md`.  
Expect rows in `goals_metric_groups` and `goals_metrics` for Medi / Banda / Phiri.

## Part D — AVD 180° FY2025 closeout (optional, 5 min)

Already created in the sandbox as a **draft** (do not confuse with “180º Review - December 2026”).

| Field | Value |
|-------|--------|
| **Name** | `AVD 180 \| HCD Scorecard closeout \| FY 2025` |
| **Who is reviewed** | Nqabile Medi |
| **Reviewers** | Self + Manager (Chisomo Banda) |
| **Structure** | 28 weighted sections (23 KPI + 5 core values = 100%) + closing narrative |
| **Status** | Draft — validate in UI before **Launch** |

### How to open it

1. Sidebar → **Performance** → **Reviews** (or **Performance reviews**)  
2. Open **AVD 180 | HCD Scorecard closeout | FY 2025**  
3. Show a Financial section (e.g. NPL **3.5%**) and a Core value (e.g. Integrity **2%**)  
4. Say: “This is the **year-end closeout for 2025**, not Goal Setting for December 2026.”  
5. Leave as draft unless you want to launch for a live fill demo

Suggested Self / Manager result mix if asked: **Self 20% / Manager 80%** (set in the review scoring UI if available).

## FAQ if asked

| Question | Answer |
|----------|--------|
| Can API create these Goals? | REST Goals create is blocked; we used a UI session (GraphQL) on 203284. |
| What about Performance Review “Goal Setting”? | Different module. Cascading Goals = ongoing KPIs. This AVD = retrospective FY2025 appraisal. |
| Parent progress? | Set parent to **Based on sub-goals** so progress rolls up. |
| Why one AVD not four? | One closeout questionnaire with **one section per Excel indicator** (weights sum to 100%). |

## Close

> “Same scorecard language as CDH’s Excel — Cascading Goals for the year, and one 180° AVD to close FY2025 against every weighted indicator.”
