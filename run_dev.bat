@echo off
setlocal

echo ========================================
echo  llama-server-manager - Dev Mode
echo ========================================
echo.

cd /d "%~dp0"

echo Starting app in development mode...
uv run app.py

endlocal
