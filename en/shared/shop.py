"""The data and the tools of the North Cycles departments.

Each department has its data, its manual and its tools: sales (catalog, stock,
shipping and payments), customer service (customers, orders, returns, exchanges
and warranty), repair shop (prices, repair history and schedule), rentals (fleet,
guided rides and bookings) and business (fleets, leasing and maintenance).
"""
import ast
import datetime
import json
import operator
import re
from pathlib import Path

from team import tool

DATA = Path(__file__).resolve().parent.parent / "data" / "shop"
TODAY = "2026-10-08"
TODAY_TEXT = "Thursday, October 8, 2026"


def _json(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


CATALOG = {p["ref"]: p for p in _json("catalog.json")}
STOCK = _json("stock.json")
CUSTOMERS = _json("customers.json")
ORDERS = _json("orders.json")
REPAIR_SHOP = _json("repair_shop.json")
RENTALS = _json("rentals.json")
BUSINESS = _json("business.json")


def manual(department):
    """The manual of a department ("sales", "customer_service", "repair_shop") or,
    with "terms_and_conditions", the full terms and conditions of sale."""
    return (DATA / "manuals" / f"{department}.md").read_text(encoding="utf-8")


def normalize(text):
    """Lowercase and without accents, to search no matter how it is written."""
    return str(text).lower().translate(str.maketrans("áéíóúü", "aeiouu"))


# --- Sales -------------------------------------------------------------------------

@tool("Finds catalog products by name, reference or category. "
      "Returns reference, name, category and price including tax.",
      text='What to look for, for example "helmet" or "Mountain 29"')
def find_product(text):
    words = normalize(text).split()
    found = [{"ref": p["ref"], "name": p["name"],
              "category": p["category"], "price": p["price"]}
             for p in CATALOG.values()
             if all(w in normalize(p["ref"] + " " + p["name"] + " "
                                   + p["category"]) for w in words)]
    return found[:10] or {"notice": "No matching products."}


@tool("Units of a product in the warehouse, by size, and date of the next "
      "restock if there is one.",
      ref='Product reference, for example "MT-2910"')
def get_stock(ref):
    ref = ref.strip().upper()
    if ref not in CATALOG:
        return {"error": f"There is no reference {ref}."}
    data = STOCK.get(ref)
    if data is None:
        return {"ref": ref, "notice": "Special-order product: no stock in the "
                                      "warehouse."}
    return {"ref": ref, **data}


# --- Customer service --------------------------------------------------------------

@tool("Finds a customer by their name or their code (CL-…). Returns their details "
      "and the numbers of their website orders.",
      customer="Name or code of the customer")
def find_customer(customer):
    key = normalize(customer)
    for code, data in CUSTOMERS.items():
        if key in (normalize(code), normalize(data["name"])) or \
                key in normalize(data["name"]):
            orders = [n for n, o in ORDERS.items() if o["customer"] == code]
            return {"code": code, **data, "orders": orders}
    return {"error": f'There is no customer "{customer}".'}


@tool("All the details of a website order: lines, shipping, amount, "
      "status, dates, destination and payment.",
      number='Order number, for example "NC-10482"')
def get_order(number):
    number = number.strip().upper()
    if number not in ORDERS:
        return {"error": f"There is no order {number}."}
    return {"number": number, **ORDERS[number]}


# --- Repair shop -------------------------------------------------------------------

@tool("The repair shop price list: hourly rate, services, time of each job "
      "and price of the parts.")
def repair_prices():
    return {key: REPAIR_SHOP[key] for key in
            ("hourly_rate", "services", "jobs", "parts")}


@tool("A customer's repair shop history: bikes, dates, jobs done "
      "and amounts.",
      customer="Name or code of the customer")
def repair_history(customer):
    data = find_customer(customer)
    if "error" in data:
        return data
    rows = [h for h in REPAIR_SHOP["history"] if h["customer"] == data["code"]]
    return {"customer": data["code"], "name": data["name"],
            "history": rows or "no visits to the repair shop"}


@tool("Free slots in the repair shop schedule on a given day.",
      date="Date as YYYY-MM-DD")
def repair_schedule(date):
    day = REPAIR_SHOP["schedule"].get(date.strip())
    if day is None:
        return {"date": date, "notice": "That day is not in the open schedule."}
    return {"date": date, **day}


# --- Rentals -----------------------------------------------------------------------

@tool("The rental price list: prices per hour, day and week of each model "
      "in the fleet, units, and price and spots of the guided rides.")
def rental_prices():
    return {"fleet": RENTALS["fleet"], "rides": RENTALS["rides"]}


@tool("Rental bikes and guided ride spots already booked on a day.",
      date="Date as YYYY-MM-DD")
def rental_bookings(date):
    return {"date": date, "booked": RENTALS["bookings"].get(date.strip(), {})}


# --- Business ----------------------------------------------------------------------

@tool("Monthly lease payments per bike, before tax, by model and "
      "term in months.")
def lease_payments():
    return BUSINESS["monthly_lease_payment"]


@tool("Contract of a business customer: type, bikes, terms and payments.",
      business="Name of the business")
def get_business(business):
    key = normalize(business)
    for name, data in BUSINESS["business_customers"].items():
        if key in normalize(name) or normalize(name) in key:
            return {"business": name, **data}
    return {"error": f'There is no business customer "{business}".'}


# --- Common ------------------------------------------------------------------------

_OPERATIONS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
               ast.Div: operator.truediv, ast.USub: operator.neg}


