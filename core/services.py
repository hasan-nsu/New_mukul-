"""Business logic: everything the pages calculate or save.

Sales model (the "day bill")
- Every sold item is one row in the `lines` tab. Rows are written the moment
  staff add an item and updated as they change quantity, price, note or the
  ⚠ flag, so nothing is lost before the evening save.
- "দিনের বিল সেভ" marks the day's rows as saved (status = সেভ). Saved rows can
  only be changed by the admin; anyone can still clear a ⚠ when the problem
  is solved.
- ⚠ (issue = হ্যাঁ) means "not paid / payment problem". The item still counts
  as a sale, but its amount is a due (বাকি) until the ⚠ is turned off. For a
  regular buyer it is part of their khata balance.
"""
from __future__ import annotations

import difflib
import secrets as _secrets
import string
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd

from . import config

TZ = ZoneInfo("Asia/Dhaka")
YES, NO = "হ্যাঁ", "না"
DRAFT, SAVED = "খসড়া", "সেভ"
NORMAL = "সাধারণ কাস্টমার"


# --------------------------------------------------------------------------
# small helpers
# --------------------------------------------------------------------------
def now() -> datetime:
    return datetime.now(TZ)


def today() -> str:
    return now().strftime("%Y-%m-%d")


def stamp() -> str:
    return now().strftime("%Y-%m-%d %H:%M:%S")


def new_id(prefix: str) -> str:
    """Short unique id, e.g. L-261206-K7QZ."""
    rnd = "".join(_secrets.choice(string.ascii_uppercase + string.digits) for _ in range(5))
    return f"{prefix}-{now().strftime('%y%m%d')}-{rnd}"


def nmap(keys: pd.Series, values, default=0.0) -> pd.Series:
    """Look up numbers by id. Always returns plain numbers, even for an empty
    list (newer pandas versions otherwise keep it as text and adding fails)."""
    if isinstance(values, dict):
        values = pd.Series(values, dtype="float64")
    out = pd.to_numeric(pd.Series(keys, dtype="object").map(values), errors="coerce")
    return out.astype("float64").fillna(default).set_axis(keys.index)


def num(x) -> float:
    try:
        return float(x or 0)
    except (TypeError, ValueError):
        return 0.0


def items_text(cart: list[dict]) -> str:
    return "; ".join(f"{int(i['qty'])} × {i['name']}" for i in cart)


class Ctx:
    """What a page needs: the store, which shop, who is working."""

    def __init__(self, store, shop: str, user_key: str, user: dict):
        self.store = store
        self.shop = shop
        self.user_key = user_key
        self.user = user
        self.pshop = config.products_shop()

    @property
    def staff_name(self):
        return self.user.get("name", self.user_key)

    @property
    def is_admin(self):
        return self.user.get("role") == "admin"

    def read(self, tab, shop=None):
        return self.store.read(shop or self.shop, tab)

    def log(self, action: str, detail: str = ""):
        try:
            self.store.append(self.shop, "log", [{
                "at": stamp(), "user": self.staff_name, "action": action, "detail": detail}],
                id_col=None)
        except Exception:
            pass


# --------------------------------------------------------------------------
# setup / seed
# --------------------------------------------------------------------------
def ensure_ready(store, shop: str):
    store.ensure_tabs(shop, with_products=(shop == config.products_shop()))
    parties = store.read(shop, "parties")
    have = set(parties["id"])
    for p in config.SEED_PARTIES.get(shop, []):
        if p["id"] not in have:
            store.append(shop, "parties", [{**p, "phone": "", "created_by": "system",
                                            "created_at": stamp()}])


def seed_demo(store):
    """Sample products, stock and a few sales so the demo isn't empty."""
    ps = config.products_shop()
    if len(store.read(ps, "products")):
        return
    samples = [
        ("সিলিং ফ্যান", "Walton", "৫৬\"", "WCF-5601", 3200, 2650, 5),
        ("সিলিং ফ্যান", "Walton", "৪৮\"", "WCF-4801", 2950, 2400, 3),
        ("সিলিং ফ্যান", "Vision", "৫৬\"", "VCF-56", 3100, 2550, 3),
        ("সিলিং ফ্যান", "GFC", "৫৬\"", "Crown", 4200, 3500, 2),
        ("সিলিং ফ্যান", "BRB", "৫৬\"", "Classic", 2800, 2300, 3),
        ("টেবিল ফ্যান", "Vision", "১৬\"", "VTF-16", 2400, 1950, 3),
        ("টেবিল ফ্যান", "Walton", "১৬\"", "WTF-16", 2500, 2000, 3),
        ("স্ট্যান্ড ফ্যান", "Jamuna", "১৮\"", "JSF-18", 3600, 2950, 2),
        ("চার্জার ফ্যান", "Super Star", "১৪\"", "SS-R14", 4500, 3700, 2),
        ("চার্জার ফ্যান", "Miyako", "১২\"", "M-R12", 3800, 3100, 2),
        ("ওয়াল ফ্যান", "Walton", "১৬\"", "WWF-16", 2700, 2200, 2),
        ("এগজস্ট ফ্যান", "Vision", "১০\"", "VEF-10", 1200, 900, 3),
        ("রেগুলেটর", "Walton", "", "Rotary", 350, 220, 10),
        ("ক্যাপাসিটর", "", "", "2.5 µF", 80, 45, 20),
    ]
    rows = []
    for i, (cat, br, sz, model, sp, bp, mn) in enumerate(samples, 1):
        rows.append({"id": f"PR-{i:04d}", "category": cat, "brand": br, "size": sz,
                     "model": model, "name": build_name(cat, br, sz, model),
                     "sell_price": sp, "buy_price": bp, "min_stock": mn, "active": YES,
                     "created_by": "demo", "created_at": stamp()})
    store.append(ps, "products", rows)
    for shop, q in (("shop1", 12), ("shop2", 4)):
        if shop not in config.shops():
            continue
        pid = new_id("K")
        items = [{"id": new_id("I"), "purchase_id": pid, "date": today(), "product_id": r["id"],
                  "product_name": r["name"], "qty": q, "unit_cost": r["buy_price"],
                  "line_total": 0, "deleted": NO} for r in rows]
        store.append(shop, "purchase_items", items, id_col=None)
        store.append(shop, "purchases", [{
            "id": pid, "date": today(), "time": "08:00", "staff": "demo",
            "party_id": "", "party_name": "শুরুর স্টক", "items_text": "শুরুর স্টক",
            "total": 0, "paid": 0, "due": 0, "method": "", "note": "ডেমো"}])
    # a few sales: yesterday (saved) and today (draft)
    if "shop1" in config.shops():
        y = (now() - timedelta(days=1)).strftime("%Y-%m-%d")
        rahim = {"id": "P-DEMO-RAHIM", "name": "রহিম ইলেকট্রিক", "kind": "buyer", "phone": "",
                 "created_by": "demo", "created_at": stamp()}
        store.append("shop1", "parties", [rahim])
        by = {r["id"]: r for r in rows}

        def L(date, pid, party, qty, price, issue=NO, note="", status=DRAFT, t="10:00"):
            r = by[pid]
            return {"id": new_id("L"), "date": date, "time": t, "staff": "আরিফ",
                    "party_id": party["id"] if party else "", "party_name": party["name"] if party else "",
                    "product_id": pid, "product_name": r["name"], "category": r["category"],
                    "qty": qty, "price": price, "line_total": qty * price, "unit_cost": r["buy_price"],
                    "issue": issue, "resolved_on": "", "note": note, "status": status, "deleted": NO,
                    "updated_by": "demo", "updated_at": stamp()}
        shakib = {"id": "P-SHAKIB", "name": "শাকিবের দোকান"}
        demo = [
            L(y, "PR-0001", None, 2, 3200, status=SAVED, t="11:10"),
            L(y, "PR-0001", rahim, 10, 2950, issue=YES, note="পরে দেবে", status=SAVED, t="12:10"),
            L(y, "PR-0001", shakib, 5, 2900, issue=YES, status=SAVED, t="16:00"),
            L(today(), "PR-0006", rahim, 3, 2400, t="10:20"),
            L(today(), "PR-0006", rahim, 2, 2350, issue=YES, note="দুইটার টাকা শুক্রবার", t="10:21"),
            L(today(), "PR-0013", None, 1, 350, issue=YES, note="টাকা বিকাশে পাঠাবে", t="11:05"),
        ]
        store.append("shop1", "lines", demo)


