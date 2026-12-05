@echo off
setlocal
if "%~1"=="" exit /b 2
if not exist "%~1" mkdir "%~1"
pushd "%~1" || exit /b 2
set "src=%~dp0..\src"
cl /nologo /EHsc /std:c++17 /utf-8 /I"%src%" /I"%~dp0mock" "%~dp0focus_tests.cpp" "%src%\focus.cpp" "%src%\focus_store.cpp" /Fe:focus_tests.exe
if errorlevel 1 exit /b 1
focus_tests.exe
exit /b %errorlevel%
