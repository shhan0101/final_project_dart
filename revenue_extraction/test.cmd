@echo off
setlocal
cd /d "%~dp0" || exit /b 1
set "PY=%~dp0..\experiments\segments\.venv\Scripts\python.exe"
rem The ETF scanner installs a permanent process-wide file and socket guard.
"%PY%" -X utf8 -m pytest -q test_detail_mcp.py test_selected50.py || exit /b 1
"%PY%" -X utf8 -m pytest -q --ignore=test_detail_mcp.py --ignore=test_selected50.py
exit /b %errorlevel%
