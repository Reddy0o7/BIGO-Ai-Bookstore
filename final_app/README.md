# Big O Smart Bookstore

CSc 322 final project by Mobin, Redwan and Sharif.

This is our AI bookstore. It runs on your own computer, and you use it in the browser. You can log in with your face or voice, buy books, rate them, chat with the store, and the super-user can manage everything. All the data is saved in text files, so there's no database.


## How to run it

You need Python 3 installed.

On Mac, right click run_mac.command and click Open (after the first time you can just double click it).
On Windows, double click run_windows.bat.

The first time it installs everything it needs, which takes a minute or two. When the Terminal says "running at http://localhost:5050", open that link in Chrome and allow the camera and microphone.

To stop it, close the Terminal window.

If you want the chat to answer general questions too, install Ollama from ollama.com and run "ollama pull llama3.2" in Terminal, then restart the app. Without it the chat still answers questions about our store and books.


## First time using it

1. Click Register, check "I'm setting up the super-user", take 3 face pictures and/or record 3 voice clips, then click Create account. This makes the admin account.
2. Everyone else registers normally and becomes a registered customer.
3. Log in with your face or voice. It will ask "Is this you?" before logging you in.

To reset everything back to the starting sample data, run "python3 seed_data.py" (on Mac: ".venv/bin/python seed_data.py"). This also deletes everyone's registered face and voice.


## What's in the folder

bookstore - all our code, one file for each class from our pseudocode (4.2 to 4.10)
BookstoreGUI.py - the main file. It starts the app, opens the page and connects everything (4.1)
data - where everything is saved: books, users, purchases, ratings, taboo words, and the store info the chatbot uses
static - what the browser loads: the screens (BookstoreGUI.js), the look (style.css), book covers and the face recognition models
templates - the page layout (BookstoreGUI.html)
seed_data.py - resets the store back to the sample data
requirements.txt - the Python packages the app needs (installed automatically)
run_mac.command / run_windows.bat - double click these to start the app


## Which file is which pseudocode

4.1 BookstoreGUI - BookstoreGUI.py, static/BookstoreGUI.js, templates/BookstoreGUI.html
4.2 User and Subclasses - bookstore/User_and_Subclasses.py
4.3 AuthManager - bookstore/AuthManager.py
4.4 FaceRecognizer, VoiceRecognizer, EmotionDetector - bookstore/FaceRecognizer_VoiceRecognizer_EmotionDetector.py
4.5 Recommender - bookstore/Recommender.py
4.6 Catalog and Book - bookstore/Catalog_and_Book.py
4.7 AccountManager - bookstore/AccountManager.py
4.8 RatingManager and TabooFilter - bookstore/RatingManager_and_TabooFilter.py
4.9 ChatBot, RAGEngine, OllamaLLM - bookstore/ChatBot_RAGEngine_OllamaLLM.py
4.10 DataStore - bookstore/DataStore.py

The bar at the bottom of the website shows which of these methods ran every time you click something.


## What it can do

- 4 types of users: visitor, registered customer, VIP and super-user.
- The home page shows the top 3 books. For customers it's based on what they looked at and bought, for everyone else it's the most popular books.
- Log in with your face (webcam) or your voice (microphone).
- Our creative feature: when you log in with your face it reads your mood and changes the top 3 books. Sad gets uplifting books, happy gets adventures, angry gets calm books, surprised gets mysteries.
- Browse books by category, author or year, search by keywords, or upload a picture of a book cover to find it.
- The chat box answers from our own files first (RAG) and says so. If it can't, it asks the Ollama LLM and says that instead. Visitors get the least info and the super-user gets the most (only the super-user can ask about the finance report).
- Customers keep money in their account. Buying a book that costs more than your balance gives a $1 fine, and if your balance goes negative your account gets suspended until the super-user reopens it.
- Anyone can rate books 1 to 5 stars with a comment. Ratings from people who bought the book count double. Books with more than 3 ratings go on the to-order list if the average is above 4, or the no-order list if it's below 2.
- Taboo words in comments get replaced with stars. A comment with more than 3 taboo words is blocked and the person gets a warning. A customer with more than 2 warnings is suspended, and a VIP goes back to a regular customer.
- A customer with more than 3 purchases or more than $200 spent becomes a VIP and gets 10% off.
- The super-user can add books, edit the taboo word list, reopen suspended accounts and see the finance report.
- All 30 books are free classics from Project Gutenberg, and after you buy one you get a link to read it.


## If something isn't working

- If the page says "site can't be reached", the app isn't running yet. Wait for the Terminal to say it's running, then refresh.
- If face or voice login keeps failing, you can change how strict it is at the top of bookstore/FaceRecognizer_VoiceRecognizer_EmotionDetector.py (FACE_MAX_DISTANCE and VOICE_MAX_DISTANCE). The Terminal prints the distance every time you try.
- Voice login works best in a quiet room with the same mic you registered with.
- For the mood detection, make the face obvious (big frown, big smile, raised eyebrows).
