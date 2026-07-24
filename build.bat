@echo off
setlocal

echo ========================================
echo  llama-server-manager - Build Script
echo ========================================
echo.

set "PROJECT_ROOT=%~dp0"
set "DIST_DIR=%PROJECT_ROOT%dist"
set "EXE_PATH=%DIST_DIR%\app.exe"

echo [1/3] Installing dependencies...
uv sync
if %errorlevel% neq 0 (
    echo [ERROR] Failed to install dependencies.
    exit /b 1
)

echo.
echo [2/3] Building executable with PyInstaller...
uv run pyinstaller --noconsole --onefile --name "app" app.py
if %errorlevel% neq 0 (
    echo [ERROR] PyInstaller build failed.
    exit /b 1
)

if not exist "%EXE_PATH%" (
    echo [ERROR] Executable not found at %EXE_PATH%
    exit /b 1
)

echo.
echo [3/3] Ensuring llamaCPP directory exists...
if not exist "%PROJECT_ROOT%llamaCPP" (
    mkdir "%PROJECT_ROOT%llamaCPP"
)
if not exist "%PROJECT_ROOT%llamaCPP\models" (
    mkdir "%PROJECT_ROOT%llamaCPP\models"
)

echo.
echo ========================================
echo  Build successful!
echo  Executable: %EXE_PATH%
echo ========================================
echo.
echo Launching app.exe...
start "" "%EXE_PATH%"

endlocal
