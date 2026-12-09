"""Data layer: Excel for master data, SQLite for everything the app writes.
Cart and ticket tables are also copied to Excel so you can open and view them."""
import sqlite3, threading
from contextlib import contextmanager
from datetime import datetime, timedelta
from openpyxl import Workbook, load_workbook
from . import config

_lock = threading.Lock()


def _rows(path, sheet):
    wb = load_workbook(path, data_only=True, read_only=True)
    it = wb[sheet].iter_rows(values_only=True)
    head = next(it)
    out = [dict(zip(head, r)) for r in it if r[0]]
    wb.close()
    return out


def _clean(v):
    return v.strftime("%d-%b-%Y") if isinstance(v, datetime) else v


PRODUCTS = {p["product_id"]: p for p in _rows(config.DATA / "products_catalog.xlsx", "Products")}
USERS = {u["user_id"]: u for u in _rows(config.DATA / "orders_master.xlsx", "Users")}
ORDERS = []
for o in _rows(config.DATA / "orders_master.xlsx", "Orders"):
    o = {k: _clean(v) for k, v in o.items()}
    o["total_inr"] = o["quantity"] * o["unit_price_inr"]
    ORDERS.append(o)


@contextmanager
def db():
    con = sqlite3.connect(config.DATA / "app.db", timeout=10)
    con.row_factory = sqlite3.Row
    try:
        with con:
            yield con
    finally:
        con.close()


