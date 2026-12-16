@echo off
rem Mimamsa offline bundle: starts the guided setup. Examples:
rem   Setup.cmd                          (guided)
rem   Setup.cmd -Step Verify             (read-only checks)
rem   Setup.cmd -Step Prerequisites
setlocal
set "PS=powershell.exe"
where pwsh.exe >nul 2>nul && set "PS=pwsh.exe"
"%PS%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup\Mimamsa-Setup.ps1" %*
exit /b %ERRORLEVEL%
