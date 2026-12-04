@echo off
setlocal
if "%~2"=="" exit /b 2
if not exist "%~1" mkdir "%~1"
set "protocol=%~f2"
pushd "%~1" || exit /b 2
set "src=%~dp0..\src"
set "z=%~dp0..\..\src\zlib"
cl /nologo /DZ_SOLO /c /O2 /I"%z%" "%z%\adler32.c" "%z%\crc32.c" "%z%\deflate.c" "%z%\trees.c" "%z%\inflate.c" "%z%\inffast.c" "%z%\inftrees.c" "%z%\zutil.c"
if errorlevel 1 exit /b 1
set "NIVEA_CACHE_TEST_DIR=%cd%"
cl /nologo /DZ_SOLO /I"%z%" adler32.obj crc32.obj deflate.obj trees.obj inflate.obj inffast.obj inftrees.obj zutil.obj /EHsc /std:c++17 /utf-8 /I"%src%" /I"%~dp0..\lib\RapidJSON\include" "%~dp0receiver_tests.cpp" "%src%\receiver.cpp" "%src%\sync_view.cpp" /Fe:receiver.exe
if errorlevel 1 exit /b 1
set "receiver=%cd%\receiver.exe"
pushd "%protocol%" || exit /b 2
"%receiver%" %3
exit /b %errorlevel%
