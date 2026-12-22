@echo off
setlocal
cd /d "%~dp0experiments\segments" || exit /b 1
if "%~1"=="" goto help
if "%~1"=="--help" goto help
".venv\Scripts\python.exe" -X utf8 run_pipeline33.py %*
exit /b %errorlevel%
:help
echo Usage: run.cmd RUN_ID [--etf] [--live]
echo Use --etf alone to prepare the ETF queues offline.
echo Offline replay example: run.cmd cj_flow_v1
echo Use a new RUN_ID for paid API calls with --live.
echo Offline DART discontinued operations regression: run.cmd RUN_ID --discontinued22