def init():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS cart(id INTEGER PRIMARY KEY, user_id TEXT, product_id TEXT, qty INTEGER, added_at TEXT);
        CREATE TABLE IF NOT EXISTS messages(id INTEGER PRIMARY KEY, user_id TEXT, role TEXT, content TEXT, at TEXT);
        CREATE TABLE IF NOT EXISTS tickets(id INTEGER PRIMARY KEY, user_id TEXT, issue_key TEXT, priority TEXT,
            summary TEXT, message TEXT, attachment TEXT, email_status TEXT, at TEXT);
        CREATE TABLE IF NOT EXISTS callbacks(id INTEGER PRIMARY KEY, user_id TEXT, reason TEXT, question TEXT, confidence INTEGER, at TEXT);
        CREATE TABLE IF NOT EXISTS chatlog(id INTEGER PRIMARY KEY, user_id TEXT, message TEXT, intent TEXT, confidence INTEGER, agents TEXT, outcome TEXT, at TEXT);
        CREATE TABLE IF NOT EXISTS unclear(user_id TEXT PRIMARY KEY, n INTEGER);
        CREATE TABLE IF NOT EXISTS errors(id INTEGER PRIMARY KEY, user_id TEXT, kind TEXT, detail TEXT, at TEXT);
        """)


def now():
    return datetime.now().isoformat(timespec="seconds")


def query(sql, args=()):
    with db() as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]


def execute(sql, args=()):
    with db() as c:
        return c.execute(sql, args).lastrowid


def log_error(user_id, kind, detail):
    execute("INSERT INTO errors(user_id,kind,detail,at) VALUES(?,?,?,?)", (user_id, kind, str(detail)[:500], now()))
    export_excel()


# ---------- catalogue and orders ----------
def search_products(text, limit=8):
    words = [w for w in text.lower().replace(",", " ").split() if len(w) > 1]
    scored = []
    for p in PRODUCTS.values():
        hay = f"{p['product_id']} {p['product_name']} {p['category']} {p['specs']}".lower()
        score = sum(1 for w in words if w in hay or w.rstrip("s") in hay)
        if score:
            scored.append((-score, p["price_inr"], p["product_id"]))
    return [PRODUCTS[pid] for _, _, pid in sorted(scored)[:limit]]


def categories():
    out = {}
    for p in PRODUCTS.values():
        out[p["category"]] = out.get(p["category"], 0) + 1
    return out


def browse(text="", limit=12):
    """No text: list the categories. With text: in-stock products of the matching category (cheapest first)."""
    words = [w for w in text.lower().replace(",", " ").split() if len(w) > 2 and w not in ("the", "all", "list", "show", "down", "available", "products", "product", "items")]
    cats = [c for c in categories() if any(w in c.lower() for w in words)]
    if not cats:
        return None
    rows = sorted((p for p in PRODUCTS.values() if p["category"] in cats and p["stock_qty"] > 0), key=lambda p: p["price_inr"])
    return rows[:limit]


def substitutes(product_id):
    p = PRODUCTS.get(product_id)
    ids = (p["substitute_ids"] or "").split(", ") if p else []
    return [PRODUCTS[i] for i in ids if i in PRODUCTS]


def user_orders(user_id):
    return [o for o in ORDERS if o["user_id"] == user_id]


# ---------- cart ----------
def add_to_cart(user_id, product_id, qty=1):
    product_id = product_id.strip().upper()
    p = PRODUCTS.get(product_id)
    if not p:
        return f"No product with ID {product_id}."
    if not 1 <= qty <= 5:
        return "Quantity must be between 1 and 5."
    in_cart = sum(r["qty"] for r in query("SELECT qty FROM cart WHERE user_id=? AND product_id=?", (user_id, product_id)))
    if p["stock_qty"] < in_cart + qty:
        subs = "; ".join(f"{s['product_id']} {s['product_name']} Rs.{s['price_inr']}" for s in substitutes(product_id))
        return f"NOT ADDED: not enough stock for {p['product_name']}. Substitutes: {subs}"
    execute("INSERT INTO cart(user_id,product_id,qty,added_at) VALUES(?,?,?,?)", (user_id, product_id, qty, now()))
    export_excel()
    return f"ADDED: {qty} x {p['product_name']} ({product_id}) at Rs.{p['price_inr']}."


def cart(user_id):
    rows = query("SELECT product_id, SUM(qty) qty FROM cart WHERE user_id=? GROUP BY product_id", (user_id,))
    for r in rows:
        r["name"] = PRODUCTS[r["product_id"]]["product_name"]
        r["amount"] = PRODUCTS[r["product_id"]]["price_inr"] * r["qty"]
    return rows


# ---------- memory ----------
def remember(user_id, role, content):
    execute("INSERT INTO messages(user_id,role,content,at) VALUES(?,?,?,?)", (user_id, role, content, now()))


def history(user_id, limit=8):
    rows = query("SELECT role, content FROM messages WHERE user_id=? ORDER BY id DESC LIMIT ?", (user_id, limit))
    return rows[::-1]


def bump_unclear(user_id):
    n = (query("SELECT n FROM unclear WHERE user_id=?", (user_id,)) or [{"n": 0}])[0]["n"] + 1
    execute("INSERT OR REPLACE INTO unclear(user_id,n) VALUES(?,?)", (user_id, n))
    return n


def reset_unclear(user_id):
    execute("INSERT OR REPLACE INTO unclear(user_id,n) VALUES(?,0)", (user_id,))


def add_callback(user_id, reason, question, confidence):
    """One support-team call request. The same question from the same customer within 24 hours is not added twice."""
    since = (datetime.now() - timedelta(hours=24)).isoformat(timespec="seconds")
    old = query("SELECT id FROM callbacks WHERE user_id=? AND question=? AND at>=?", (user_id, question, since))
    if old:
        return old[0]["id"]
    cid = execute("INSERT INTO callbacks(user_id,reason,question,confidence,at) VALUES(?,?,?,?,?)",
                  (user_id, reason, question, int(confidence), now()))
    export_excel()
    return cid


def log_turn(user_id, message, intent, confidence, agents, outcome):
    execute("INSERT INTO chatlog(user_id,message,intent,confidence,agents,outcome,at) VALUES(?,?,?,?,?,?,?)",
            (user_id, message, intent, int(confidence), agents, outcome, now()))
    export_excel()


def tickets(user_id):
    return query("SELECT id, issue_key, priority, summary, email_status, at FROM tickets WHERE user_id=? ORDER BY id DESC", (user_id,))


def recent_ticket(user_id, issue_key):
    since = (datetime.now() - timedelta(hours=24)).isoformat(timespec="seconds")
    rows = query("SELECT * FROM tickets WHERE user_id=? AND issue_key=? AND at>=? ORDER BY id DESC LIMIT 1",
                 (user_id, issue_key, since))
    return rows[0] if rows else None


# ---------- Excel copies ----------
def _safe_cell(v):
    # Stop customer text being run as an Excel formula
    return "'" + v if isinstance(v, str) and v.startswith(("=", "+", "-", "@")) else v


def _write_book(name, sheets):
    wb = Workbook()
    wb.remove(wb.active)
    for title, rows in sheets.items():
        ws = wb.create_sheet(title)
        if rows:
            ws.append(list(rows[0].keys()))
            for r in rows:
                ws.append([_safe_cell(v) for v in r.values()])
    wb.save(config.DATA / name)


def _cart_rows():
    rows = []
    for r in query("SELECT * FROM cart ORDER BY id"):
        p, u = PRODUCTS[r["product_id"]], USERS[r["user_id"]]
        rows.append({"cart_entry_id": r["id"], "added_at": r["added_at"], "user_id": u["user_id"], "customer_name": u["name"],
                     "product_id": p["product_id"], "product_name": p["product_name"], "product_type": p["category"],
                     "brand": p["brand"], "qty": r["qty"], "unit_price_inr": p["price_inr"], "amount_inr": p["price_inr"] * r["qty"],
                     "status": "In Cart (not yet ordered)"})
    return rows


def _cart_summary(rows):
    out = {}
    for r in rows:
        k = r["product_id"]
        row = out.setdefault(k, {"product_id": k, "product_name": r["product_name"], "product_type": r["product_type"],
                                 "total_qty": 0, "customers": set()})
        row["total_qty"] += r["qty"]
        row["customers"].add(r["user_id"])
    return [{**v, "customers": len(v["customers"])} for v in out.values()]


def _callback_rows():
    """Rebuilt from the database, but the support team's own Status / Assigned to / Notes columns are kept."""
    kept = {}
    path = config.DATA / "support_callbacks.xlsx"
    if path.exists():
        try:
            ws = load_workbook(path, data_only=True)["Callbacks"]
            head = [c.value for c in ws[1]]
            for r in ws.iter_rows(min_row=2, values_only=True):
                d = dict(zip(head, r))
                kept[d.get("callback_id")] = d
        except Exception:
            pass
    rows = []
    for r in query("SELECT * FROM callbacks ORDER BY id"):
        u, old = USERS[r["user_id"]], kept.get(r["id"], {})
        rows.append({"callback_id": r["id"], "requested_at": r["at"], "customer_id": u["user_id"], "customer_name": u["name"],
                     "phone": u.get("phone"), "email": u["email"], "reason": r["reason"], "customer_question": r["question"],
                     "confidence_pct": r["confidence"], "status": old.get("status") or "Pending call",
                     "assigned_to": old.get("assigned_to"), "notes": old.get("notes")})
    return rows


