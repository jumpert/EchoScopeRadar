@echo off
setlocal
if exist "%~dp0.venv\Scripts\pythonw.exe" if exist "%~dp0.env" (
  start "" "%~dp0.venv\Scripts\pythonw.exe" -m echoscope.presentation.web --env-file "%~dp0.env" %*
  exit /b 0
)
if exist "%~dp0EchoScopeRadar.exe" (
  start "" "%~dp0EchoScopeRadar.exe" %*
  exit /b 0
)
set "PACKAGED=%~dp0dist\0.20.1\EchoScopeRadar\EchoScopeRadar.exe"
if exist "%PACKAGED%" (
  start "" "%PACKAGED%" %*
  exit /b 0
)
set "PYTHONW=%~dp0.venv\Scripts\pythonw.exe"
if exist "%PYTHONW%" (
  start "" "%PYTHONW%" -m echoscope.presentation.web %*
  exit /b 0
)
set "INSTALLED=%~dp0.venv\Scripts\echoscope-web.exe"
if exist "%INSTALLED%" (
  start "" "%INSTALLED%" %*
  exit /b 0
)
echo Falta la instalacion inicial de EchoScope Radar. Consulta README.md.
pause
exit /b 1
