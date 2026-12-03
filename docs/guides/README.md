# Guias operacionais (`docs/guides`)

Índice rápido: o que **usar hoje** vs o que é **legado** (desatualizado em relação à estrutura atual do repo).

## Usar agora

| Guia | Para quê |
|------|----------|
| [DEMO_PERSONALIZATION_PLAYBOOK.md](DEMO_PERSONALIZATION_PLAYBOOK.md) | **Principal** — personalizar sandbox demo (Wave 1), limitações API, fotos, MCP SQL |
| [../CLIENTS.md](../CLIENTS.md) | Mapa de pastas ↔ company_id ↔ história + **dois caminhos de seed** |
| [../../clients/_template_wave1/](../../clients/_template_wave1/) | Esqueleto para nova demo Wave 1 |
| [GUIA_ATUALIZACAO_NOMES_AFRICANOS.md](GUIA_ATUALIZACAO_NOMES_AFRICANOS.md) | Renomear pessoas para nomes regionais |
| [PASSO_A_PASSO_OAUTH2_FACTORIAL.md](PASSO_A_PASSO_OAUTH2_FACTORIAL.md) | OAuth2 Factorial |
| [COMO_USAR_ATTENDANCE_SENDER.md](COMO_USAR_ATTENDANCE_SENDER.md) | Enviar clock in/out |
| [GUIA_DEBUG_ATTENDANCE_SENDER.md](GUIA_DEBUG_ATTENDANCE_SENDER.md) | Debug do attendance sender |

## Documentação relacionada (fora desta pasta)

| Path | Para quê |
|------|----------|
| [docs/ESTRUTURA.md](../ESTRUTURA.md) | Mapa do repositório + comandos CLI |
| [docs/factorial-help/](../factorial-help/) | Pack de produto Factorial (Help Center) — não é seed |
| [README.md](../../README.md) | Entrada do projeto (app, CLI, dados) |
| Templates cliente | `clients/sng-grant-thornton/README.md`, `clients/glovo-sibasi/README.md` |

## Legado — ler com cuidado

Estes ficheiros descrevem reestruturações antigas e podem contradizer o layout atual (`clients/`, `uc.py`, app desktop). **Não apagar**; preferir o playbook + `docs/ESTRUTURA.md`.

| Guia | Nota |
|------|------|
| [NOVA_ESTRUTURA.md](NOVA_ESTRUTURA.md) | Desatualizado vs estrutura atual |
| [REESTRUTURACAO_COMPLETA.md](REESTRUTURACAO_COMPLETA.md) | Histórico de migração |
| [GUIA_AUTOMATIZACAO_COMPLETA.md](GUIA_AUTOMATIZACAO_COMPLETA.md) | Automação antiga; validar contra scripts atuais |
