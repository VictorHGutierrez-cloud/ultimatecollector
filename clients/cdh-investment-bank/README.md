# Demo CDH Investment Bank — Cascading Goals

Sandbox oficial CDH: **company 203284**  
Dashboard: [app.eu2.demo…switchToCompanyId=203284](https://app.eu2.demo.factorial.dev/dashboard?switchToCompanyId=203284)

Foco: **Performance → Goals** com parent/sub-goal, **Percentage** + **Quarterly**.

Não é Wave 1 visual (sem announcements / fotos / PDFs).  
Não é o cliente antigo `cdh-malawi` (188450).  
(Nota: um seed acidental foi feito na 202659; a demo correta é **203284**.)

## Termos simples

| Termo | O que é |
|-------|---------|
| **catalog.json** | Receita: cast, teams, árvore `cascading_goals` |
| **Cast** | 5 pessoas renomeadas para a história |
| **Parent / Sub-goal** | Cascata Whole company → Team → Employee |
| **cascade_goals_map.md** | Tabela para criares as metas na UI |
| **goals_metrics** | Tabela SQL Legacy onde as metas nativas aparecem |
| **sql_avd_goals_consolidado.sql** | Relatório Legacy SQL AVD (Self/Manager). Goals (`goals_metrics`) pode não existir no warehouse do demo — ver descoberta no próprio `.sql` |

## O que já está feito

- Token API `203284` em `secrets/seutoken.txt`
- Briefing + catalog + mapa
- Cast: Thandiwe, Chisomo, Kondwani, **Nqabile Medi**, Yamikani + teams CDH
- **19 Cascading Goals na company 203284** via UI session GraphQL
- **AVD 180 FY2025** (draft id `349637`): 28 secções weighted + Self/Manager para Nqabile
- Logs: `run_log/seed_goals_session_latest.json`, `run_log/avd_fy2025_latest.json`

## Comandos

```bash
python scripts/clients/cdh-investment-bank/cdh_inventory.py
python scripts/clients/cdh-investment-bank/cdh_seed_cast.py --dry-run
python scripts/clients/cdh-investment-bank/cdh_seed_cast.py --apply
python scripts/clients/cdh-investment-bank/cdh_probe_goals_api.py

# Goals nativos (precisa UC_UI_EMAIL / UC_UI_PASSWORD)
python scripts/clients/cdh-investment-bank/cdh_seed_goals_session.py --apply --company-id 203284

# AVD 180 retrospectiva FY2025 (API key)
python scripts/clients/cdh-investment-bank/cdh_seed_avd_2025.py --dry-run
python scripts/clients/cdh-investment-bank/cdh_seed_avd_2025.py --apply
```

## Ver na UI

1. Login → [company 203284](https://app.eu2.demo.factorial.dev/dashboard?switchToCompanyId=203284)  
2. **Performance → Goals**  
3. Abre um parent bank → **Sub-goals** → HCD → **Nqabile Medi**  
4. Folhas: **Percentage** + **Quarterly**  
5. **Performance → Reviews** → **AVD 180 | HCD Scorecard closeout | FY 2025** (rascunho)
6. Relatório SQL: colar [`run_log/sql_avd_goals_consolidado.sql`](run_log/sql_avd_goals_consolidado.sql) em **Analytics / Legacy SQL**

## Fora de escopo

Announcements, fotos, PDFs.  
API key sozinha **não** cria Goals (`Forbidden`); precisa sessão UI.  
AVD fica em **draft** até validares e lançares na UI.
