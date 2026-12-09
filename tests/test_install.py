"""Pruebas de install.py y uninstall.py: dónde va el enlace, qué se hace con lo que ya hay en su lugar,
los avisos (PATH, veraPDF) y la prueba final del programa. Todo en carpetas temporales, con un HOME y
un PATH de la prueba y un pdf2iso.py falso: nunca la carpeta personal del usuario."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import install  # noqa: E402

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="the installer is for Linux")


@pytest.fixture
def home(tmp_path, monkeypatch):
    """Un HOME vacío, y un PATH con solo las órdenes del sistema (sin veraPDF ni uv)."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("PATH", "/usr/bin:/bin")
    return home


def fake_program(folder: Path, works: bool = True) -> Path:
    """A pdf2iso.py that only answers --version (or fails), not executable yet."""
    folder.mkdir(parents=True, exist_ok=True)
    script = folder / "pdf2iso.py"
    body = 'echo "pdf2iso 9.9"' if works else 'echo "no pikepdf" >&2; exit 3'
    script.write_text(f"#!/bin/sh\n{body}\n")
    script.chmod(0o644)
    return script


@pytest.fixture
def script(tmp_path):
    return fake_program(tmp_path / "prog")


def test_local_bin_when_there_is_no_bin(home, script, capsys):
    install.install(script, home)
    link = home / ".local" / "bin" / "pdf2iso"
    assert link.is_symlink() and os.readlink(link) == str(script)
    # chmod +x, as before
    assert os.access(script, os.X_OK)
    out = capsys.readouterr().out
    assert f"Linked {link} -> {script}." in out
    assert "Installed: pdf2iso 9.9.  Try: pdf2iso --help" in out


def test_bin_when_it_exists(home, script):
    (home / "bin").mkdir()
    install.install(script, home)
    assert (home / "bin" / "pdf2iso").is_symlink()
    assert not (home / ".local").exists()


def test_bin_through_a_link(home, script, tmp_path):
    # ~/bin como enlace a otra carpeta cuenta como ~/bin
    real = tmp_path / "real-bin"
    real.mkdir()
    (home / "bin").symlink_to(real)
    install.install(script, home)
    assert (real / "pdf2iso").is_symlink()


def test_bin_that_is_a_file(home, script):
    (home / "bin").write_text("not a folder")
    assert install.bin_folder(home) == home / ".local" / "bin"


def test_already_there(home, script, capsys):
    (home / "bin").mkdir()
    link = home / "bin" / "pdf2iso"
    link.symlink_to(script)
    install.install(script, home)
    assert f"{link} already points to {script}." in capsys.readouterr().out
    assert os.readlink(link) == str(script)


@pytest.mark.parametrize("target", ["other.py", "gone.py"])
def test_other_link_replaced(home, script, target, capsys):
    # un enlace a otra copia, o roto, se reemplaza
    (home / "other.py").write_text("#!/bin/sh\n")
    (home / "bin").mkdir()
    link = home / "bin" / "pdf2iso"
    link.symlink_to(home / target)
    install.install(script, home)
    assert os.readlink(link) == str(script)
    assert f"Replacing {link} (it pointed to {home / target})." in capsys.readouterr().out
    # (no temporary link left behind)
    assert sorted(p.name for p in (home / "bin").iterdir()) == ["pdf2iso"]


@pytest.mark.parametrize("kind", ["file", "folder"])
def test_never_replaces_a_real_file(home, script, kind, capsys):
    (home / "bin").mkdir()
    link = home / "bin" / "pdf2iso"
    link.write_text("mine\n") if kind == "file" else link.mkdir()
    with pytest.raises(SystemExit) as stop:
        install.install(script, home)
    assert stop.value.code == 1
    assert "exists and is not a link" in capsys.readouterr().err
    assert not link.is_symlink()


def test_no_program(home, tmp_path, capsys):
    with pytest.raises(SystemExit) as stop:
        install.install(tmp_path / "nowhere" / "pdf2iso.py", home)
    assert stop.value.code == 1
    assert "install.py: there is no" in capsys.readouterr().err


