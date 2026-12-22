@echo off
setlocal
python "%~dp0tools\setup_image.py" --check
set "result=%ERRORLEVEL%"
pause
exit /b %result%
