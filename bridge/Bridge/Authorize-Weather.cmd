@echo off
powershell.exe -NoProfile -File "%~dp0WeatherLocation.ps1" -Authorize
if errorlevel 1 start "" ms-settings:privacy-location
pause
