# DEMO SCRIPT — SNG Grant Thornton · Front-facing

**Sandbox:** company `202659` (perfil `sng-grant-thornton`)  
**Duração:** ~10–12 minutos  
**Foco:** Directory, Locations, Teams, Announcements (+ capas), Documents  
**Fora desta wave:** performance CA2025, payroll Two-Pot, ATS, leave ITC/APC

Briefing: `sng-grant-thorntonasset/BRIEFING_SNG_HRIS.md`

---

## Antes da demo (2 minutos)

1. Abra Factorial no sandbox SNG Grant Thornton.
2. Confirme People: **Agnes Dire** (CEO) e **Neridha Moodley** (People & Culture).
3. Abra **Company announcements** — 5 posts SNG **já com capa** roxa.
4. Abra **Documents** e confira os 3 PDFs SNG.
5. **Legal entities (se ainda aparecer Barcelona/France):** siga o passo a passo no `README.md` — apagar as SNG vazias e renomear Barcelona → Inc. / Valencia → Advisory. A API não move pessoas sozinha.

---

## Click-path (frente visual)

### 1) Org / Locations (~2 min)

- Abra **Locations**.
- Mostre Midrand National HQ + a rede nacional:
  - SNG Midrand National HQ
  - SNG Cape Town
  - SNG Durban
  - SNG Bloemfontein
  - SNG East London
  - SNG Polokwane
  - SNG Rustenburg
  - SNG Thohoyandou
- Frase: *“Mais de mil profissionais em escritórios reais da SNG — a demo já fala África do Sul.”*

### 2) People / Directory (~3 min)

- Abra **Employees / People**.
- Destaque:
  - **Agnes Dire** — CEO
  - **Neridha Moodley** — People & Culture
  - EXCO: Aaron Mthimunye, Alex Philippou, Oupa Mbokodo, Khanyisa Cingo-Ngandu
  - **Lerato Dlamini** — First-Year Trainee (SAICA)
  - Managers regionais: Nomsa (Cape Town), Thabo (Midrand Audit)
- Frase: *“Em 10 segundos o cliente sente SNG Grant Thornton — nomes sul-africanos, não um sandbox genérico.”*

### 3) Teams (~1 min)

- Abra **Teams**.
- Foque nos 5 times que começam com **SNG** (os antigos do sandbox ficaram como `(Archive) …`).
- Mostre Executive, General Assurance, Tax, Advisory, People & Culture, com leads corretos.

### 4) Announcements (~3 min)

- No menu lateral, abra **Announcements** / **Communities** (não a aba Teams).
- Entre no grupo **Company announcements**.
- Os 5 posts SNG devem estar no topo, **com capa roxa**:
  1. Welcome — Ubuntu Bethu
  2. Discover Your Purple
  3. CARE values
  4. Agnes Dire — CEO from 1 July 2026
  5. Level 1 B-BBEE — People & Culture pulse
- Frase: *“Cultura e transformação aparecem no feed — Purple, CARE e Level 1.”*
- Se não aparecer: dê refresh (F5). Se ainda faltar capa, rode  
  `python scripts/clients/sng-grant-thornton/sng_fix_front.py --apply`

### 5) Documents (~2 min)

- Abra **Documents** (company).
- Mostre:
  - `SNG_People_Culture_Welcome_Demo.pdf`
  - `SNG_Discover_Your_Purple_OnePager.pdf`
  - `SNG_SAICA_Trainee_Onboarding_Checklist.pdf`
- Frase: *“Do EVP de graduados ao checklist SAICA — o material já está na casa das pessoas.”*

### 6) Fecho verbal (~1 min)

- “Próximas waves: CA2025 performance, leave ITC/APC, Two-Pot e reporting EEA/B-BBEE.”
- Não abra performance nesta wave.

---

## Como re-seedar (se precisar)

```bash
python scripts/clients/sng-grant-thornton/sng_inventory.py
python scripts/clients/sng-grant-thornton/sng_seed_front.py --dry-run
python scripts/clients/sng-grant-thornton/sng_seed_front.py --apply
python scripts/clients/sng-grant-thornton/sng_upload_documents.py --apply
```
