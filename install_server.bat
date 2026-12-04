@echo off
cd /d %~dp0
set "PYTHON="
for %%P in ("E:\anaconda\python.exe" "C:\Python312\python.exe" "C:\Python311\python.exe" "%USERPROFILE%\anaconda3\python.exe") do (
  if exist %%P set "PYTHON=%%~P"
)
if not defined PYTHON set "PYTHON=python"
echo Installing dependencies...
"%PYTHON%" -m pip install -r requirements.txt
echo.
echo Install finished. Run start_server.bat next.
pause
