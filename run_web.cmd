@echo off
setlocal
cd /d "%~dp0" || exit /b 1
"experiments\segments\.venv\Scripts\python.exe" -X utf8 -m uvicorn web.backend.main:app --host 127.0.0.1 --port 8787
