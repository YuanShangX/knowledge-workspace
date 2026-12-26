@echo off
setlocal
cd /d "%~dp0backend"
set PYTHONUTF8=1
uv run --locked python -m scripts.workspace --open
if errorlevel 1 pause
