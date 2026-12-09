"""RatingManager and TabooFilter."""
import re

from . import AccountManager, DataStore
from .trace import trace


class TabooFilter:
    @staticmethod
    def words():
        return DataStore.load_words()

    @staticmethod
    def countTaboo(comment):
        trace("TabooFilter.countTaboo")
        taboo = set(TabooFilter.words())
        return sum(1 for w in re.findall(r"[A-Za-z0-9']+", comment) if w.lower() in taboo)

    @staticmethod
    def mask(comment):
        trace("TabooFilter.mask")
        taboo = set(TabooFilter.words())
        return re.sub(r"[A-Za-z0-9']+",
                      lambda m: "*" * len(m.group()) if m.group().lower() in taboo else m.group(),
                      comment)

    @staticmethod
    def addWord(w):
        trace("TabooFilter.addWord")
        w = w.strip().lower()
        if not w or not re.fullmatch(r"[a-z0-9']+", w):
            return "Enter a single word"
        words = TabooFilter.words()
        if w in words:
            return "Already on the list"
        words.append(w)
        DataStore.save_words(words)
        return ""

    @staticmethod
    def removeWord(w):
        trace("TabooFilter.removeWord")
        w = w.strip().lower()
        words = TabooFilter.words()
        if w not in words:
            return "Not on the list"
        words.remove(w)
        DataStore.save_words(words)
        return ""


def ratings_for(bookID):
    return [r for r in DataStore.load("ratings.txt") if r["bookID"] == bookID]


def weightedAverage(bookID):
    trace("RatingManager.weightedAverage")
    total = weights = 0
    for r in ratings_for(bookID):
        w = 2 if r["isPurchaser"] == "1" else 1
        total += w * int(r["stars"])
        weights += w
    return round(total / weights, 2) if weights else 0


def has_bought(userID, bookID):
    return any(h["userID"] == userID and h["bookID"] == bookID and h["action"] == "purchase"
               for h in DataStore.load("history.txt"))


def submitRating(user, bookID, stars, comment):
    """Returns (status, message, user). status is 'saved', 'blocked' or 'error'."""
    trace("RatingManager.submitRating")
    try:
        stars = int(stars)
    except (TypeError, ValueError):
        stars = 0
    if stars not in (1, 2, 3, 4, 5):
        return "error", "Please choose 1 to 5 stars", user
    comment = (comment or "").strip()
    n = TabooFilter.countTaboo(comment)
    if n > 3:
        msg = f"Your comment was blocked because it has {n} taboo words."
        if user.is_customer:
            user, extra = AccountManager.addWarning(user)
            msg += " " + extra
        return "blocked", msg, user
    clean = TabooFilter.mask(comment)
    bought = user.is_customer and has_bought(user.userID, bookID)
    DataStore.append("ratings.txt", {
        "ratingID": DataStore.next_id("ratings.txt", "ratingID", "R"),
        "bookID": bookID, "userID": user.userID if user.userType != "VS" else "visitor",
        "stars": stars, "comment": clean, "isPurchaser": "1" if bought else "0",
        "date": DataStore.today()})
    updateOrderLists(bookID)
    msg = "Thanks, your rating was saved."
    if clean != comment:
        msg += " Some words were replaced with *."
    return "saved", msg, user


def updateOrderLists(bookID):
    trace("RatingManager.updateOrderLists")
    lists = [x for x in DataStore.load("lists.txt") if x["bookID"] != bookID]
    if len(ratings_for(bookID)) > 3:
        avg = weightedAverage(bookID)
        if avg < 2:
            lists.append({"bookID": bookID, "list": "no-order"})
        elif avg > 4:
            lists.append({"bookID": bookID, "list": "to-order"})
    DataStore.save("lists.txt", lists)
