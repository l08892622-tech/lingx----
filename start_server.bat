@echo off
cd /d %~dp0
set "PYTHON="
for %%P in ("E:\anaconda\python.exe" "C:\Python312\python.exe" "C:\Python311\python.exe" "%USERPROFILE%\anaconda3\python.exe") do (
  if exist %%P set "PYTHON=%%~P"
)
if not defined PYTHON set "PYTHON=python"
echo.
echo Service is starting. Open one of these URLs after startup:
echo Local:   http://127.0.0.1:8000
echo Remote:  http://SERVER_PUBLIC_IP:8000
echo Do NOT open http://0.0.0.0:8000 in a browser.
echo.
"%PYTHON%" -m uvicorn app.main:app --host 0.0.0.0 --port 8000
if errorlevel 1 pause
