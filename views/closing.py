from datetime import date as _date

import streamlit as st

from core import config, services as sv, ui
from core.ui import t, money


def page():
    c = ui.ctx()
    ui.flash_show()
    st.markdown(f"## 🌙 {t('দিন শেষ', 'Day closing')} — {ui.shop_name(c.shop)}")
    d = sv.today()
    if c.is_admin:
        picked = st.date_input(t("তারিখ", "Date"), value=_date.fromisoformat(d), key="cl_date")
        d = picked.isoformat()
    s = sv.day_summary(c, d)
    if s["drafts"]:
        st.warning(t(f"দিনের বিল এখনো সেভ হয়নি ({ui.qty(s['drafts'])}টি পণ্য খসড়ায়)। আগে **দিনের বিল** পাতায় সেভ করুন।",
                     f"The day bill isn't saved yet ({s['drafts']} items in draft). Save it on the **Day bill** page first."))

    m = st.columns(4)
    m[0].metric(t("আজকের বিক্রি", "Sales"), money(s["sales_total"]))
    m[1].metric(t("পণ্য", "Items"), ui.qty(s["items"]))
    m[2].metric(t("⚠ নতুন বাকি", "⚠ New dues"), money(s["due_created"]))
    m[3].metric(t("বাকি আদায়", "Dues collected"), money(s["collected"] + s["solved_today"]))

    left, right = st.columns([3, 2], gap="large")
    with left:
        with st.container(border=True):
            if s["by_party"]:
                st.markdown(f"**{t('কার কাছে কত বিক্রি', 'Sales by customer')}**")
                st.dataframe({t("কাকে", "To"): list(s["by_party"]), t("টাকা", "Amount"): [money(v) for v in s["by_party"].values()]},
                             hide_index=True, width="stretch")
            _cash_box(c, d, s)
    with right:
        with st.container(border=True):
            _expenses(c, d, s)


def _cash_box(c, d, s):
    st.markdown(f"#### 💵 {t('ক্যাশ বাক্সের হিসাব', 'Cash box')}")
    lines = [
        (t("আগের দিন বাক্সে রেখে যাওয়া", "Left in box yesterday"), s["opening"]),
        (t("+ আজকের বিক্রিতে টাকা পাওয়া (⚠ ছাড়া)", "+ Received from today's sales (without ⚠)"), s["received_sales"]),
        (t("+ পুরনো ⚠ মিটে টাকা পাওয়া", "+ Old ⚠ solved today"), s["solved_today"]),
        (t("+ ক্রেতার টাকা জমা", "+ Money received from buyers"), s["collected"]),
        (t("− সাপ্লায়ারকে দেওয়া", "− Paid to suppliers"), s["purchase_paid"] + s["paid_out"]),
        (t("− খরচ", "− Expenses"), s["expenses"]),
    ]
    st.dataframe({t("হিসাব", "Item"): [l[0] for l in lines], t("টাকা", "Amount"): [money(l[1]) for l in lines]},
                 hide_index=True, width="stretch")
    st.markdown(f"<div class='nm-total'>{t('বাক্সে থাকার কথা', 'Should be in box')}: {money(s['expected'])}</div>",
                unsafe_allow_html=True)

    prev = sv.closing_for(c, d)
    if prev:
        diff = prev["difference"]
        cls = "nm-ok" if abs(diff) < 1 else "nm-due"
        st.markdown(f"✅ {t('দিন শেষ করা হয়েছে', 'Day closed')} — {prev['staff']} · {t('গুনে পাওয়া', 'Counted')} "
                    f"{money(prev['counted'])} · <span class='{cls}'>{t('পার্থক্য', 'Difference')} {money(diff)}</span>",
                    unsafe_allow_html=True)
        if not st.toggle(t("আবার দিন শেষ করুন (পুরনোটাও রেকর্ডে থাকবে)", "Close again (the old one stays on record)"), key="cl_again"):
            return

    counted = st.number_input(t("বাক্সে গুনে কত পেলেন?", "How much did you count in the box?"), min_value=0, step=100, key=ui.fkey("cl_", f"counted_{d}"))
    diff = counted - s["expected"]
    if counted:
        if abs(diff) < 1:
            st.success(t("✅ মিলে গেছে!", "✅ It matches!"))
        elif diff < 0:
            st.error(t(f"🔴 কম আছে: {money(-diff)}", f"🔴 Short by {money(-diff)}"))
        else:
            st.warning(t(f"🟡 বেশি আছে: {money(diff)}", f"🟡 Extra {money(diff)}"))
    left = st.number_input(t("কাল সকালের জন্য বাক্সে কত রেখে যাচ্ছেন?", "How much are you leaving in the box for tomorrow?"),
                           min_value=0, step=100, key=ui.fkey("cl_", f"left_{d}"))
    note = st.text_input(t("নোট (ঐচ্ছিক)", "Note (optional)"), key=ui.fkey("cl_", f"note_{d}"),
                         placeholder=t("যেমন: ৫০০০ টাকা মালিককে দেওয়া হয়েছে", "e.g. 5000 handed to owner"))
    if st.button(t("🌙 দিন শেষ সেভ করুন", "🌙 Save day closing"), type="primary", width="stretch", key="cl_save"):
        try:
            sv.save_closing(c, d, s, counted, left, note)
        except Exception:
            ui.save_failed_msg()
            return
        ui.reset_keys("cl_")
        ui.flash("ok", t("✅ দিন শেষ সেভ হয়েছে। ধন্যবাদ!", "✅ Day closing saved. Thank you!"))
        st.rerun()


