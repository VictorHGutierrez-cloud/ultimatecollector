# SMA — esqueleto Wave 1

Pasta local do cliente **SMA** (Spectrum Management Authority, Jamaica). Company ID **209664**. A API key do sandbox está em `secrets/seutoken.txt`.

A frente e o alinhamento das pessoas já foram gravados. Toda a gente ativa está em **SMA Kingston** e numa das 5 divisões. As lojas e as equipas de loja foram apagadas. Os 10 PDFs do cliente estão em Documents. Os nomes de demonstração e as legal entities France / Barcelona / Valencia continuam.

## O que já existe

| Ficheiro / pasta | Função |
|------------------|--------|
| `profile.json` | Identidade do cliente (`id`: `sma`, company `209664`) |
| `catalog.json` | Receita da demo — ainda com campos `REPLACE` (pessoas e locais) |
| `api_helpers.py` | Ligação à API Factorial (já aponta para `sma`) |
| `DEMO_SCRIPT.md` | Roteiro da call — ainda em branco |
| `secrets/seutoken.txt` | API key do sandbox (já guardada) |
| `run_log/` | Logs de inventário e seed |
| `smaasset/` | PDFs do cliente, fotos e capas |

## O que ainda pede uma decisão tua

1. Lista de nomes reais (ou inventados por ti) para substituir os nomes de demonstração.
2. Se queres o ciclo de desempenho, as licenças e as vagas de recrutamento — isso é outra volta, mais funda do que a frente.

Playbook: [docs/guides/DEMO_PERSONALIZATION_PLAYBOOK.md](../../docs/guides/DEMO_PERSONALIZATION_PLAYBOOK.md)
