# Demo SNG Grant Thornton — Factorial (South Africa)

Personaliza o sandbox Factorial **company `202659`** (perfil `sng-grant-thornton`) com a história **SNG Grant Thornton × Factorial**.

Foco desta wave: **frente visual** (Directory, Locations, Teams, Announcements, Documents). Sem ciclo de avaliação de desempenho.

> **Template ouro Wave 1.** Novo cliente: copia `clients/_template_wave1/` ou inspira-te nesta pasta.  
> Scripts `_probe_*` estão em `scripts/clients/sng-grant-thornton/_probes/` (só debug).

## Termos simples

| Termo | O que é | Onde está |
|-------|---------|-----------|
| **catalog.json** | Receita da demo: pessoas, escritórios, posts | `clients/sng-grant-thornton/catalog.json` |
| **Inventário** | Foto do que já existe na conta hoje | `inventory_report.md` + `run_log/inventory.json` |
| **Seed** | Grava a receita na Factorial | `scripts/clients/sng-grant-thornton/sng_seed_front.py` |
| **Dry-run** | Simula sem gravar | `--dry-run` |
| **Apply** | Grava de verdade | `--apply` |
| **Front-facing** | O que se vê em 10 segundos | People, Locations, Announcements, Documents |

## História (resumo)

- Empresa: **SNG Grant Thornton** — professional services SA, Level 1 B-BBEE
- Cultura: Ubuntu Bethu · CARE · Discover Your Purple
- CEO: **Agnes Dire** · People & Culture: **Neridha Moodley**
- Escritórios: Midrand HQ + Cape Town, Durban, Bloemfontein, East London, Polokwane, Rustenburg, Thohoyandou
- Briefing: `sng-grant-thorntonasset/BRIEFING_SNG_HRIS.md`

## Passo a passo

### 1) Credenciais

API key em `clients/sng-grant-thornton/secrets/seutoken.txt` (não use em produção).

### 2) Inventário

```bash
python uc.py --client sng-grant-thornton demo inventory
# ou: python scripts/clients/sng-grant-thornton/sng_inventory.py
```

Abra: `clients/sng-grant-thornton/inventory_report.md`

### 3) Seed (simulação)

```bash
python uc.py --client sng-grant-thornton demo front --dry-run
```

### 4) Seed (aplicar)

```bash
python uc.py --client sng-grant-thornton demo front --apply
```

### 4b) Sanity check (antes da call)

```bash
python uc.py --client sng-grant-thornton demo check
```

### 5) Documentos (PDFs demo)

```bash
python scripts/clients/sng-grant-thornton/build_sng_demo_pdfs.py
python scripts/clients/sng-grant-thornton/sng_upload_documents.py --apply
```

### 6) Fotos (opcional)

```bash
set UC_UI_EMAIL=...
set UC_UI_PASSWORD=...
python uc.py --client sng-grant-thornton demo photos --apply
```

### 7) Roteiro

Abra `DEMO_SCRIPT.md` (~10–12 min, frente visual).

## Scripts oficiais vs probes

| Oficial | Pasta / ficheiro |
|---------|------------------|
| Inventário, seed, PDFs, fotos, rename, cleanup | `scripts/clients/sng-grant-thornton/sng_*.py` |
| Probes UI/GraphQL (não usar na demo) | `scripts/clients/sng-grant-thornton/_probes/` |

## O que esta wave prepara

- Legal entities: SNG Grant Thornton Inc. + Advisory (ZAR)
- 8 locations SA (Midrand main)
- 5 times (Executive, Assurance, Tax, Advisory, People & Culture)
- Cast SA (Agnes, Neridha, EXCO, trainee Lerato, managers)
- 5 announcements com capa roxa
- 3 PDFs demo (P&C welcome, Discover Your Purple, SAICA checklist)

## Nota rápida — Legal entities (ajuste manual de 2 minutos)

A API **cria** legal entities SNG, mas **não consegue**:
- renomear Barcelona / Valencia / France
- mover pessoas para a nova entity (erro: *só pelo contract legal entity change flow*)

Por isso a tela mostra SNG com **0 employees** e as antigas ainda cheias.

### O que fazer no painel Factorial (ordem importante)

1. Abra **Settings → Legal entities** (ou Organization → Legal entities).
2. Nas duas SNG com **0 employees**, clique na engrenagem → **Delete** (se o botão existir).  
   - `SNG Grant Thornton Inc.` (vazia)  
   - `SNG Grant Thornton Advisory` (vazia)
3. Abra a engrenagem de **Barcelona Legal entity** → edite o nome para **SNG Grant Thornton Inc.** (e país ZA / moeda ZAR se o formulário deixar).
4. Renomeie **Valencia Legal entity** → **SNG Grant Thornton Advisory**.
5. Renomeie **France Entity** → **(Archive) France Entity**.
6. Dê refresh (F5).

Assim a entidade principal fica com ~43 pessoas e a Advisory com ~4 — demo visualmente correta.

## Fora do escopo (agora)

Performance CA2025, leave ITC/APC, payroll Two-Pot, EEA2/EEA4, ATS completo, logo Settings, October Health SSO.
