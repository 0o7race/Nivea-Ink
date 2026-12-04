@echo off
setlocal
powershell.exe -NoLogo -NoProfile -File "%~dp0Manage-NiveaBridge.ps1" %*
exit /b %errorlevel%
