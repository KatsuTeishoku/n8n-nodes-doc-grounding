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

where node >nul 2>&1
if errorlevel 1 (
  echo Node.js was not found. Install Node.js 20 LTS or newer, then run this again.
  goto done
)

for /f "delims=" %%S in ('docker inspect -f "{{.State.Status}}" n8n 2^>nul') do set "N8NSTATE=%%S"
if /I not "%N8NSTATE%"=="running" (
  echo Project 1 is not running. Start it with startN8Nserver.cmd, then run this again.
  goto done
)

if not exist "dist\nodes\DocGrounding\DocGrounding.node.js" (
  echo Building the Doc Grounding node...
  powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\windows\build.ps1"
  if errorlevel 1 (
    echo Build failed. Read the messages above.
    goto done
  )
)

echo Installing the Doc Grounding node into n8n...
powershell -NoProfile -ExecutionPolicy Bypass -File "scripts\windows\install-n8n.ps1"
if errorlevel 1 (
  echo Install failed. Read the messages above.
  goto done
)

echo.
echo The node is loaded. Open https://localhost:8443 and accept the certificate warning.
echo To remove the node, run stopDocGrounding.cmd

:done
echo.
pause
endlocal
