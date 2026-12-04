@echo off
setlocal
if "%~1"=="" exit /b 2
set "checks=%~dp0"
set "src=%checks%..\src"
if not exist "%~1" mkdir "%~1"
pushd "%~1" || exit /b 2
cl /nologo /EHsc /std:c++17 /utf-8 /I"%src%" /I"%checks%..\lib\RapidJSON\include" "%checks%usage_today.cpp" "%src%\receiver.cpp" "%src%\sync_view.cpp" "%src%\pages.cpp" "%src%\canvas.cpp" "%src%\navigation.cpp" "%src%\resources.cpp" "%src%\calendar_page.cpp" "%src%\gregorian_calendar.cpp" /Fe:usage_today.exe
if errorlevel 1 exit /b 1
usage_today.exe
exit /b %errorlevel%
