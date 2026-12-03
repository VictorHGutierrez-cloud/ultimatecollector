#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CLI unificado do Ultimate Collector.

Exemplos:
  python -m ultimate_collector clients list
  python -m ultimate_collector --client africa verify-token
  python -m ultimate_collector --client africa collect employees
  python -m ultimate_collector --client szv seed --dry-run
  python -m ultimate_collector --client sng-grant-thornton demo front --dry-run
  python -m ultimate_collector --client sng-grant-thornton demo check
  python -m ultimate_collector menu
"""

from __future__ import annotations

import argparse
import sys

from ultimate_collector.core.client_config import (
    activate_client,
    list_clients,
    load_profile,
)
from ultimate_collector.core.paths import PROJECT_ROOT
from ultimate_collector.services import demo_front


def _ensure_project_root() -> None:
    root = str(PROJECT_ROOT)
    if root not in sys.path:
        sys.path.insert(0, root)


def cmd_clients_list(_args: argparse.Namespace) -> int:
    clients = list_clients()
    if not clients:
        print("Nenhum cliente encontrado em clients/*/profile.json")
        return 1
    print("Clientes sandbox disponíveis:\n")
    for cid in clients:
        profile = load_profile(cid)
        seed = "sim" if profile.features.get("seed") else "nao"
        print(f"  {cid:12} {profile.name} (company {profile.company_id}) [seed: {seed}]")
    return 0


def cmd_clients_create(args: argparse.Namespace) -> int:
    from ultimate_collector.services.sandbox_runner import SandboxRunner

    try:
        result = SandboxRunner.create_from_token(
            api_key=args.token,
            display_name=args.name or None,
            client_id=args.client_id or None,
            auth_type=args.auth,
            base_url=args.url,
        )
    except Exception as exc:
        print(f"ERRO: {exc}")
        return 1

    action = "atualizado" if result.get("updated") else "criado"
    print(f"Cliente {action}: {result['client_id']}")
    print(f"Company ID: {result['company_id']}")
    print(f"Profile: {result['profile_path']}")
    print(f"Token:   {result['token_path']}")
    return 0


def cmd_verify_token(args: argparse.Namespace) -> int:
    from ultimate_collector.services.sandbox_runner import SandboxRunner

    result = SandboxRunner.verify_token(args.client)
    return 0 if result["has_token"] and result["match"] and result["connection_ok"] else 1


def cmd_collect(args: argparse.Namespace) -> int:
    from ultimate_collector.services.sandbox_runner import SandboxRunner

    return SandboxRunner.collect(args.client, categories=args.categories or None)


def cmd_send(args: argparse.Namespace) -> int:
    from ultimate_collector.services.sandbox_runner import SandboxRunner

    return SandboxRunner.send_attendance(args.client, employee_ids=args.employees)


def cmd_seed(args: argparse.Namespace) -> int:
    from ultimate_collector.services.sandbox_runner import SandboxRunner

    return SandboxRunner.seed_demo(args.client, apply=bool(args.apply))


def cmd_demo_list(_args: argparse.Namespace) -> int:
    rows = demo_front.list_wave1()
    if not rows:
        print("Nenhum cliente Wave 1 registado.")
        return 1
    print("Clientes Wave 1 (demo front):\n")
    for cfg in rows:
        print(f"  {cfg.client_id:22} {cfg.story}")
        print(f"    seed:       {cfg.seed_script}")
        print(f"    inventory:  {cfg.inventory_script}")
    print("\nExemplos:")
    print("  python uc.py --client sng-grant-thornton demo front --dry-run")
    print("  python uc.py --client sng-grant-thornton demo check")
    print("  python uc.py --client sng-grant-thornton demo photos --apply")
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    action = getattr(args, "demo_cmd", None)
    if action == "list":
        return cmd_demo_list(args)
    if not args.client:
        print("ERRO: demo requer --client (exceto 'demo list')")
        return 1
    if action == "inventory":
        return demo_front.run_inventory(args.client)
    if action == "front":
        apply = bool(getattr(args, "apply", False))
        if not apply and not getattr(args, "dry_run", False):
            # default dry-run
            apply = False
        if apply and getattr(args, "dry_run", False):
            print("ERRO: usa so --dry-run OU --apply")
            return 2
        return demo_front.run_front_seed(args.client, apply=apply)
    if action == "docs":
        return demo_front.run_upload_docs(args.client, apply=bool(getattr(args, "apply", False)))
    if action == "check":
        return demo_front.run_sanity_check(args.client)
    if action == "photos":
        return demo_front.run_photos(
            args.client,
            apply=bool(getattr(args, "apply", False)),
            all_employees=bool(getattr(args, "all_employees", False)),
            limit=int(getattr(args, "limit", 0) or 0),
            only=str(getattr(args, "only", "") or ""),
        )
    print("ERRO: subcomando demo desconhecido. Usa: list|inventory|front|docs|check|photos")
    return 2


def cmd_menu(_args: argparse.Namespace) -> int:
    from ultimate_collector.sandbox_menu import run_sandbox_menu

    return run_sandbox_menu()


def cmd_info(args: argparse.Namespace) -> int:
    profile = activate_client(args.client)
    print(f"ID:       {profile.id}")
    print(f"Nome:     {profile.name}")
    print(f"Company:  {profile.company_id}")
    print(f"API:      {profile.api.get('provider')} @ {profile.api.get('base_url')}")
    print(f"Dados:    {profile.data_path}")
    print(f"Collect:  {', '.join(profile.features.get('collect', []))}")
    print(f"Send:     {', '.join(profile.features.get('send', []))}")
    print(f"Seed:     {'sim' if profile.features.get('seed') else 'nao'}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ultimate_collector",
        description="Ultimate Collector - sandbox editor CLI",
    )
    parser.add_argument(
        "--client", "-c",
        help="ID do cliente sandbox (africa, szv, ibero, presales)",
    )

    sub = parser.add_subparsers(dest="command")

    clients_parser = sub.add_parser("clients", help="Gerenciar clientes")
    clients_sub = clients_parser.add_subparsers(dest="clients_cmd")
    cl = clients_sub.add_parser("list", help="Listar clientes")
    cl.set_defaults(func=cmd_clients_list)

    cc = clients_sub.add_parser("create", help="Criar cliente a partir da API key")
    cc.add_argument("--token", required=True, help="API key JWT")
    cc.add_argument("--name", default="", help="Nome amigavel")
    cc.add_argument("--id", dest="client_id", default="", help="ID curto opcional")
    cc.add_argument("--auth", default="x-api-key", choices=["x-api-key", "bearer"])
    cc.add_argument("--url", default="https://api.eu2.demo.factorial.dev")
    cc.set_defaults(func=cmd_clients_create)

    sub.add_parser("menu", help="Menu interativo").set_defaults(func=cmd_menu)

    p = sub.add_parser("verify-token", help="Validar token")
    p.set_defaults(func=cmd_verify_token)

    p = sub.add_parser("info", help="Perfil do cliente")
    p.set_defaults(func=cmd_info)

    p = sub.add_parser("collect", help="Coletar dados")
    p.add_argument("categories", nargs="*", help="Categorias")
    p.set_defaults(func=cmd_collect)

    p = sub.add_parser("send", help="Enviar presenca")
    p.add_argument("--employees", type=lambda s: [int(x) for x in s.split(",")])
    p.set_defaults(func=cmd_send)

    p = sub.add_parser("seed", help="Popular sandbox demo (profundo / SZV)")
    p.add_argument("--dry-run", action="store_true", help="Simular (padrao)")
    p.add_argument("--apply", action="store_true", help="Aplicar de verdade")
    p.set_defaults(func=cmd_seed)

    demo = sub.add_parser("demo", help="Wave 1: front seed, check, fotos")
    demo_sub = demo.add_subparsers(dest="demo_cmd")
    dl = demo_sub.add_parser("list", help="Listar clientes Wave 1")
    dl.set_defaults(func=cmd_demo_list)
    for name, help_txt in (
        ("inventory", "Correr inventário Wave 1"),
        ("front", "Seed frente (catalog → API)"),
        ("docs", "Upload documentos demo"),
        ("check", "Sanity check (pronto para a call?)"),
        ("photos", "Upload fotos de perfil (sessão UI)"),
    ):
        dp = demo_sub.add_parser(name, help=help_txt)
        if name in ("front", "docs"):
            dp.add_argument("--dry-run", action="store_true", help="Simular / listar")
            dp.add_argument("--apply", action="store_true", help="Aplicar de verdade")
        if name == "photos":
            dp.add_argument("--apply", action="store_true", required=True)
            dp.add_argument("--all-employees", action="store_true")
            dp.add_argument("--limit", type=int, default=0)
            dp.add_argument("--only", type=str, default="")
        dp.set_defaults(func=cmd_demo)

    return parser


def main(argv: list[str] | None = None) -> int:
    _ensure_project_root()
    argv = list(argv if argv is not None else sys.argv[1:])

    if not argv:
        build_parser().print_help()
        return 0

    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "clients":
        if args.clients_cmd == "list":
            return cmd_clients_list(args)
        if args.clients_cmd == "create":
            return cmd_clients_create(args)
        parser.parse_args(["clients", "--help"])
        return 0

    if args.command == "demo":
        if not getattr(args, "demo_cmd", None):
            parser.parse_args(["demo", "--help"])
            return 0
        return cmd_demo(args)

    needs_client = {"verify-token", "info", "collect", "send", "seed"}
    if args.command in needs_client and not args.client:
        print(f"ERRO: comando '{args.command}' requer --client")
        return 1

    if hasattr(args, "func"):
        return args.func(args)

    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
