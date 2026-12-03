# Playbook — Personalizar demo Factorial

Guia único para criar e polir um **ambiente demo** no Factorial usando este repositório (Ultimate Collector).

Escrito em português simples. Nomes da interface Factorial ficam em inglês quando for o termo oficial (`Organisation`, `Time off`).

**Começar um cliente novo (esqueleto):** [clients/_template_wave1/](../../clients/_template_wave1/)

**Templates ouro (completos):**

- [clients/sng-grant-thornton/README.md](../../clients/sng-grant-thornton/README.md) — SNG Grant Thornton (África do Sul)
- [clients/glovo-sibasi/README.md](../../clients/glovo-sibasi/README.md) — **Kibanda / Brenda** (pasta local `glovo-sibasi`)

Mapa de todos os clientes: [docs/CLIENTS.md](../CLIENTS.md)  
Índice dos outros guias: [docs/guides/README.md](README.md)

### Dois caminhos de seed (importante)

| Caminho | Usar para | Comando típico |
|---------|-----------|----------------|
| CLI `demo front` | Wave 1 (SNG, Kibanda) | `python uc.py --client sng-grant-thornton demo front --dry-run` |
| Scripts `*_seed_front.py` | Mesmo Wave 1, path direto | `python scripts/clients/{id}/{prefix}_seed_front.py --dry-run` |
| App Desktop / `uc.py seed` | Seed **profundo SZV** (aba Demo) | `python uc.py --client szv seed --dry-run` |

Sanidade antes da call: `python uc.py --client {id} demo check`  
Fotos: `python uc.py --client {id} demo photos --apply` (env `UC_UI_EMAIL` / `UC_UI_PASSWORD`)

Não esperes que o botão Demo do app faça o seed do Kibanda ou do SNG.

---

## 1) O que é “personalizar uma demo”

| Tipo | O que o cliente vê | Exemplos |
|------|--------------------|----------|
| **Wave 1 — frente visual** | Em ~10 segundos: nomes, fotos, escritórios, times, announcements, PDFs | Kibanda, SNG |
| **Seed profundo** | Histórico de negócio: férias, attendance, goals, SQL scenarios | SZV, STATIN, LIAT |

Este playbook foca a **Wave 1**. Seed profundo usa os mesmos `clients/{id}/` + scripts, mas com mais módulos e, às vezes, o MCP SQL (secção 6).

### Termos

