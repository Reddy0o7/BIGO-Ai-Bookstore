@echo off
REM Starts the Big O Smart Bookstore on Windows. Double-click this file.

REM go to the folder this file is in (final_app)
cd /d "%~dp0"

REM first time only: make a private Python folder (.venv) just for this app
if not exist .venv\Scripts\python.exe python -m venv .venv

REM install the packages listed in requirements.txt (quick if they are already installed)
.venv\Scripts\python -m pip install -q --disable-pip-version-check -r requirements.txt

REM if there is no sample data yet, make it (books, users, covers)
if not exist data\books.txt .venv\Scripts\python seed_data.py

REM open the website in the browser
start "" http://localhost:5050

REM start the app
.venv\Scripts\python BookstoreGUI.py
pause
