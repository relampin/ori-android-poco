@echo off
setlocal
cd /d "%~dp0"
echo 1 - Cena 288 e malhas comuns
echo 2 a 5 - Demais arquivos da cena 296
echo 0 - Todos os 48 arquivos
choice /c 123450 /n /m "Selecione o lote (1, 2, 3, 4, 5 ou 0) "
set "lote=%errorlevel%"
if "%lote%"=="6" set "lote=0"
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -File "%~dp0tools\select_meshes218.ps1" -Lote %lote%
if errorlevel 1 pause
