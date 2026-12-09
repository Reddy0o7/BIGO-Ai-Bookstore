"""DataStore: reads and writes the local text files (no database, like the spec says).

Every file is one header line, then one record per line, fields split by "|".
"""
import os
import threading
from datetime import date

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "data")

HEADERS = {
    "users.txt": ["userID", "name", "userType", "balance", "warnings", "status",
                  "purchaseCount", "totalPaid"],
    "books.txt": ["bookID", "title", "author", "category", "year", "price", "description",
                  "moods", "gutenbergID", "purchaseCount", "viewCount"],
    "history.txt": ["userID", "bookID", "action", "date"],
    "ratings.txt": ["ratingID", "bookID", "userID", "stars", "comment", "isPurchaser", "date"],
    "transactions.txt": ["transID", "userID", "bookID", "type", "amount", "date"],
    "lists.txt": ["bookID", "list"],
}

_lock = threading.RLock()


def path(name):
    return os.path.join(DATA, name)


def today():
    return date.today().isoformat()


def _clean(value):
    return str(value).replace("|", "/").replace("\n", " ").replace("\r", " ")


def load(name):
    """load(file): returns a list of dictionaries, one per line."""
    with _lock:
        p = path(name)
        if not os.path.exists(p):
            save(name, [])
            return []
        with open(p, encoding="utf-8") as fh:
            lines = fh.read().splitlines()
        if not lines:
            return []
        header = lines[0].split("|")
        return [dict(zip(header, line.split("|"))) for line in lines[1:] if line.strip()]


def save(name, records):
    """save(file, records): rewrites the whole file."""
    with _lock:
        header = HEADERS[name]
        tmp = path(name) + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write("|".join(header) + "\n")
            for r in records:
                fh.write("|".join(_clean(r.get(h, "")) for h in header) + "\n")
        os.replace(tmp, path(name))


def append(name, record):
    with _lock:
        rows = load(name)
        rows.append(record)
        save(name, rows)


def next_id(name, key, prefix, width=4):
    rows = load(name)
    n = 0
    for r in rows:
        digits = r.get(key, "")[len(prefix):]
        if digits.isdigit():
            n = max(n, int(digits))
    return f"{prefix}{n + 1:0{width}d}"


# taboo.txt is just one word per line
def load_words():
    with _lock:
        p = path("taboo.txt")
        if not os.path.exists(p):
            return []
        with open(p, encoding="utf-8") as fh:
            return [w.strip().lower() for w in fh if w.strip()]


def save_words(words):
    with _lock:
        with open(path("taboo.txt"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(words) + ("\n" if words else ""))
