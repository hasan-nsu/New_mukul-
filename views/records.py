"""📋 হিসাবের খাতা — owner only. Every sale and every stock-in of a date, to
check and fix. Changes here are the same records everywhere: stock, khatas,
payment issues, closing and dashboard all follow."""
from datetime import date as _date, timedelta

import streamlit as st

from core import config, services as sv, ui
from core.ui import t, money
from views.sales import short_name


def _safe(fn, *a, **k):
    try:
        fn(*a, **k)
    except Exception:
        ui.flash("err", t("❌ সেভ হয়নি — ইন্টারনেট সমস্যা। আবার চেষ্টা করুন।", "❌ Not saved — internet problem. Try again."))


def page():
    c = ui.ctx()
    if not c.is_admin:
        st.error(t("এই পাতা শুধু মালিকের জন্য।", "This page is for the owner only."))
        return
    ui.flash_show()
    views = [t("🧾 বিক্রি", "🧾 Sales"), t("💰 টাকা জমা", "💰 Money in"), t("📦 স্টক ইন", "📦 Stock in")]
    top = st.columns([2.3, 0.4, 1.5, 0.4, 2.1], vertical_alignment="center")
    with top[0]:
        v = st.segmented_control(" ", views, default=views[0], key="rec_view", label_visibility="collapsed") or views[0]
    d = st.session_state.get("rec_date", sv.today())
    if top[1].button("‹", key="rec_prev", width="stretch", help=t("আগের দিন", "Previous day")):
        st.session_state["rec_date"] = (_date.fromisoformat(d) - timedelta(days=1)).isoformat()
        st.rerun()
    picked = top[2].date_input(" ", value=_date.fromisoformat(d), key=f"rec_pick_{d}", label_visibility="collapsed",
                               max_value=_date.fromisoformat(sv.today()))
    if picked.isoformat() != d:
        st.session_state["rec_date"] = picked.isoformat()
        st.rerun()
    if top[3].button("›", key="rec_next", width="stretch", help=t("পরের দিন", "Next day"), disabled=d >= sv.today()):
        st.session_state["rec_date"] = (_date.fromisoformat(d) + timedelta(days=1)).isoformat()
        st.rerun()
    t1, t2 = top[4].columns([1.5, 1], vertical_alignment="center")
    t1.markdown(f"<div style='font-weight:700;font-size:1.1rem'>{ui.date_label(d, with_day=True)}</div>", unsafe_allow_html=True)

    def make_pdf(d=d):
        from core import pdf
        return pdf.day_pdf(c, d)
    t2.download_button(t("📄 PDF ডাউনলোড", "📄 Download PDF"), data=make_pdf, file_name=f"NME-{c.shop}-{d}.pdf",
                       mime="application/pdf", key=f"rec_pdf_{d}", on_click="ignore", width="stretch",
                       help=t("এই তারিখের বিক্রি, বাকি, স্টক ইন ও খরচ — প্রিন্ট বা রেখে দেওয়ার জন্য",
                              "Sales, dues, stock in and expenses of this date — to print or keep"))

    if v == views[0]:
        _sales(c, d)
    elif v == views[1]:
        _money(c, d)
    else:
        _stock(c, d)


# --------------------------------------------------------------------------
# money received on the date (dues paid: old dues, ⚠ items, part payments)
# --------------------------------------------------------------------------
def _remove_money(c, row):
    try:
        if row["source"] == "settle" and row["id"]:
            pays = sv.payments(c)
            lid = pays.loc[pays["id"] == row["id"], "line_id"]
            ln = sv.lines(c)
            hit = ln[ln["id"] == (lid.iloc[0] if len(lid) else "")]
            if len(hit):
                sv.reopen_line(c, hit.iloc[0].to_dict())      # the item becomes ⚠ (unpaid) again
            else:
                sv.void(c, "টাকা জমা", row["id"], "হিসাবের খাতা থেকে বাতিল")
        else:
            sv.void(c, "টাকা জমা", row["id"], "হিসাবের খাতা থেকে বাতিল")
        ui.flash("ok", t(f"🗑️ বাতিল হয়েছে — {row['who']}: {money(row['amount'])}", f"🗑️ Removed — {row['who']}: {money(row['amount'])}"))
    except Exception:
        ui.flash("err", t("❌ সেভ হয়নি — আবার চেষ্টা করুন।", "❌ Not saved — try again."))