def _log_rows():
    return [{"id": r["id"], "at": r["at"], "customer_id": r["user_id"], "customer_name": USERS[r["user_id"]]["name"],
             "message": r["message"], "intent": r["intent"], "confidence_pct": r["confidence"], "agents": r["agents"],
             "outcome": r["outcome"]} for r in query("SELECT * FROM chatlog ORDER BY id")]


def export_excel():
    with _lock:
        try:
            rows = _cart_rows()
            _write_book("cart_queries.xlsx", {"Cart_Items": rows, "Cart_Analytics": _cart_summary(rows)})
            _write_book("support_callbacks.xlsx", {"Callbacks": _callback_rows()})
            _write_book("chat_log.xlsx", {"Chat_Log": _log_rows()})
            _write_book("escalations_log.xlsx", {
                "Tickets": query("SELECT * FROM tickets"), "Errors": query("SELECT * FROM errors")})
        except PermissionError:
            pass  # the file is open in Excel; SQLite still has the data


CUSTOMER_TABLES = ("cart", "messages", "tickets", "callbacks", "chatlog", "unclear", "errors")


def reset_customer_data():
    """Admin action: delete everything customers entered. Catalog, orders and policy documents are not touched."""
    counts = {}
    with db() as c:
        for t in CUSTOMER_TABLES:
            counts[t] = c.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            c.execute(f"DELETE FROM {t}")
        try:
            c.execute("DELETE FROM sqlite_sequence")  # ticket and request numbers start again from 1
        except sqlite3.OperationalError:
            pass
    folder = config.DATA / "uploads"
    files = [f for f in folder.glob("*") if f.is_file()] if folder.exists() else []
    for f in files:
        f.unlink(missing_ok=True)
    counts["uploaded_files"] = len(files)
    locked = []
    for name in ("cart_queries.xlsx", "support_callbacks.xlsx", "chat_log.xlsx", "escalations_log.xlsx"):
        try:
            (config.DATA / name).unlink(missing_ok=True)
        except PermissionError:
            locked.append(name)  # open in Excel; it is rewritten empty on the next export
    export_excel()
    counts["excel_files_open_in_excel"] = locked
    return counts
