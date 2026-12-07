"""Aura Player uninstaller.

Removes shortcuts, the per-user uninstall registry entry, then schedules the
install folder to be deleted after this EXE has exited (Windows cannot delete
a running executable).
"""

from __future__ import annotations

import argparse
import base64
import os
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

import tkinter as tk
from tkinter import messagebox

APP_NAME = "Aura Player"
UNINSTALL_KEY = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{APP_NAME}"
LOCAL_BASE = Path(os.getenv("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
LOG_PATH = LOCAL_BASE / "AuraPlayer" / "uninstall.log"

DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200


def log(message: str) -> None:
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open("a", encoding="utf-8") as handle:
            handle.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n")
    except OSError:
        pass


def ps_quote(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def run_powershell(code: str) -> tuple[int, str]:
    encoded = base64.b64encode(code.encode("utf-16le")).decode("ascii")
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-EncodedCommand", encoded],
            capture_output=True,
            text=True,
            check=False,
        )
        output = (result.stdout + result.stderr).strip()
        log(f"powershell rc={result.returncode}: {output[:300]}")
        return result.returncode, output
    except OSError as exc:
        log(f"powershell failed: {exc}")
        return 1, str(exc)


def install_dir() -> Path:
    override = os.getenv("AURA_UNINSTALL_DIR")
    if override:
        return Path(override).resolve()
    return Path(sys.executable).resolve().parent


def desktop_path() -> Path:
    rc, output = run_powershell("[Environment]::GetFolderPath('DesktopDirectory')")
    if rc == 0 and output:
        return Path(output.splitlines()[-1].strip())
    return Path.home() / "Desktop"


def start_menu_folder() -> Path:
    appdata = Path(os.getenv("APPDATA") or Path.home() / "AppData" / "Roaming")
    return appdata / "Microsoft" / "Windows" / "Start Menu" / "Programs" / APP_NAME


def kill_running_app() -> None:
    subprocess.run(
        ["taskkill", "/F", "/IM", "Aura Player.exe", "/T"],
        capture_output=True,
        text=True,
        check=False,
    )


def remove_shortcuts(target_dir: Path) -> None:
    paths = [
        desktop_path() / f"{APP_NAME}.lnk",
        start_menu_folder(),
    ]
    for path in paths:
        try:
            if path.is_dir():
                shutil_rmtree(path)
            elif path.exists():
                path.unlink()
        except OSError as exc:
            log(f"could not remove {path}: {exc}")


def shutil_rmtree(path: Path) -> None:
    import shutil
    shutil.rmtree(path, ignore_errors=True)


def remove_registry() -> None:
    code = f"Remove-Item -Path {ps_quote(rf'HKCU:\{UNINSTALL_KEY}')} -Recurse -Force -ErrorAction SilentlyContinue"
    run_powershell(code)


def schedule_folder_delete(target: Path) -> None:
    """Delete the install folder after this process exits."""
    pid = os.getpid()
    script = Path(tempfile.gettempdir()) / f"aura_uninstall_{pid}.ps1"
    code = f"""
$target = {ps_quote(str(target))}
$waitPid = {pid}
for ($i = 0; $i -lt 60; $i++) {{
    if (-not (Get-Process -Id $waitPid -ErrorAction SilentlyContinue)) {{ break }}
    Start-Sleep -Milliseconds 200
}}
for ($i = 0; $i -lt 12; $i++) {{
    try {{
        Remove-Item -LiteralPath $target -Recurse -Force -ErrorAction Stop
        break
    }} catch {{
        Start-Sleep -Milliseconds 300
    }}
}}
Remove-Item -LiteralPath $PSCommandPath -Force -ErrorAction SilentlyContinue
"""
    script.write_text(code, encoding="utf-8")
    subprocess.Popen(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
         "-File", str(script)],
        creationflags=DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP,
        close_fds=True,
    )


def perform_uninstall() -> Path:
    target = install_dir()
    if not (target / "Aura Player.exe").is_file():
        raise RuntimeError(f"Aura Player installation not found in {target}")
    kill_running_app()
    remove_shortcuts(target)
    remove_registry()
    schedule_folder_delete(target)
    log(f"Uninstall requested for {target}")
    return target


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--silent", action="store_true")
    parser.add_argument("--yes", action="store_true")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    log("Uninstaller started")
    if not args.silent and not args.yes:
        answer = messagebox.askyesno(
            f"Uninstall {APP_NAME}",
            f"Remove {APP_NAME} from this computer?\n\n"
            "Your settings and cache in %LOCALAPPDATA%\\AuraPlayer are kept.",
        )
        if not answer:
            return 0
    try:
        target = perform_uninstall()
        if not args.silent:
            messagebox.showinfo(
                f"Uninstall {APP_NAME}",
                f"{APP_NAME} was uninstalled from:\n{target}",
            )
        return 0
    except Exception as exc:  # noqa: BLE001
        log(traceback.format_exc())
        if not args.silent:
            messagebox.showerror(
                f"Uninstall {APP_NAME}", f"Uninstall failed:\n{exc}"
            )
        print(f"Uninstall failed: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
