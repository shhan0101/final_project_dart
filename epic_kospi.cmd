@echo off
setlocal
call "%~dp0epic_excel.cmd" --kospi %*
if "%~1"=="" pause
