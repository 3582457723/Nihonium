@echo off
setlocal
python "%~dp0tools\setup_image.py"
set "result=%ERRORLEVEL%"
pause
exit /b %result%
