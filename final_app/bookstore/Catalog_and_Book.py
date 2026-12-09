"""Catalog and Book: browsing, keyword search, picture search, adding books."""
import io
import os
import re

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import DataStore
from .trace import trace

COVERS = os.path.join(DataStore.BASE, "static", "covers")
CATEGORIES = ["Literature", "Mystery", "Adventure", "Science Fiction", "Science",
              "Children", "Philosophy", "Horror"]
MOODS = ["uplifting", "adventure", "calm", "mystery"]
STOP = {"the", "a", "an", "of", "and", "or", "to", "in", "on", "is", "for", "by", "with", "book", "books"}


class Book:
    def __init__(self, r):
        self.bookID = r["bookID"]
        self.title = r["title"]
        self.author = r["author"]
        self.category = r["category"]
        self.year = int(r.get("year") or 0)
        self.price = float(r.get("price") or 0)
        self.description = r.get("description", "")
        self.moods = [m for m in r.get("moods", "").split(",") if m]
        self.gutenbergID = r.get("gutenbergID", "")
        self.purchaseCount = int(r.get("purchaseCount") or 0)
        self.viewCount = int(r.get("viewCount") or 0)

    def to_record(self):
        return {"bookID": self.bookID, "title": self.title, "author": self.author,
                "category": self.category, "year": self.year, "price": f"{self.price:.2f}",
                "description": self.description, "moods": ",".join(self.moods),
                "gutenbergID": self.gutenbergID, "purchaseCount": self.purchaseCount,
                "viewCount": self.viewCount}

    def to_json(self):
        d = self.to_record()
        d["price"] = self.price
        d["cover"] = f"/static/covers/{self.bookID}.png"
        d["read"] = (f"https://www.gutenberg.org/ebooks/{self.gutenbergID}" if self.gutenbergID else "")
        return d

    def _bump(self, field):
        rows = DataStore.load("books.txt")
        for r in rows:
            if r["bookID"] == self.bookID:
                r[field] = str(int(r.get(field) or 0) + 1)
                setattr(self, field, int(r[field]))
        DataStore.save("books.txt", rows)

    def recordView(self):
        trace("Book.recordView")
        self._bump("viewCount")

    def recordPurchase(self):
        trace("Book.recordPurchase")
        self._bump("purchaseCount")


def all_books():
    return [Book(r) for r in DataStore.load("books.txt")]


def getBook(bookID):
    trace("Catalog.getBook")
    for b in all_books():
        if b.bookID == bookID:
            return b
    return None


def authors():
    return sorted({b.author for b in all_books()})


def categories():
    return sorted({b.category for b in all_books()} | set(CATEGORIES))


def browse(category="Any", author="Any", year_from=None, year_to=None):
    trace("Catalog.browse")
    if year_from and year_to and year_from > year_to:
        return None, "Please enter a valid year range"
    out = []
    for b in all_books():
        if category not in ("", "Any") and b.category != category:
            continue
        if author not in ("", "Any") and b.author != author:
            continue
        if year_from and b.year < year_from:
            continue
        if year_to and b.year > year_to:
            continue
        out.append(b)
    if not out:
        return [], "No books found"
    return out, ""


def words_of(text):
    return [w for w in re.findall(r"[a-z0-9']+", text.lower()) if w not in STOP]


def searchByKeyword(text):
    trace("Catalog.searchByKeyword")
    keys = words_of(text)
    scored = []
    for b in all_books():
        hay = " ".join([b.title, b.author, b.category, b.description, " ".join(b.moods)]).lower()
        score = sum(1 for k in keys if k in hay)
        if score:
            scored.append((score, b))
    scored.sort(key=lambda x: (-x[0], x[1].title))
    return [b for _, b in scored]


# picture search
# OpenCV's ORB finds small "corner" points in a picture and describes each one.
# We find those points in the uploaded photo and in every cover, and count how many
# match. The cover with the most matching points is the book in the photo.
orb = cv2.ORB_create(nfeatures=1000)
matcher = cv2.BFMatcher(cv2.NORM_HAMMING, crossCheck=True)
MIN_MATCHES = 25   # fewer matching points than this = not a cover we know


def keypoints(img):
    gray = np.asarray(img.convert("L").resize((400, 600)))   # same size as our covers
    return orb.detectAndCompute(gray, None)[1]


