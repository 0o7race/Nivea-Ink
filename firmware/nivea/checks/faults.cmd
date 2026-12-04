@echo off
setlocal
if "%~1"=="" exit /b 2
if not exist "%~1" mkdir "%~1"
pushd "%~1" || exit /b 2
cl /nologo /EHsc /std:c++20 "%~dp0frame_faults.cpp" /Fe:frame_faults.exe || exit /b 1
frame_faults.exe
exit /b %errorlevel%
