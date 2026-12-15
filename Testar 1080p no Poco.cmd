@echo off
setlocal
cd /d "%~dp0"
".local\venv\Scripts\python.exe" -B "tools\poco_reuse.py" reuse --fullhd
if errorlevel 1 (
  pause
  exit /b 1
)
