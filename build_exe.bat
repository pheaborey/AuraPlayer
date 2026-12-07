@echo off
setlocal
cd /d "%~dp0"

echo [*] Installing build dependencies...
python -m pip install --upgrade pyinstaller

echo [*] Building Aura Player...
python -m PyInstaller ^
  --noconfirm ^
  --clean ^
  --onedir ^
  --windowed ^
  --icon "%CD%\installer\assets\aura.ico" ^
  --name "Aura Player" ^
  --add-data "aura;aura" ^
  main.py

echo.
echo [OK] Executable created in: dist\Aura Player\Aura Player.exe
echo.
echo Note: VLC must be installed on the target PC, or place libvlc.dll,
echo       libvlccore.dll and the plugins folder next to the .exe.
pause