# --------------------------------------------------------------------------
# products & stock
# --------------------------------------------------------------------------
def build_name(cat, brand, size, model) -> str:
    return " ".join(x.strip() for x in (cat, brand, size, model) if x and x.strip())


def product_title(r) -> str:
    """Name without the category word (the category shows as a coloured badge)."""
    t = " ".join(x for x in (r.get("brand", ""), r.get("size", ""), r.get("model", "")) if x)
    return t or r.get("name", "")


def products(ctx: Ctx, active_only=True) -> pd.DataFrame:
    df = ctx.store.read(ctx.pshop, "products")
    if len(df):
        df = df[(df["id"].str.strip() != "") & (df["name"].str.strip() != "")]
    if active_only and len(df):
        df = df[df["active"].isin([YES, "yes", "Yes", "TRUE", "True", "1", ""])]
    return df


def similar_products(ctx: Ctx, name: str, limit=5) -> list[str]:
    names = list(products(ctx, active_only=False)["name"])
    low = {n.lower(): n for n in names}
    hits = difflib.get_close_matches(name.lower(), list(low), n=limit, cutoff=0.6)
    return [low[h] for h in hits]


def add_product(ctx: Ctx, cat, brand, size, model, sell_price, buy_price, min_stock) -> dict:
    df = products(ctx, active_only=False)
    n = len(df) + 1
    existing = set(df["id"])
    pid = f"PR-{n:04d}"
    while pid in existing:
        n += 1
        pid = f"PR-{n:04d}"
    row = {"id": pid, "category": cat, "brand": brand, "size": size, "model": model,
           "name": build_name(cat, brand, size, model), "sell_price": sell_price,
           "buy_price": buy_price, "min_stock": min_stock, "active": YES,
           "created_by": ctx.staff_name, "created_at": stamp()}
    ctx.store.append(ctx.pshop, "products", [row])
    ctx.log("নতুন পণ্য", row["name"])
    return row


def update_product(ctx: Ctx, pid: str, values: dict):
    ctx.store.update_row(ctx.pshop, "products", pid, values)
    ctx.log("পণ্য পরিবর্তন", f"{pid}: {values}")


def voided(ctx: Ctx, shop=None) -> set:
    v = ctx.read("voids", shop)
    return set(v["ref_id"])


def _valid(df: pd.DataFrame, id_col: str, bad: set) -> pd.DataFrame:
    if not len(df):
        return df
    return df[~df[id_col].isin(bad)]


def lines(ctx, shop=None) -> pd.DataFrame:
    df = ctx.read("lines", shop)
    if len(df):
        df = df[df["deleted"] != YES].copy()
        df["line_total"] = df["qty"] * df["price"]
    return df


def purchases(ctx, shop=None):
    bad = voided(ctx, shop)
    items = _valid(ctx.read("purchase_items", shop), "purchase_id", bad)
    if len(items):
        items = items[items["deleted"] != YES].copy()
        items["line_total"] = items["qty"] * items["unit_cost"]
    return _valid(ctx.read("purchases", shop), "id", bad), items


def payments(ctx, shop=None):
    return _valid(ctx.read("payments", shop), "id", voided(ctx, shop))


def expenses(ctx, shop=None):
    return _valid(ctx.read("expenses", shop), "id", voided(ctx, shop))


def stock(ctx: Ctx, shop=None) -> pd.Series:
    """Current stock per product id for one shop."""
    shop = shop or ctx.shop
    ln = lines(ctx, shop)
    _, pi = purchases(ctx, shop)
    inn = pi.groupby("product_id")["qty"].sum() if len(pi) else pd.Series(dtype=float)
    out = ln.groupby("product_id")["qty"].sum() if len(ln) else pd.Series(dtype=float)
    return inn.sub(out, fill_value=0)


def stock_table(ctx: Ctx, shop=None) -> pd.DataFrame:
    p = products(ctx)
    st_ = stock(ctx, shop)
    if not len(p):
        return p
    p = p.copy()
    p["stock"] = nmap(p["id"], st_)
    return p


