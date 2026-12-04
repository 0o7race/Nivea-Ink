@echo off
setlocal
call "%~dp0Manage-NiveaBridge.cmd" Uninstall
if errorlevel 1 (pause & exit /b 1)
exit /b 0
