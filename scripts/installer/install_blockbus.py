#!/usr/bin/env python3
from __future__ import annotations

"""BlockBus installer (cross-platform, stdlib-only).

Goals:
- Detect OS (Windows/Linux).
- Best-effort uninstall older BlockBus (pip + pipx).
- Offer an install method (pipx recommended for CLI).
- Optionally add the right scripts directory to PATH (user-level).
- On Linux, optionally install minimal system prereqs (via sudo, best-effort).

This script is designed to be:
- runnable via `python scripts/installer/install_blockbus.py`
- packable via PyInstaller (onefile)
"""

import argparse
import os
import platform
import shlex
import site
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


def _is_windows() -> bool:
    return platform.system().lower().startswith("win")


def _is_linux() -> bool:
    return platform.system().lower() == "linux"


def _run(cmd: list[str], *, check: bool = False) -> int:
    try:
        p = subprocess.run(cmd, check=check)
        return int(p.returncode)
    except FileNotFoundError:
        return 127
    except subprocess.CalledProcessError as e:
        return int(getattr(e, "returncode", 1) or 1)


def _which(exe: str) -> Optional[str]:
    from shutil import which

    return which(exe)


def _prompt_bool(q: str, default: bool = True, *, non_interactive: bool = False) -> bool:
    if non_interactive:
        return default
    suf = "[Y/n]" if default else "[y/N]"
    while True:
        ans = input(f"{q} {suf} ").strip().lower()
        if not ans:
            return default
        if ans in ("y", "yes"):
            return True
        if ans in ("n", "no"):
            return False


def _prompt_choice(q: str, choices: list[str], default: str, *, non_interactive: bool = False) -> str:
    if non_interactive:
        return default
    ch = "/".join(choices)
    while True:
        ans = input(f"{q} [{ch}] (default: {default}) ").strip().lower()
        if not ans:
            return default
        if ans in choices:
            return ans


def _repo_root_from_here() -> Path:
    # .../scripts/installer/install_blockbus.py
    return Path(__file__).resolve().parents[2]


def _detect_linux_pkg_manager() -> Optional[str]:
    for pm in ("apt-get", "dnf", "yum", "pacman"):
        if _which(pm):
            return pm
    return None


def _linux_install_prereqs(*, non_interactive: bool) -> None:
    pm = _detect_linux_pkg_manager()
    if not pm:
        print("[warn] no supported package manager found (apt/dnf/yum/pacman). Skipping prereqs.")
        return

    if os.geteuid() != 0:
        if not _which("sudo"):
            print("[warn] not root and sudo not found. Skipping prereqs.")
            return
        sudo = ["sudo"]
    else:
        sudo = []

    # Minimal best-effort prereqs.
    if pm == "apt-get":
        cmd = sudo + [pm, "update"]
        _run(cmd)
        cmd = sudo + [pm, "install", "-y", "python3-venv", "python3-pip"]
        _run(cmd)
    elif pm in ("dnf", "yum"):
        cmd = sudo + [pm, "install", "-y", "python3", "python3-pip"]
        _run(cmd)
    elif pm == "pacman":
        cmd = sudo + [pm, "-Sy", "--noconfirm", "python", "python-pip"]
        _run(cmd)


def _find_python() -> list[str]:
    """Return a python launcher command list."""
    # In normal use, sys.executable is python.
    if getattr(sys, "frozen", False):
        if _is_windows() and _which("py"):
            return ["py", "-3"]
        if _which("python3"):
            return ["python3"]
        if _which("python"):
            return ["python"]
        return [sys.executable]
    return [sys.executable]


def _pip_uninstall(python: list[str], pkg: str) -> None:
    _run(python + ["-m", "pip", "uninstall", "-y", pkg])


def _pip_install(python: list[str], spec: str, *, user: bool = False, editable: bool = False) -> int:
    cmd = python + ["-m", "pip", "install"]
    if user:
        cmd.append("--user")
    if editable:
        cmd += ["-e", spec]
    else:
        cmd.append(spec)
    return _run(cmd)


def _ensure_pipx(python: list[str]) -> bool:
    if _which("pipx"):
        return True
    # Install pipx with --user
    rc = _pip_install(python, "pipx", user=True)
    if rc != 0:
        return False
    return True


def _pipx_install(python: list[str], spec: str, *, force: bool = False) -> int:
    pipx = ["pipx"] if _which("pipx") else python + ["-m", "pipx"]
    cmd = pipx + ["install"]
    if force:
        cmd.append("--force")
    cmd.append(spec)
    return _run(cmd)


def _pipx_uninstall(python: list[str], pkg: str) -> None:
    pipx = ["pipx"] if _which("pipx") else python + ["-m", "pipx"]
    _run(pipx + ["uninstall", pkg])


def _scripts_dir_user() -> Path:
    # Cross-platform best-effort.
    if _is_windows():
        # e.g. C:\Users\X\AppData\Roaming\Python\Python310\Scripts
        sp = site.getusersitepackages()
        base = Path(sp).parents[1]  # .../Python310
        return base / "Scripts"
    # Linux/macOS: ~/.local/bin by default
    return Path(site.getuserbase()) / "bin"


def _path_contains(p: Path) -> bool:
    parts = os.environ.get("PATH", "").split(os.pathsep)
    return str(p) in parts