def unit_cost(ctx: Ctx, product_id: str, shop=None) -> float:
    """Latest buying price this shop paid; falls back to product buy price."""
    _, pi = purchases(ctx, shop)
    if len(pi):
        rows = pi[(pi["product_id"] == product_id) & (pi["unit_cost"] > 0)]
        if len(rows):
            return num(rows.iloc[-1]["unit_cost"])
    p = products(ctx, active_only=False)
    r = p[p["id"] == product_id]
    return num(r.iloc[0]["buy_price"]) if len(r) else 0.0


def best_sellers(ctx: Ctx, n=12, days=60) -> list[str]:
    ln = lines(ctx)
    p = products(ctx)
    ids = []
    if len(ln):
        since = (now() - timedelta(days=days)).strftime("%Y-%m-%d")
        recent = ln[ln["date"] >= since]
        ids = list(recent.groupby("product_id")["qty"].sum().sort_values(ascending=False).index)
    ids = [i for i in ids if i in set(p["id"])]
    for pid in p["id"]:
        if len(ids) >= n:
            break
        if pid not in ids:
            ids.append(pid)
    return ids[:n]


# --------------------------------------------------------------------------
# the day bill (sale lines)
# --------------------------------------------------------------------------
def day_lines(ctx: Ctx, date: str, shop=None) -> pd.DataFrame:
    ln = lines(ctx, shop)
    return ln[ln["date"] == date] if len(ln) else ln


def can_edit(ctx: Ctx, line: dict) -> bool:
    return ctx.is_admin or (line.get("status") != SAVED and line.get("date") == today())


def add_line(ctx: Ctx, product: dict, party: dict | None, date: str | None = None) -> dict:
    date = date or today()
    row = {"id": new_id("L"), "date": date or today(), "time": now().strftime("%H:%M"),
           "staff": ctx.staff_name, "party_id": party["id"] if party else "",
           "party_name": party["name"] if party else "", "product_id": product["id"],
           "product_name": product["name"], "category": product.get("category", ""),
           "qty": 1, "price": "", "line_total": 0, "unit_cost": unit_cost(ctx, product["id"]),
           "issue": NO, "resolved_on": "", "note": "", "status": DRAFT if date == today() else SAVED, "deleted": NO,
           "updated_by": ctx.staff_name, "updated_at": stamp()}
    ctx.store.append(ctx.shop, "lines", [row])
    if date != today():
        ctx.log("আগের তারিখে বিক্রি যোগ", f"{date} {product['name']} ({party['name'] if party else NORMAL})")
    return row


def update_line(ctx: Ctx, line: dict, **vals):
    """line: the current row (dict). vals: qty, price, note, issue, party…"""
    if "qty" in vals or "price" in vals:
        q = num(vals.get("qty", line.get("qty")))
        p = num(vals.get("price", line.get("price")))
        vals["line_total"] = q * p
    if "issue" in vals:
        vals["resolved_on"] = "" if vals["issue"] == YES else (today() if line.get("issue") == YES else line.get("resolved_on", ""))
    vals["updated_by"] = ctx.staff_name
    vals["updated_at"] = stamp()
    ctx.store.update_row(ctx.shop, "lines", line["id"], vals)
    if "issue" in vals and line.get("status") == SAVED:
        ctx.log("পেমেন্ট সমস্যা " + ("চালু" if vals["issue"] == YES else "মিটেছে"),
                f"{line.get('date')} {line.get('product_name')} ({line.get('party_name') or NORMAL})")
    elif line.get("status") == SAVED:
        ctx.log("সেভ করা বিক্রি পরিবর্তন", f"{line.get('date')} {line.get('product_name')}: {vals}")


def delete_line(ctx: Ctx, line: dict):
    ctx.store.update_row(ctx.shop, "lines", line["id"], {
        "deleted": YES, "updated_by": ctx.staff_name, "updated_at": stamp()})
    if line.get("status") == SAVED:
        ctx.log("সেভ করা বিক্রি মুছে ফেলা", f"{line.get('date')} {line.get('product_name')}")


def save_day(ctx: Ctx, date: str) -> int:
    d = day_lines(ctx, date)
    todo = d[d["status"] != SAVED] if len(d) else d
    if len(todo):
        ctx.store.update_rows(ctx.shop, "lines", {
            r["id"]: {"status": SAVED, "updated_by": ctx.staff_name, "updated_at": stamp()}
            for _, r in todo.iterrows()})
    ctx.log("দিনের বিল সেভ", f"{date}: {len(todo)}টি নতুন পণ্য")
    try:
        refresh_summaries(ctx)
    except Exception:
        pass
    return len(todo)


def covered_by_payments(ctx: Ctx, shop=None) -> dict:
    """How much of each ⚠ item is already paid. Returns {line_id: amount}.

    1. Money given for ONE item (part payment, or "বাকি শোধ" when ⚠ was turned
       off) counts for that item.
    2. A regular buyer's lump sum ("টাকা জমা" without an item) pays their
       OLDEST dues first: old khata balance, then ⚠ items by date and time.

    Nothing extra is stored: it is worked out from the records each time, so
    the khata balance (⚠ items + old balance − all money received) is always
    the same number everywhere."""
    shop = shop or ctx.shop
    ln = lines(ctx, shop)
    pays = payments(ctx, shop)
    out: dict = {}
    if not len(ln):
        return out
    fl = ln[ln["issue"] == YES]
    totals = dict(zip(fl["id"], fl["line_total"])) if len(fl) else {}
    pin = pays[pays["direction"] == "in"] if len(pays) else pays
    # 1. money for a specific item
    extra_by_party: dict = {}
    if len(pin):
        direct = pin[pin["line_id"] != ""]
        for lid, amt in direct.groupby("line_id")["amount"].sum().items():
            if lid in totals:
                use = min(float(amt), float(totals[lid]))
                out[lid] = use
                if amt - use > 0.5:      # more than the item: becomes credit for the buyer
                    pid = direct[direct["line_id"] == lid].iloc[0]["party_id"]
                    if pid:
                        extra_by_party[pid] = extra_by_party.get(pid, 0.0) + float(amt - use)
    # 2. lump sums, oldest dues first (regular buyers only)
    buyers = set(parties(ctx, "buyer", shop)["id"])
    for pid in buyers:
        credit = extra_by_party.get(pid, 0.0)
        if len(pin):
            credit += float(pin[(pin["party_id"] == pid) & (pin["line_id"] == "")]["amount"].sum())
        if credit <= 0:
            continue
        debits = []
        if len(pays):
            for _, r in pays[(pays["party_id"] == pid) & (pays["direction"] == "out")].iterrows():
                debits.append((r["date"], r["time"], "", float(r["amount"])))
        for _, r in fl[fl["party_id"] == pid].iterrows():
            left = float(r["line_total"]) - out.get(r["id"], 0.0)
            if left > 0.5:
                debits.append((r["date"], r["time"], r["id"], left))
        for _d, _t, lid, amt in sorted(debits, key=lambda x: (x[0], x[1])):
            if credit <= 0:
                break
            c = min(credit, amt)
            credit -= c
            if lid:
                out[lid] = out.get(lid, 0.0) + c
    return out


