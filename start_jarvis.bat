@echo off
rem JARVIS'i bu dosyanin bulundugu klasorden baslatir.
cd /d "%~dp0"
if exist "venv\Scripts\pythonw.exe" (
    start "" "venv\Scripts\pythonw.exe" main.py
) else (
    start "" pythonw main.py
)

