"""Aura Player setup installer.

Builds a per-user Windows setup EXE: no administrator prompt, installs to
%LOCALAPPDATA%\\Programs\\Aura Player, creates shortcuts, and registers an
uninstall entry. VLC is expected to be installed already.
"""

from __future__ import annotations

import argparse
import base64
import os
import queue
import shutil
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

import tkinter as tk
from tkinter import filedialog, messagebox, ttk

APP_NAME = "Aura Player"
APP_VERSION = "1.0.0"
PUBLISHER = "Aura Player"
UNINSTALL_KEY = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\{APP_NAME}"
LOCAL_BASE = Path(os.getenv("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
LOG_PATH = LOCAL_BASE / "AuraPlayer" / "setup.log"

DETACHED_PROCESS = 0x00000008
CREATE_NEW_PROCESS_GROUP = 0x00000200


def log(message: str) -> None:
    try:
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        with LOG_PATH.open("a", encoding="utf-8") as handle:
            handle.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')} {message}\n")
    except OSError:
        pass


def bundle_dir() -> Path:
    """Root of bundled data: _MEIPASS in the EXE, project root in source mode."""
    return Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))


def payload_app() -> Path:
    override = os.getenv("AURA_PAYLOAD_DIR")
    if override:
        return Path(override)
    return bundle_dir() / "_payload" / "Aura Player"


def payload_uninstaller() -> Path:
    override = os.getenv("AURA_UNINSTALLER_EXE")
    if override:
        return Path(override)
    return bundle_dir() / "_payload" / "uninstall.exe"


def payload_icon() -> Path:
    override = os.getenv("AURA_ICON")
    if override:
        return Path(override)
    return bundle_dir() / "_payload" / "aura.ico"


def default_install_dir() -> Path:
    return LOCAL_BASE / "Programs" / APP_NAME


def ps_quote(value: str) -> str:
    """Quote a string for a PowerShell single-quoted literal."""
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


def find_vlc() -> Path | None:
    candidates = [
        os.getenv("VLC_DIR") or "",
        r"C:\Program Files\VideoLAN\VLC",
        r"C:\Program Files (x86)\VideoLAN\VLC",
    ]
    for raw in candidates:
        if not raw:
            continue
        directory = Path(raw)
        if (directory / "libvlc.dll").is_file():
            return directory
    return None


def desktop_path() -> Path:
    code = "[Environment]::GetFolderPath('DesktopDirectory')"
    rc, output = run_powershell(code)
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


def create_shortcut(
    target: Path,
    shortcut: Path,
    description: str,
    icon: Path | None = None,
) -> None:
    shortcut.parent.mkdir(parents=True, exist_ok=True)
    icon_path = icon or target
    code = f"""
$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut({ps_quote(str(shortcut))})
$link.TargetPath = {ps_quote(str(target))}
$link.WorkingDirectory = {ps_quote(str(target.parent))}
$link.IconLocation = {ps_quote(str(icon_path) + ',0')}
$link.Description = {ps_quote(description)}
$link.Save()
"""
    rc, output = run_powershell(code)
    if rc != 0:
        raise RuntimeError(f"Could not create shortcut {shortcut.name}: {output}")


def register_uninstall(install_dir: Path, size_kb: int) -> None:
    code = f"""
$key = {ps_quote(rf'HKCU:\{UNINSTALL_KEY}')}
New-Item -Path $key -Force | Out-Null
Set-ItemProperty -Path $key -Name 'DisplayName' -Value {ps_quote(APP_NAME)}
Set-ItemProperty -Path $key -Name 'DisplayVersion' -Value {ps_quote(APP_VERSION)}
Set-ItemProperty -Path $key -Name 'Publisher' -Value {ps_quote(PUBLISHER)}
Set-ItemProperty -Path $key -Name 'DisplayIcon' -Value {ps_quote(str(install_dir / 'aura.ico') + ',0')}
Set-ItemProperty -Path $key -Name 'InstallLocation' -Value {ps_quote(str(install_dir))}
Set-ItemProperty -Path $key -Name 'UninstallString' -Value {ps_quote(str(install_dir / 'uninstall.exe'))}
Set-ItemProperty -Path $key -Name 'NoModify' -Value 1 -Type DWord
Set-ItemProperty -Path $key -Name 'NoRepair' -Value 1 -Type DWord
Set-ItemProperty -Path $key -Name 'EstimatedSize' -Value {size_kb} -Type DWord
"""
    rc, output = run_powershell(code)
    if rc != 0:
        raise RuntimeError(f"Could not register uninstall entry: {output}")


