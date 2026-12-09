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

# home, browse, search

@app.get("/api/home")
def home():
    """showHomePage(): top 3 books (changed by mood if logged in with face)."""
    trace("BookstoreGUI.showHomePage")
    user = current_user()
    emotion = session.get("emotion") if user.userType != "VS" else None

    books = Recommender.getTop3(user, emotion)

    greeting = Recommender.MOOD_TEXT.get(emotion, "") if emotion else ""
    if is_customer(user):
        why = "Based on what you browsed and bought"
    else:
        why = "Most purchased and browsed"

    return ok(top3=[book_info(b) for b in books], greeting=greeting, why=why,
              categories=Catalog_and_Book.categories(), authors=Catalog_and_Book.authors())


@app.get("/api/books")
def browse():
    """Browse by category, author and year range."""
    def to_year(text):
        if not text:
            return None
        try:
            return int(text)
        except ValueError:
            return "bad"

    year_from = to_year(request.args.get("from"))
    year_to = to_year(request.args.get("to"))
    if year_from == "bad" or year_to == "bad":
        return fail("Please enter a valid year range")

    category = request.args.get("category", "Any")
    author = request.args.get("author", "Any")
    books, message = Catalog_and_Book.browse(category, author, year_from, year_to)
    if books is None:
        return fail(message)
    return ok(books=[book_info(b) for b in books], message=message)


@app.get("/api/search")
def search():
    """Search by keywords."""
    words = request.args.get("q", "").strip()
    if not words:
        return fail("Type a keyword or upload a picture")
    books = Catalog_and_Book.searchByKeyword(words)
    message = "" if books else "No matching books found"
    return ok(books=[book_info(b) for b in books], message=message)


@app.post("/api/search/image")
def search_image():
    """Search by a picture of a book cover."""
    picture = request.files.get("image")
    if not picture:
        return fail("Type a keyword or upload a picture")
    books, message = Catalog_and_Book.searchByImage(picture.read(), picture.filename)
    if books is None:
        return fail(message)
    return ok(books=[book_info(b) for b in books], message=message)

#  one book: view, buy, rate

@app.get("/api/book/<book_id>")
def book_page(book_id):
    """showBookPage(bookID): book info, comments, price for this user."""
    trace("BookstoreGUI.showBookPage")
    book = Catalog_and_Book.getBook(book_id)
    if not book:
        return fail("Book not found", 404)

    user = current_user()
    book.recordView()
    if is_customer(user):     # remember what customers look at, for their top 3
        DataStore.append("history.txt", {"userID": user.userID, "bookID": book.bookID,
                                         "action": "view", "date": DataStore.today()})

    comments = []
    for r in reversed(RatingManager_and_TabooFilter.ratings_for(book.bookID)):   # newest first
        comments.append({"user": r["userID"], "stars": int(r["stars"]), "comment": r["comment"],
                         "purchaser": r["isPurchaser"] == "1", "date": r.get("date", "")})

    order_lists = {row["bookID"]: row["list"] for row in DataStore.load("lists.txt")}
    owned = is_customer(user) and RatingManager_and_TabooFilter.has_bought(user.userID, book.bookID)

    return ok(book=book_info(book),
              comments=comments,
              onList=order_lists.get(book.bookID, ""),                     # to-order / no-order
              yourPrice=round(book.price * (1 - user.getDiscount()), 2),   # VIP pays 10% less
              canBuy=is_customer(user),
              owned=owned)


@app.post("/api/book/<book_id>/buy")
def buy(book_id):
    """RegisteredCustomer.purchase(): AccountManager does the balance, fine and VIP rules."""
    book = Catalog_and_Book.getBook(book_id)
    if not book:
        return fail("Book not found", 404)
    bought, message, user = AccountManager.processPurchase(current_user(), book)
    logged_out = log_out_if_suspended(user)
    if not bought:
        return fail(message, loggedOut=logged_out)
    return ok(message=message)


@app.post("/api/book/<book_id>/rate")
def rate(book_id):
    """User.rateBook(): RatingManager checks taboo words and saves the stars + comment."""
    if not Catalog_and_Book.getBook(book_id):
        return fail("Book not found", 404)
    form = request.get_json(force=True)
    result, message, user = RatingManager_and_TabooFilter.submitRating(
        current_user(), book_id, form.get("stars"), form.get("comment", ""))
    logged_out = log_out_if_suspended(user)
    if result != "saved":
        return fail(message, loggedOut=logged_out, blocked=(result == "blocked"))
    return ok(message=message)

#  chat box

@app.post("/api/chat")
def chat():
    """showChatBox(): the question goes to ChatBot (RAG first, then the LLM)."""
    trace("BookstoreGUI.showChatBox")
    question = (request.get_json(force=True).get("question") or "").strip()
    if not question:
        return fail("Type a question first")
    reply = ChatBot.answer(question, current_user(), session.get("emotion"))
    return ok(**reply)

#  my account

@app.get("/api/account")
def account():
    """My account page: purchases, deposits and fines."""
    user = current_user()
    if user.userType == "VS":
        return fail("Please log in", 401)

    titles = {b.bookID: b.title for b in Catalog_and_Book.all_books()}
    history = []
    for t in DataStore.load("transactions.txt"):
        if t["userID"] == user.userID:
            t["title"] = titles.get(t["bookID"], "")
            history.append(t)

    return ok(transactions=list(reversed(history)),        # newest first
              face=FaceRecognizer.enrolled(user.userID),
              voice=VoiceRecognizer.enrolled(user.userID))


@app.post("/api/deposit")
def deposit():
    """RegisteredCustomer.deposit()"""
    user = current_user()
    if not is_customer(user):
        return fail("Only customers can deposit money")
    amount = request.get_json(force=True).get("amount")
    user, error = AccountManager.deposit(user, amount)
    if error:
        return fail(error)
    return ok(message=f"Deposited. New balance ${user.balance:.2f}")

