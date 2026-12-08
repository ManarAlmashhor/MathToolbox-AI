@echo off
cd /d "%~dp0"
python --version >nul 2>nul
if errorlevel 1 (
    py -3 gui_app.py
) else (
    python gui_app.py
)
if errorlevel 1 pause
