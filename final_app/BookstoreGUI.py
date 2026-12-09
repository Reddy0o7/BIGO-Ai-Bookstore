"""
BookstoreGUI.py  (pseudocode 4.1 BookstoreGUI)

This is the main file of the Big O Smart Bookstore. Run it, then open http://localhost:5050

What it does:
  1. Starts a small web server (Flask).
  2. Sends the page (templates/BookstoreGUI.html + static/BookstoreGUI.js) to the browser.
  3. Every time the user clicks something, the browser asks one of the "/api/..." addresses
     below. Each one calls the right class from the bookstore folder and sends back the answer.

So this file doesn't do any bookstore rules itself. It just connects the screens to the classes.
"""
import base64
import os
import secrets

from flask import Flask, jsonify, render_template, request, session

from bookstore import (AccountManager, AuthManager, Catalog_and_Book, DataStore,
                       RatingManager_and_TabooFilter, Recommender, User_and_Subclasses)
from bookstore.ChatBot_RAGEngine_OllamaLLM import ChatBot, OllamaLLM
from bookstore.FaceRecognizer_VoiceRecognizer_EmotionDetector import FaceRecognizer, VoiceRecognizer
from bookstore.RatingManager_and_TabooFilter import TabooFilter
from bookstore.trace import get_trace, trace

#setup
app = Flask(__name__)

# The session (who is logged in) is kept in a browser cookie that is signed with a secret key.
# We make a random key the first time and save it in data/secret.key.
key_file = DataStore.path("secret.key")
if not os.path.exists(key_file):
    with open(key_file, "w") as f:
        f.write(secrets.token_hex(16))
app.secret_key = open(key_file).read().strip()

# biggest upload allowed (cover pictures, voice clips): 20 MB
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024


#helpers used by every page

def current_user():
    """Who is using the site right now. Anyone not logged in is a Visitor."""
    user_id = session.get("userID")
    if user_id:
        user = User_and_Subclasses.get_user(user_id)
        if user and user.status == "active":
            return user
        session.pop("userID", None)      # account was deleted or suspended, so log them out
    return User_and_Subclasses.Visitor()


def me():
    """Info about the current user that the browser shows in the top bar."""
    user = current_user()
    info = user.to_json()
    info["loggedIn"] = user.userType != "VS"
    info["emotion"] = session.get("emotion") if info["loggedIn"] else None
    return info


def ok(**data):
    """A successful answer. Also sends who is logged in and which methods ran (for the bottom bar)."""
    data["ok"] = True
    data["trace"] = get_trace()
    data["me"] = me()
    return jsonify(data)


def fail(message, code=400, **data):
    """An error answer. The browser shows the message to the user."""
    data["ok"] = False
    data["error"] = message
    data["trace"] = get_trace()
    data["me"] = me()
    return jsonify(data), code


def book_info(book):
    """A book plus its weighted star rating, ready to show on a card."""
    info = book.to_json()
    info["rating"] = RatingManager_and_TabooFilter.weightedAverage(book.bookID)
    info["ratingCount"] = len(RatingManager_and_TabooFilter.ratings_for(book.bookID))
    return info


def log_out_if_suspended(user):
    """A fine or a warning can suspend the account. If so, log the user out right away."""
    if user.status == "suspended" and session.get("userID") == user.userID:
        session.clear()
        return True
    return False


def is_customer(user):
    return user.userType in ("RC", "VC")

# the page itself

@app.route("/")
def index():
    return render_template("BookstoreGUI.html")


@app.get("/api/status")
def status():
    """Is Ollama running? Does the super-user still need to set up a face or voice?"""
    su_needs_setup = []
    for user in User_and_Subclasses.all_users():
        if user.userType == "SU" and not FaceRecognizer.enrolled(user.userID) \
                and not VoiceRecognizer.enrolled(user.userID):
            su_needs_setup.append(user.userID)
    return ok(ollama=OllamaLLM.available(), suSetupNeeded=su_needs_setup)
