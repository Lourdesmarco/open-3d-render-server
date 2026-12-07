@echo off
setlocal
cd /d "%~dp0.."
".venv\Scripts\python.exe" -m app.tasks.cleanup
exit /b %ERRORLEVEL%