def searchByImage(file_bytes, filename=""):
    trace("Catalog.searchByImage")
    if filename and not filename.lower().endswith((".jpg", ".jpeg", ".png")):
        return None, "Please upload a JPG or PNG image"
    try:
        photo = keypoints(Image.open(io.BytesIO(file_bytes)))
    except Exception:
        return None, "Please upload a JPG or PNG image"
    scored = []
    for b in all_books():
        cover = keypoints(Image.open(os.path.join(COVERS, f"{b.bookID}.png")))
        if photo is None or cover is None:
            continue
        good = [m for m in matcher.match(photo, cover) if m.distance < 30]   # close matches only
        scored.append((len(good), b))
    scored.sort(key=lambda x: -x[0])
    if not scored or scored[0][0] < MIN_MATCHES:
        return [], "No matching books found"
    best = scored[0][0]
    # show the best cover, plus any other cover that matched almost as well
    return [b for n, b in scored if n >= 0.75 * best], ""


# ---------- covers ----------
PALETTE = ["#2F4B7C", "#7A2D6E", "#1F7A4D", "#A6620A", "#B3261E", "#3D5A80", "#6B4E9B",
           "#2A7F8C", "#8C3B2A", "#4E6E2E", "#9B3D61", "#355C7D"]


def _font(size, bold=False):
    names = (["DejaVuSerif-Bold.ttf", "Georgia Bold.ttf", "/System/Library/Fonts/Supplemental/Georgia Bold.ttf"]
             if bold else
             ["DejaVuSans.ttf", "Arial.ttf", "/System/Library/Fonts/Supplemental/Arial.ttf"])
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except Exception:
            pass
    return ImageFont.load_default(size=size)


def _wrap(draw, text, font, width):
    lines, line = [], ""
    for word in text.split():
        test = (line + " " + word).strip()
        if draw.textlength(test, font=font) <= width:
            line = test
        else:
            if line:
                lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def make_cover(book_id, title, author):
    """Draws a simple cover picture for a book that has no cover image."""
    n = int(re.sub(r"\D", "", book_id) or 0)
    bg = PALETTE[n % len(PALETTE)]
    img = Image.new("RGB", (400, 600), bg)
    d = ImageDraw.Draw(img)
    d.rectangle([24, 24, 376, 576], outline="#FFFFFF", width=3)
    # simple shapes so every cover looks different (helps picture search)
    rng = np.random.default_rng(n * 7919 + 13)
    for _ in range(3):
        x, y, r = rng.integers(60, 340), rng.integers(330, 480), rng.integers(25, 70)
        shade = tuple(int(c) for c in rng.integers(150, 255, 3))
        d.ellipse([x - r, y - r, x + r, y + r], outline=shade, width=6)
    ft, fa = _font(40, True), _font(24)
    y = 70
    for line in _wrap(d, title, ft, 320)[:5]:
        d.text((200, y), line, font=ft, fill="#FFFFFF", anchor="ma")
        y += 50
    d.text((200, 520), author, font=fa, fill="#F0F0F0", anchor="ma")
    img.save(os.path.join(COVERS, f"{book_id}.png"))


def addBook(info, cover_bytes=None):
    trace("Catalog.addBook")
    for field in ("title", "author", "category", "year", "price"):
        if not str(info.get(field, "")).strip():
            return None, f"Please fill in the {field}"
    try:
        price = float(info["price"])
        year = int(info["year"])
    except ValueError:
        return None, "Price and year must be numbers"
    if price <= 0:
        return None, "Price must be a positive number"
    books = all_books()
    for b in books:
        if b.title.lower() == info["title"].strip().lower() and b.author.lower() == info["author"].strip().lower():
            return None, "This book is already in the store"
    book_id = DataStore.next_id("books.txt", "bookID", "B", 3)
    moods = [m for m in info.get("moods", []) if m in MOODS]
    book = Book({"bookID": book_id, "title": info["title"].strip(), "author": info["author"].strip(),
                 "category": info["category"].strip(), "year": year, "price": price,
                 "description": info.get("description", "").strip(), "moods": ",".join(moods),
                 "gutenbergID": str(info.get("gutenbergID", "")).strip(), "purchaseCount": 0,
                 "viewCount": 0})
    if cover_bytes:
        try:
            Image.open(io.BytesIO(cover_bytes)).convert("RGB").resize((400, 600)).save(
                os.path.join(COVERS, f"{book_id}.png"))
        except Exception:
            return None, "The cover must be a JPG or PNG image"
    else:
        make_cover(book_id, book.title, book.author)
    DataStore.append("books.txt", book.to_record())
    return book, ""
