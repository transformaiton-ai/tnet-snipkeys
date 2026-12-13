@echo off
rem Start TNet SnipKeys WITH a console window (useful if something breaks:
rem error messages stay visible). Normal use: the desktop shortcut.
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" main.py
) else (
  echo .venv not found - run install.bat first.
  pause
)
