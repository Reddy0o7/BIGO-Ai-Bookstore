"""
seed_data.py  -  resets the store back to the starting sample data.

What it does:
  1. Writes the sample books, users, purchases and ratings into the data/ text files.
  2. Writes the taboo words and the store info that the chatbot answers from.
  3. Draws a cover picture for every book (static/covers/).

Run it with:  python3 seed_data.py
WARNING: this deletes everyone's registered faces and voices, and all purchases made in the app.
"""
import os
import shutil

from bookstore import Catalog_and_Book, DataStore

#the sample data

# The 30 books. All are free classics from Project Gutenberg.
# Each line is: bookID, title, author, category, year, price, description, mood tags, Gutenberg ebook number
# (the mood tags are for our creative feature: uplifting / adventure / calm / mystery)
BOOKS = [
    ("B001", "Moby-Dick", "Herman Melville", "Adventure", 1851, 9.99, "Captain Ahab hunts the great white whale across the oceans", "adventure", 2701),
    ("B002", "Pride and Prejudice", "Jane Austen", "Literature", 1813, 8.50, "Elizabeth Bennet and Mr. Darcy clash and fall in love in English society", "uplifting,calm", 1342),
    ("B003", "Frankenstein", "Mary Shelley", "Horror", 1818, 7.99, "A young scientist creates life and is haunted by his creature", "mystery", 84),
    ("B004", "Dracula", "Bram Stoker", "Horror", 1897, 9.00, "A vampire travels from Transylvania to England, told through letters and diaries", "mystery", 345),
    ("B005", "Little Women", "Louisa May Alcott", "Literature", 1868, 8.99, "Four sisters grow up together during the American Civil War", "uplifting,calm", 514),
    ("B006", "The Adventures of Sherlock Holmes", "Arthur Conan Doyle", "Mystery", 1892, 7.50, "Twelve cases solved by the detective Sherlock Holmes and Dr. Watson", "mystery", 1661),
    ("B007", "Alice's Adventures in Wonderland", "Lewis Carroll", "Children", 1865, 5.99, "A girl falls down a rabbit hole into a strange and funny world", "uplifting,adventure", 11),
    ("B008", "The Time Machine", "H. G. Wells", "Science Fiction", 1895, 6.50, "A traveler builds a machine and visits the far future of humanity", "adventure,mystery", 35),
    ("B009", "A Tale of Two Cities", "Charles Dickens", "Literature", 1859, 8.25, "Love and sacrifice in London and Paris during the French Revolution", "", 98),
    ("B010", "On the Origin of Species", "Charles Darwin", "Science", 1859, 10.99, "Darwin explains evolution by natural selection", "calm", 1228),
    ("B011", "Relativity: The Special and General Theory", "Albert Einstein", "Science", 1916, 9.50, "Einstein explains relativity for general readers", "calm", 5001),
    ("B012", "The Secret Garden", "Frances Hodgson Burnett", "Children", 1911, 6.99, "A lonely orphan brings a hidden garden and a sad house back to life", "uplifting,calm", 113),
    ("B013", "Anne of Green Gables", "L. M. Montgomery", "Children", 1908, 7.50, "An imaginative, cheerful orphan girl finds a home on Prince Edward Island", "uplifting", 45),
    ("B014", "Emma", "Jane Austen", "Literature", 1815, 7.20, "A young matchmaker in a quiet village learns about herself", "calm,uplifting", 158),
    ("B015", "Treasure Island", "Robert Louis Stevenson", "Adventure", 1883, 6.99, "Young Jim Hawkins sails with pirates in search of buried treasure", "adventure", 120),
    ("B016", "Around the World in Eighty Days", "Jules Verne", "Adventure", 1873, 7.25, "Phileas Fogg bets he can travel around the world in 80 days", "adventure,uplifting", 103),
    ("B017", "Twenty Thousand Leagues Under the Sea", "Jules Verne", "Science Fiction", 1870, 8.10, "Captain Nemo explores the oceans in the submarine Nautilus", "adventure", 164),
    ("B018", "The War of the Worlds", "H. G. Wells", "Science Fiction", 1898, 6.75, "Martians invade England with heat rays and tripods", "adventure,mystery", 36),
    ("B019", "The Hound of the Baskervilles", "Arthur Conan Doyle", "Mystery", 1902, 7.80, "Sherlock Holmes investigates a family curse and a giant hound on the moors", "mystery", 2852),
    ("B020", "Strange Case of Dr Jekyll and Mr Hyde", "Robert Louis Stevenson", "Horror", 1886, 5.50, "A respected doctor hides a monstrous second self", "mystery", 43),
    ("B021", "The Picture of Dorian Gray", "Oscar Wilde", "Literature", 1890, 7.40, "A young man stays beautiful while his portrait shows his sins", "mystery", 174),
    ("B022", "Jane Eyre", "Charlotte Bronte", "Literature", 1847, 8.80, "An orphaned governess finds love and independence", "uplifting", 1260),
    ("B023", "The Adventures of Tom Sawyer", "Mark Twain", "Adventure", 1876, 6.60, "A clever boy has adventures along the Mississippi River", "adventure,uplifting", 74),
    ("B024", "Peter Pan", "J. M. Barrie", "Children", 1911, 5.75, "The boy who never grows up takes Wendy to Neverland", "adventure,uplifting", 16),
    ("B025", "The Wonderful Wizard of Oz", "L. Frank Baum", "Children", 1900, 5.99, "Dorothy follows the yellow brick road with her new friends", "adventure,uplifting", 55),
    ("B026", "Meditations", "Marcus Aurelius", "Philosophy", 180, 6.20, "A Roman emperor's calm notes on how to live a good life", "calm", 2680),
    ("B027", "Walden", "Henry David Thoreau", "Philosophy", 1854, 7.10, "Two years of simple living in a cabin by a quiet pond", "calm", 205),
    ("B028", "The Art of War", "Sun Tzu", "Philosophy", -500, 4.99, "Ancient Chinese advice on strategy and conflict", "", 132),
    ("B029", "A Christmas Carol", "Charles Dickens", "Literature", 1843, 4.50, "Scrooge is visited by three ghosts and changes his ways", "uplifting", 46),
    ("B030", "The Count of Monte Cristo", "Alexandre Dumas", "Adventure", 1844, 11.50, "A wrongly jailed sailor escapes and plans his revenge", "adventure,mystery", 1184),
]
# How popular some books are at the start: (times bought, times viewed).
# This decides the top 3 that visitors see. Books not listed start at (2, 6).
POPULARITY = {"B002": (20, 55), "B006": (14, 44), "B001": (12, 40), "B003": (15, 38), "B004": (11, 30),
       "B012": (10, 29), "B005": (9, 27), "B015": (8, 26), "B007": (8, 25), "B013": (9, 24)}

