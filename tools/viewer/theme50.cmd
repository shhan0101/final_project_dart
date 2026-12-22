@echo off
setlocal
cd /d "%~dp0..\..\experiments\segments" || exit /b 1
.venv\Scripts\python.exe -X utf8 theme50_server.py --open
