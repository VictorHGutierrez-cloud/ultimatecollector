# Security Associates — pasta do cliente

Foco atual: **estudo de ROI + proposta HTML Factorial-first** para Security Associates Bermuda (~200 colaboradores). Identidade Factorial dominante; cliente só como contexto da negociação.

## ROI / proposta comercial

| Ficheiro / pasta | Função |
|------------------|--------|
| [`ROI_STUDY.md`](ROI_STUDY.md) | Extração da call + números lista vs Black Friday |
| [`roi-proposta/`](roi-proposta/) | Site interativo (Node + React) — ver README lá dentro |
| `security-associates-bermudaasset/security associates.txt` | Transcrição da discovery |

### Ver a proposta no PC

```powershell
cd "clients\security-associates-bermuda\roi-proposta"
npm install
npm run dev
```

Abre `http://localhost:5180` no browser.

## Esqueleto Wave 1 (sandbox Factorial — opcional / depois)

| Ficheiro / pasta | Função |
|------------------|--------|
| `profile.json` | Identidade do cliente |
| `catalog.json` | Receita da demo — campos `REPLACE` |
| `api_helpers.py` | Ligação à API |
| `DEMO_SCRIPT.md` | Roteiro da call demo |
| `secrets/` | API key (`seutoken.txt`) |
| `run_log/` | Logs |

Playbook de demo: [docs/guides/DEMO_PERSONALIZATION_PLAYBOOK.md](../../docs/guides/DEMO_PERSONALIZATION_PLAYBOOK.md)
