@echo off
rem Lanzador para Windows (requiere Python 3 con: pip install -r requirements.txt)
cd /d "%~dp0"
pythonw -m bootlogostudio %*