# Sample accounts so the admin panel has something to show.
# Each line is: userID, name, type, balance, warnings, status, number of purchases, total paid
# Your team registers its own accounts (with face/voice) in the app.
USERS = [
    ("admin", "Super User", "SU", 0, 0, "active", 0, 0),
    ("lisa", "Lisa", "RC", 32.51, 1, "active", 2, 17.49),
    ("tom", "Tom", "VC", 57.92, 0, "active", 5, 42.08),
    ("kate22", "Kate", "RC", -1.00, 0, "suspended", 1, 9.00),
]
# What the sample users viewed or bought: userID, bookID, action
HISTORY = [("lisa", "B002", "purchase"), ("lisa", "B014", "view"), ("lisa", "B005", "purchase"),
           ("tom", "B006", "purchase"), ("tom", "B019", "purchase"), ("tom", "B030", "purchase"),
           ("tom", "B001", "purchase"), ("tom", "B015", "purchase"), ("kate22", "B004", "purchase")]
# Sample ratings: bookID, userID, stars, comment, did they buy it (1 = yes)
# Book B006 has 4 good ratings (to-order list) and B028 has 4 bad ones (no-order list).
RATINGS = [("B006", "tom", 5, "Holmes is the best.", 1), ("B006", "lisa", 5, "Clever stories.", 0),
           ("B006", "visitor", 4, "Fun to read.", 0), ("B006", "kate22", 5, "Loved every case.", 0),
           ("B002", "lisa", 5, "My favorite romance.", 1), ("B001", "tom", 4, "Long but great.", 1),
           ("B028", "visitor", 1, "Too short and dry.", 0), ("B028", "lisa", 2, "Not for me.", 0),
           ("B028", "tom", 1, "Boring.", 0), ("B028", "kate22", 2, "Meh.", 0),
           ("B004", "kate22", 4, "Creepy in a good way.", 1)]
# Words that get replaced with * in comments
TABOO = ["stupid", "idiot", "dumb", "trash", "garbage", "hate", "ugly", "loser"]

