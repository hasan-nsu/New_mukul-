import pandas as pd
import streamlit as st

from core import services as sv, ui
from core.ui import t, money


def page():
    c = ui.ctx()
    st.markdown("## " + t("⚙️ অ্যাডমিন", "⚙️ Admin") + f" — {ui.shop_name(c.shop)}")
    ui.flash_show()
    tb = st.tabs([t("❌ ভুল এন্ট্রি বাতিল", "❌ Cancel a wrong entry"), t("📜 পরিবর্তনের তালিকা", "📜 Change log"),
                  t("🔑 পাসওয়ার্ড", "🔑 Passwords")])
    with tb[0]:
        _void(c)
    with tb[1]:
        lg = c.read("log")
        if len(lg):
            lg = lg.sort_values("at", ascending=False).head(200)
            st.dataframe({t("সময়", "Time"): lg["at"].tolist(), t("কে", "Who"): lg["user"].tolist(),
                          t("কী", "What"): lg["action"].tolist(), t("বিস্তারিত", "Details"): lg["detail"].tolist()},
                         hide_index=True, width="stretch")
        vd = c.read("voids")
        if len(vd):
            st.markdown(f"**{t('বাতিল করা এন্ট্রি', 'Cancelled entries')}**")
            st.dataframe({t("নং", "No."): vd["ref_id"].tolist(), t("কী", "What"): vd["ref_type"].tolist(),
                          t("কে", "By"): vd["by"].tolist(), t("কারণ", "Reason"): vd["reason"].tolist(),
                          t("সময়", "Time"): vd["at"].tolist()}, hide_index=True, width="stretch")
    with tb[2]:
        st.markdown(t(
            "পাসওয়ার্ড বদলাতে: কম্পিউটারে `python tools/make_password_hash.py` চালান, নতুন পাসওয়ার্ড দিন, "
            "যে লেখাটা আসবে সেটা Streamlit Cloud-এর **Settings → Secrets**-এ ওই ব্যক্তির `password_hash`-এর জায়গায় বসান। "
            "বিস্তারিত SETUP গাইডে আছে।",
            "To change a password: run `python tools/make_password_hash.py` on a computer, type the new password, "
            "and paste the result into Streamlit Cloud **Settings → Secrets** as that person's `password_hash`. "
            "Details are in the SETUP guide."))


def _void(c):
    st.caption(t("পুরনো এন্ট্রি মুছে ফেলা হয় না — 'বাতিল' হিসেবে চিহ্ন দেওয়া হয়, যাতে সব রেকর্ডে থাকে।",
                 "Old entries are never deleted — they are marked 'cancelled' so everything stays on record."))
    st.caption(t("বিক্রির কোনো পণ্য ভুল হলে: দিনের বিল পাতায় তারিখ বদলে সেই পণ্যের ✕ চাপুন বা ঠিক করুন।",
                 "A wrong sale item: open the Day bill, change the date, and fix it or press ✕."))
    types = {"purchase": t("স্টক ইন", "Stock in"),
             "payment": t("টাকা লেনদেন", "Money"), "expense": t("খরচ", "Expense")}
    kind = st.pills(t("কী বাতিল করবেন?", "What to cancel?"), list(types), format_func=types.get, key="vd_kind")
    if not kind:
        return
    bad = sv.voided(c)
    if kind == "purchase":
        df = c.read("purchases")
        lab = lambda r: f"{r['date']} {r['time']} · {r['id']} · {r['party_name'] or '-'} · {r['items_text']} · {money(r['total'])}"
    elif kind == "payment":
        df = c.read("payments")
        lab = lambda r: f"{r['date']} {r['time']} · {r['id']} · {r['party_name']} · {money(r['amount'])} ({r['method']})"
    else:
        df = c.read("expenses")
        lab = lambda r: f"{r['date']} {r['time']} · {r['id']} · {r['category']} · {money(r['amount'])}"
    df = df[~df["id"].isin(bad)] if len(df) else df
    if not len(df):
        st.caption("—")
        return
    df = df.sort_values(["date", "time"], ascending=False).head(150)
    labels = {r["id"]: lab(r) for _, r in df.iterrows()}
    rid = st.selectbox(t("🔍 এন্ট্রি খুঁজুন", "🔍 Find entry"), list(labels), format_func=labels.get,
                       index=None, key=f"vd_pick_{kind}")
    if not rid:
        return
    reason = st.text_input(t("কারণ (জরুরি)", "Reason (required)"), key=f"vd_reason_{rid}")
    sure = st.checkbox(t("হ্যাঁ, এটা বাতিল করতে চাই", "Yes, cancel this entry"), key=f"vd_sure_{rid}")
    if st.button(t("❌ বাতিল করুন", "❌ Cancel entry"), type="primary", disabled=not (sure and reason.strip()),
                 key=f"vd_btn_{rid}"):
        try:
            sv.void(c, types[kind], rid, reason.strip())
        except Exception:
            ui.save_failed_msg()
            return
        ui.flash("ok", t(f"✅ বাতিল হয়েছে: {rid}", f"✅ Cancelled: {rid}"))
        st.rerun()
