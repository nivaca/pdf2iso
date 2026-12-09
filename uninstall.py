#!/usr/bin/env python3
# pdf2iso: Copyright (C) 2026 Nicolas Vaughan <nicolasvaughan@proton.me>
# SPDX-License-Identifier: GPL-3.0-or-later (see LICENCE.txt)
"""Quita la orden pdf2iso que hizo install.py: el enlace en ~/bin o en ~/.local/bin,
pero solo si apunta a esta copia.

    ./uninstall.py

(Es lo mismo que ./install.py --uninstall. Esta carpeta queda como está.)
"""

import argparse
import sys

# sin __pycache__ en la carpeta del programa
sys.dont_write_bytecode = True
import install  # noqa: E402


def main(argv: list[str] | None = None) -> None:
    # sin opciones propias: solo --help, en inglés
    parser = argparse.ArgumentParser(prog="uninstall.py", description=install.UNINSTALL_HELP)
    parser.parse_args(argv)
    try:
        install.uninstall()
    except OSError as e:
        # same as install.py: one line, no traceback
        install.die(str(e))


if __name__ == "__main__":
    main()
