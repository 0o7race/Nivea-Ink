@echo off
setlocal
powershell.exe -NoProfile -File "%~dp0Start-NiveaBridge.ps1" %*
set "NIVEA_EXIT=%errorlevel%"
if not "%NIVEA_EXIT%"=="0" if "%~1"=="" pause
exit /b %NIVEA_EXIT%