| Termo | Significado |
|-------|-------------|
| **Sandbox / demo account** | Conta Factorial de demonstração (não produção) |
| **Cliente (pasta)** | Pasta em `clients/{id}/` com token, catálogo e scripts |
| **catalog.json** | Receita da demo: cast, locations, teams, posts |
| **Inventário** | O que já existe na API hoje |
| **Dry-run** | Simula sem gravar |
| **Apply** | Grava de verdade na Factorial |
| **Front-facing** | O que aparece na UI logo ao abrir |
| **Cast** | Pessoas “história” da demo (protagonistas + staff) |
| **Asset folder** | `clients/{id}/{id}asset/` — PDFs, capas, fotos |
| **run_log/** | JSON/logs de inventário, seed e uploads |

---

## 2) Fluxo padrão Wave 1 (front-facing)

```mermaid
flowchart LR
  token[API_token] --> clientFolder[clients_id]
  clientFolder --> briefing[Briefing_app_or_chat]
  briefing --> inventory[Inventory]
  inventory --> catalog[catalog_json]
  catalog --> assets[asset_folder]
  assets --> dryRun[seed_dry_run]
  dryRun --> apply[seed_apply]
  apply --> docs[upload_PDFs]
  docs --> photos[optional_photos]
  photos --> script[DEMO_SCRIPT]
```

### Passo 0 — Briefing (obrigatório)

**Antes** de inventário ou seed, responde ao questionário. Sem isto, o agente não deve inventar país, protagonista, locais ou tom.

| Como | O quê |
|------|--------|
| **Briefing UI (recomendado)** | React em inglês: `python -m ultimate_collector.services.briefing_server` + `cd web && npm run dev` → wizard → **Save briefing** → **Copy Cursor prompt** |
| **App desktop** | Aba **Briefing** só lança o servidor / abre o browser |
| **Chat Cursor** | O agente pergunta as questões (regra `demo-personalization`) se não houver ficheiro |
| **Ficheiros gerados** | `clients/{id}/BRIEFING.md` + `clients/{id}/run_log/briefing_latest.json` |

Perguntas (resumo):

1. Nome da empresa / demo  
2. País e idioma  
3. Indústria e história (1–2 frases)  
4. Protagonista (nome + cargo)  
5. Escritórios / localizações  
6. Equipas / departamentos  
7. Tom dos announcements  
8. Tens fotos? (sim / nao / parcial)  
9. Tens PDFs? (sim / nao / gerar)  
10. Login UI pronto para fotos? (sim / nao / depois) — **nunca** guardar password no briefing  
11. Profundidade: `wave1` / `wave1+docs` / `profundo`  
12. Notas especiais (opcional)

### Passo 1 — Token e pasta do cliente

1. Obtém a **API key** do sandbox (Help Center / Settings da conta demo).
2. Cria o cliente:
   - **App desktop:** `Novo cliente (pelo token)` → cola a key → `Criar cliente`
   - **Ou código:** `create_client_from_token` em `ultimate_collector/core/client_config.py`
   - **Ou esqueleto Wave 1:** copia `clients/_template_wave1/` → `clients/{id}/` e preenche (ver README do template)
3. Confirma que existem:
   - `clients/{id}/profile.json` (`company_id`, API version, paths)
   - `clients/{id}/secrets/seutoken.txt`
   - `clients/{id}/{id}asset/`

Teste rápido:

```bash
python uc.py clients list
python uc.py --client {id} verify-token
```

### Passo 2 — Inventário

Lista o que já está na conta (employees, locations, teams, legal entities, posts…).

Padrão de script:

```bash
python scripts/clients/{id}/{prefix}_inventory.py
```

Saídas típicas: `clients/{id}/inventory_report.md` e `clients/{id}/run_log/inventory.json`.

Usa o inventário para decidir **rename** vs **criar novo**, e para mapear `rename_from` no cast.

### Passo 3 — Receita (`catalog.json`)

Em `clients/{id}/catalog.json` descreve:

- Empresa / país / moeda / história
- **Locations** (escritórios / branches)
- **Teams** + leads
- **Cast** (nome, email demo, gender, location, team)
- **Announcements** (título, corpo, ficheiro de capa)
- **Documents** a subir (paths nos assets)

Helpers partilhados costumam ficar em `clients/{id}/api_helpers.py`.

### Passo 4 — Assets

Coloca em `clients/{id}/{id}asset/`:

- PDFs leves de demo (welcome, checklist, handbook)
- `announcements/` — imagens de capa
- `photos/` — fotos de perfil (JPG)
- Briefing / one-pager da história (opcional)

### Passo 5 — Seed (dry-run → apply)

```bash
python scripts/clients/{id}/{prefix}_seed_front.py --dry-run
python scripts/clients/{id}/{prefix}_seed_front.py --apply
```

Revisa `run_log/seed_latest.json` (ou timestamped). Só depois faz `--apply`.

O que a Wave 1 costuma gravar:

- Rename / alinhamento do cast
- Locations + membership de workplaces
- Teams + members/leads
- Announcements com capa (multipart)
- Ajustes de legal entity **quando a API deixar**

### Passo 6 — Documentos

```bash
python scripts/clients/{id}/build_*_demo_pdfs.py   # se existir
python scripts/clients/{id}/{prefix}_upload_documents.py --apply
```

### Passo 7 — Fotos de perfil (quando precisares)

A API REST pública **não** tem endpoint de avatar de employee. Usar sessão web + GraphQL multipart (ver secção 3).

Exemplo SNG:

```bash
set SNG_UI_EMAIL=...
set SNG_UI_PASSWORD=...
python scripts/clients/sng-grant-thornton/sng_upload_photos_ui.py --apply
python scripts/clients/sng-grant-thornton/sng_upload_photos_ui.py --apply --all-employees
```

Credenciais só por variável de ambiente — **não** no git.

### Passo 8 — README + DEMO_SCRIPT do cliente

- `clients/{id}/README.md` — termos + passo a passo (como Kibanda/SNG)
- `clients/{id}/DEMO_SCRIPT.md` — roteiro de 10–15 min para a call
- Guia de **texto de produto** (não seed): [docs/factorial-help/how-to-write-client-guides.md](../factorial-help/how-to-write-client-guides.md)

---

## 3) Limitações reais da API (aprendidas na prática)

| Tema | Realidade | O que fazer |
|------|-----------|-------------|
| **Foto de perfil** | Sem REST público de avatar | Login UI + GraphQL multipart `updateApicoreAccess` (`avatar: File`). Ref: `sng_upload_photos_ui.py` |
| **Legal entity no contrato** | Muitas vezes bloqueado (“contract legal entity change flow”) | Renomear LEs existentes na UI, ou só alinhar `location_id` via API |
| **Announcements / posts** | Grupo: ler `posts_group_id` na resposta; criar com `post_group_id` | Inventariar o Company announcements group antes de republicar |
| **Capa do post** | Precisa multipart `cover_image` | Guardar JPGs em `{id}asset/announcements/` |
| **Times antigos / Archive** | Memberships órfãs deixam a org chart estranha | Tirar membros → renomear archive → realocar → apagar times velhos |
| **Seed do app/CLI** | Painel Demo / `uc.py seed` está centrado em **SZV** | Clientes front (Kibanda/SNG) usam scripts em `scripts/clients/{id}/` |
| **Bulk photos** | Help Center: uma a uma na UI | O script multipart contorna em massa **na sessão** do admin demo |

---

## 4) Checklist — cliente pronto (Wave 1)

Marca quando existir:

- [ ] `clients/{id}/BRIEFING.md` (+ `run_log/briefing_latest.json`) — preenchido na aba Briefing do app
- [ ] `clients/{id}/profile.json`
- [ ] `clients/{id}/secrets/` com token (gitignore)
- [ ] `clients/{id}/catalog.json`
- [ ] `clients/{id}/api_helpers.py`
- [ ] `clients/{id}/{id}asset/` (PDFs / announcements / photos)
- [ ] `clients/{id}/README.md`
- [ ] `clients/{id}/DEMO_SCRIPT.md`
- [ ] `clients/{id}/run_log/` (inventory + seed logs)
- [ ] `scripts/clients/{id}/` com inventory + seed_front (+ upload docs)
- [ ] `python uc.py --client {id} verify-token` OK
- [ ] Dry-run limpo + apply feito
- [ ] (Opcional) fotos via script de sessão

---

## 5) Convenções de scripts

```
scripts/clients/{id}/
  {prefix}_inventory.py
  {prefix}_seed_front.py          # --dry-run | --apply
  {prefix}_upload_documents.py
  {prefix}_upload_photos_ui.py    # opcional (sessão + GraphQL)
  build_*_demo_pdfs.py            # opcional
  _probe_*.py                     # temporário / exploração — não é o fluxo oficial
```

Regras:

1. Sempre `activate_client("{id}")` no início.
2. Gravar evidência em `clients/{id}/run_log/`.
3. Preferir `--dry-run` antes de `--apply`.
4. Não commitar `secrets/`, storage de browser, nem passwords em ficheiros.
5. `_probe_*` / pasta `_probes/` = só debug (ex. SNG: `scripts/clients/sng-grant-thornton/_probes/`). O README do cliente aponta só os scripts oficiais.

---

## 6) Capacidades MCP / SQL (re-simulação)

MCP: **`estudo-sql-resim`** (Cursor).

### Para que serve

Quando tens um **SQL de exemplo** ou um cenário (ex.: time off Jamaica) e queres saber **que dados faltam** no sandbox para a query “fazer sentido”.

### O que faz

1. Analisa o SQL / requisitos (`analyze_sql_file` / `analyze_sql_text`)
2. Varre dados locais do Collector (`scan_local_data`)
3. Varre inventário na API Factorial em modo READ (`scan_api_inventory`)
4. Relatório de gaps (`gap_report_*`)
5. Propõe plano de inject/modify em JSON (`propose_inject_plan`)

### O que **não** faz

- Não cola SQL na UI Presto/SQL do Factorial
- Não substitui os seed scripts do Collector
- Não grava sozinho na conta — **tu / o Collector** aplicam POST/PUT depois

### Fluxo típico

```text
1. analyze_sql_file  (ou analyze_sql_text)
2. scan_local_data(client)
3. scan_api_inventory(client)     # recomendado
4. gap_report_...                 # ex. gap_report_jamaica_timeoff
5. propose_inject_plan(...)
6. Humano / scripts Collector aplicam as mudanças
```

Paths que o MCP conhece (máquina local de desenvolvimento):

- Collector: pasta deste repo
- Dados coletados: `data/clients/{id}/`
- Estudo SQL (pasta irmã, se existir): `Estudo SQL`

Artefactos úteis no repo: SQL Jamaica (STATIN) em `queries/clients/statistic-institute/jamaica-vacation/sqlexemplo*.txt`; notas em `clients/statistic-institute/statistic-instituteasset/`.

---

## 7) Outros MCPs e docs de produto

| Ferramenta | Quando usar |
|------------|-------------|
| **Factorial MCP** | Perguntas de produto / Help Center (precisa auth) |
| **Browserbase** | Automação UI no browser quando a API não chega (sessão pode falhar se API key inválida) |
| **Playwright local** | Mesmo caso — fotos, cliques, login ID Factorial (usado no SNG) |
| **docs/factorial-help/** | Pack local de produto (módulos, glossary, como escrever DEMO_SCRIPT de negócio) |

Diferença importante:

- **Este playbook** = como **popular** o sandbox (Collector + scripts)
- **factorial-help** = como o **produto Factorial** funciona e como escrever guias para o cliente

---

## 8) Atalhos rápidos

| Quero… | Faço… |
|--------|--------|
| Novo sandbox a partir do token | App → Novo cliente (pelo token) |
| Ver clientes | `python uc.py clients list` |
| Inventariar | `python scripts/clients/{id}/*_inventory.py` |
| Seed frente | `*_seed_front.py --dry-run` depois `--apply` |
| Subir PDFs | `*_upload_documents.py --apply` |
| Subir fotos | `*_upload_photos_ui.py` + env de login |
| Entender gaps de um SQL | MCP `estudo-sql-resim` |
| Escrever roteiro da call | `DEMO_SCRIPT.md` + [how-to-write-client-guides.md](../factorial-help/how-to-write-client-guides.md) |

---

## 9) Segurança

- Nunca commits de `secrets/`, `.env`, tokens, passwords de UI
- Contas demo só — não uses estes scripts em produção do cliente
- Screenshots/`run_log` podem ter PII de sandbox; trata com cuidado ao partilhar