def perform_install(
    install_dir: Path,
    *,
    desktop: bool,
    start_menu: bool,
    progress,
) -> Path:
    install_dir = install_dir.expanduser().resolve()
    source = payload_app()
    uninstaller = payload_uninstaller()
    icon = payload_icon()

    progress("Checking installation files...", 5)
    if not (source / "Aura Player.exe").is_file():
        raise RuntimeError(f"Application payload is missing: {source}")
    if not uninstaller.is_file():
        raise RuntimeError(f"Uninstaller payload is missing: {uninstaller}")
    if not icon.is_file():
        raise RuntimeError(f"Icon payload is missing: {icon}")

    progress("Closing any running Aura Player...", 12)
    kill_running_app()

    progress("Copying application files...", 25)
    shutil.rmtree(install_dir, ignore_errors=True)
    shutil.copytree(source, install_dir, dirs_exist_ok=True)
    shutil.copy2(uninstaller, install_dir / "uninstall.exe")
    shutil.copy2(icon, install_dir / "aura.ico")

    installed_icon = install_dir / "aura.ico"
    size_kb = sum(
        item.stat().st_size for item in install_dir.rglob("*") if item.is_file()
    ) // 1024

    progress("Creating shortcuts...", 70)
    target = install_dir / "Aura Player.exe"
    if start_menu:
        folder = start_menu_folder()
        create_shortcut(target, folder / f"{APP_NAME}.lnk", APP_NAME,
                        installed_icon)
        create_shortcut(
            install_dir / "uninstall.exe",
            folder / f"Uninstall {APP_NAME}.lnk",
            f"Uninstall {APP_NAME}",
            installed_icon,
        )
    if desktop:
        create_shortcut(target, desktop_path() / f"{APP_NAME}.lnk", APP_NAME,
                        installed_icon)

    progress("Registering uninstall information...", 90)
    register_uninstall(install_dir, size_kb)

    vlc = find_vlc()
    if vlc:
        progress(f"VLC found at {vlc}", 96)
        log(f"VLC detected: {vlc}")
    else:
        progress("Warning: VLC was not found; install VLC before playing media.", 96)
        log("WARNING: VLC not detected")

    progress("Installation complete.", 100)
    log(f"Installed to {install_dir}")
    return install_dir