def issue_state(line: dict) -> str:
    """none = no ⚠ · open = ⚠ and money still due · solved = ⚠ but fully paid."""
    if line.get("issue") != YES:
        return "none"
    left = num(line.get("remaining", num(line.get("line_total")) - num(line.get("covered", 0))))
    return "open" if left > 0.5 else "solved"


def line_remaining(ctx: Ctx, line: dict) -> float:
    cov = covered_by_payments(ctx).get(line["id"], 0.0)
    return max(0.0, num(line["qty"]) * num(line["price"]) - cov) if line.get("issue") == YES else 0.0


def _line_party(line: dict) -> dict:
    return {"id": line.get("party_id", ""), "name": line.get("party_name") or NORMAL}


AUTO_NOTES = ("— বাকি শোধ", "— আংশিক জমা")


def user_note(note) -> str:
    """The comment someone typed (not the automatic '… — বাকি শোধ' text)."""
    n = str(note or "").strip()
    return "" if (not n or n.endswith(AUTO_NOTES)) else n


def settle_line(ctx: Ctx, line: dict, note: str = "") -> float:
    """⚠ off: what is still due on this item has been paid now. Returns the amount.
    note: optional comment when the money was taken (shown on দিন শেষ and under the item)."""
    left = line_remaining(ctx, line)
    paid_before = covered_by_payments(ctx).get(line["id"], 0.0)
    note = str(note or "").strip()
    if line.get("date") == today() and paid_before <= 0.5:
        # flagged and cleared on the same day, nothing paid in between:
        # simply not a due any more (its money counts with today's sales)
        if note:
            old = str(line.get("note") or "").strip()
            update_line(ctx, line, issue=NO, note=(old + " · " if old else "") + "💬 " + note)
        else:
            update_line(ctx, line, issue=NO)
        return left
    if left > 0.5:
        ctx.store.append(ctx.shop, "payments", [{
            "id": new_id("T"), "date": today(), "time": now().strftime("%H:%M"), "staff": ctx.staff_name,
            "party_id": line.get("party_id", ""), "party_name": line.get("party_name") or NORMAL,
            "direction": "in", "amount": left, "method": config.METHODS[0],
            "note": note or f"{line.get('product_name', '')} — বাকি শোধ", "line_id": line["id"], "source": "settle"}])
    ctx.store.update_row(ctx.shop, "lines", line["id"], {"resolved_on": today(), "updated_by": ctx.staff_name,
                                                         "updated_at": stamp()})
    ctx.log("পেমেন্ট সমস্যা মিটেছে", f"{line.get('date')} {line.get('product_name')} ({line.get('party_name') or NORMAL}): ৳{left:g}")
    return left


def settle_payments(ctx: Ctx, line_id: str) -> pd.DataFrame:
    pays = payments(ctx)
    return pays[(pays["line_id"] == line_id) & (pays["source"] == "settle")] if len(pays) else pays


def reopen_line(ctx: Ctx, line: dict) -> bool:
    """⚠ on again after it was solved by mistake: cancel the automatic payment."""
    sp = settle_payments(ctx, line["id"])
    for _, r in sp.iterrows():
        void(ctx, "টাকা জমা (⚠ আবার চালু)", r["id"], f"{line.get('product_name')} — ⚠ আবার চালু")
    if line.get("issue") != YES:
        update_line(ctx, line, issue=YES)
    else:
        ctx.store.update_row(ctx.shop, "lines", line["id"], {"resolved_on": "", "updated_by": ctx.staff_name,
                                                             "updated_at": stamp()})
    return len(sp) > 0


def part_pay_line(ctx: Ctx, line: dict, amount: float, note: str = ""):
    """Some money for one ⚠ item (normal customers, or a buyer paying for one item)."""
    ctx.store.append(ctx.shop, "payments", [{
        "id": new_id("T"), "date": today(), "time": now().strftime("%H:%M"), "staff": ctx.staff_name,
        "party_id": line.get("party_id", ""), "party_name": line.get("party_name") or NORMAL,
        "direction": "in", "amount": num(amount), "method": config.METHODS[0],
        "note": note or f"{line.get('product_name', '')} — আংশিক জমা", "line_id": line["id"], "source": "part"}])
    ctx.log("আংশিক টাকা জমা", f"{line.get('date')} {line.get('product_name')} ({line.get('party_name') or NORMAL}): ৳{num(amount):g}")


def with_cover(ctx: Ctx, df: pd.DataFrame, shop=None) -> pd.DataFrame:
    """Adds 'covered' (paid from lump sums) and 'remaining' to ⚠ lines."""
    if not len(df):
        return df.assign(covered=pd.Series(dtype="float64"), remaining=pd.Series(dtype="float64"))
    cov = covered_by_payments(ctx, shop)
    df = df.copy()
    df["covered"] = [float(cov.get(i, 0.0)) if f == YES else 0.0 for i, f in zip(df["id"], df["issue"])]
    df["remaining"] = [(lt - cv) if f == YES else 0.0 for lt, cv, f in zip(df["line_total"], df["covered"], df["issue"])]
    return df


def open_issues(ctx: Ctx, date: str | None = None, shop=None) -> pd.DataFrame:
    """⚠ items that are still (partly) unpaid."""
    ln = lines(ctx, shop)
    if not len(ln):
        return with_cover(ctx, ln, shop)
    ln = ln[ln["issue"] == YES]
    if date:
        ln = ln[ln["date"] == date]
    ln = with_cover(ctx, ln, shop)
    ln = ln[ln["remaining"] > 0.5] if len(ln) else ln
    return ln.sort_values(["date", "time"], ascending=[False, False])


