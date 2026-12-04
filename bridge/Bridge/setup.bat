@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (set "PY=python") else (set "PY=py -3")
%PY% -m venv .venv
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip install -r requirements-windows.txt
if errorlevel 1 goto fail
.venv\Scripts\python.exe -B bridge.py --help >nul
if errorlevel 1 goto fail
echo Setup complete.
pause
exit /b 0
:fail
echo Setup failed. Please install Python 3.11 or newer and check network access.
pause
exit /b 1
