#!/bin/bash
# Starts the Big O Smart Bookstore on a Mac. Double-click this file (or run: bash run_mac.command)

# go to the folder this file is in (final_app)
cd "$(dirname "$0")"

# first time only: make a private Python folder (.venv) just for this app
if [ ! -d .venv ]; then
  echo "First run: setting up Python (takes a minute)..."
  python3 -m venv .venv || { echo "Python 3 is missing. Install it from python.org"; read; exit 1; }
fi

# install the packages listed in requirements.txt (quick if they're already installed)
.venv/bin/pip install -q --disable-pip-version-check -r requirements.txt || { echo "Package install failed"; read; exit 1; }

# if there is no sample data yet, make it (books, users, covers)
if [ ! -f data/books.txt ]; then .venv/bin/python seed_data.py; fi

# open the website in the browser after 2 seconds
(sleep 2; open "http://localhost:5050") &

# start the app
.venv/bin/python BookstoreGUI.py
