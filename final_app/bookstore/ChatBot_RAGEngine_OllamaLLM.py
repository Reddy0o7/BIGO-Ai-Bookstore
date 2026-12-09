"""ChatBot, RAGEngine and OllamaLLM.

How a chat question is answered (same as our pseudocode 4.9):
1. ChatBot guesses the topic and checks the user's type is allowed to ask it.
2. RAGEngine looks for paragraphs in our local files that match the question.
   If it finds some, the answer comes from them and is labelled "via RAG".
3. Otherwise the question goes to the local Ollama LLM and is labelled "by the LLM".
"""
import glob
import json
import os
import re
import urllib.request

from . import AccountManager, Catalog_and_Book, DataStore, Recommender
from .trace import trace

OLLAMA_URL = "http://localhost:11434"
OLLAMA_MODEL = "llama3.2"
RAG_DIR = DataStore.path("rag")

# words that don't help find an answer ("what", "is", "the", ...)
STOP_WORDS = set("""a an the is are was were be been am i you he she it we they me my your our their this
that these those of to in on at for from by with about as and or but if then so do does did can could
would should will may might what which who whom whose when why how there here have has had not no yes
please tell know any some much many more most just also get got give show like want need its book books
happen happens read thing things one ok okay hi hello thanks thank""".split())

# extra words to look for, so "store hours" also finds "open 9am to 9pm"
SYNONYMS = {
    "hours": ["open"], "hour": ["open"], "close": ["open"], "time": ["open"], "store": ["bookstore"],
    "where": ["address"], "located": ["address"], "location": ["address"],
    "refund": ["returned"], "return": ["returned"], "vip": ["discount"], "discount": ["vip"],
    "cost": ["price"], "made": ["team", "built"], "built": ["team"], "login": ["log"],
    "sign": ["log", "register"], "emotion": ["mood"], "mood": ["emotion"], "rating": ["rate"],
    "warnings": ["warning"], "warning": ["warnings"], "returns": ["returned"],
    "ratings": ["rate"], "comments": ["comment"], "fines": ["fine"],
}

# which kinds of questions each user type may ask (VS < RC < VC < SU)
ALLOWED = {
    "VS": ["store info", "books"],
    "RC": ["store info", "books", "my account"],
    "VC": ["store info", "books", "my account", "recommendations"],
    "SU": ["store info", "books", "my account", "recommendations", "finance"],
}
TOPIC_WORDS = {
    "finance": ["finance", "financial", "revenue", "profit", "income", "earnings", "report",
                "sales", "fines", "deposits", "money made", "transactions"],
    "my account": ["my balance", "my account", "my warnings", "my purchases", "my orders",
                   "how much money do i", "am i vip", "am i a vip", "my status", "i bought",
                   "my history", "my money"],
    "recommendations": ["recommend", "suggest", "what should i read", "for me", "my taste"],
}


def words_of(text):
    """The lower-case words of a text, without the stop words."""
    return [w for w in re.findall(r"[a-z0-9']+", text.lower()) if w not in STOP_WORDS and len(w) > 1]


class OllamaLLM:
    @staticmethod
    def find_model():
        """Asks Ollama which models are installed. Returns a model name, or None if Ollama is off."""
        try:
            with urllib.request.urlopen(OLLAMA_URL + "/api/tags", timeout=3) as r:
                names = [m["name"] for m in json.load(r)["models"]]
        except Exception:
            return None
        for name in names:
            if name.startswith(OLLAMA_MODEL):
                return name
        return names[0] if names else None

    @staticmethod
    def available():
        return OllamaLLM.find_model() is not None

    @staticmethod
    def generate(question, context=None):
        """Sends the question (and the local info, if any) to Ollama. Returns (text, error)."""
        trace("OllamaLLM.generate")
        model = OllamaLLM.find_model()
        if model is None:
            return None, "Ollama is not running"
        prompt = question
        if context:
            prompt = ("Answer using only this information:\n" + context + "\n\nQuestion: " + question)
        body = json.dumps({
            "model": model,
            "system": "You are the friendly assistant of the Big O Smart Bookstore. Keep answers short.",
            "prompt": prompt,
            "stream": False,
        }).encode()
        request = urllib.request.Request(OLLAMA_URL + "/api/generate", data=body,
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=60) as r:
                return json.load(r)["response"].strip(), ""
        except Exception as e:
            return None, f"Ollama error: {e}"


