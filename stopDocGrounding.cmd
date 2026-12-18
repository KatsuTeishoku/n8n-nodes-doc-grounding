@echo off
setlocal
cd /d "%~dp0"

where docker >nul 2>&1
if errorlevel 1 (
  echo Docker was not found. Install Docker Desktop and start it, then run this again.
  goto done
)

docker info >nul 2>&1
if errorlevel 1 (
  echo Docker Desktop is not running. Start it, wait until it says Running, then run this again.
  goto done
)

for /f "delims=" %%S in ('docker inspect -f "{{.State.Status}}" n8n 2^>nul') do set "N8NSTATE=%%S"
if /I not "%N8NSTATE%"=="running" (
  echo Project 1 is not running, so the node is not loaded. Nothing to remove.
  goto done
)

echo Removing the Doc Grounding node. Workflows stay in the n8n database.
powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\windows\uninstall-n8n.ps1"
if errorlevel 1 (
  echo Remove failed. Read the messages above.
  goto done
)

echo Stopped.
echo To install the node again, run startDocGrounding.cmd

:done
echo.
pause
endlocal