def _add_path_user(p: Path) -> None:
    if _path_contains(p):
        print(f"[ok] PATH already contains: {p}")
        return
    if _is_windows():
        # setx modifies user environment; requires reopening terminal.
        newp = os.environ.get("PATH", "") + os.pathsep + str(p)
        # setx has length limits; best-effort.
        rc = _run(["cmd", "/c", "setx", "PATH", newp])
        if rc == 0:
            print(f"[ok] Added to user PATH via setx: {p}")
            print("[note] Restart your terminal/session to pick up PATH changes.")
        else:
            print("[warn] Failed to update PATH via setx. Add this directory manually:")
            print(f"       {p}")
        return

    # Linux: append to ~/.profile
    profile = Path.home() / ".profile"
    line = f'export PATH="$PATH:{p}"'
    if profile.exists():
        txt = profile.read_text(encoding="utf-8", errors="ignore")
        if line in txt:
            print(f"[ok] ~/.profile already contains PATH export for: {p}")
            return
    with profile.open("a", encoding="utf-8") as f:
        f.write("\n# Added by BlockBus installer\n")
        f.write(line + "\n")
    print(f"[ok] Appended PATH export to ~/.profile: {p}")
    print("[note] Restart your shell (or run `source ~/.profile`).")


def _quick_check() -> None:
    exe = _which("blockbus")
    if not exe:
        print("[warn] blockbus not found on PATH yet. Restart your terminal or add scripts dir to PATH.")
        return
    _run([exe, "--help"])
    # Run a light doctor. If user isn't in a project, it'll just print basic info.
    _run([exe, "doctor", "--path", "."])


@dataclass
class InstallPlan:
    method: str  # pipx|pip_user|pip_editable
    source: str  # local|pypi
    add_path: bool
    install_prereqs: bool


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(description="Install BlockBus (cross-platform).")
    ap.add_argument("--non-interactive", action="store_true", help="Do not prompt; use defaults")
    ap.add_argument("--from-pypi", action="store_true", help="Install from PyPI instead of local repo")
    ap.add_argument("--source", default="", help="Local source path (repo) to install from")
    ap.add_argument("--method", choices=["pipx", "pip_user", "pip_editable"], default="pipx")
    ap.add_argument("--no-path", action="store_true", help="Do not modify PATH")
    ap.add_argument("--prereqs", action="store_true", help="(Linux) attempt to install minimal system prereqs")
    ap.add_argument("--uninstall-only", action="store_true", help="Only uninstall old versions")
    ns = ap.parse_args(argv)

    noni = bool(ns.non_interactive)
    python = _find_python()
    repo = Path(ns.source).resolve() if ns.source else _repo_root_from_here()
    source = "pypi" if ns.from_pypi else "local"

    print(f"[info] OS: {platform.system()} ({platform.platform()})")
    print(f"[info] Python launcher: {shlex.join(python)}")
    if source == "local":
        print(f"[info] Repo root: {repo}")

    if _is_linux() and (ns.prereqs or _prompt_bool("Install minimal system prereqs? (Linux only)", default=False, non_interactive=noni)):
        _linux_install_prereqs(non_interactive=noni)

    # Uninstall older versions
    print("[step] Uninstalling older BlockBus (pip + pipx, best-effort)...")
    _pip_uninstall(python, "blockbus")
    # pipx uninstall is optional
    try:
        _pipx_uninstall(python, "blockbus")
    except Exception:
        pass

    if ns.uninstall_only:
        print("[ok] Uninstall-only complete.")
        return 0

    # Choose method interactively (if requested)
    method = ns.method
    if not noni:
        method = _prompt_choice("Install method", ["pipx", "pip_user", "pip_editable"], default=method, non_interactive=noni)

    add_path = not ns.no_path
    if not noni:
        add_path = _prompt_bool("Add the scripts directory to PATH (user-level)?", default=True, non_interactive=noni)

    plan = InstallPlan(method=method, source=source, add_path=add_path, install_prereqs=bool(ns.prereqs))
    print(f"[plan] method={plan.method} source={plan.source} add_path={plan.add_path}")

    # Install
    if plan.method == "pipx":
        print("[step] Ensuring pipx...")
        if not _ensure_pipx(python):
            print("[error] Failed to install pipx. Try method=pip_user or install pipx manually.")
            return 2
        if plan.source == "local":
            spec = str(repo)
        else:
            spec = "blockbus"
        print(f"[step] pipx install {spec}")
        rc = _pipx_install(python, spec, force=True)
        if rc != 0:
            print("[error] pipx install failed.")
            return rc

        if plan.add_path:
            pipx_cmd = ["pipx"] if _which("pipx") else python + ["-m", "pipx"]
            _run(pipx_cmd + ["ensurepath"])

    elif plan.method == "pip_user":
        if plan.source == "local":
            spec = str(repo)
        else:
            spec = "blockbus"
        print(f"[step] pip install --user {spec}")
        rc = _pip_install(python, spec, user=True, editable=False)
        if rc != 0:
            print("[error] pip install --user failed.")
            return rc
        if plan.add_path:
            _add_path_user(_scripts_dir_user())

    else:  # pip_editable
        if plan.source != "local":
            print("[warn] pip_editable is intended for a local repo; switching to local.")
        print(f"[step] pip install -e {repo}")
        rc = _pip_install(python, str(repo), user=False, editable=True)
        if rc != 0:
            print("[error] pip install -e failed.")
            return rc
        if plan.add_path:
            # editable install still needs scripts dir on PATH
            _add_path_user(_scripts_dir_user())

    print("[ok] Installation complete.")
    print("[step] Quick check...")
    _quick_check()
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