def _money(c, d):
    mi = sv.money_in(c, d)
    m = st.columns(3)
    m[0].metric(t("মোট টাকা জমা", "Money received"), money(mi["amount"].sum() if len(mi) else 0))
    m[1].metric(t("কতজন দিল", "From how many"), ui.qty(mi["who"].nunique() if len(mi) else 0))
    m[2].metric(t("পুরনো বাকি থেকে", "For old dues"),
                money(mi[mi["what"] == "পুরনো বাকি / জমা"]["amount"].sum() if len(mi) else 0))
    st.caption(t("এখানে শুধু বাকির টাকা — ক্রেতা পুরনো বাকি দিলে, ⚠ পণ্যের টাকা পেলে, বা আংশিক দিলে। সাথে সাথে টাকা দেওয়া বিক্রি এখানে নেই।",
                 "Only money for dues: old dues, ⚠ items paid, part payments. Sales paid on the spot are not here."))
    left, right = st.columns([2.4, 1], gap="medium")
    with left:
        if not len(mi):
            ui.empty_state("💰", t("এই তারিখে কেউ বাকির টাকা দেয়নি", "No money for dues on this date"))
        for i, r_ in mi.iterrows():
            row = r_.to_dict()
            with st.container(border=True, key=f"mrow_{i}"):
                a, b, cc = st.columns([5, 1.6, 0.7], vertical_alignment="center")
                what = ui.money_what(row) if row["what"] == "পুরনো বাকি / জমা" else f"🧾 {ui.money_what(row)}"
                meta = " · ".join(x for x in (ui.digits(row["time"]), row["staff"],
                                             row["method"] if row["method"] != config.METHODS[0] else "") if x)
                a.markdown(f"<b style='font-size:1.05rem'>{row['who']}</b> <span class='nm-muted'>· {meta}</span><br>"
                           f"<span style='color:#0E4D4A'>{what}</span>"
                           + (f"<br><span class='nm-lnote'>💬 {row['comment']}</span>" if row["comment"] else ""),
                           unsafe_allow_html=True)
                b.markdown(f"<div style='text-align:right;font-weight:700;font-size:1.15rem;color:#14663F'>+ {money(row['amount'])}</div>",
                           unsafe_allow_html=True)
                if row["id"]:
                    cc.button("✕", key=f"rm_mny_{row['id']}", on_click=_remove_money, args=(c, row),
                              help=t("ভুল হলে বাতিল করুন (⚠ পণ্যের টাকা হলে পণ্যটা আবার ⚠ হবে)",
                                     "Remove if wrong (for a ⚠ item, the item becomes ⚠ again)"))
    with right:
        with st.container(border=True):
            st.markdown(f"#### ➕ {t('এই তারিখে টাকা জমা যোগ করুন', 'Add money received on this date')}")
            st.caption(t("ভুলে যাওয়া টাকা জমা এখানে যোগ করুন। পুরনো বাকি থেকে কাটা হবে (সবচেয়ে পুরনো আগে)।",
                         "Add money you forgot to enter. It comes off the oldest dues first."))
            bs = sv.parties(c, "buyer")
            if not len(bs):
                st.info(t("কোনো ক্রেতা নেই।", "No buyers yet."))
                return
            bdf = sv.balances(c, "buyer")
            bal = dict(zip(bdf["id"], bdf["balance"])) if len(bdf) else {}
            ids = list(bs["id"])
            names = dict(zip(bs["id"], bs["name"]))
            pid = st.selectbox(t("কে দিল?", "Who paid?"), ids, key=ui.fkey("mny_", "who"),
                               format_func=lambda i: f"{names[i]}  ·  {t('বাকি', 'due')} {money(bal.get(i, 0))}")
            amt = st.number_input(t("কত টাকা?", "How much?"), min_value=0, step=100, value=None,
                                  key=ui.fkey("mny_", "amt"), placeholder=t("টাকা", "Amount"))
            note = st.text_input(t("💬 নোট (ঐচ্ছিক)", "💬 Note (optional)"), key=ui.fkey("mny_", "note"))
            if st.button(t("💰 টাকা জমা সেভ করুন", "💰 Save money received"), type="primary", width="stretch", key="mny_save"):
                if not amt:
                    st.error(t("টাকার পরিমাণ লিখুন।", "Enter an amount."))
                else:
                    try:
                        sv.save_payment(c, sv.new_id("T"), {"id": pid, "name": names[pid]}, "in", amt,
                                        config.METHODS[0], note, date=d)
                        ui.reset_keys("mny_")
                        ui.flash("ok", t(f"✅ জমা হয়েছে — {names[pid]}: {money(amt)} ({ui.date_label(d)})",
                                         f"✅ Saved — {names[pid]}: {money(amt)} ({ui.date_label(d)})"))
                    except Exception:
                        ui.flash("err", t("❌ সেভ হয়নি — আবার চেষ্টা করুন।", "❌ Not saved — try again."))
                    st.rerun()


