@echo off
setlocal
cd /d "%~dp0"
title TNet SnipKeys - Install
echo ============================================================
echo   TNet SnipKeys v2 installer
echo   Type a shortcut anywhere - it pastes your text / email.
echo   Profiles + ALO fill web forms for you.
echo ============================================================
echo.

rem --- Find Python (py launcher first, then python) ---
set "PY="
where py >nul 2>nul && set "PY=py -3"
if not defined PY ( where python >nul 2>nul && set "PY=python" )
if not defined PY (
  echo [X] Python was not found on this computer.
  echo.
  echo     1. Go to https://www.python.org/downloads/
  echo     2. Download Python 3.11 or newer and run the installer.
  echo     3. IMPORTANT: tick "Add python.exe to PATH" on the first screen.
  echo     4. Then double-click install.bat again.
  echo.
  pause
  exit /b 1
)
echo [OK] Python found:
%PY% --version
echo.

rem --- Create a private virtual environment next to the program ---
if not exist ".venv\Scripts\python.exe" (
  echo Creating .venv ...
  %PY% -m venv .venv
  if errorlevel 1 ( echo [X] Could not create the virtual environment. & pause & exit /b 1 )
) else (
  echo [OK] .venv already exists.
)

echo Installing packages (keyboard, pywin32, pystray, Pillow) ...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo [X] Package install failed. Check your internet connection and run install.bat again.
  pause
  exit /b 1
)
echo [OK] Packages installed.
echo.
echo Restoring ALO artwork and icons...
".venv\Scripts\python.exe" -m app.restore_assets
echo.

rem --- Desktop shortcut (no console window: pythonw) ---
echo Creating desktop shortcut "TNet SnipKeys" ...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$ws = New-Object -ComObject WScript.Shell;" ^
  "$lnk = $ws.CreateShortcut([IO.Path]::Combine([Environment]::GetFolderPath('Desktop'),'TNet SnipKeys.lnk'));" ^
  "$lnk.TargetPath = '%~dp0.venv\Scripts\pythonw.exe';" ^
  "$lnk.Arguments = '\"%~dp0main.py\"';" ^
  "$lnk.WorkingDirectory = '%~dp0';" ^
  "$lnk.IconLocation = '%~dp0assets\icon.ico';" ^
  "$lnk.Description = 'TNet SnipKeys - type a shortcut, paste anything';" ^
  "$lnk.Save()"
if errorlevel 1 echo [!] Shortcut creation failed - you can still start with run-hidden.vbs

echo.
echo ============================================================
echo   DONE. Starting TNet SnipKeys now...
echo   - Small window appears (always on top). Hide it any time;
echo     it lives in the system tray (near the clock).
echo   - Press Ctrl+Alt+S anywhere to show/hide it.
echo   - Fill in your Profile first (the person button), or ask ALO.
echo   - Try it: open Notepad or Outlook and type  111  or  ;;sig
echo.
echo   FILL THIS PAGE (one-time, 30 seconds):
echo   The browser extension lives in this folder:
echo     %~dp0extension
echo   In Chrome/Edge: chrome://extensions - Developer mode ON -
echo   Load unpacked - choose that folder - paste the pairing token
echo   from SnipKeys Settings (gear icon) into the extension options.
echo   SnipKeys also shows these steps when you click Fill this page.
echo ============================================================
echo.
start "" ".venv\Scripts\pythonw.exe" "%~dp0main.py"
pause
