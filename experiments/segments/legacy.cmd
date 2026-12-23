@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PYTHONPATH=%~dp0..\..\revenue_extraction;%PYTHONPATH%"
".venv\Scripts\python.exe" -X utf8 %*
exit /b %errorlevel%
