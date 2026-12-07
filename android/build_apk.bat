@echo off
setlocal
cd /d "%~dp0"

if not defined LOCALAPPDATA (
  echo [ERROR] LOCALAPPDATA is not set.
  pause
  exit /b 1
)

set "ANDROID_HOME=%LOCALAPPDATA%\Android\Sdk"
set "ANDROID_SDK_ROOT=%ANDROID_HOME%"

if not exist "local.properties" (
  echo sdk.dir=%ANDROID_HOME:\=/%> local.properties
)

if not exist "gradle\wrapper\gradle-wrapper.jar" (
  echo [ERROR] Gradle wrapper is missing. Restore android\gradle\wrapper.
  pause
  exit /b 1
)

set "TASK=assembleDebug"
set "SOURCE=app\build\outputs\apk\debug\app-debug.apk"
set "OUTPUT=dist\AuraPlayer-debug.apk"

if /I "%~1"=="release" (
  set "TASK=assembleRelease"
  set "SOURCE=app\build\outputs\apk\release\app-release.apk"
  set "OUTPUT=dist\AuraPlayer-release.apk"
)

echo [*] Building APK (%TASK%)...
call gradlew.bat %TASK% --no-daemon
if errorlevel 1 goto :fail

if not exist "dist" mkdir dist
copy /Y "%SOURCE%" "%OUTPUT%">nul
if errorlevel 1 goto :fail

if /I "%~1"=="release" del /Q "dist\AuraPlayer-release-unsigned.apk" 2>nul

echo.
echo [OK] APK: %OUTPUT%
echo.
pause
exit /b 0

:fail
echo.
echo [ERROR] APK build failed.
pause
exit /b 1
