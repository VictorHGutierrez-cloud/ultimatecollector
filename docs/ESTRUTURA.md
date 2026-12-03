# Estrutura do Repositório

## Personalizar demos

Playbook completo (Wave 1, limitações API, fotos, MCP SQL):

**[docs/guides/DEMO_PERSONALIZATION_PLAYBOOK.md](guides/DEMO_PERSONALIZATION_PLAYBOOK.md)**

Mapa de clientes (pasta → company_id → história): **[docs/CLIENTS.md](CLIENTS.md)**

Índice de guias: [docs/guides/README.md](guides/README.md)

## Mapa visual

```
Ultimate_Collector_Limpo/
├── app/                           ← APP DESKTOP (CustomTkinter)
│   ├── main.py                    ← python app/main.py
│   ├── ui/
│   │   ├── app_window.py
│   │   ├── token_panel.py
│   │   ├── collect_panel.py
│   │   ├── send_panel.py
│   │   ├── seed_panel.py
│   │   ├── log_panel.py
│   │   └── catalog/               ← editor do catalog.json
│   └── services/
│       ├── threading_runner.py
│       └── catalog_service.py
│
├── build/                         ← gerar .exe
│   ├── build_exe.bat
│   ├── create_shortcut.ps1
│   ├── ultimate_collector.spec
│   └── README_BUILD.md
│
├── uc.py                          ← CLI principal
├── ultimate_collector.py          ← atalho menu sandbox
│
├── ultimate_collector/            ← pacote Python
│   ├── cli.py
│   ├── sandbox_menu.py
│   ├── services/sandbox_runner.py ← usado pelo app e CLI
│   ├── core/
│   │   ├── client_config.py       ← create_client_from_token, activate_client
│   │   ├── config.py
│   │   ├── paths.py
│   │   └── api_client.py
│   ├── collectors/
│   └── senders/
│
├── clients/                       ← sandboxes / demos
│   ├── _template_wave1/           ← esqueleto nova demo Wave 1
│   ├── sng-grant-thornton/        ← template ouro Wave 1 (SA)
│   ├── glovo-sibasi/              ← Kibanda (Brenda); pasta ≠ história
│   ├── szv/                       ← seed profundo (app Demo)
│   ├── liat-air/
│   ├── statistic-institute/
│   ├── cdh-malawi/
│   ├── africa/
│   ├── ibero/
│   └── presales/
│
├── scripts/clients/{id}/          ← inventory / seed_front / upload (+ _probes/)
├── queries/
│   ├── shared/                    ← SQL reutilizável
│   ├── clients/{id}/              ← SQL por sandbox (ex. STATIN jamaica-vacation)
│   └── README.md
├── references/
│   ├── factorial/                 ← ANSA, Feature Map F25
│   ├── document-templates/
│   ├── images/
│   └── clients/                   ← materiais por conta (ex. grupoq)
├── docs/
│   ├── ESTRUTURA.md               ← este ficheiro
│   ├── guides/                    ← playbook + ops
│   └── factorial-help/            ← pack produto Factorial
├── config/
├── assets/oas/
├── build/previews/                ← artefactos PDF (regeneráveis; ver .gitignore)
├── tools/                         ← utilitários dev pontuais (não confundir com ultimate_collector/tools)
├── data/clients/{id}/raw/
└── dist/UltimateCollector/        ← .exe gerado (após build)
```

## Comandos por tarefa

| Tarefa | Comando |
|--------|---------|
| App desktop (dev) | `python app/main.py` |
| Gerar .exe | `build\build_exe.bat` |
| Menu sandbox CLI | `python uc.py menu` |
| Listar clientes | `python uc.py clients list` |
| Validar token | `python uc.py --client africa verify-token` |
| Coletar | `python uc.py --client africa collect employees` |
| Seed SZV (app/CLI) | `python uc.py --client szv seed --dry-run` |
| Wave 1 list / check | `python uc.py demo list` · `python uc.py --client sng-grant-thornton demo check` |
| Seed frente Wave 1 | `python uc.py --client sng-grant-thornton demo front --dry-run` |
| Fotos Wave 1 | `python uc.py --client sng-grant-thornton demo photos --apply` |
| Seed frente (path direto) | `python scripts/clients/sng-grant-thornton/sng_seed_front.py --dry-run` |

## Perfil de cliente (`profile.json`)

Cada cliente tem `clients/{id}/profile.json` com `company_id`, API, secrets e features (`collect`, `send`, `seed`).

## Adicionar novo cliente

### Caminho recomendado (demo Wave 1)

1. App desktop → **Novo cliente (pelo token)** *ou* `create_client_from_token` *ou* copia `clients/_template_wave1/`
2. Segue o [playbook de personalização](guides/DEMO_PERSONALIZATION_PLAYBOOK.md)
3. Copia o estilo de `clients/sng-grant-thornton/` ou `clients/glovo-sibasi/` (Kibanda)
4. Lembra: seed do app = SZV; Wave 1 = `*_seed_front.py` (ver [CLIENTS.md](CLIENTS.md))

### Caminho mínimo (só pasta + token)

1. Cria `clients/novo_cliente/profile.json`
2. Cria `clients/novo_cliente/secrets/` com token
3. Roda `python uc.py clients list`
4. Testa: `python uc.py --client novo_cliente verify-token`
5. No app desktop o cliente aparece no dropdown automaticamente