# --------------------------------------------------------------------------
# parties (buyers & suppliers)
# --------------------------------------------------------------------------
def parties(ctx: Ctx, kind: str, shop=None) -> pd.DataFrame:
    df = ctx.read("parties", shop)
    return df[df["kind"] == kind] if len(df) else df


def find_or_add_party(ctx: Ctx, name: str, kind: str, phone: str = "") -> dict:
    name = " ".join(name.split())
    df = parties(ctx, kind)
    m = df[df["name"].str.lower() == name.lower()] if len(df) else df
    if len(m):
        return m.iloc[0].to_dict()
    row = {"id": new_id("P"), "name": name, "kind": kind, "phone": phone,
           "created_by": ctx.staff_name, "created_at": stamp()}
    ctx.store.append(ctx.shop, "parties", [row])
    ctx.log("নতুন " + ("ক্রেতা" if kind == "buyer" else "সাপ্লায়ার"), name)
    return row


def top_parties(ctx: Ctx, kind: str, n=50) -> list[dict]:
    df = parties(ctx, kind)
    if not len(df):
        return []
    tx = lines(ctx) if kind == "buyer" else purchases(ctx)[0]
    pays = payments(ctx)
    counts = pd.concat([tx["party_id"], pays["party_id"]]).value_counts() if len(tx) or len(pays) else pd.Series(dtype=int)
    df = df.copy()
    df["n"] = nmap(df["id"], counts)
    df["seed"] = df["id"].isin(["P-SHAKIB", "P-MAIN"])
    df = df.sort_values(["seed", "n", "name"], ascending=[False, False, True])
    return df.head(n).to_dict("records")


def balances(ctx: Ctx, kind: str, shop=None) -> pd.DataFrame:
    """Buyer balance = ⚠ items + old balances − money received.
    Supplier balance = unpaid purchases + old balances − money paid."""
    shop = shop or ctx.shop
    df = parties(ctx, kind, shop)
    pays = payments(ctx, shop)
    if len(pays):
        p_in = pays[pays["direction"] == "in"].groupby("party_id")["amount"].sum()
        p_out = pays[pays["direction"] == "out"].groupby("party_id")["amount"].sum()
    else:
        p_in = p_out = pd.Series(dtype=float)
    df = df.copy()
    if kind == "buyer":
        ln = lines(ctx, shop)
        fl = ln[ln["issue"] == YES] if len(ln) else ln
        due = fl.groupby("party_id")["line_total"].sum() if len(fl) else pd.Series(dtype=float)
        df["balance"] = nmap(df["id"], due) + nmap(df["id"], p_out) - nmap(df["id"], p_in)
        last = pd.concat([ln[["party_id", "date"]], pays[["party_id", "date"]]]) if (len(ln) or len(pays)) else pd.DataFrame(columns=["party_id", "date"])
    else:
        tx = purchases(ctx, shop)[0]
        due = (tx["total"] - tx["paid"]).groupby(tx["party_id"]).sum() if len(tx) else pd.Series(dtype=float)
        df["balance"] = nmap(df["id"], due) + nmap(df["id"], p_in) - nmap(df["id"], p_out)
        last = pd.concat([tx[["party_id", "date"]], pays[["party_id", "date"]]]) if (len(tx) or len(pays)) else pd.DataFrame(columns=["party_id", "date"])
    lm = last.groupby("party_id")["date"].max() if len(last) else {}
    df["last_activity"] = [str(lm.get(i, "")) if len(lm) else "" for i in df["id"]]
    return df


def ledger_days(ctx: Ctx, party_id: str, kind: str) -> list[dict]:
    """The khata, grouped by date, NEWEST FIRST. Each day: goods (with every
    item), money rows, the balance at the end of that day."""
    pays = payments(ctx)
    pays = pays[pays["party_id"] == party_id] if len(pays) else pays
    days: dict[str, dict] = {}

    def day(d):
        return days.setdefault(d, {"date": d, "goods": [], "money": [], "debit": 0.0, "credit": 0.0})

    if kind == "buyer":
        ln = lines(ctx)
        ln = ln[ln["party_id"] == party_id] if len(ln) else ln
        ln = with_cover(ctx, ln)
        for _, r in ln.iterrows():
            dd = day(r["date"])
            dd["goods"].append(r.to_dict())
            if r["issue"] == YES:
                dd["debit"] += r["line_total"]
    else:
        tx, items = purchases(ctx)
        tx = tx[tx["party_id"] == party_id] if len(tx) else tx
        for _, r in tx.iterrows():
            dd = day(r["date"])
            its = items[items["purchase_id"] == r["id"]] if len(items) else items
            for _, it in its.iterrows():
                dd["goods"].append({"id": r["id"], "product_name": it["product_name"], "qty": it["qty"],
                                    "price": it["unit_cost"], "line_total": it["qty"] * it["unit_cost"],
                                    "issue": NO, "note": r["note"], "time": r["time"], "staff": r["staff"]})
            dd["debit"] += r["total"] - r["paid"]
            if r["paid"]:
                dd["money"].append({"id": r["id"], "kind": "paid_at_purchase", "amount": r["paid"],
                                    "note": "", "time": r["time"], "method": r["method"]})
    for _, r in pays.iterrows():
        dd = day(r["date"])
        opening = r["method"] == config.OPENING
        adds = (r["direction"] == "out") if kind == "buyer" else (r["direction"] == "in")
        dd["money"].append({"id": r["id"], "kind": "opening" if opening else ("pay"), "amount": r["amount"],
                            "note": r["note"], "time": r["time"], "method": r["method"]})
        if adds:
            dd["debit"] += r["amount"]
        else:
            dd["credit"] += r["amount"]
    bal = 0.0
    out = []
    for d in sorted(days):
        dd = days[d]
        bal += dd["debit"] - dd["credit"]
        dd["balance"] = bal
        out.append(dd)
    return list(reversed(out))


