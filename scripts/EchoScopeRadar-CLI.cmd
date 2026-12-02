@echo off
setlocal
set "CLI=%~dp0tools\EchoScopeRadar-cli\EchoScopeRadar-cli.exe"
if exist "%~dp0.env" (
  "%CLI%" --env-file "%~dp0.env" %*
) else (
  "%CLI%" %*
)
exit /b %ERRORLEVEL%
