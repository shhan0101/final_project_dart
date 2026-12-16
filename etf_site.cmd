@echo off
cd /d "%~dp0experiments\segments"
echo http://127.0.0.1:8766/
.venv\Scripts\python.exe -m http.server 8766 --bind 127.0.0.1 --directory results/theme765/site
