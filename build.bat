@echo off
REM Build MikuLator.exe (single-file Windows app) from source.
REM Requires Python 3.10+ with Tkinter installed.
setlocal
python -m pip install -r requirements.txt
python -m PyInstaller --noconfirm --onefile --windowed --name MikuLator --icon assets\icon.ico --add-data "assets;assets" mikulator.py
echo.
echo Done: dist\MikuLator.exe
pause
