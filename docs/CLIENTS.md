# Clientes / sandboxes neste repo

Mapa rápido: pasta local → conta Factorial → história → tipo de demo.

Playbook Wave 1: [guides/DEMO_PERSONALIZATION_PLAYBOOK.md](guides/DEMO_PERSONALIZATION_PLAYBOOK.md)

## Tabela

| Pasta (`clients/`) | Company ID | Nome no profile | História / nota | Tipo | Script principal (se existir) |
|--------------------|------------|-----------------|-----------------|------|-------------------------------|
| `sng-grant-thornton` | 202659 | SNG Grant Thornton South Africa | SNG GT SA — Ubuntu Bethu / CARE / Purple. Template ouro Wave 1 | Wave 1 (frente) | `scripts/clients/sng-grant-thornton/sng_seed_front.py` |
| `glovo-sibasi` | 191232 | Glovo (Sibasi) | **Demo Kibanda / Brenda** (nome da pasta ≠ história) | Wave 1 (frente) | `scripts/clients/glovo-sibasi/kibanda_seed_front.py` |
| `szv` | 167952 | SZV Social & Health Insurances | Seed profundo ligado ao app Desktop (**Demo**) | Profundo | `python uc.py --client szv seed` |
| `liat-air` | 195679 | LIAT AIR | Aviação / Caribbean — docs e seed próprios | Misto | `scripts/clients/liat-air/` |
| `statistic-institute` | 191864 | Statistic Institute | STATIN — time off, competencies, business cases | Profundo / módulos | `scripts/clients/statistic-institute/` |
| `cdh-malawi` | 188450 | CDH Malawi | CDH Malawi | Misto | `scripts/clients/cdh-malawi/` (se houver) |
| `africa` | 55229 | Factorial RH Africa | Tenant África — collect/send | Ops / base | CLI `uc.py --client africa` |
| `ibero` | 28692 | Ibero Demo | Demo Ibero | Ops / base | CLI |
| `presales` | 27275 | Pre-sales / Cursor Tenant | Tenant presales | Ops / base | CLI |
| `sma` | 209664 | SMA | Spectrum Management Authority (Jamaica) — frente simulada, ainda sem apply | Wave 1 (frente) | `scripts/clients/sma/sma_seed_front.py` |

## Tipos (em uma linha)

| Tipo | Significado |
|------|-------------|
| **Wave 1 (frente)** | Directory, locations, teams, announcements, PDFs, fotos — roteiro curto |
| **Profundo** | Histórico de negócio (time off, attendance, goals, SQL scenarios…) |
| **Misto** | Frente + alguns módulos |
| **Ops / base** | Mais collect/send do que história comercial polida |

## Alias importantes

- Pasta **`glovo-sibasi`** = demo **Kibanda** (Brenda). Nos scripts o prefixo é `kibanda_*`.
- Pasta **`clients/_template_wave1/`** = esqueleto para **nova** demo Wave 1 (não é um tenant real).

## Dois caminhos de seed (não misturar)

| Caminho | Quando usar | Como |
|---------|-------------|------|
| **Wave 1 — CLI `demo`** | Frente visual (SNG, Kibanda) | `python uc.py --client {id} demo front --dry-run` → `--apply` |
| **Wave 1 — scripts diretos** | Mesmo fluxo, path explícito | `python scripts/clients/{id}/{prefix}_seed_front.py --dry-run` |
| **Profundo — app / CLI `seed`** | SZV (painel **Demo** do Desktop) | `python uc.py --client szv seed --dry-run` |

Outros comandos Wave 1: `demo inventory` · `demo check` · `demo docs --apply` · `demo photos --apply` · `demo list`

O seed do app/CLI **não** substitui o seed Wave 1.

## Credenciais

- API keys de **sandbox** deste repo: ver nota no [`.gitignore`](../.gitignore) (hoje o projeto versiona tokens de demo de propósito).
- **Nunca** commits de passwords de login UI, `ui_storage_state.json`, ou chaves de **produção**.
- Fotos / Playwright: usar variáveis de ambiente (`SNG_UI_EMAIL`, `SNG_UI_PASSWORD`, etc.).

## Como validar um cliente

```bash
python uc.py clients list
python uc.py --client {pasta} verify-token
```

## `run_log/` — o que versionar

| Versionar no git | Manter só local (`.gitignore`) |
|------------------|--------------------------------|
| `*_latest.json`, `inventory.json`, relatórios `.md` usados no playbook | Screenshots de probe UI (`ui_*.png`, `avd*.png`, `login_*.png`, `goals_ui_*.png`) |
| JSON de apply/dry-run com histórico curto | `gql_*.json`, `ui_*.html`, dumps de login |
| | Qualquer `run_log/` dentro de `scripts/clients/` (usar só `clients/{id}/run_log/`) |

Regra prática: se é para **provar um passo de demo** → commit; se é **screenshot de automação** → local.