def _value(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPERATIONS:
        return _OPERATIONS[type(node.op)](_value(node.left), _value(node.right))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPERATIONS:
        return _OPERATIONS[type(node.op)](_value(node.operand))
    raise ValueError("only numbers, parentheses and + - * /")


@tool("Calculates an arithmetic operation with numbers, parentheses and + - * /.",
      expression='The operation, for example "75 + 2 * (0.25 * 30 + 18)"')
def calculate(expression):
    try:
        result = _value(ast.parse(str(expression).replace(",", ""),
                                  mode="eval").body)
    except (SyntaxError, ValueError, ZeroDivisionError) as error:
        return {"error": f"Cannot calculate: {error}"}
    return {"result": round(result, 2)}


_DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


@tool("Adds (or subtracts, with a negative number) days to a date and says which "
      "day of the week it falls on.",
      date="Date as YYYY-MM-DD", days="Days to add (number)")
def add_days(date, days):
    try:
        day = (datetime.date.fromisoformat(date.strip())
               + datetime.timedelta(days=int(days)))
    except (ValueError, TypeError) as error:
        return {"error": f"Invalid date or days: {error}"}
    return {"date": day.isoformat(), "weekday": _DAYS[day.weekday()]}


@tool("Days between two dates (negative if the second one is earlier).",
      start="Date as YYYY-MM-DD", end="Date as YYYY-MM-DD")
def days_between(start, end):
    try:
        days = (datetime.date.fromisoformat(end.strip())
                - datetime.date.fromisoformat(start.strip())).days
    except ValueError as error:
        return {"error": f"Invalid date: {error}"}
    return {"days": days}


COMMON = [calculate, add_days, days_between]
TOOLS = {"sales": [find_product, get_stock],
         "customer_service": [find_customer, get_order],
         "repair_shop": [repair_prices, repair_history, repair_schedule],
         "rentals": [rental_prices, rental_bookings],
         "business": [lease_payments, get_business]}
NAMES = {"sales": "sales", "customer_service": "customer service",
         "repair_shop": "repair shop", "rentals": "rentals and rides",
         "business": "business sales"}
SMALL_STORE = ["sales", "customer_service", "repair_shop"]
FULL_STORE = list(TOOLS)


def tools_of(departments):
    """The tools of several departments together, plus the common ones."""
    return [t for d in departments for t in TOOLS[d]] + COMMON


# --- Queries with a known answer ---------------------------------------------------

def queries(file="queries.json"):
    path = DATA.parent / "queries" / file
    return json.loads(path.read_text(encoding="utf-8"))


def final_answer(text):
    """What comes after the last "ANSWER:" in the text. If there is none, a very
    short answer ("990", "delayed") is taken whole; otherwise, None."""
    if not text:
        return None
    if "ANSWER:" not in text.upper():
        return text.strip() if len(text.strip()) <= 25 else None
    return text[text.upper().rfind("ANSWER:") + len("ANSWER:"):].strip()


def read_number(text):
    """The first number in a text, written the American way (1,379.50) or not
    (1379,5)."""
    found = re.search(r"-?\d[\d.,]*", text)
    if not found:
        return None
    figure = found.group().rstrip(".,")
    if "." in figure:                                # 1,379.50 or 19.5
        figure = figure.replace(",", "")
    elif re.fullmatch(r"-?\d{1,3}(,\d{3})+", figure):  # 1,379
        figure = figure.replace(",", "")
    return float(figure.replace(",", "."))


def is_correct(text, expected):
    """True if the final answer matches the expected one: the same number (with
    a one-cent margin), the same date, the same yes or no, or the word asked for."""
    value = final_answer(text)
    if value is None:
        return False
    value = normalize(value).replace("$", " ").replace("dollars", " ")
    if isinstance(expected, (int, float)):
        number = read_number(value)
        return number is not None and abs(number - expected) < 0.011
    expected = normalize(expected)
    if expected in ("yes", "no"):
        return value.strip(" .!*").startswith(expected)
    return expected in value
