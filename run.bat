@echo off
cd /d "%~dp0"

.core\.venv\Scripts\python.exe .core\scripts\main.py > runtime.txt

pause