@echo off
setlocal
call "%~dp0epic_excel.cmd" --kosdaq %*
if "%~1"=="" pause
