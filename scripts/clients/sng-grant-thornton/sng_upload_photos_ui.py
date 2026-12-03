#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Wrapper SNG → script partilhado de fotos.

Preferido:
  python scripts/shared/upload_avatars_session.py --client sng-grant-thornton --apply
  python uc.py --client sng-grant-thornton demo photos --apply

Credenciais: UC_UI_EMAIL / UC_UI_PASSWORD (ou SNG_UI_*).
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SHARED = ROOT / "scripts" / "shared" / "upload_avatars_session.py"


def main() -> int:
    spec = importlib.util.spec_from_file_location("upload_avatars_session", SHARED)
    if spec is None or spec.loader is None:
        print(f"ERRO: nao encontrei {SHARED}")
        return 2
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    argv = list(sys.argv[1:])
    if "--client" not in argv and "-c" not in argv:
        argv = ["--client", "sng-grant-thornton", *argv]
    return int(mod.main(argv))


if __name__ == "__main__":
    raise SystemExit(main())