# --------------------------------------------------------------------------
# sales of the date
# --------------------------------------------------------------------------
def _sales(c, d):
    lines = sv.with_cover(c, sv.day_lines(c, d))
    lines = lines.assign(who=lines["party_name"].replace("", sv.NORMAL)) if len(lines) else lines
    f1, f2, f3 = st.columns([1.6, 0.9, 1.8], vertical_alignment="center")
    whos = [t("সব ক্রেতা", "All customers")] + (sorted(lines["who"].unique().tolist()) if len(lines) else [])
    who = f1.selectbox("who", whos, key="rec_who_filter", label_visibility="collapsed")
    only_issue = f2.toggle(t("শুধু ⚠", "Only ⚠"), key="rec_only_issue")
    q = f3.text_input("q", key="rec_q", label_visibility="collapsed", placeholder=t("🔍 পণ্য খুঁজুন (তালিকায়)", "🔍 Find a product in the list"))
    shown = lines
    if len(shown):
        if who != whos[0]:
            shown = shown[shown["who"] == who]
        if only_issue:
            shown = shown[shown["issue"] == sv.YES]
        for w in q.lower().split():
            shown = shown[shown["product_name"].str.lower().str.contains(w, regex=False)]
    tot = shown["line_total"].sum() if len(shown) else 0
    due = shown["remaining"].sum() if len(shown) else 0
    m = st.columns(4)
    m[0].metric(t("মোট বিক্রি", "Sales"), money(tot))
    m[1].metric(t("টাকা পাওয়া", "Received"), money(tot - due))
    m[2].metric(t("⚠ বাকি", "⚠ Due"), money(due))
    m[3].metric(t("পণ্য", "Items"), ui.qty(shown["qty"].sum() if len(shown) else 0))

    left, right = st.columns([2.4, 1], gap="medium")
    with left:
        pnotes = sv.line_notes(c)
        with st.container(height=560, border=False):
            if not len(shown):
                ui.empty_state("📭", t("এই তারিখে কোনো বিক্রি নেই", "No sales on this date"))
            for _, r in shown.sort_values("time").iterrows():
                row = r.to_dict()
                ui.line_row(
                    row["id"], row["category"], short_name(row), row["party_name"], row["qty"], row["price"],
                    row["note"], sv.issue_state(row), row["unit_cost"], True,
                    on_qty=lambda v, row=row: _safe(sv.update_line, c, row, qty=v),
                    on_price=lambda v, row=row: _safe(sv.update_line, c, row, price=v),
                    on_note=lambda v, row=row: _safe(sv.update_line, c, row, note=v),
                    on_issue=lambda v, row=row: ui.issue_click(c, row),
                    on_remove=lambda row=row: _safe(sv.delete_line, c, row),
                    sub=f"{ui.digits(row['time'])} · {row['staff']}</span>"
                        + ui.cover_status(row["issue"] == sv.YES, row["covered"], row["line_total"])[0]
                        + "".join(f" <span class='nm-lnote'>💬 {n}</span>" for n in pnotes.get(row["id"], [])) + "<span>")
    with right:
        with st.container(border=True):
            st.markdown(f"**{t('➕ এই তারিখে বিক্রি যোগ করুন', '➕ Add a sale on this date')}**")
            st.caption(t("ভুলে যাওয়া বিক্রি এখানে যোগ করুন।", "Add a sale that was forgotten that day."))
            buyers = sv.top_parties(c, "buyer")
            names = {"__normal__": sv.NORMAL, **{b["id"]: b["name"] for b in buyers}}
            st.selectbox(t("কার কাছে বিক্রি?", "Selling to?"), list(names), format_func=names.get, key="rec_add_who")

            def add(pid):
                p = sv.products(c, active_only=False)
                r = p[p["id"] == pid]
                if not len(r):
                    return
                who_id = st.session_state.get("rec_add_who", "__normal__")
                party = None
                if who_id != "__normal__":
                    df = sv.parties(c, "buyer")
                    pr = df[df["id"] == who_id]
                    party = pr.iloc[0].to_dict() if len(pr) else None
                try:
                    row = sv.add_line(c, r.iloc[0].to_dict(), party, d)
                except Exception:
                    ui.flash("err", t("❌ যোগ হয়নি — আবার চেষ্টা করুন।", "❌ Not added — try again."))
                    return
                st.session_state["_fresh"] = row["id"]
                ui.focus(f"pr_{row['id']}")
            ui.product_search(c, add, key="search")
            st.caption(t("পণ্য বাছলে বাম দিকের তালিকায় যোগ হবে — সেখানে দাম লিখুন।",
                         "The item appears in the list on the left — type its price there."))


