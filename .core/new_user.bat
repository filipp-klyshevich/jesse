@echo off
cd /d "%~dp0scripts"

"..\.venv\Scripts\python.exe" -m ext_tools.new_user

pause