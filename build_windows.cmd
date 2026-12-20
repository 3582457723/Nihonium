@echo off
setlocal
python "%~dp0tools\build_altos.py" --pick --disk
set "result=%ERRORLEVEL%"
pause
exit /b %result%
