#!/usr/bin/env python3
# pdf2iso: Copyright (C) 2026 Nicolas Vaughan <nicolasvaughan@proton.me>
# SPDX-License-Identifier: GPL-3.0-or-later (see LICENCE.txt)
"""Instala pdf2iso como una orden para el usuario actual (Linux), o la quita:

    ./install.py               enlaza ~/bin/pdf2iso (o ~/.local/bin/...)
    ./install.py --uninstall   quita ese enlace (lo mismo que ./uninstall.py)

La orden es un enlace simbólico a pdf2iso.py, en esta carpeta, así que la carpeta
debe quedarse donde está; si se mueve, hay que volver a correr ./install.py. El
enlace va en ~/bin si esa carpeta existe, y si no en ~/.local/bin (que se crea si
hace falta). No se copia nada, y nada necesita permisos de administrador.

Reemplaza a install.sh, que hacía lo mismo hasta la versión 2.1.3.
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

if sys.version_info < (3, 14):
    sys.exit("pdf2iso needs Python 3.14 or later")

NAME = "pdf2iso"
# la carpeta real, con los enlaces resueltos (como `pwd -P`)
HERE = Path(os.path.realpath(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = HERE / f"{NAME}.py"

# English, for --help
INSTALL_HELP = f"""\
Install {NAME} as a command for this user (Linux):

    ./install.py               link ~/bin/{NAME} (or ~/.local/bin/...)
    ./install.py --uninstall   remove that link (the same as ./uninstall.py)

The command is a symbolic link to {NAME}.py in this folder, so
the folder must stay where it is; after moving it, run ./install.py
again.  The link goes in ~/bin if that folder exists, and otherwise in
~/.local/bin (made if need be).  Nothing is copied, and nothing needs
root."""
UNINSTALL_HELP = f"""\
Remove the command {NAME} made by ./install.py (the link in ~/bin or
~/.local/bin), if it points to this copy.  This folder is left as it is."""


def die(message: str) -> None:
    """Error message with the name of the installer, and exit status 1."""
    print(f"install.py: {message}", file=sys.stderr)
    sys.exit(1)


def bin_folder(home: Path | None = None) -> Path:
    """~/bin si existe (aunque sea un enlace a una carpeta); si no, ~/.local/bin."""
    home = Path.home() if home is None else home
    return home / "bin" if (home / "bin").is_dir() else home / ".local" / "bin"


def points_here(link: Path, script: Path = SCRIPT) -> bool:
    """¿Es LINK un enlace que lleva (quizá por otros enlaces) a esta copia del script?"""
    return link.is_symlink() and os.path.realpath(link) == os.path.realpath(script)


def make_executable(path: Path) -> None:
    """Like `chmod +x`: x for everyone, except what the umask takes away."""
    # la umask solo se puede leer cambiándola: se pone y se devuelve enseguida
    umask = os.umask(0)
    os.umask(umask)
    mode = path.stat().st_mode
    path.chmod(mode | (0o111 & ~umask))


def link_to(script: Path, link: Path) -> None:
    """Pone LINK -> SCRIPT, reemplazando un enlace que ya esté (como `ln -sfn`)."""
    # el enlace nuevo se hace al lado y luego toma el lugar del viejo, de una vez
    tmp = link.with_name(f".{link.name}.{os.getpid()}.tmp")
    tmp.unlink(missing_ok=True)
    tmp.symlink_to(script)
    os.replace(tmp, link)


def path_note(folder: Path) -> None:
    """Dice cómo añadir FOLDER al PATH, si no está en él."""
    # the same test as the shell's case ":$PATH:" in *":$BIN:"*
    if f":{folder}:" in f":{os.environ.get('PATH', '')}:":
        return
    print()
    print(f"Note: {folder} is not in your PATH, so the shell will not find")
    print(f"{NAME} yet.  Add it, for example with this line at the end of")
    print("~/.bashrc (or the file of your shell), and open a new terminal:")
    print()
    print(f'    export PATH="{folder}:$PATH"')


def try_it(link: Path, script: Path) -> None:
    """Corre LINK --version: así se comprueban Python y pikepdf (Ghostscript se
    comprueba al convertir un archivo). Si no arranca, sale con 1."""
    print()
    try:
        done = subprocess.run([str(link), "--version"], stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, text=True, errors="replace")
        ok, out = done.returncode == 0, done.stdout
    except OSError as e:
        # e.g. a bad interpreter line: the shell would say it cannot execute it
        ok, out = False, str(e)
    # como $(...): sin los saltos de línea del final
    out = out.rstrip("\n")
    if ok:
        print(f"Installed: {out}.  Try: {NAME} --help")
        return
    print("The link is in place, but the program does not start yet:")
    # cada línea de la salida, con sangría (una vacía también, como `echo | sed`)
    for line in out.split("\n"):
        print(f"    {line}")
    if shutil.which("uv"):
        print(f"uv is installed: 'uv run {script}' works with a Python of its own.")
    sys.exit(1)


def verapdf_warning(folder: Path) -> None:
    """veraPDF es opcional, pero sin él los PDF/A no se validan."""
    own = folder / "verapdf"
    # the command on the PATH, or one next to the link
    if shutil.which("verapdf") or (own.is_file() and os.access(own, os.X_OK)):
        return
    print()
    print(f"Warning: veraPDF was not found, so {NAME} will convert to PDF/A")
    print("without validating the result (and --validate will refuse to run).")
    print("Install it from https://verapdf.org/software/ and put the verapdf")
    print("command in your PATH, or give its path with --verapdf.")


def install(script: Path = SCRIPT, home: Path | None = None) -> None:
    """Hace el enlace (o lo deja, si ya está bien), avisa de lo que falte y lo prueba."""
    folder = bin_folder(home)
    link = folder / NAME
    if not script.is_file():
        die(f"there is no {script}")
    make_executable(script)
    folder.mkdir(parents=True, exist_ok=True)

    # tres casos: ya apunta aquí, es otro enlace, o hay un archivo de verdad
    if points_here(link, script):
        print(f"{link} already points to {script}.")
    elif link.is_symlink():
        print(f"Replacing {link} (it pointed to {os.readlink(link)}).")
        link_to(script, link)
    elif link.exists():
        die(f"{link} exists and is not a link; remove it first if it can go")
    else:
        link.symlink_to(script)
        print(f"Linked {link} -> {script}.")

    path_note(folder)
    try_it(link, script)
    verapdf_warning(folder)


def uninstall(script: Path = SCRIPT, home: Path | None = None) -> None:
    """Quita el enlace, pero solo si apunta a esta copia."""
    link = bin_folder(home) / NAME
    if points_here(link, script):
        link.unlink()
        print(f"Removed {link}.")
    # is_symlink(): a broken link counts as something in the way
    elif link.exists() or link.is_symlink():
        die(f"{link} does not point to this copy ({script}); left alone")
    else:
        print(f"There is no {link}; nothing to do.")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="install.py", description=INSTALL_HELP,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--uninstall", action="store_true",
                        help="remove the link instead (the same as ./uninstall.py)")
    args = parser.parse_args(argv)
    try:
        if args.uninstall:
            uninstall()
        else:
            install()
    except OSError as e:
        # un error del sistema (permisos, disco lleno...) en una línea, sin traza
        die(str(e))


if __name__ == "__main__":
    main()
