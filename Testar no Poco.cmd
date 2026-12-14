@echo off
setlocal
cd /d "%~dp0"
".local\venv\Scripts\python.exe" "tools\test_managed.py" --device
if errorlevel 1 (
  echo Teste interrompido. Confira a mensagem acima.
  pause
  exit /b 1
)
pause
