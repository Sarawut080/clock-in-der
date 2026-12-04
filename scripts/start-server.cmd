@echo off
rem Start the Django WSGI server with Waitress (used by Windows Task Scheduler at boot).
rem ASCII-only on purpose: cmd.exe reads .cmd files using the console code page, so non-ASCII text can corrupt it.
rem Always runs from the project root so .env and uploads\ resolve consistently.
rem Override the port with:  set PORT=8766 && scripts\start-server.cmd
cd /d "%~dp0.."
if "%PORT%"=="" set PORT=8000
if not exist logs mkdir logs
".venv\Scripts\waitress-serve.exe" --listen=0.0.0.0:%PORT% timeinout.wsgi:application >> "logs\server.log" 2>&1
