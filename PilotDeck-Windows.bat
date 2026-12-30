@echo off
rem PilotDeck — lanceur Windows sans installation (plan B si l'exe ne demarre pas).
rem Usage : double-cliquer. Installe Python 3.12 + les dependances dans .venv au 1er lancement.
setlocal
cd /d "%~dp0"

set "PY=py -3.12"
%PY% --version >nul 2>&1
if errorlevel 1 (
  echo Python 3.12 est requis. Tentative d'installation via winget...
  winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
  set "PY=py -3.12"
)

if not exist ".venv\Scripts\python.exe" (
  echo Creation de l'environnement virtuel...
  %PY% -m venv .venv
  if errorlevel 1 goto :error
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 goto :error
)

if "%1"=="--self-test" (
  ".venv\Scripts\python.exe" -m pilotdeck --self-test
  pause
  exit /b %errorlevel%
)

start "" ".venv\Scripts\pythonw.exe" -m pilotdeck
exit /b 0

:error
echo.
echo Echec de l'installation. Verifiez la connexion reseau et Python 3.12.
pause
exit /b 1
