"""AccountManager: purchases, deposits, fines, warnings, suspension, VIP promotion, finance report."""
from . import DataStore, User_and_Subclasses
from .trace import trace

FINE = 1.00


def _transaction(userID, bookID, kind, amount):
    DataStore.append("transactions.txt", {
        "transID": DataStore.next_id("transactions.txt", "transID", "T"),
        "userID": userID, "bookID": bookID, "type": kind,
        "amount": f"{amount:.2f}", "date": DataStore.today()})


def processPurchase(customer, book):
    """Returns (ok, message, customer). customer may come back promoted or suspended."""
    trace("AccountManager.processPurchase")
    if not customer.is_customer:
        return False, "Please log in as a customer to buy books", customer
    price = round(book.price * (1 - customer.getDiscount()), 2)
    if price > customer.balance:
        customer = applyFine(customer)
        msg = f"Not enough money (price ${price:.2f}, balance before fine ${customer.balance + FINE:.2f}). A $1 fine was charged."
        if customer.status == "suspended":
            msg += " Your balance is now negative, so your account is suspended."
        return False, msg, customer
    customer.balance = round(customer.balance - price, 2)
    customer.purchaseCount += 1
    customer.totalPaid = round(customer.totalPaid + price, 2)
    book.recordPurchase()
    _transaction(customer.userID, book.bookID, "purchase", price)
    DataStore.append("history.txt", {"userID": customer.userID, "bookID": book.bookID,
                                     "action": "purchase", "date": DataStore.today()})
    customer, promoted = checkPromotion(customer)
    User_and_Subclasses.save_user(customer)
    msg = f"Bought {book.title} for ${price:.2f}."
    if promoted:
        msg += " Congratulations, you are now a VIP customer (10% off every purchase)!"
    return True, msg, customer


def deposit(customer, amount):
    trace("AccountManager.deposit")
    try:
        amount = round(float(amount), 2)
    except (TypeError, ValueError):
        return None, "Please enter a positive amount"
    if amount <= 0:
        return None, "Please enter a positive amount"
    customer.balance = round(customer.balance + amount, 2)
    _transaction(customer.userID, "", "deposit", amount)
    User_and_Subclasses.save_user(customer)
    return customer, ""


def applyFine(customer):
    trace("AccountManager.applyFine")
    customer.balance = round(customer.balance - FINE, 2)
    _transaction(customer.userID, "", "fine", FINE)
    if customer.balance < 0:
        suspend(customer)
    User_and_Subclasses.save_user(customer)
    return customer


def addWarning(customer):
    """Returns (customer, what happened)."""
    trace("AccountManager.addWarning")
    customer.warnings += 1
    result = f"You received a warning ({customer.warnings} so far)."
    if customer.warnings > 2:
        if customer.userType == "VC":
            customer = demote(customer)
            result = "You received a 3rd warning, so you lost VIP status."
        else:
            suspend(customer)
            result = "You received a 3rd warning, so your account is suspended."
    User_and_Subclasses.save_user(customer)
    return customer, result


def checkPromotion(customer):
    trace("AccountManager.checkPromotion")
    if customer.userType == "RC" and (customer.purchaseCount > 3 or customer.totalPaid > 200):
        return User_and_Subclasses.change_type(customer, "VC"), True
    return customer, False


def suspend(customer):
    trace("AccountManager.suspend")
    customer.status = "suspended"


def demote(vip):
    trace("AccountManager.demote")
    rc = User_and_Subclasses.change_type(vip, "RC")
    rc.warnings = 0
    return rc


def reopen(userID, amount):
    trace("AccountManager.reopen")
    user = User_and_Subclasses.get_user(userID)
    if not user:
        return "No such user"
    if user.status != "suspended":
        return "This account is already active"
    try:
        amount = round(float(amount), 2)
    except (TypeError, ValueError):
        return "Please enter a positive amount"
    if amount <= 0:
        return "Please enter a positive amount"
    if user.balance + amount <= 0:
        return f"The deposit must bring the balance above $0 (balance is ${user.balance:.2f})"
    user.balance = round(user.balance + amount, 2)
    _transaction(userID, "", "deposit", amount)
    user = User_and_Subclasses.change_type(user, "RC")
    user.status, user.warnings = "active", 0
    User_and_Subclasses.save_user(user)
    return ""


def financeReport():
    trace("AccountManager.financeReport")
    t = DataStore.load("transactions.txt")

    def total(kind):
        return round(sum(float(x["amount"]) for x in t if x["type"] == kind), 2)

    customers = [u for u in User_and_Subclasses.all_users() if u.userType in ("RC", "VC")]
    sales = {}
    for x in t:
        if x["type"] == "purchase":
            sales.setdefault(x["bookID"], [0, 0.0])
            sales[x["bookID"]][0] += 1
            sales[x["bookID"]][1] += float(x["amount"])
    lists = DataStore.load("lists.txt")
    return {
        "revenue": total("purchase"), "fines": total("fine"), "deposits": total("deposit"),
        "balances": round(sum(u.balance for u in customers), 2),
        "customers": len(customers), "vips": sum(1 for u in customers if u.userType == "VC"),
        "sales": {k: {"copies": v[0], "amount": round(v[1], 2)} for k, v in sales.items()},
        "toOrder": [x["bookID"] for x in lists if x["list"] == "to-order"],
        "noOrder": [x["bookID"] for x in lists if x["list"] == "no-order"],
        "suspended": [u.userID for u in User_and_Subclasses.all_users() if u.status == "suspended"],
        "transactions": len(t),
    }
