@echo off
setlocal
cd /d "%~dp0revenue_extraction" || exit /b 1
if "%~1"=="" goto help
if "%~1"=="--help" goto help
"%~dp0experiments\segments\.venv\Scripts\python.exe" -X utf8 run_pipeline33.py %*
exit /b %errorlevel%
:help
echo Usage: run.cmd RUN_ID [--year YYYY --period FY/Q1/H1/Q3] [--etf] [--live] [--key2] [--stage3] [--fresh33]
echo Period example: run.cmd NEW_ID --year 2026 --period H1 --first10 --live --themes
echo Without --live a specified period prepares DART inputs only.
echo Add --themes to a live run for stage 3 and theme matching.
echo Add --theme-db to live theme matching for Supabase output after installing integration/theme_v3.sql.
echo First 10 of 33: run.cmd NEW_ID --fresh33 --first10 --live --themes
echo Existing run: run.cmd RUN_ID --themes-only [--live] [--key2]
echo Use --etf alone to prepare the ETF queues offline.
echo Offline DART sample: run.cmd NEW_RUN_ID --etf --sample30
echo Paid frozen sample: run.cmd LIVE_ID --from30=NEW_RUN_ID --live --stage3
echo Offline replay example: run.cmd cj_flow_v1
echo Use a new RUN_ID for paid API calls with --live.
echo Offline DART discontinued operations regression: run.cmd RUN_ID --discontinued22
