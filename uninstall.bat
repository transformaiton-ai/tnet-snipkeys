@echo off
setlocal
cd /d "%~dp0"
title TNet SnipKeys - Uninstall
echo ============================================================
echo   TNet SnipKeys - Uninstall
echo ============================================================
echo.
echo This will:
echo   - close SnipKeys if it is running
echo   - remove the Desktop shortcut
echo   - remove "Start with Windows" if you turned it on
echo   - delete this program folder: %~dp0
echo.
echo Your shortcuts and profile live separately in:
echo   %APPDATA%\TNetSnipKeys
echo You will be asked whether to keep or delete them.
echo If you are upgrading to a newer SnipKeys, KEEP them.
echo.
set /p CONFIRM=Type Y and press Enter to uninstall, anything else to cancel:
if /i not "%CONFIRM%"=="Y" (
  echo Cancelled - nothing was removed.
  pause
  exit /b 0
)

echo.
echo Closing SnipKeys...
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and $_.CommandLine -like '*%~dp0main.py*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
timeout /t 2 /nobreak >nul

echo Removing Desktop shortcut...
del /q "%USERPROFILE%\Desktop\TNet SnipKeys.lnk" 2>nul
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$d=[Environment]::GetFolderPath('Desktop'); Remove-Item -LiteralPath (Join-Path $d 'TNet SnipKeys.lnk') -Force -ErrorAction SilentlyContinue"

echo Removing Start-with-Windows entry...
reg delete "HKCU\Software\Microsoft\Windows\CurrentVersion\Run" /v TNetSnipKeys /f >nul 2>nul

echo.
set /p DELDATA=Also delete your saved shortcuts and profile? Type Y to delete, Enter to KEEP them:
if /i "%DELDATA%"=="Y" (
  echo Deleting %APPDATA%\TNetSnipKeys ...
  rmdir /s /q "%APPDATA%\TNetSnipKeys" 2>nul
) else (
  echo Kept your shortcuts and profile in %APPDATA%\TNetSnipKeys
)

echo.
echo If you installed the browser extension, remove it too:
echo   Chrome/Edge - chrome://extensions - SnipKeys - Remove
echo.
echo Deleting the program folder now. This window will close by itself.
echo Done - SnipKeys is uninstalled.
timeout /t 3 /nobreak >nul

rem --- Delete our own folder from a temp script, then delete that script ---
set "CLEANUP=%TEMP%\tnet-snipkeys-cleanup.bat"
> "%CLEANUP%" echo @echo off
>>"%CLEANUP%" echo timeout /t 2 /nobreak ^>nul
>>"%CLEANUP%" echo rmdir /s /q "%~dp0"
>>"%CLEANUP%" echo del /q "%%~f0"
start "" /min "%CLEANUP%"
exit /b 0