def _expenses(c, d, s):
    st.markdown(f"#### 🧾 {t('খরচ', 'Expenses')}")
    ex = s["expense_rows"]
    if len(ex):
        st.dataframe({t("খাত", "For"): ex["category"].tolist(), t("টাকা", "Amount"): [money(x) for x in ex["amount"]],
                      t("নোট", "Note"): ex["note"].tolist(), t("কে", "By"): ex["staff"].tolist()},
                     hide_index=True, width="stretch")
        st.markdown(f"**{t('মোট খরচ', 'Total')}: {money(s['expenses'])}**")
    if d != sv.today():
        return
    if "ex_docid" not in st.session_state:
        st.session_state["ex_docid"] = sv.new_id("X")
    other = t("✏️ অন্যান্য / নতুন", "✏️ Other / new")
    used = list(c.read("expenses")["category"]) if len(c.read("expenses")) else []
    cats = list(dict.fromkeys([x for x in config.EXPENSE_CATS if x != "অন্যান্য"] + [x for x in used if x and x != "অন্যান্য"]))
    cat = st.pills(t("কিসের খরচ?", "What for?"), cats + [other], key=ui.fkey("ex_", "cat"))
    if cat == other:
        cat = st.text_input(t("কিসের খরচ? লিখুন (পরের বার বাটন হয়ে থাকবে)", "What was it for? (it becomes a button next time)"),
                            key=ui.fkey("ex_", "newcat"), placeholder=t("যেমন: মিস্ত্রি, পার্সেল…", "e.g. mechanic, parcel…")).strip()
    amt = st.number_input(t("টাকা", "Amount"), min_value=0, step=10, key=ui.fkey("ex_", "amt"))
    note = st.text_input(t("নোট / মন্তব্য", "Note / comment"), key=ui.fkey("ex_", "note"),
                         placeholder=t("বিস্তারিত লিখুন (ঐচ্ছিক)", "Details (optional)"))
    if st.button(t("✅ খরচ সেভ করুন", "✅ Save expense"), key="ex_save", width="stretch"):
        if not cat or amt <= 0:
            st.error(t("খাত বেছে নিন আর টাকা লিখুন।", "Choose what for and enter an amount."))
            return
        try:
            sv.save_expense(c, st.session_state["ex_docid"], cat, amt, note)
        except Exception:
            ui.save_failed_msg()
            return
        ui.reset_keys("ex_")
        ui.flash("ok", t(f"✅ খরচ সেভ হয়েছে: {cat} {money(amt)}", f"✅ Expense saved: {cat} {money(amt)}"))
        st.rerun()