class RAGEngine:
    @staticmethod
    def paragraphs():
        """Every paragraph of the files in data/rag/, plus one line per book in the store."""
        result = []
        for file in sorted(glob.glob(os.path.join(RAG_DIR, "*.txt"))):
            with open(file, encoding="utf-8") as fh:
                for p in fh.read().split("\n\n"):
                    if p.strip():
                        result.append(" ".join(p.split()))
        for b in Catalog_and_Book.all_books():
            result.append(f"{b.title} by {b.author} ({b.year}) is a {b.category} book that costs "
                          f"${b.price:.2f}. {b.description}.")
        return result

    @staticmethod
    def retrieve(question):
        """Pseudocode: score each paragraph by how many question words it contains, keep the top 3."""
        trace("RAGEngine.retrieve")
        asked = set(words_of(question))
        if not asked:
            return []
        # a short question needs 1 matching word, a longer one needs 2
        needed = 1 if len(asked) <= 2 else 2
        scored = []
        for p in RAGEngine.paragraphs():
            p_words = set(words_of(p))
            score = 0
            for w in asked:
                if w in p_words or any(s in p_words for s in SYNONYMS.get(w, [])):
                    score += 1
            if score >= needed:
                scored.append((score, p))
        scored.sort(key=lambda x: -x[0])
        return [p for score, p in scored[:3]]

    @staticmethod
    def isRelated(question):
        trace("RAGEngine.isRelated")
        return len(RAGEngine.retrieve(question)) > 0


class ChatBot:
    @staticmethod
    def guessTopic(question):
        q = " " + question.lower() + " "
        for topic in ["finance", "my account", "recommendations"]:
            for phrase in TOPIC_WORDS[topic]:
                if phrase in q:
                    return topic
        return "books"

    @staticmethod
    def labelSource(answer, source):
        trace("ChatBot.labelSource")
        if source == "RAG":
            label = "Answered via RAG from our local files"
        else:
            label = "Answered by the LLM (Ollama), not from our files"
        return {"answer": answer, "source": source, "label": label}

    @staticmethod
    def answer(question, user, emotion=None):
        trace("ChatBot.answer")
        question = question.strip()
        topic = ChatBot.guessTopic(question)
        if topic not in ALLOWED[user.userType]:
            return {"answer": "That information isn't available for your account type.",
                    "source": "none", "label": f"'{topic}' questions need a higher account type"}

        # these 3 topics answer from the user's own data (also local files, so RAG)
        if topic == "finance":
            r = AccountManager.financeReport()
            info = (f"Revenue from sales: ${r['revenue']:.2f}. Fines collected: ${r['fines']:.2f}. "
                    f"Deposits: ${r['deposits']:.2f}. Money in customer accounts: ${r['balances']:.2f}. "
                    f"Customers: {r['customers']} ({r['vips']} VIP). "
                    f"Suspended accounts: {', '.join(r['suspended']) or 'none'}. "
                    f"To-order list: {', '.join(r['toOrder']) or 'empty'}. "
                    f"No-order list: {', '.join(r['noOrder']) or 'empty'}.")
            return ChatBot.ragAnswer(question, info)

        if topic == "my account":
            bought = [h["bookID"] for h in DataStore.load("history.txt")
                      if h["userID"] == user.userID and h["action"] == "purchase"]
            titles = [b.title for b in Catalog_and_Book.all_books() if b.bookID in bought]
            info = (f"{user.name}'s account type: {user.userType}. Balance: ${user.balance:.2f}. "
                    f"Warnings: {user.warnings}. Purchases: {user.purchaseCount} "
                    f"(total paid ${user.totalPaid:.2f}). Books bought: {', '.join(titles) or 'none yet'}.")
            return ChatBot.ragAnswer(question, info)

        if topic == "recommendations":
            books = Recommender.getTop3(user, emotion)
            info = "Recommended for you: " + "; ".join(f"{b.title} by {b.author}" for b in books) + "."
            return ChatBot.ragAnswer(question, info)

        # store info / books: search the local files first
        found = RAGEngine.retrieve(question)
        if found:
            return ChatBot.ragAnswer(question, "\n".join(found), shown_if_no_llm=found[0])

        # nothing local matched, so ask the LLM
        reply, error = OllamaLLM.generate(question)
        if error:
            return {"answer": "The chat assistant is not available right now (Ollama is not running), "
                              "and this question isn't about our local files.",
                    "source": "none", "label": "Start Ollama to get general answers"}
        return ChatBot.labelSource(reply, "LLM")

    @staticmethod
    def ragAnswer(question, info, shown_if_no_llm=None):
        """Ollama turns the local info into a nice sentence. If Ollama is off, we show the info itself."""
        reply, error = OllamaLLM.generate(question, info)
        if error or not reply:
            reply = shown_if_no_llm or info
        return ChatBot.labelSource(reply, "RAG")
