# Motorola — incidências México (API → relatório / SQL agnóstico)

## Regra de ouro

**O SQL do Analytics é agnóstico.** Não traz lista de nomes, IDs, datas de período nem feriados injectados.  
Lê sempre do warehouse Factorial: quem está ativo, o contrato vigente, o calendário de feriados e as batidas.

| Fonte no SQL (Presto Analytics) | Tabela |
|----------------------------------|--------|
| Colaboradores | `employees` (`status = 'active'`) |
| Jornada / dias | `contracts` (`current_contract = true`) |
| Feriados | `company_holidays` |
| Ponto | `shifts` (`clock_in` / `clock_out`) |
| Período | filtros externos `{{Date_init}}` / `{{Date_end}}` |
| Teto dobles/semana | `mx_policy.json` → regenera o número no SQL (`max_dobles_semana`) |

**Não usar** tabelas REST tipo `employees__employees` / `contracts__contract_versions` — no Presto Analytics elas **não existem**.

O relatório **API** (Python) continua a servir de gabarito / teste. `--only-codes` filtra **só** o CSV/JSON da API — **nunca** o SQL.

## Como correr (passo a passo)

1. Abre um terminal na pasta do projeto.
2. Regenera o SQL agnóstico (e, se quiseres, o gabarito API):

```bash
python scripts/clients/motorola/motorola_mx_incidencias_report.py ^
  --date-init 2026-09-10 ^
  --date-end 2026-09-25 ^
  --export-sql
```

3. Saídas:
   - `clients/motorola/run_log/mx_incidencias_latest.json` — totais API
   - `clients/motorola/run_log/sql_incidencias_mexico_quincena.sql` — **detalhe diário**
   - `clients/motorola/run_log/sql_incidencias_mexico_totais.sql` — **totais**

4. No **Analytics → SQL editor**:
   - Cola o SQL **quincena** ou **totais**
   - Preenche os filtros `Date_init` e `Date_end` (ex. 2026-09-10 / 2026-09-25)
   - Aparece **todo colaborador ativo com batida** nesse período (não só o cast de 8)

### Gabarito só dos 8 exemplos (API, opcional)

```bash
python scripts/clients/motorola/motorola_mx_incidencias_report.py ^
  --date-init 2026-09-10 ^
  --date-end 2026-09-25 ^
  --only-codes 13020981,13022755,13024765,13019424,13004783,13030723,13021892,13028172
```

Isto **não** altera o SQL.

## Cast seed (clock-in dos 8 exemplos)

```bash
python scripts/clients/motorola/motorola_seed_mx_8_examples.py --apply
```

| Code | Nome | Gabarito (10–25 Sep) |
|------|------|----------------------|
| 13020981 | Victoria | 9 dobles + 3 triples + 1 prima |
| 13022755 | Anallancy | 18 dobles |
| 13024765 | Marlene | 27 dobles + 33 triples |
| 13019424 | Oscar | 1 doble + 2 triples (semana cortada) |
| 13004783 | Luis | 2 primas (domingos) |
| 13030723 | Armando | 1 prima |
| 13021892 | Esequiel | 12h festivo |
| 13028172 | Rosa | 8h festivo |

## O que o cliente vê no dia 1

1. Configura contratos, calendário de feriados e ponto no Factorial.  
2. Cola o SQL (já genérico).  
3. Escolhe o período nos filtros.  
4. O relatório calcula dobles / triples / prima / festivo para **quem tiver ponto** — sem reescrever SQL por pessoa.

## Ficheiros

- Motor: `scripts/clients/motorola/motorola_mx_incidencias_report.py`
- Seed 8: `scripts/clients/motorola/motorola_seed_mx_8_examples.py`
- Policy: `clients/motorola/mx_policy.json`
- SQL: `clients/motorola/run_log/sql_incidencias_mexico_*.sql`
