@echo off
REM One-click run on Windows. First time: install Python 3.11+ from python.org (tick "Add to PATH").
cd /d "%~dp0"
python -m pip install --quiet -r requirements.txt
python -m evmon run %*
start "" "docs\index.html"