# --------------------------------------------------------------------------
# purchases, payments, expenses
# --------------------------------------------------------------------------
def save_purchase(ctx: Ctx, pid: str, cart: list[dict], party: dict | None,
                  paid: float, method: str, note: str, date: str | None = None) -> dict:
    d, t = (date or today()), now().strftime("%H:%M")
    total = sum(num(i["qty"]) * num(i["price"]) for i in cart)
    paid = max(0.0, min(num(paid), total))
    items = [{"id": new_id("I"), "purchase_id": pid, "date": d, "product_id": i["id"], "product_name": i["name"],
              "qty": num(i["qty"]), "unit_cost": num(i["price"]),
              "line_total": num(i["qty"]) * num(i["price"]), "note": i.get("note", ""), "deleted": NO} for i in cart]
    head = {"id": pid, "date": d, "time": t, "staff": ctx.staff_name,
            "party_id": party["id"] if party else "", "party_name": party["name"] if party else "",
            "items_text": items_text(cart), "total": total, "paid": paid, "due": total - paid,
            "method": method if paid > 0 else "", "note": note}
    ctx.store.append(ctx.shop, "purchase_items", items, id_col="purchase_id")
    ctx.store.append(ctx.shop, "purchases", [head])
    if d != today():
        ctx.log("আগের তারিখে স্টক ইন", f"{d} {head['party_name'] or '-'}: {head['items_text']}")
    return head


def is_real_purchase(head: dict) -> bool:
    """Opening stock and stock-count corrections are not purchases from a dealer."""
    return num(head.get("total")) > 0


def entered_on(rec_id: str) -> str:
    """Our ids look like K-261207-XXXXX: the middle part is the day it was typed in."""
    try:
        part = str(rec_id).split("-")[1]
        return f"20{part[:2]}-{part[2:4]}-{part[4:6]}"
    except Exception:
        return ""


def can_edit_purchase(ctx: Ctx, head: dict) -> bool:
    return ctx.is_admin or head.get("date") == today() or entered_on(head.get("id", "")) == today()


def _recompute_purchase(ctx: Ctx, pid: str):
    p, items = purchases(ctx)
    head = p[p["id"] == pid]
    if not len(head):
        return
    head = head.iloc[0]
    its = items[items["purchase_id"] == pid] if len(items) else items
    if not len(its):          # every item deleted -> the whole entry is cancelled
        void(ctx, "স্টক ইন", pid, "সব পণ্য মুছে ফেলা হয়েছে")
        return
    total = float((its["qty"] * its["unit_cost"]).sum()) if len(its) else 0.0
    paid = min(num(head["paid"]), total)
    text = "; ".join(f"{int(r['qty'])} × {r['product_name']}" for _, r in its.iterrows())
    ctx.store.update_row(ctx.shop, "purchases", pid, {"total": total, "paid": paid, "due": total - paid,
                                                      "items_text": text})


def update_purchase_note(ctx: Ctx, item: dict, note: str):
    ctx.store.update_row(ctx.shop, "purchase_items", item["id"], {"note": note})
    ctx.log("স্টক ইন নোট", f"{item.get('date')} {item.get('product_name')}: {note}")


def update_purchase_item(ctx: Ctx, item: dict, qty=None, cost=None):
    vals = {}
    q = num(item["qty"]) if qty is None else num(qty)
    c = num(item["unit_cost"]) if cost is None else num(cost)
    vals.update(qty=q, unit_cost=c, line_total=q * c)
    ctx.store.update_row(ctx.shop, "purchase_items", item["id"], vals)
    _recompute_purchase(ctx, item["purchase_id"])
    ctx.log("স্টক ইন পরিবর্তন", f"{item.get('date')} {item.get('product_name')}: {item.get('qty')}×{item.get('unit_cost')} → {q}×{c}")


def delete_purchase_item(ctx: Ctx, item: dict):
    ctx.store.update_row(ctx.shop, "purchase_items", item["id"], {"deleted": YES})
    _recompute_purchase(ctx, item["purchase_id"])
    ctx.log("স্টক ইন থেকে পণ্য মুছে ফেলা", f"{item.get('date')} {item.get('product_name')}")


def set_purchase_paid(ctx: Ctx, head: dict, paid: float):
    total = num(head["total"])
    paid = max(0.0, min(num(paid), total))
    ctx.store.update_row(ctx.shop, "purchases", head["id"], {"paid": paid, "due": total - paid})
    ctx.log("স্টক ইনে দেওয়া টাকা পরিবর্তন", f"{head.get('date')} {head.get('party_name')}: {head.get('paid')} → {paid}")


def price_stats(ctx: Ctx, shop=None) -> pd.DataFrame:
    """Per product: latest buying price and quantity-weighted average buying
    price, from real stock-in entries of this shop."""
    p, items = purchases(ctx, shop)
    if not len(items):
        return pd.DataFrame(columns=["last_cost", "avg_cost"])
    real = set(p[p["total"] > 0]["id"]) if len(p) else set()
    it = items[items["purchase_id"].isin(real) & (items["qty"] > 0) & (items["unit_cost"] > 0)]
    if not len(it):
        return pd.DataFrame(columns=["last_cost", "avg_cost"])
    last = it.groupby("product_id")["unit_cost"].last()
    avg = (it["qty"] * it["unit_cost"]).groupby(it["product_id"]).sum() / it.groupby("product_id")["qty"].sum()
    return pd.DataFrame({"last_cost": last, "avg_cost": avg})


def supplier_records(ctx: Ctx, sel: str) -> list[dict]:
    """sel: a supplier id, "__all__" or "__none__". Days newest first; each day
    has its stock-in entries (with items) and money paid."""
    p, items = purchases(ctx)
    if len(p):
        p = p[p["total"] > 0] if sel != "__all__" else p
        if sel == "__none__":
            p = p[p["party_id"] == ""]
        elif sel != "__all__":
            p = p[p["party_id"] == sel]
    pays = payments(ctx)
    if sel not in ("__all__", "__none__") and len(pays):
        pays = pays[pays["party_id"] == sel]
    else:
        pays = pays.iloc[0:0] if len(pays) else pays
    days: dict[str, dict] = {}
    for _, h in (p.iterrows() if len(p) else []):
        its = items[items["purchase_id"] == h["id"]] if len(items) else items
        days.setdefault(h["date"], {"date": h["date"], "entries": [], "money": []})["entries"].append(
            {"head": h.to_dict(), "items": [r.to_dict() for _, r in its.iterrows()]})
    for _, r in (pays.iterrows() if len(pays) else []):
        days.setdefault(r["date"], {"date": r["date"], "entries": [], "money": []})["money"].append(r.to_dict())
    out = [days[d] for d in sorted(days, reverse=True)]
    for d in out:
        d["entries"].sort(key=lambda e: e["head"].get("time", ""), reverse=True)
    return out