class InstallerGUI:
    def __init__(self, root: tk.Tk, args: argparse.Namespace) -> None:
        self.root = root
        self.args = args
        self.events: queue.Queue[tuple] = queue.Queue()
        self.installing = False

        root.title(f"{APP_NAME} Setup")
        root.resizable(False, False)

        heading = ttk.Label(
            root, text=f"{APP_NAME} {APP_VERSION}", font=("Segoe UI", 16, "bold")
        )
        heading.pack(anchor="w", padx=20, pady=(18, 2))
        ttk.Label(
            root,
            text="Install for this user. No administrator rights are required.",
        ).pack(anchor="w", padx=20, pady=(0, 14))

        dest_frame = ttk.Frame(root)
        dest_frame.pack(fill="x", padx=20)
        ttk.Label(dest_frame, text="Destination:").pack(anchor="w")
        row = ttk.Frame(dest_frame)
        row.pack(fill="x", pady=(4, 0))
        initial = args.dir or str(default_install_dir())
        self.destination = tk.StringVar(value=initial)
        entry = ttk.Entry(row, textvariable=self.destination, width=54)
        entry.pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="Browse...", command=self._browse).pack(
            side="left", padx=(6, 0)
        )

        options = ttk.Frame(root)
        options.pack(fill="x", padx=20, pady=14)
        self.desktop_var = tk.BooleanVar(value=not args.no_desktop)
        self.start_var = tk.BooleanVar(value=not args.no_startmenu)
        ttk.Checkbutton(
            options, text="Create desktop shortcut", variable=self.desktop_var
        ).pack(anchor="w")
        ttk.Checkbutton(
            options, text="Add to Start Menu", variable=self.start_var
        ).pack(anchor="w", pady=(4, 0))

        vlc = find_vlc()
        vlc_text = (
            f"VLC detected: {vlc}"
            if vlc
            else "VLC not found. Install VLC from videolan.org before playing media."
        )
        ttk.Label(root, text=vlc_text, foreground="#0066cc" if vlc else "#b00020",
                  wraplength=430).pack(anchor="w", padx=20)

        self.progress = ttk.Progressbar(
            root, orient="horizontal", mode="determinate", maximum=100
        )
        self.progress.pack(fill="x", padx=20, pady=(16, 4))
        self.status = ttk.Label(root, text="Ready to install.")
        self.status.pack(anchor="w", padx=20)

        buttons = ttk.Frame(root)
        buttons.pack(fill="x", padx=20, pady=(18, 20))
        self.install_button = ttk.Button(
            buttons, text="Install", command=self._start_install
        )
        self.install_button.pack(side="right")
        self.cancel_button = ttk.Button(buttons, text="Cancel", command=root.destroy)
        self.cancel_button.pack(side="right", padx=(0, 8))

        self.root.after(100, self._poll_events)

    def _browse(self) -> None:
        chosen = filedialog.askdirectory(initialdir=self.destination.get())
        if chosen:
            self.destination.set(chosen)

    def _start_install(self) -> None:
        if self.installing:
            return
        self.installing = True
        self.install_button.configure(state="disabled")
        self.cancel_button.configure(state="disabled")
        threading.Thread(target=self._worker, daemon=True).start()

    def _worker(self) -> None:
        def report(text: str, percent: int) -> None:
            self.events.put(("progress", text, percent))

        try:
            installed = perform_install(
                Path(self.destination.get()),
                desktop=self.desktop_var.get(),
                start_menu=self.start_var.get(),
                progress=report,
            )
            self.events.put(("done", installed, None))
        except Exception as exc:  # noqa: BLE001 - report to the user
            log(traceback.format_exc())
            self.events.put(("error", str(exc), traceback.format_exc()))

    def _poll_events(self) -> None:
        while True:
            try:
                kind, first, second = self.events.get_nowait()
            except queue.Empty:
                break
            if kind == "progress":
                self.status.configure(text=first)
                self.progress["value"] = second
            elif kind == "done":
                self.status.configure(text="Installation complete.")
                self.progress["value"] = 100
                launch = messagebox.askyesno(
                    f"{APP_NAME} Setup",
                    f"{APP_NAME} was installed to:\n{first}\n\nLaunch it now?",
                )
                if launch:
                    subprocess.Popen(
                        [str(first / "Aura Player.exe")],
                        cwd=str(first),
                        close_fds=True,
                    )
                self.root.destroy()
                return
            elif kind == "error":
                messagebox.showerror(
                    f"{APP_NAME} Setup",
                    f"Installation failed:\n{first}\n\nSee setup.log for details.",
                )
                self.install_button.configure(state="normal")
                self.cancel_button.configure(state="normal")
                self.installing = False
                return
        self.root.after(100, self._poll_events)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(add_help=False)
    parser.add_argument("--dir", dest="dir", default=None)
    parser.add_argument("--silent", action="store_true")
    parser.add_argument("--no-desktop", action="store_true")
    parser.add_argument("--no-startmenu", action="store_true")
    return parser.parse_args()


def run_silent(args: argparse.Namespace) -> int:
    target = Path(args.dir).expanduser() if args.dir else default_install_dir()
    try:
        perform_install(
            target,
            desktop=not args.no_desktop,
            start_menu=not args.no_startmenu,
            progress=lambda text, percent: log(f"{percent}% {text}"),
        )
        return 0
    except Exception as exc:  # noqa: BLE001
        log(traceback.format_exc())
        print(f"Installation failed: {exc}", file=sys.stderr)
        return 1


def main() -> int:
    args = parse_args()
    log(f"Setup started (silent={args.silent}, dir={args.dir or 'default'})")
    if args.silent:
        return run_silent(args)

    root = tk.Tk()
    InstallerGUI(root, args)
    root.mainloop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
