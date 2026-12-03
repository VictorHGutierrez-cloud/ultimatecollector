# Queries (SQL)

| Pasta | Conteúdo |
|-------|----------|
| `shared/` | SQL reutilizável (sobreaviso, relatórios individuais, etc.) |
| `clients/{cliente}/` | SQL ligado a um sandbox específico |

## Statistic Institute — Jamaica vacation

Ficheiros `sqlexemplo*.txt` em:

`clients/statistic-institute/jamaica-vacation/`

Atualização automática de tiers SIJ:

```bash
python scripts/clients/statistic-institute/refresh_sij_vacation_tiers.py
```

Constantes em `ultimate_collector/core/paths.py`: `SIJ_JAMAICA_SQL_DIR`, `sij_jamaica_sql_paths()`.
