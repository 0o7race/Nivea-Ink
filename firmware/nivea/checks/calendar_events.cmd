@echo off
setlocal
if "%~2"=="" exit /b 2
if not exist "%~2" mkdir "%~2"
pushd "%~2" || exit /b 2
set "src=%~dp0..\src"
cl /nologo /EHsc /std:c++17 /utf-8 /I"%src%" /I"%~dp0..\lib\RapidJSON\include" "%~dp0calendar_events.cpp" "%src%\canvas.cpp" "%src%\resources.cpp" "%src%\navigation.cpp" "%src%\pages.cpp" "%src%\calendar_page.cpp" "%src%\gregorian_calendar.cpp" "%src%\receiver.cpp" /Fe:calendar_events.exe
if errorlevel 1 exit /b 1
calendar_events.exe "%~f1" .
exit /b %errorlevel%
