@echo off
setlocal
cd /d "%~dp0"

set "ICON=%CD%\installer\assets\aura.ico"

echo [*] Building Aura Player application...
python -m PyInstaller --noconfirm --clean --onedir --windowed --icon "%ICON%" --name "Aura Player" --add-data "aura;aura" main.py
if errorlevel 1 goto :fail

echo [*] Building uninstaller...
python -m PyInstaller --noconfirm --clean --onefile --windowed --icon "%ICON%" --name "uninstall" --distpath installer\build --workpath installer\build\work --specpath installer\build installer\uninstall_app.py
if errorlevel 1 goto :fail

echo [*] Building setup EXE...
set "APP_PAYLOAD=%CD%\dist\Aura Player"
set "UNINSTALL_PAYLOAD=%CD%\installer\build\uninstall.exe"
set "ICON_PAYLOAD=%CD%\installer\assets\aura.ico"
python -m PyInstaller --noconfirm --clean --onefile --windowed --icon "%ICON%" --name "Aura Player Setup" --distpath installer\dist --workpath installer\build\setup_work --specpath . --add-data "%APP_PAYLOAD%;_payload/Aura Player" --add-data "%UNINSTALL_PAYLOAD%;_payload" --add-data "%ICON_PAYLOAD%;_payload" installer\setup_app.py
if errorlevel 1 goto :fail

echo.
echo [OK] Setup EXE: installer\dist\Aura Player Setup.exe
echo.
pause
exit /b 0

:fail
echo.
echo [ERROR] Build failed.
pause
exit /b 1
