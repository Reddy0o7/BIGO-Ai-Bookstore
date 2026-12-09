"""User (abstract) and its subclasses: Visitor, RegisteredCustomer, VIPCustomer, SuperUser."""
from . import DataStore


class User:
    userType = "VS"

    def __init__(self, record=None):
        r = record or {}
        self.userID = r.get("userID", "visitor")
        self.name = r.get("name", "Visitor")
        self.balance = float(r.get("balance", 0) or 0)
        self.warnings = int(r.get("warnings", 0) or 0)
        self.status = r.get("status", "active")
        self.purchaseCount = int(r.get("purchaseCount", 0) or 0)
        self.totalPaid = float(r.get("totalPaid", 0) or 0)

    def getDiscount(self):
        return 0.0

    @property
    def is_customer(self):
        return self.userType in ("RC", "VC")

    def to_record(self):
        return {
            "userID": self.userID, "name": self.name, "userType": self.userType,
            "balance": f"{self.balance:.2f}", "warnings": self.warnings, "status": self.status,
            "purchaseCount": self.purchaseCount, "totalPaid": f"{self.totalPaid:.2f}",
        }

    def to_json(self):
        d = self.to_record()
        d["balance"] = round(self.balance, 2)
        d["totalPaid"] = round(self.totalPaid, 2)
        d["discount"] = self.getDiscount()
        return d


class Visitor(User):
    userType = "VS"


class RegisteredCustomer(User):
    userType = "RC"


class VIPCustomer(RegisteredCustomer):
    userType = "VC"

    def getDiscount(self):
        return 0.10


class SuperUser(User):
    userType = "SU"


CLASSES = {"VS": Visitor, "RC": RegisteredCustomer, "VC": VIPCustomer, "SU": SuperUser}


def from_record(record):
    return CLASSES.get(record.get("userType", "RC"), RegisteredCustomer)(record)


def get_user(userID):
    for r in DataStore.load("users.txt"):
        if r["userID"] == userID:
            return from_record(r)
    return None


def all_users():
    return [from_record(r) for r in DataStore.load("users.txt")]


def save_user(user):
    """Writes one user back into users.txt (adds it if new)."""
    rows = DataStore.load("users.txt")
    rec = user.to_record()
    for i, r in enumerate(rows):
        if r["userID"] == user.userID:
            rows[i] = rec
            break
    else:
        rows.append(rec)
    DataStore.save("users.txt", rows)


def change_type(user, new_type):
    """Returns the same user as a different subclass (promotion / demotion)."""
    rec = user.to_record()
    rec["userType"] = new_type
    return from_record(rec)
