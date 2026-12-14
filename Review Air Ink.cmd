@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
    set "AIRINK_PY=.venv\Scripts\pythonw.exe"
) else (
    set "AIRINK_PY=pythonw.exe"
)
start "" "%AIRINK_PY%" studio.py --review
