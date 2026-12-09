"""Recommender: top 3 books, with the emotion-aware twist (our creative feature)."""
from . import Catalog_and_Book, DataStore
from .trace import trace

MOOD_TO_GENRE = {          # detected mood -> kind of book we suggest
    "sad": "uplifting",
    "happy": "adventure",
    "angry": "calm",
    "surprised": "mystery",
}

MOOD_TEXT = {
    "sad": "You look a little down, so here are some uplifting reads.",
    "happy": "You look happy! Here are some adventures to match.",
    "angry": "Rough day? Here are some calm, light reads.",
    "surprised": "You look surprised, so here are some mysteries.",
}


def _history(userID):
    return [h for h in DataStore.load("history.txt") if h["userID"] == userID]


def popularTop3(exclude=()):
    trace("Recommender.popularTop3")
    books = [b for b in Catalog_and_Book.all_books() if b.bookID not in exclude]
    books.sort(key=lambda b: (-(b.purchaseCount + b.viewCount), b.title))
    return books[:3]


def personalTop3(user):
    trace("Recommender.personalTop3")
    hist = _history(user.userID)
    if not hist:
        return popularTop3()
    by_id = {b.bookID: b for b in Catalog_and_Book.all_books()}
    seen = [by_id[h["bookID"]] for h in hist if h["bookID"] in by_id]
    owned = {h["bookID"] for h in hist if h["action"] == "purchase"}
    scored = []
    for b in by_id.values():
        if b.bookID in owned:
            continue
        score = 0
        for s in seen:
            if b.category == s.category:
                score += 2
            if b.author == s.author:
                score += 3
        scored.append((score, b.purchaseCount + b.viewCount, b))
    scored.sort(key=lambda x: (-x[0], -x[1], x[2].title))
    top = [b for score, _, b in scored if score > 0][:3]
    for b in popularTop3(exclude=owned | {x.bookID for x in top}):
        if len(top) < 3:
            top.append(b)
    return top


def applyMood(books, emotion, user=None):
    trace("Recommender.applyMood")
    genre = MOOD_TO_GENRE.get(emotion)
    if not genre:
        return books
    owned = set()
    liked_cats, liked_authors = set(), set()
    if user is not None and user.userType in ("RC", "VC"):
        by_id = {b.bookID: b for b in Catalog_and_Book.all_books()}
        for h in _history(user.userID):
            b = by_id.get(h["bookID"])
            if b:
                liked_cats.add(b.category)
                liked_authors.add(b.author)
                if h["action"] == "purchase":
                    owned.add(b.bookID)
    matches = [b for b in Catalog_and_Book.all_books() if genre in b.moods and b.bookID not in owned]
    matches.sort(key=lambda b: (-(3 * (b.author in liked_authors) + 2 * (b.category in liked_cats)),
                                -(b.purchaseCount + b.viewCount)))
    out = []
    for b in matches + books:
        if b.bookID not in {x.bookID for x in out}:
            out.append(b)
    return out[:3]


def getTop3(user, emotion=None):
    trace("Recommender.getTop3")
    books = personalTop3(user) if user.userType in ("RC", "VC") else popularTop3()
    if emotion and emotion != "neutral":
        books = applyMood(books, emotion, user)
    return books
