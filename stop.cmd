@echo off
setlocal
cd /d "%~dp0backend"
set PYTHONUTF8=1
uv run --no-sync python -m scripts.workspace --stop
if errorlevel 1 pause
