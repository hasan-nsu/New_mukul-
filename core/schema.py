"""Sheet (tab) definitions.

Every tab has an internal key used by the code and a Bangla header that is
written in row 1 of the Google Sheet. Columns are matched by header text, so
the owner can reorder columns in the sheet without breaking the app.
"""

# tab_key: (sheet tab title, [(column_key, bangla_header), ...])
TABS = {
    "products": ("পণ্য", [
        ("id", "আইডি"),
        ("category", "ধরন"),
        ("brand", "ব্র্যান্ড"),
        ("size", "সাইজ"),
        ("model", "মডেল"),
        ("name", "পণ্যের নাম"),
        ("sell_price", "বিক্রয় মূল্য"),
        ("buy_price", "ক্রয় মূল্য"),
        ("min_stock", "সর্বনিম্ন স্টক"),
        ("active", "চালু"),
        ("created_by", "যোগ করেছেন"),
        ("created_at", "যোগের সময়"),
    ]),
    # One row per sold item. The day's bill is these rows; they are saved
    # automatically as staff work, and locked when the day bill is saved.
    "lines": ("বিক্রি", [
        ("id", "আইডি"),
        ("date", "তারিখ"),
        ("time", "সময়"),
        ("staff", "কে লিখেছে"),
        ("party_id", "ক্রেতা আইডি"),
        ("party_name", "ক্রেতা"),
        ("product_id", "পণ্য আইডি"),
        ("product_name", "পণ্যের নাম"),
        ("category", "ধরন"),
        ("qty", "পরিমাণ"),
        ("price", "দাম"),
        ("line_total", "মোট"),
        ("unit_cost", "ক্রয় মূল্য"),
        ("issue", "পেমেন্ট সমস্যা"),      # হ্যাঁ = not paid / problem (counts as due)
        ("resolved_on", "সমস্যা মেটার তারিখ"),
        ("note", "নোট"),
        ("status", "অবস্থা"),             # খসড়া (draft) / সেভ (saved)
        ("deleted", "মুছে ফেলা"),
        ("updated_by", "শেষ পরিবর্তন"),
        ("updated_at", "পরিবর্তনের সময়"),
    ]),
    "purchases": ("স্টক ইন", [
        ("id", "ক্রয় নং"),
        ("date", "তারিখ"),
        ("time", "সময়"),
        ("staff", "কে লিখেছে"),
        ("party_id", "সাপ্লায়ার আইডি"),
        ("party_name", "সাপ্লায়ার"),
        ("items_text", "পণ্য"),
        ("total", "মোট"),
        ("paid", "পরিশোধ"),
        ("due", "বাকি"),
        ("method", "মাধ্যম"),
        ("note", "নোট"),
    ]),
    "purchase_items": ("স্টক ইনের পণ্য", [
        ("id", "আইডি"),
        ("purchase_id", "ক্রয় নং"),
        ("date", "তারিখ"),
        ("product_id", "পণ্য আইডি"),
        ("product_name", "পণ্যের নাম"),
        ("qty", "পরিমাণ"),
        ("unit_cost", "ক্রয় মূল্য"),
        ("line_total", "মোট"),
        ("note", "নোট"),
        ("deleted", "মুছে ফেলা"),
    ]),
    "payments": ("টাকা লেনদেন", [
        ("id", "লেনদেন নং"),
        ("date", "তারিখ"),
        ("time", "সময়"),
        ("staff", "কে লিখেছে"),
        ("party_id", "আইডি"),
        ("party_name", "নাম"),
        ("direction", "দিক"),          # in = we received, out = we paid
        ("amount", "টাকা"),
        ("method", "মাধ্যম"),
        ("note", "নোট"),
        ("line_id", "কোন পণ্যের জন্য"),  # money for one ⚠ item (empty = lump sum)
        ("source", "ধরন"),              # settle = ⚠ বন্ধ করে বাকি শোধ, part = আংশিক জমা
    ]),
    "parties": ("ক্রেতা ও সাপ্লায়ার", [
        ("id", "আইডি"),
        ("name", "নাম"),
        ("kind", "ধরন"),              # buyer / supplier
        ("phone", "ফোন"),
        ("created_by", "যোগ করেছেন"),
        ("created_at", "যোগের সময়"),
    ]),
    "expenses": ("খরচ", [
        ("id", "খরচ নং"),
        ("date", "তারিখ"),
        ("time", "সময়"),
        ("staff", "কে লিখেছে"),
        ("category", "খাত"),
        ("amount", "টাকা"),
        ("note", "নোট"),
    ]),
    "closings": ("দিন শেষ", [
        ("id", "আইডি"),
        ("date", "তারিখ"),
        ("staff", "কে লিখেছে"),
        ("opening", "শুরুর ক্যাশ"),
        ("cash_in", "ক্যাশ এসেছে"),
        ("cash_out", "ক্যাশ গেছে"),
        ("expected", "থাকার কথা"),
        ("counted", "গুনে পাওয়া"),
        ("difference", "পার্থক্য"),
        ("left_in_box", "বাক্সে রাখা"),
        ("note", "নোট"),
        ("created_at", "সেভের সময়"),
    ]),
    "voids": ("বাতিল", [
        ("id", "আইডি"),
        ("ref_type", "কী বাতিল"),
        ("ref_id", "নং"),
        ("by", "কে বাতিল করেছে"),
        ("reason", "কারণ"),
        ("at", "সময়"),
    ]),
    "log": ("পরিবর্তন", [
        ("at", "সময়"),
        ("user", "কে"),
        ("action", "কী করেছে"),
        ("detail", "বিস্তারিত"),
    ]),
    # Summary tabs: rewritten by the app, for the owner to read.
    "sum_stock": ("⭐ বর্তমান স্টক", [
        ("name", "পণ্যের নাম"),
        ("category", "ধরন"),
        ("stock", "স্টক"),
        ("min_stock", "সর্বনিম্ন স্টক"),
        ("status", "অবস্থা"),
    ]),
    "sum_parties": ("⭐ বাকির হিসাব", [
        ("name", "নাম"),
        ("kind", "ধরন"),
        ("balance", "বাকি"),
        ("last_activity", "শেষ লেনদেন"),
    ]),
    "sum_daily": ("⭐ দৈনিক হিসাব", [
        ("date", "তারিখ"),
        ("sales", "বিক্রি"),
        ("memos", "পণ্য"),
        ("received", "টাকা পাওয়া"),
        ("due_created", "নতুন বাকি"),
        ("due_collected", "বাকি আদায়"),
        ("purchases", "মাল কেনা"),
        ("expenses", "খরচ"),
    ]),
}

# Tabs every shop sheet has. Products live only in the "products shop" sheet.
SHOP_TABS = [k for k in TABS if k != "products"]
SUMMARY_TABS = ["sum_stock", "sum_parties", "sum_daily"]

NUMERIC_COLS = {
    "sell_price", "buy_price", "min_stock", "total", "paid", "due", "qty",
    "price", "line_total", "unit_cost", "amount", "opening", "cash_in",
    "cash_out", "expected", "counted", "difference", "left_in_box",
}


def columns(tab_key):
    return [c for c, _ in TABS[tab_key][1]]


def headers(tab_key):
    return [h for _, h in TABS[tab_key][1]]


def title(tab_key):
    return TABS[tab_key][0]
