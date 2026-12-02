@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" "HUB\main.py" %*
) else (
    python "HUB\main.py" %*
)
if errorlevel 1 pause