def test_path_note(home, script, monkeypatch, capsys):
    install.install(script, home)
    folder = home / ".local" / "bin"
    assert f'export PATH="{folder}:$PATH"' in capsys.readouterr().out
    # con la carpeta en el PATH, no hay nota
    monkeypatch.setenv("PATH", f"/usr/bin:{folder}:/bin")
    install.install(script, home)
    assert "not in your PATH" not in capsys.readouterr().out


def test_verapdf_warning(home, script, tmp_path, monkeypatch, capsys):
    (home / "bin").mkdir()
    install.install(script, home)
    assert "Warning: veraPDF was not found" in capsys.readouterr().out
    # one next to the link is enough, if it can run
    vera = home / "bin" / "verapdf"
    vera.write_text("#!/bin/sh\n")
    vera.chmod(0o644)
    install.install(script, home)
    assert "veraPDF was not found" in capsys.readouterr().out
    vera.chmod(0o755)
    install.install(script, home)
    assert "veraPDF" not in capsys.readouterr().out


def test_program_that_does_not_start(home, tmp_path, monkeypatch, capsys):
    script = fake_program(tmp_path / "broken", works=False)
    with pytest.raises(SystemExit) as stop:
        install.install(script, home)
    assert stop.value.code == 1
    out = capsys.readouterr().out
    assert "The link is in place, but the program does not start yet:\n    no pikepdf\n" in out
    assert "uv is installed" not in out
    # con uv en el PATH, se sugiere
    tools = tmp_path / "tools"
    tools.mkdir()
    (tools / "uv").write_text("#!/bin/sh\n")
    (tools / "uv").chmod(0o755)
    monkeypatch.setenv("PATH", f"{tools}:/usr/bin:/bin")
    with pytest.raises(SystemExit):
        install.install(script, home)
    assert f"uv is installed: 'uv run {script}'" in capsys.readouterr().out


def test_uninstall(home, script, capsys):
    install.install(script, home)
    capsys.readouterr()
    link = home / ".local" / "bin" / "pdf2iso"
    install.uninstall(script, home)
    assert not os.path.lexists(link)
    assert capsys.readouterr().out == f"Removed {link}.\n"
    # a second time there is nothing to do
    install.uninstall(script, home)
    assert capsys.readouterr().out == f"There is no {link}; nothing to do.\n"
    assert script.exists()


@pytest.mark.parametrize("kind", ["other", "broken", "file"])
def test_uninstall_leaves_others_alone(home, script, kind, capsys):
    (home / "bin").mkdir()
    link = home / "bin" / "pdf2iso"
    if kind == "file":
        link.write_text("mine\n")
    else:
        other = home / "other.py"
        if kind == "other":
            other.write_text("#!/bin/sh\n")
        link.symlink_to(other)
    with pytest.raises(SystemExit) as stop:
        install.uninstall(script, home)
    assert stop.value.code == 1
    assert "does not point to this copy" in capsys.readouterr().err
    assert os.path.lexists(link)


def run(program: str, *args: str, home: Path) -> subprocess.CompletedProcess:
    """Runs the real script of the project, with HOME in the test."""
    env = {**os.environ, "HOME": str(home), "PATH": "/usr/bin:/bin", "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.run([sys.executable, str(ROOT / program), *args], env=env, capture_output=True,
                          text=True)


def test_uninstall_py_is_install_py_uninstall(home):
    # los dos, sin enlace: nada que hacer, con el mismo mensaje
    a = run("install.py", "--uninstall", home=home)
    b = run("uninstall.py", home=home)
    assert a.returncode == b.returncode == 0
    assert a.stdout == b.stdout == f"There is no {home / '.local' / 'bin' / 'pdf2iso'}; nothing to do.\n"


def test_options(home):
    assert run("install.py", "--help", home=home).returncode == 0
    assert run("uninstall.py", "--help", home=home).returncode == 0
    wrong = run("install.py", "--nothing", home=home)
    assert wrong.returncode == 2 and "usage:" in wrong.stderr
    # nothing was made in HOME
    assert list(home.iterdir()) == []
