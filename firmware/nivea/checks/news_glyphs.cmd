@echo off
setlocal
if "%~2"=="" exit /b 2
set "checks=%~dp0"
set "wire=%~f2"
set "src=%checks%..\src"
if not exist "%~1" mkdir "%~1"
pushd "%~1" || exit /b 2
cl /nologo /EHsc /std:c++17 /utf-8 /I"%src%" /I"%checks%..\lib\RapidJSON\include" "%checks%news_glyphs.cpp" "%src%\receiver.cpp" "%src%\sync_view.cpp" "%src%\pages.cpp" "%src%\canvas.cpp" "%src%\navigation.cpp" "%src%\resources.cpp" "%src%\calendar_page.cpp" "%src%\gregorian_calendar.cpp" /Fe:news_glyphs.exe
if errorlevel 1 exit /b 1
news_glyphs.exe "%checks%news_glyph_samples.json" "%wire%" .
exit /b %errorlevel%
