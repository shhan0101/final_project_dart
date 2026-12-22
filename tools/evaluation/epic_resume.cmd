@echo off
setlocal
call "%~dp0epic_excel.cmd" --resume-both %*
if "%~1"=="" pause
