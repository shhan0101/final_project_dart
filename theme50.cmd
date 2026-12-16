@echo off
cd /d "%~dp0experiments\segments"
.venv\Scripts\python.exe -X utf8 theme50_server.py --open
