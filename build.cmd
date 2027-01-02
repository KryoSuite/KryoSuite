@echo off
setlocal
cd /d "%~dp0"
set PY=python
where py >nul 2>nul && set PY=py -3
%PY% scripts\test.py || exit /b 1
%PY% scripts\build.py %*
exit /b %errorlevel%