# --------------------------------------------------------------------------
# stock in of the date
# --------------------------------------------------------------------------
def _stock(c, d):
    p, items = sv.purchases(c)
    p = p[p["date"] == d] if len(p) else p
    tot = p["total"].sum() if len(p) else 0
    m = st.columns(3)
    m[0].metric(t("মোট কেনা", "Bought"), money(tot))
    m[1].metric(t("দিয়েছি", "Paid"), money(p["paid"].sum() if len(p) else 0))
    m[2].metric(t("পণ্য এসেছে", "Items in"), ui.qty(items[items["purchase_id"].isin(set(p["id"]))]["qty"].sum() if len(p) and len(items) else 0))

    left, right = st.columns([2.4, 1], gap="medium")
    with left:
        with st.container(height=560, border=False):
            if not len(p):
                ui.empty_state("📦", t("এই তারিখে কোনো স্টক ইন নেই", "No stock in on this date"))
            for _, h in p.sort_values("time").iterrows():
                h = h.to_dict()
                its = items[items["purchase_id"] == h["id"]] if len(items) else items
                with st.container(border=True):
                    who = h["party_name"] or t("সাপ্লায়ার ছাড়া", "No supplier")
                    st.markdown(f"<div style='display:flex;gap:12px;align-items:center;flex-wrap:wrap'><b style='font-size:1.05rem'>{who}</b>"
                                f"<span class='nm-muted'>{ui.digits(h['time'])} · {h['staff']}</span>"
                                f"<span style='margin-left:auto'>{t('মোট', 'Total')} <b>{money(h['total'])}</b> · "
                                f"{t('দিয়েছি', 'Paid')} <b class='nm-ok'>{money(h['paid'])}</b></span></div>", unsafe_allow_html=True)
                    hd = st.columns([3, 1, 1.3, 1.3, 2.6, 0.5])
                    for col, lab in zip(hd, [t("পণ্য", "Item"), t("পরিমাণ", "Qty"), t("কেনা দাম", "Cost"), t("মোট", "Total"), t("নোট", "Note"), ""]):
                        col.markdown(f"<span class='nm-muted'>{lab}</span>", unsafe_allow_html=True)
                    for _, it in its.iterrows():
                        it = it.to_dict()
                        cols = st.columns([3, 1, 1.3, 1.3, 2.6, 0.5], vertical_alignment="center")
                        cols[0].markdown(it["product_name"])
                        for key, val in ((f"rq_{it['id']}", it["qty"]), (f"rc_{it['id']}", it["unit_cost"])):
                            if st.session_state.get(f"_src_{key}") != sv.num(val):
                                st.session_state[key] = int(sv.num(val))
                                st.session_state[f"_src_{key}"] = sv.num(val)
                        cols[1].number_input("q", min_value=1, step=1, key=f"rq_{it['id']}", label_visibility="collapsed",
                                             on_change=lambda it=it: _safe(sv.update_purchase_item, c, it, qty=st.session_state[f"rq_{it['id']}"]))
                        cols[2].number_input("c", min_value=0, step=50, key=f"rc_{it['id']}", label_visibility="collapsed",
                                             on_change=lambda it=it: _safe(sv.update_purchase_item, c, it, cost=st.session_state[f"rc_{it['id']}"]))
                        cols[3].markdown(f"**{money(sv.num(it['qty']) * sv.num(it['unit_cost']))}**")
                        cols[4].text_input("n", value=it.get("note", ""), key=f"pi_{it['id']}_note", label_visibility="collapsed",
                                           placeholder=t("যেমন: ২টা রিপেয়ারে", "e.g. 2 sent for repair"),
                                           on_change=lambda it=it: _safe(sv.update_purchase_note, c, it, st.session_state[f"pi_{it['id']}_note"]))
                        cols[5].button("✕", key=f"rm_pi_{it['id']}", help=t("মুছুন", "Delete"),
                                       on_click=lambda it=it: _safe(sv.delete_purchase_item, c, it))
                    if h["party_id"] and sv.num(h["total"]) > 0:
                        pk = f"rp_{h['id']}"
                        if st.session_state.get(f"_src_{pk}") != sv.num(h["paid"]):
                            st.session_state[pk] = int(sv.num(h["paid"]))
                            st.session_state[f"_src_{pk}"] = sv.num(h["paid"])
                        a, b = st.columns([2, 3], vertical_alignment="center")
                        a.markdown(f"**{t('এই বিলে দিয়েছি', 'Paid on this bill')}**")
                        b.number_input("paid", min_value=0, step=500, key=pk, label_visibility="collapsed",
                                       on_change=lambda h=h, pk=pk: _safe(sv.set_purchase_paid, c, h, st.session_state[pk]))
    with right:
        with st.container(border=True):
            st.markdown(f"**{t('➕ এই তারিখে স্টক ইন যোগ করুন', '➕ Add stock in on this date')}**")
            sups = sv.top_parties(c, "supplier")
            names = {"__none__": t("সাপ্লায়ার ছাড়া", "No supplier"), **{s_["id"]: s_["name"] for s_ in sups}}
            sup = st.selectbox(t("কার কাছ থেকে কেনা?", "Bought from?"), list(names), format_func=names.get, key="rs_sup")
            prods = sv.products(c)
            labels = {r["id"]: ui.search_label(r) for _, r in prods.iterrows()}
            pid = st.selectbox(t("পণ্য", "Product"), list(labels), format_func=labels.get, index=None, key=ui.fkey("rs_", "pid"),
                               placeholder=t("লিখুন: walton, ৫৬…", "Type: walton, 56…"))
            q1, q2 = st.columns(2)
            qn = q1.number_input(t("পরিমাণ", "Qty"), min_value=1, step=1, value=1, key=ui.fkey("rs_", "qty"))
            cost = q2.number_input(t("কেনা দাম", "Cost"), min_value=0, step=50, value=None, key=ui.fkey("rs_", "cost"), placeholder=t("দাম", "Cost"))
            paid = 0
            if sup != "__none__":
                paid = st.number_input(t("এখন কত দিলেন?", "Paid now"), min_value=0, step=500, value=0, key=ui.fkey("rs_", "paid"))
            note = st.text_input(t("নোট", "Note"), key=ui.fkey("rs_", "note"), placeholder=t("যেমন: ২টা রিপেয়ারে", "e.g. 2 sent for repair"))
            if st.button(t("✅ যোগ করুন", "✅ Add"), type="primary", width="stretch", key="rs_save"):
                if not pid or not cost:
                    st.error(t("পণ্য আর কেনা দাম দিন।", "Choose a product and enter the cost."))
                else:
                    r = prods[prods["id"] == pid].iloc[0]
                    party = None
                    if sup != "__none__":
                        df = sv.parties(c, "supplier")
                        pr = df[df["id"] == sup]
                        party = pr.iloc[0].to_dict() if len(pr) else None
                    total = qn * cost
                    try:
                        sv.save_purchase(c, sv.new_id("K"), [{"id": pid, "name": r["name"], "qty": qn, "price": cost, "note": note}],
                                         party, paid if party else total, config.METHODS[0], "", date=d)
                    except Exception:
                        ui.save_failed_msg()
                        return
                    ui.reset_keys("rs_")
                    ui.flash("ok", t(f"✅ যোগ হয়েছে — {r['name']} × {ui.qty(qn)}", f"✅ Added — {r['name']} × {qn}"))
                    st.rerun()