def save_payment(ctx: Ctx, pay_id: str, party: dict, direction: str, amount: float,
                 method: str, note: str, date: str | None = None) -> dict:
    """date: only the owner adds money for an earlier date (হিসাবের খাতা)."""
    row = {"id": pay_id, "date": date or today(), "time": now().strftime("%H:%M"),
           "staff": ctx.staff_name, "party_id": party["id"], "party_name": party["name"],
           "direction": direction, "amount": num(amount), "method": method, "note": note}
    ctx.store.append(ctx.shop, "payments", [row])
    return row


def save_expense(ctx: Ctx, exp_id: str, category: str, amount: float, note: str) -> dict:
    row = {"id": exp_id, "date": today(), "time": now().strftime("%H:%M"),
           "staff": ctx.staff_name, "category": category, "amount": num(amount), "note": note}
    ctx.store.append(ctx.shop, "expenses", [row])
    return row


def line_notes(ctx: Ctx, shop=None) -> dict:
    """line id -> comments written when money was taken for that ⚠ item."""
    pay = payments(ctx, shop)
    if not len(pay) or "line_id" not in pay:
        return {}
    pay = pay[(pay["line_id"].astype(str) != "") & (pay["direction"] == "in")]
    out = {}
    for _, r_ in pay.iterrows():
        n = user_note(r_["note"])
        if n:
            out.setdefault(r_["line_id"], []).append(n)
    return out


def money_in(ctx: Ctx, date: str, shop=None) -> pd.DataFrame:
    """Everyone who gave money on `date` for dues (not today's normal paid sales):
    time, who, amount, method, what (item or পুরনো বাকি), comment, staff, id (payment id or '')."""
    shop = shop or ctx.shop
    cols = ["time", "who", "party_id", "amount", "method", "what", "line_date", "comment", "staff", "id", "source"]
    pay = payments(ctx, shop)
    pay = pay[(pay["date"] == date) & (pay["direction"] == "in") & (pay["method"] != config.OPENING)] if len(pay) else pay
    ln = lines(ctx, shop)
    by_id = ln.set_index("id") if len(ln) else None
    rows = []
    for _, p_ in pay.iterrows():
        lid = str(p_.get("line_id", "") or "")
        if lid and by_id is not None and lid in by_id.index:
            x = by_id.loc[lid]
            what, ldate = f"{x['product_name']}" + (" — আংশিক" if p_.get("source") == "part" else ""), x["date"]
        else:
            what, ldate = "পুরনো বাকি / জমা", ""
        rows.append([p_["time"], p_["party_name"] or NORMAL, p_["party_id"], num(p_["amount"]), p_["method"], what, ldate,
                     user_note(p_["note"]), p_["staff"], p_["id"], p_.get("source", "") or "lump"])
    # older ⚠ items cleared on this date without a payment row (from before payments were written)
    if len(ln):
        old = ln[(ln["date"] != date) & (ln["issue"] != YES) & (ln["resolved_on"] == date)]
        for _, x in old.iterrows():
            rows.append(["", x["party_name"] or NORMAL, x["party_id"], num(x["line_total"]), config.METHODS[0],
                         f"{x['product_name']}", x["date"], "", x.get("updated_by", ""), "", "settle"])
    df = pd.DataFrame(rows, columns=cols)
    return df.sort_values("time", kind="stable").reset_index(drop=True) if len(df) else df


def void(ctx: Ctx, ref_type: str, ref_id: str, reason: str):
    ctx.store.append(ctx.shop, "voids", [{
        "id": new_id("V"), "ref_type": ref_type, "ref_id": ref_id,
        "by": ctx.staff_name, "reason": reason, "at": stamp()}])
    ctx.log("বাতিল", f"{ref_type} {ref_id}: {reason}")


# --------------------------------------------------------------------------
# day closing
# --------------------------------------------------------------------------
def opening_cash(ctx: Ctx, date: str, shop=None) -> float:
    c = ctx.read("closings", shop)
    c = c[c["date"] < date] if len(c) else c
    if not len(c):
        return 0.0
    last_date = c["date"].max()
    return num(c[c["date"] == last_date].iloc[-1]["left_in_box"])


def received_on(ln: pd.DataFrame, date: str) -> float:
    """Money actually received on `date` for sale lines:
    lines of that day without ⚠ (and not solved later), plus older ⚠ lines
    whose problem was solved on that day."""
    if not len(ln):
        return 0.0
    same = ln[(ln["date"] == date) & (ln["issue"] != YES) & (ln["resolved_on"].isin(["", date]))]
    later = ln[(ln["date"] != date) & (ln["issue"] != YES) & (ln["resolved_on"] == date)]
    return same["line_total"].sum() + later["line_total"].sum()


def day_summary(ctx: Ctx, date: str, shop=None) -> dict:
    shop = shop or ctx.shop
    ln = lines(ctx, shop)
    p, _ = purchases(ctx, shop)
    pay = payments(ctx, shop)
    ex = expenses(ctx, shop)
    dl = ln[ln["date"] == date] if len(ln) else ln
    p, pay, ex = (df[df["date"] == date] if len(df) else df for df in (p, pay, ex))
    pay = pay[pay["method"] != config.OPENING] if len(pay) else pay
    # still unpaid from today's ⚠ items (paid later today = not a new due any more)
    flagged_today = with_cover(ctx, dl[dl["issue"] == YES], shop)["remaining"].clip(lower=0).sum() if len(dl) else 0.0
    solved_today = (ln[(ln["date"] != date) & (ln["issue"] != YES) & (ln["resolved_on"] == date)]["line_total"].sum()
                    if len(ln) else 0.0)
    out = {
        "sales_total": dl["line_total"].sum() if len(dl) else 0.0,
        "items": dl["qty"].sum() if len(dl) else 0,
        "lines": len(dl),
        "received_sales": received_on(ln, date) - solved_today,
        "solved_today": solved_today,
        "due_created": flagged_today,
        "collected": pay[pay["direction"] == "in"]["amount"].sum() if len(pay) else 0.0,
        "paid_out": pay[pay["direction"] == "out"]["amount"].sum() if len(pay) else 0.0,
        "purchase_paid": p["paid"].sum() if len(p) else 0.0,
        "purchases_total": p["total"].sum() if len(p) else 0.0,
        "expenses": ex["amount"].sum() if len(ex) else 0.0,
        "expense_rows": ex,
        "saved": bool(len(dl)) and bool((dl["status"] == SAVED).all()),
        "drafts": int((dl["status"] != SAVED).sum()) if len(dl) else 0,
    }
    out["cash_in"] = out["received_sales"] + out["solved_today"] + out["collected"]
    out["cash_out"] = out["purchase_paid"] + out["paid_out"] + out["expenses"]
    out["opening"] = opening_cash(ctx, date, shop)
    out["expected"] = out["opening"] + out["cash_in"] - out["cash_out"]
    if len(dl):
        g = dl.assign(who=dl["party_name"].replace("", NORMAL)).groupby("who")["line_total"].sum()
        out["by_party"] = g.sort_values(ascending=False).to_dict()
    else:
        out["by_party"] = {}
    return out