# The store info the chatbot answers from (RAG). Each paragraph is one piece of info.
STORE_INFO = """The Big O Smart Bookstore is open 9am to 9pm, every day of the week, including weekends and holidays.

Our store address is 160 Convent Avenue, New York, NY (sample address for this class project).

The Big O team that built this bookstore is Mobin, Redwan and Sharif, for the CSc 322 software engineering course.

Books can be returned within 14 days of purchase for store credit. Returned money goes back into your account balance.

VIP customers get 10 percent off every purchase. A registered customer becomes a VIP after more than 3 purchases or after paying more than 200 dollars in total.

Customers keep money in their account by making a deposit on the My account page. If you try to buy a book that costs more than your balance, the purchase is rejected and a 1 dollar fine is charged.

An account with a negative balance is suspended and cannot log in. A suspended customer must ask the super-user to reopen the account with a deposit that makes the balance positive.

Anyone can rate a book with 1 to 5 stars and a comment. Ratings from customers who bought the book count double. Books with more than 3 ratings and an average above 4 go on the to-order list, and books with an average below 2 go on the no-order list.

Comments are checked against a taboo word list kept by the super-user. Taboo words are replaced with stars, and a comment with more than 3 taboo words is blocked. The author gets a warning. A registered customer with more than 2 warnings is suspended, and a VIP with more than 2 warnings goes back to a registered customer.

Registered customers, VIP customers and the super-user log in with their face using the webcam or their voice using the microphone. To register, a visitor takes a few face pictures and/or records a few short voice clips.

Our creative feature is emotion-aware recommendations. When you log in with your face, the system reads your expression. If you look sad it suggests uplifting books, if you look happy it suggests adventures, if you look angry it suggests calm books, and if you look surprised it suggests mysteries. The face picture is never saved.

All our books are free public domain classics from Project Gutenberg, so after buying a book you can read the full text on gutenberg.org.

Book categories in the store include literature, mystery, adventure, science fiction, science, children's books, philosophy and horror.
"""


# writing the files

def main():
    data = DataStore.DATA
    day = "2026-11-20"     # date used for all the sample records

    # 1. empty the faces/ and voices/ folders (removes everyone's registration)
    for folder in ["faces", "voices"]:
        shutil.rmtree(os.path.join(data, folder), ignore_errors=True)
        os.makedirs(os.path.join(data, folder))
    os.makedirs(os.path.join(data, "rag"), exist_ok=True)
    os.makedirs(Catalog_and_Book.COVERS, exist_ok=True)

    # 2. books.txt
    books = []
    for (book_id, title, author, category, year, price, description, moods, gutenberg_id) in BOOKS:
        bought, viewed = POPULARITY.get(book_id, (2, 6))
        books.append({"bookID": book_id, "title": title, "author": author, "category": category,
                      "year": year, "price": f"{price:.2f}", "description": description,
                      "moods": moods, "gutenbergID": gutenberg_id,
                      "purchaseCount": bought, "viewCount": viewed})
    DataStore.save("books.txt", books)

    # 3. users.txt
    users = []
    for (user_id, name, user_type, balance, warnings, status, purchases, total_paid) in USERS:
        users.append({"userID": user_id, "name": name, "userType": user_type, "balance": balance,
                      "warnings": warnings, "status": status, "purchaseCount": purchases,
                      "totalPaid": total_paid})
    DataStore.save("users.txt", users)

    # 4. history.txt
    history = []
    for (user_id, book_id, action) in HISTORY:
        history.append({"userID": user_id, "bookID": book_id, "action": action, "date": day})
    DataStore.save("history.txt", history)

    # 5. ratings.txt
    ratings = []
    number = 1
    for (book_id, user_id, stars, comment, bought_it) in RATINGS:
        ratings.append({"ratingID": f"R{number:04d}", "bookID": book_id, "userID": user_id,
                        "stars": stars, "comment": comment, "isPurchaser": bought_it, "date": day})
        number += 1
    DataStore.save("ratings.txt", ratings)

    # 6. transactions.txt: one line per purchase from HISTORY, then some deposits and a fine
    price_of = {book[0]: book[5] for book in BOOKS}
    transactions = []
    for (user_id, book_id, action) in HISTORY:
        if action == "purchase":
            amount = price_of[book_id]
            if user_id == "tom" and book_id in ("B001", "B015"):
                amount = amount * 0.9          # Tom was already a VIP for these two (10% off)
            transactions.append({"userID": user_id, "bookID": book_id, "type": "purchase",
                                 "amount": f"{amount:.2f}"})
    transactions.append({"userID": "lisa", "bookID": "", "type": "deposit", "amount": "50.00"})
    transactions.append({"userID": "tom", "bookID": "", "type": "deposit", "amount": "100.00"})
    transactions.append({"userID": "kate22", "bookID": "", "type": "deposit", "amount": "9.00"})
    transactions.append({"userID": "kate22", "bookID": "", "type": "fine", "amount": "1.00"})  # why Kate is suspended
    number = 1
    for t in transactions:
        t["transID"] = f"T{number:04d}"
        t["date"] = day
        number += 1
    DataStore.save("transactions.txt", transactions)

    # 7. lists.txt (matches the sample ratings above)
    DataStore.save("lists.txt", [{"bookID": "B006", "list": "to-order"},
                                 {"bookID": "B028", "list": "no-order"}])

    # 8. taboo.txt and the chatbot's store info
    DataStore.save_words(TABOO)
    with open(os.path.join(data, "rag", "store_info.txt"), "w", encoding="utf-8") as f:
        f.write(STORE_INFO)

    # 9. draw a cover picture for every book
    for book in BOOKS:
        Catalog_and_Book.make_cover(book[0], book[1], book[2])

    print(f"Sample data ready: {len(BOOKS)} books, {len(USERS)} users.")


if __name__ == "__main__":
    main()
