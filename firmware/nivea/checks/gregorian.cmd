@echo off
setlocal
if "%~1"=="" exit /b 2
if not exist "%~1" mkdir "%~1"
pushd "%~1" || exit /b 2
set "src=%~dp0..\src"
cl /nologo /O2 /EHsc /std:c++17 /utf-8 /I"%src%" "%~dp0gregorian_calendar_tests.cpp" "%src%\gregorian_calendar.cpp" /Fe:gregorian.exe
if errorlevel 1 exit /b 1
gregorian.exe
set "result=%errorlevel%"
popd
exit /b %result%