def save_closing(ctx: Ctx, date: str, summary: dict, counted: float, left: float, note: str):
    row = {"id": new_id("C"), "date": date, "staff": ctx.staff_name,
           "opening": summary["opening"], "cash_in": summary["cash_in"],
           "cash_out": summary["cash_out"], "expected": summary["expected"],
           "counted": num(counted), "difference": num(counted) - summary["expected"],
           "left_in_box": num(left), "note": note, "created_at": stamp()}
    ctx.store.append(ctx.shop, "closings", [row])
    try:
        refresh_summaries(ctx)
    except Exception:
        pass
    return row


def closing_for(ctx: Ctx, date: str):
    c = ctx.read("closings")
    c = c[c["date"] == date] if len(c) else c
    return c.iloc[-1].to_dict() if len(c) else None


# --------------------------------------------------------------------------
# summaries for the owner (written to ⭐ tabs) and dashboard
# --------------------------------------------------------------------------
def refresh_summaries(ctx: Ctx, shop=None):
    shop = shop or ctx.shop
    t = stock_table(ctx, shop)
    rows = []
    for _, r in t.sort_values(["category", "name"]).iterrows():
        status = "শেষ" if r["stock"] <= 0 else ("কম" if r["stock"] <= r["min_stock"] else "ঠিক আছে")
        rows.append({"name": r["name"], "category": r["category"], "stock": r["stock"],
                     "min_stock": r["min_stock"], "status": status})
    ctx.store.overwrite(shop, "sum_stock", rows)

    rows = []
    for kind, label in (("buyer", "ক্রেতা"), ("supplier", "সাপ্লায়ার")):
        b = balances(ctx, kind, shop)
        for _, r in b[b["balance"].abs() > 0.5].sort_values("balance", ascending=False).iterrows():
            rows.append({"name": r["name"], "kind": label, "balance": r["balance"],
                         "last_activity": r["last_activity"]})
    ln = lines(ctx, shop)
    nf = ln[(ln["issue"] == YES) & (ln["party_id"] == "")] if len(ln) else ln
    if len(nf):
        rows.append({"name": NORMAL + " (পেমেন্ট সমস্যা)", "kind": "ক্রেতা", "balance": nf["line_total"].sum(),
                     "last_activity": nf["date"].max()})
    ctx.store.overwrite(shop, "sum_parties", rows)

    dates = sorted(set(ln["date"]) | set(payments(ctx, shop)["date"]) | set(expenses(ctx, shop)["date"]), reverse=True) if len(ln) else []
    rows = []
    for d in dates[:120]:
        ds = day_summary(ctx, d, shop)
        rows.append({"date": d, "sales": ds["sales_total"], "memos": ds["items"],
                     "received": ds["cash_in"], "due_created": ds["due_created"],
                     "due_collected": ds["collected"] + ds["solved_today"],
                     "purchases": ds["purchases_total"], "expenses": ds["expenses"]})
    ctx.store.overwrite(shop, "sum_daily", rows)


def period_report(ctx: Ctx, shop: str, start: str, end: str) -> dict:
    ln = lines(ctx, shop)
    p, _ = purchases(ctx, shop)
    pay = payments(ctx, shop)
    ex = expenses(ctx, shop)
    f = lambda df: df[(df["date"] >= start) & (df["date"] <= end)] if len(df) else df
    ln, p, pay, ex = map(f, (ln, p, pay, ex))
    pay = pay[pay["method"] != config.OPENING] if len(pay) else pay
    revenue = ln["line_total"].sum() if len(ln) else 0.0
    cost = (ln["qty"] * ln["unit_cost"]).sum() if len(ln) else 0.0
    internal = ln["party_id"] == "P-SHAKIB" if len(ln) else pd.Series(dtype=bool)
    return {
        "sales": revenue, "items": ln["qty"].sum() if len(ln) else 0,
        "internal_sales": ln[internal]["line_total"].sum() if len(ln) else 0.0,
        "normal_sales": ln[ln["party_id"] == ""]["line_total"].sum() if len(ln) else 0.0,
        "party_sales": (ln[(ln["party_id"] != "") & ~internal].groupby("party_name")["line_total"].sum()
                        .sort_values(ascending=False) if len(ln) else pd.Series(dtype=float)),
        "profit": revenue - cost, "revenue": revenue, "cost": cost,
        "expenses": ex["amount"].sum() if len(ex) else 0.0, "purchases": p["total"].sum() if len(p) else 0.0,
        "collected": pay[pay["direction"] == "in"]["amount"].sum() if len(pay) else 0.0,
        "open_issues": with_cover(ctx, ln[ln["issue"] == YES], shop)["remaining"].sum() if len(ln) else 0.0,
        "daily": ln.groupby("date")["line_total"].sum() if len(ln) else pd.Series(dtype=float),
        "top_products": (ln.groupby("product_name").agg(qty=("qty", "sum"), amount=("line_total", "sum"))
                         .sort_values("qty", ascending=False).head(10) if len(ln) else pd.DataFrame()),
    }


def slow_movers(ctx: Ctx, shop: str, days=60) -> pd.DataFrame:
    t = stock_table(ctx, shop)
    if not len(t):
        return t
    ln = lines(ctx, shop)
    since = (now() - timedelta(days=days)).strftime("%Y-%m-%d")
    sold = set(ln[ln["date"] >= since]["product_id"]) if len(ln) else set()
    return t[(t["stock"] > 0) & (~t["id"].isin(sold))]
