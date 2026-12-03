# Simulação — pause de accrual só se leave > 14 dias

**Regra (confirmada pelo cliente):** férias **só pausam** quando o leave tem **mais de 14 dias corridos** (`calendar_days > 14`).  
**Threshold:** estritamente `> 14` (14 dias **não** pausa).

Dados atuais no sandbox STATIN (191864) — leaves existentes **mantidos** + Felicity seedada agora.

## Leaves na API (após seed Felicity)

| Pessoa | Datas | Dias corridos | Porta >14? | Gap C (esperado) |
|--------|-------|---------------|------------|------------------|
| **Charles Carter** | 2026-12-01 .. 2026-12-18 | **18** | **SIM** | ≈ `18 × (20/365)` = **0.9863** |
| **Felicity Ford** | 2026-08-03 .. 2026-08-18 | **16** | **SIM** | ≈ `16 × (25/365)` = **1.0959** |
| Steven Scott | 2026-02-20 .. 2026-03-05 | 14 | NÃO (=14) | **0** |
| Steven Scott | 2026-01-05 .. 2026-01-18 | 14 | NÃO | **0** |
| Steven Scott | 2025-12-01 .. 2025-12-14 | 14 | NÃO | **0** |
| Diana Davis | 2026-08-10 .. 2026-08-20 | 11 | NÃO | **0** |
| Steven Scott | 2026-01-19 .. 2026-01-28 | 10 | NÃO | **0** |
| Bernarda Baker | 2026-06-01 .. 2026-06-07 | 7 | NÃO | **0** |
| Steven Scott | 2026-02-03 .. 2026-02-09 | 7 | NÃO | **0** |
| Steven Scott | 2026-01-29 .. 2026-02-02 | 5 | NÃO | **0** |
| Clara Cooper | 2026-06-25 .. 2026-06-26 | 2 | NÃO | **0** |

Tiers usados no SQL (sandbox map): Charles/Diana/Bernarda/Clara = **20**/ano; Felicity = **25**/ano.

## Como ler A / B / C (SQL corrigido)

| Coluna | Significado |
|--------|-------------|
| **A** | O que a Factorial ainda accruaria durante o leave (`dias × tier/365`) |
| **B** | Accrual Jamaica durante o leave → **0** só se porta >14 aberta; senão = A |
| **C** | Gap para ajuste manual → **A** se >14; **0** se ≤14 |

## Filtros sugeridos no Analytics

| Caso | `Data_init` | `Data_end` | Esperado |
|------|-------------|------------|----------|
| Charles | 2026-12-01 | 2026-12-31 | 1 linha pause, C≈0.9863 |
| Felicity | 2026-08-01 | 2026-08-31 | 1 linha pause, C≈1.0959 (Diana 11d fica C=0) |
| Bernarda | 2026-06-01 | 2026-06-30 | Bernarda C=0; Clara C=0 |
| Ano cheio | 2026-01-01 | 2026-12-31 | Só Charles + Felicity com C>0 |

## Arquivos SQL atualizados

- `queries/clients/statistic-institute/jamaica-vacation/sqlexemplo.txt` / `sqlexemplo_power.txt` — Absence Proof A/B/C  
- `queries/clients/statistic-institute/jamaica-vacation/sqlexemplo_resumo.txt` — totais por colaborador  
- `queries/clients/statistic-institute/jamaica-vacation/sqlexemplo_elegibilidade_resumo.txt` — monthly close (só soma dias de leaves >14)  
- `queries/clients/statistic-institute/jamaica-vacation/sqlexemplo_elegibilidade_detalhe.txt` — audit por leave (Gap=0 se ≤14)

## Seed Felicity

```bash
python scripts/clients/statistic-institute/seed_jamaica_pause_demo.py
```

Resultado (2026-10-07): leave id `7712219`, 2026-08-03..2026-08-18, **16** dias, approved.
