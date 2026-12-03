# Estudo de ROI — Factorial × Security Associates

**Cliente:** Security Associates Limited · Bermuda · ~200 colaboradores  
**Moeda:** USD  
**Tom:** proposta Factorial para o cliente (não brochure do site da SA)  
**Fonte call:** `security-associates-bermudaasset/security associates.txt`  
**Capacidades:** Feature Map F25 (Documents, Core workflows, Time Tracking, Time Off, Trainings/LMS, Performance)

---

## 1. Resumo executivo

A SA já gere tempo (férias, sick, clock) em **TCP**. O gap confirmado na call é **document management** (filing cabinets + chase), com **appraisals** e **treino RUSO** ainda manuais.

Factorial fecha esse espectro num único portal. Pacote comercial default: **Consulting PRO Enterprise** ($7.4/seat) + **LMS** ($1.6/seat) × **200 seats**.

| | Lista | Black Friday (−30%) |
|--|------:|--------------------:|
| Mensal | **USD 1.800** | **USD 1.260** |
| Anual | **USD 21.600** | **USD 15.120** |
| Benefício base (50 h × $28) | USD 1.400 / mês | idem |
| ROI ano 1 | **~78%** | **~111%** |
| Payback | **~15 meses** | **~11 meses** |

A proposta HTML tem calculadora dinâmica (seats + LMS + add-ons); o ROI usa o total gerado, não um valor inventado.

---

## 2. Dores da negociação (call)

1. Chase de documentos / filing cabinets  
2. Appraisals em papel que atrasam  
3. RUSO por email + ficheiro  
4. TCP cobre time, mas não o resto do HR  
5. Adoção mobile para oficiais menos “tech-heavy”

---

## 3. Stack atual (resumo)

| Área | Hoje | Status |
|------|------|--------|
| Time off / clock | TCP | Working |
| Scheduling | App dedicada | Partial |
| Documents | Cabinets | Gap |
| Onboarding pack | Print / chase | Gap |
| RUSO training | Email + file | Manual |
| Payroll | Contador externo | External |
| Performance | Paper | Gap |

---

## 4. Solução Factorial (Feature → Benefit → Impact)

| Módulo (F25) | Resolve | Impacto |
|--------------|---------|---------|
| **Documents** (e-sign, pastas, bulk, templates, tasks no OB) | Chase + cabinets | Ficheiro digital; incompletos filtráveis |
| **Automations / onboarding tasks** | Day-zero papel | Pack no telemóvel; pending visível |
| **Time Tracking** (mobile, geo, timesheets, overtime) | Paridade/upgrade vs TCP | Dados limpos para Ops + accountant |
| **Time Off** (mobile, multi-approval, anexos, counters) | Fluxo já conhecido | Integrado ao mesmo perfil |
| **Trainings + LMS** (tests, completion, certificates) | RUSO manual | Evidência de compliance |
| **Performance** (cycles, reminders, agreements) | Appraisals papel | Ciclos que não escorregam |

**Extra leve:** Compensation / payslips em bulk para o accountant; **One** (AI) para perguntas a policies/time — alinhado à conversa Workday/AI na call.  
**Fora deste deal:** dump de Procurement, CRM, Benefits ES, etc.

---

## 5. Assumptions ROI

| Parâmetro | Default | Editável no HTML |
|-----------|---------|------------------|
| Horas poupadas / mês | 50 | Sim |
| Custo / hora escritório | USD 28 | Sim |
| Lista | 2.000 / mês | Fixo |
| Black Friday | −30% → 1.400 | Toggle |

---

## 6. Objeções

| Objeção | Resposta |
|---------|----------|
| App complexa | Já usam TCP; vídeos + UX simples; Ops valida no terreno |
| TCP cobre time | ROI = docs + treino + performance |
| CFO | Payback live + Black Friday |
| Mudança | Faseado: Documents → time → training |

---

## 7. Proposta interativa

[`roi-proposta/`](roi-proposta/) — identidade **Factorial** (indigo/coral); logo SA discreto na nav; calculadora Black Friday.
