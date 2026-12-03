# Template Wave 1 — copiar para nova demo

Isto **não** é um cliente real. É um esqueleto para personalização **front-facing**.

## Como usar (passo a passo)

1. Cria o cliente com token (App → **Novo cliente (pelo token)**) *ou* copia esta pasta:
   ```text
   clients/_template_wave1/  →  clients/meu-cliente/
   ```
2. Renomeia a pasta de assets:
   ```text
   _template_wave1asset/  →  meu-clienteasset/
   ```
3. Edita `profile.json`: `id`, `name`, `company_id`, `api.base_url`, paths.
4. Coloca a API key em `secrets/seutoken.txt`.
5. Preenche `catalog.json` (cast, locations, teams, announcements).
6. Ajusta `api_helpers.py` (`CLIENT_ID`, `ASSET_DIR` / nome da pasta asset).
7. Copia scripts a partir de SNG ou Kibanda:
   - `scripts/clients/sng-grant-thornton/` **ou**
   - `scripts/clients/glovo-sibasi/`
   e renomeia o prefixo (`sng_` / `kibanda_` → o teu).
8. Segue o playbook: [docs/guides/DEMO_PERSONALIZATION_PLAYBOOK.md](../../docs/guides/DEMO_PERSONALIZATION_PLAYBOOK.md)

## Ficheiros neste template

| Ficheiro / pasta | Função |
|------------------|--------|
| `profile.json` | Perfil Collector (company_id, API, secrets) |
| `catalog.json` | Receita Wave 1 (mínima — preencher) |
| `api_helpers.py` | Helpers HTTP genéricos |
| `DEMO_SCRIPT.md` | Esqueleto do roteiro da call |
| `secrets/` | Colocar `seutoken.txt` (não partilhar fora de demos) |
| `run_log/` | Logs de inventário / seed |
| `_template_wave1asset/` | PDFs, `announcements/`, `photos/` |

## Templates ouro (completos)

- `clients/sng-grant-thornton/` — SNG Grant Thornton
- `clients/glovo-sibasi/` — **Kibanda** (Brenda); pasta chama-se glovo-sibasi