#  register and log in

def read_voice_clips(clips):
    """The browser sends each voice clip as text (base64). Turn them back into WAV files."""
    wav_files = []
    for clip in clips or []:
        try:
            wav_files.append(base64.b64decode(clip.split(",")[-1]))
        except Exception:
            pass      # skip a broken clip
    return wav_files


@app.post("/api/register")
def register():
    """Visitor.register(): username + face fingerprints and/or voice clips."""
    trace("Visitor.register")
    form = request.get_json(force=True)
    user, error = AuthManager.registerUser(
        form.get("username"),
        form.get("name"),
        form.get("faces") or [],                 # the 128-number face fingerprints
        read_voice_clips(form.get("voices")),     # the WAV clips
        bool(form.get("superUser")))              # first-run super-user setup
    if error:
        return fail(error)
    return ok(message=f"Welcome, {user.name}! Your account is ready. Now log in with your face or voice.")

# Logging in has 2 steps:
#   step 1 (face or voice) finds who it looks/sounds like and remembers them as "pending"
#   step 2 (confirm) happens after the user answers "Is this you?"

@app.post("/api/login/face")
def login_face():
    """Step 1 with face: AuthManager.loginByFace() also reads the mood (our creative feature)."""
    trace("BookstoreGUI.showLoginScreen")
    form = request.get_json(force=True)
    user, emotion, confidence, error = AuthManager.loginByFace(form.get("descriptor"),
                                                               form.get("expressions"))
    if error:
        return fail(error)
    session["pending"] = {"userID": user.userID, "emotion": emotion}
    return ok(candidate=user.name, confidence=round(confidence, 2), emotion=emotion)


@app.post("/api/login/voice")
def login_voice():
    """Step 1 with voice: AuthManager.loginByVoice()"""
    trace("BookstoreGUI.showLoginScreen")
    clips = read_voice_clips([request.get_json(force=True).get("clip", "")])
    if not clips:
        return fail("No recording received")
    user, confidence, error = AuthManager.loginByVoice(clips[0])
    if error:
        return fail(error)
    session["pending"] = {"userID": user.userID, "emotion": None}
    return ok(candidate=user.name, confidence=round(confidence, 2))


@app.post("/api/login/confirm")
def login_confirm():
    """Step 2: the user clicked Yes or No on "Is this you?"."""
    pending = session.pop("pending", None)
    if not pending:
        return fail("Please log in again")
    if not request.get_json(force=True).get("yes"):
        return fail("Login cancelled")
    user, error = AuthManager.confirmLogin(pending["userID"])     # stops suspended accounts
    if error:
        return fail(error)
    session["userID"] = user.userID
    session["emotion"] = pending["emotion"]
    return ok(message=f"Welcome back, {user.name}!")


@app.post("/api/logout")
def logout():
    session.clear()
    return ok()

#  super-user (admin panel)

def is_super_user():
    return current_user().userType == "SU"


@app.get("/api/admin")
def admin():
    """showAdminPanel(): finance report, taboo words, all accounts."""
    trace("BookstoreGUI.showAdminPanel")
    if not is_super_user():
        return fail("Access denied", 403)

    accounts = []
    for user in User_and_Subclasses.all_users():
        info = user.to_json()
        info["face"] = FaceRecognizer.enrolled(user.userID)
        info["voice"] = VoiceRecognizer.enrolled(user.userID)
        accounts.append(info)

    return ok(report=AccountManager.financeReport(),
              titles={b.bookID: b.title for b in Catalog_and_Book.all_books()},
              taboo=TabooFilter.words(),
              users=accounts,
              categories=Catalog_and_Book.categories(),
              moods=Catalog_and_Book.MOODS)


@app.post("/api/admin/book")
def admin_add_book():
    """SuperUser.addBook(): the form fields plus an optional cover picture."""
    trace("SuperUser.addBook")
    if not is_super_user():
        return fail("Access denied", 403)
    info = request.form.to_dict()
    info["moods"] = request.form.getlist("moods")
    cover = request.files.get("cover")
    cover_bytes = cover.read() if cover and cover.filename else None
    book, error = Catalog_and_Book.addBook(info, cover_bytes)
    if error:
        return fail(error)
    return ok(message=f"Added {book.title} as {book.bookID}", bookID=book.bookID)


@app.post("/api/admin/taboo")
def admin_taboo():
    """SuperUser.editTabooList(): add or remove one word."""
    trace("SuperUser.editTabooList")
    if not is_super_user():
        return fail("Access denied", 403)
    form = request.get_json(force=True)
    word = form.get("word", "")
    if form.get("action") == "add":
        error = TabooFilter.addWord(word)
    else:
        error = TabooFilter.removeWord(word)
    if error:
        return fail(error)
    return ok(taboo=TabooFilter.words())


@app.post("/api/admin/reopen")
def admin_reopen():
    """SuperUser.reopenAccount(): deposit money into a suspended account to make it active again."""
    trace("SuperUser.reopenAccount")
    if not is_super_user():
        return fail("Access denied", 403)
    form = request.get_json(force=True)
    error = AccountManager.reopen(form.get("userID", ""), form.get("amount"))
    if error:
        return fail(error)
    return ok(message=f"{form.get('userID')} is active again")

#  start the app

if __name__ == "__main__":
    print("\n  Big O Smart Bookstore running at  http://localhost:5050\n")
    if OllamaLLM.available():
        print("  Ollama: found")
    else:
        print("  Ollama: not running (chat still answers from local files)")
    app.run(host="127.0.0.1", port=5050, threaded=True)
