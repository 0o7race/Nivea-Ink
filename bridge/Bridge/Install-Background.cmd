@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  call setup.bat
  if errorlevel 1 exit /b 1
)
call Manage-NiveaBridge.cmd Install
if errorlevel 1 (pause & exit /b 1)
exit /b 0
