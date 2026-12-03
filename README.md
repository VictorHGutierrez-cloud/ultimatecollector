# Ultimate Collector

**Fábrica interna de demos Factorial** — coletar dados, enviar presença e **personalizar sandboxes** (história, org, docs, fotos), com CLI, menu e **app desktop (.exe)**.

| Queres… | Abre… |
|---------|--------|
| **Demos** (personalizar sandbox) | [docs/guides/DEMO_PERSONALIZATION_PLAYBOOK.md](docs/guides/DEMO_PERSONALIZATION_PLAYBOOK.md) · [docs/CLIENTS.md](docs/CLIENTS.md) |
| **Integrações** (ex. Ontop) | [integrations/ontop/Ontop/](integrations/ontop/Ontop/) |
| **Propostas** (kit comercial) | [sales/kit_proposta_killer/00_README.md](sales/kit_proposta_killer/00_README.md) |
| Mapa do repositório | [docs/ESTRUTURA.md](docs/ESTRUTURA.md) |
| Templates ouro | `clients/sng-grant-thornton/` · `clients/glovo-sibasi/` (Kibanda) |
| Novo cliente Wave 1 (esqueleto) | `clients/_template_wave1/` |

## App Desktop (recomendado)

### Desenvolvimento (sem .exe)

```bash
pip install -r requirements.txt
python app/main.py
```

### Gerar o .exe

1. Dê dois cliques em [`build/build_exe.bat`](build/build_exe.bat)
2. Abra `dist/UltimateCollector/UltimateCollector.exe`
3. (Opcional) rode [`build/create_shortcut.ps1`](build/create_shortcut.ps1) para atalho na Área de Trabalho

Guia completo: [`build/README_BUILD.md`](build/README_BUILD.md)

### Como usar o app

1. Clique em **Novo cliente (pelo token)**
2. Cole a API key (o Company ID e lido automaticamente)
3. (Opcional) digite um nome tipo `Acme Demo`
4. Clique **Criar cliente**
5. Abra a aba **Briefing** → **Start briefing server** → **Open Briefing UI** (React, English)
6. No browser: responde ao wizard → **Save briefing** → **Copy Cursor prompt**
7. Clique **Testar conexao**
8. Use as outras abas:
   - **Coletar** — baixa dados da API
   - **Enviar** — clock in/out
   - **Demo** — seed SZV + botão **Editar Demo** (catalog.json)

### Briefing UI (React)

```bash
# Terminal 1 — API (salva BRIEFING.md)
python -m ultimate_collector.services.briefing_server --open

# Terminal 2 — UI em desenvolvimento
cd web
npm install
npm run dev
```

Abre `http://127.0.0.1:5173/`. Depois do build (`npm run build`), a API também serve a UI em `http://127.0.0.1:5179/`.

Wave 1 (SNG / Kibanda) depois do briefing: CLI `demo inventory` → `demo front` → `demo check` (ver playbook).

---

## Personalizar demo Factorial

Playbook: **[docs/guides/DEMO_PERSONALIZATION_PLAYBOOK.md](docs/guides/DEMO_PERSONALIZATION_PLAYBOOK.md)**

### CLI Wave 1 (recomendado)

```bash
python uc.py demo list
python uc.py --client sng-grant-thornton demo inventory
python uc.py --client sng-grant-thornton demo front --dry-run
python uc.py --client sng-grant-thornton demo front --apply
python uc.py --client sng-grant-thornton demo check
python uc.py --client sng-grant-thornton demo photos --apply
```

Fotos: define `UC_UI_EMAIL` e `UC_UI_PASSWORD` (login da conta demo).  
Script partilhado: `scripts/shared/upload_avatars_session.py`

Seed **profundo SZV** (aba Demo do app) continua: `python uc.py --client szv seed --dry-run`

---

## CLI (`uc.py`)

```bash
pip install -r requirements.txt

python uc.py menu
python uc.py clients list
python uc.py --client africa verify-token
python uc.py --client africa collect employees
python uc.py --client szv seed --dry-run
python uc.py --client sng-grant-thornton demo check
```

---

## Onde ficam os dados coletados

Cada cliente salva em:

```
data/clients/{cliente}/raw/{categoria}/
```

Exemplo (Africa + employees):

`data/clients/africa/raw/employees/employees_20260912_120000.csv`

## Pasta de materiais por cliente (`{cliente}asset`)

Ao criar (ou ativar) um cliente, o sistema cria:

```
clients/{cliente}/{cliente}asset/
```

Exemplo para Statistic Institute:

`clients/statistic-institute/statistic-instituteasset/`

Coloque aí PDFs, Excel e docs do demo (Time Off, etc.).

SQL e referências partilhadas (não na raiz):

- `queries/shared/` — SQL genérico
- `queries/clients/statistic-institute/jamaica-vacation/` — relatórios Jamaica (STATIN)
- `references/factorial/` — PDFs ANSA / Feature Map
- Ver [`queries/README.md`](queries/README.md)

## Credenciais por cliente

| Cliente | Pasta | Token |
|---------|-------|-------|
| Africa (55229) | `clients/africa/secrets/` | `seutoken.txt` |
| SZV (167952) | `clients/szv/secrets/` | ou `config/unificado.env` |
| Ibero (28692) | `clients/ibero/secrets/` | `chaveapiibero.txt` |
| Pre-sales (27275) | `clients/presales/secrets/` | `apitenantpresales.txt` |

Config global (fallback): `config/unificado.env`

---

## Estrutura

```
Ultimate_Collector_Limpo/
├── app/                       ← APP DESKTOP (CustomTkinter)
│   ├── main.py
│   ├── ui/                    ← paineis + editor de catalog
│   └── services/
├── build/                     ← gerar .exe
│   ├── build_exe.bat
│   ├── ultimate_collector.spec
│   └── README_BUILD.md
├── uc.py                      ← CLI
├── ultimate_collector/        ← pacote Python
│   ├── cli.py
│   ├── services/sandbox_runner.py
│   └── core/client_config.py
├── clients/                   ← perfis sandbox / demos
├── scripts/clients/           ← seed / inventory por cliente
├── queries/                   ← SQL (shared + por cliente)
├── references/                ← PDFs produto, templates, imagens
├── config/
├── assets/oas/
└── docs/
    ├── ESTRUTURA.md
    ├── guides/                ← playbook de demos + ops
    └── factorial-help/        ← pack produto Factorial
```

---

## Fases concluídas

| Fase | Entrega |
|------|---------|
| Core multi-cliente | `clients/*/profile.json` + CLI |
| Prep desktop | paths PyInstaller + session token + SandboxRunner |
| A | App: token + testar + coletar + log |
| B | App: enviar presença |
| C | App: seed SZV dry-run/apply |
| D | Build `.exe` (PyInstaller onedir) |
| E | Editor visual do `catalog.json` |
