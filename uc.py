#!/usr/bin/env python3
"""
Atalho principal na raiz do projeto.

Exemplos:
  python uc.py menu
  python uc.py clients list
  python uc.py --client africa verify-token
  python uc.py --client sng-grant-thornton demo front --dry-run
  python uc.py --client sng-grant-thornton demo check
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from ultimate_collector.cli import main

raise SystemExit(main())
