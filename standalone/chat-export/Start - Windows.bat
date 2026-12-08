@echo off
setlocal
title Claude Chat Export
cd /d "%~dp0"
if not exist "app\export_chat.py" goto notunzipped

call :find_python
if defined PY goto run

echo Python 3.11 or newer is needed. It is free and you only install it once.
where winget >nul 2>nul
if errorlevel 1 goto manual
choice /c YN /m "Install Python now using the Windows package installer"
if errorlevel 2 goto manual
winget install -e --id Python.Python.3.12 --scope user
call :find_python
if defined PY goto run
echo.
echo If Python installed successfully, close this window and double-click this file again.
pause
exit /b 1

:manual
echo.
echo Install Python from https://www.python.org/downloads/
echo Tick "Add python.exe to PATH" in the installer, then double-click this file again.
start "" "https://www.python.org/downloads/"
pause
exit /b 1

:notunzipped
echo Please unzip first: right-click the zip file, choose "Extract All",
echo then double-click this file inside the extracted folder.
pause
exit /b 1

:run
%PY% "app\export_chat.py" %*
if errorlevel 1 pause
exit /b

:find_python
set "PY="
for %%C in ("py -3" "python" "python3") do (
  if not defined PY %%~C -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul && set "PY=%%~C"
)
if defined PY exit /b 0
for %%V in (314 313 312 311) do (
  if not defined PY if exist "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe" set PY="%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
)
exit /b 0
