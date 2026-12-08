"""Buyer and supplier pages. Both look and work the same way."""
import streamlit as st

from core import config, services as sv, ui
from core.ui import t, money


def buyers_page():
    _page("buyer")


def suppliers_page():
    from views import stock
    stock.page()


def _safe(fn, *a, **k):
    try:
        fn(*a, **k)
    except Exception:
        ui.flash("err", t("❌ সেভ হয়নি — ইন্টারনেট সমস্যা। আবার চেষ্টা করুন।", "❌ Not saved — internet problem. Try again."))


def _page(kind: str):
    c = ui.ctx()
    ui.flash_show()
    sel_key = f"sel_{kind}"
    bal = sv.balances(c, kind)
    if len(bal):
        order = {p["id"]: i for i, p in enumerate(sv.top_parties(c, kind))}
        bal = bal.assign(_o=sv.nmap(bal["id"], order, 999)).sort_values("_o")
    left, right = st.columns([1, 2.6], gap="medium")

    with left:
        with st.container(border=True):
            st.markdown("#### " + (t("ক্রেতা", "Buyers") if kind == "buyer" else t("সাপ্লায়ার", "Suppliers")))
            names = {r["id"]: r["name"] + (f"  ·  {money(r['balance'])}" if r["balance"] > 0.5 else "") for _, r in bal.iterrows()} if len(bal) else {}

            def picked():
                v = st.session_state.get(f"{kind}_search")
                if v:
                    st.session_state[sel_key] = v
                    st.session_state[f"{kind}_search"] = None
            st.selectbox(t("নাম খুঁজুন", "Find a name"), list(names), format_func=names.get, index=None,
                         key=f"{kind}_search", on_change=picked, label_visibility="collapsed",
                         placeholder=t("🔍 নাম খুঁজুন…", "🔍 Find a name…"))
            tot = bal["balance"].clip(lower=0).sum() if len(bal) else 0
            st.markdown(f"<div style='display:flex;justify-content:space-between' class='nm-muted'><span>"
                        f"{t('মোট পাওনা', 'Total owed to us') if kind == 'buyer' else t('মোট দেনা', 'Total we owe')}</span>"
                        f"<span class='nm-due'>{money(tot)}</span></div>", unsafe_allow_html=True)
            with st.container(height=520, border=False):
                for _, r in bal.iterrows():
                    due = (t("বাকি নেই", "No due") if abs(r["balance"]) < 0.5 else
                           (money(r["balance"]) if r["balance"] > 0 else t("অগ্রিম ", "Advance ") + money(-r["balance"])))
                    if st.button(f"**{r['name']}**  \n{due}", key=f"who_{kind}_{r['id']}", width="stretch",
                                 type="primary" if st.session_state.get(sel_key) == r["id"] else "secondary"):
                        st.session_state[sel_key] = r["id"]
                        st.rerun()
            if st.button(t("+ নতুন ", "+ New ") + (t("ক্রেতা", "buyer") if kind == "buyer" else t("সাপ্লায়ার", "supplier")),
                         key=f"new_{kind}", width="stretch"):
                _new_party(kind)

    with right:
        sel = st.session_state.get(sel_key)
        row = bal[bal["id"] == sel] if (sel and len(bal)) else bal.iloc[0:0] if len(bal) else bal
        if not sel or not len(row):
            with st.container(border=True):
                ui.empty_state("👈", t("বাম দিক থেকে একটি নাম চাপুন", "Tap a name on the left"))
            return
        _detail(c, kind, row.iloc[0].to_dict())


@st.dialog("নতুন নাম")
def _new_party(kind):
    c = ui.ctx()
    nm = st.text_input(t("নাম", "Name"), key="np_name")
    ph = st.text_input(t("ফোন (ঐচ্ছিক)", "Phone (optional)"), key="np_phone")
    if st.button(t("✅ যোগ করুন", "✅ Add"), type="primary", width="stretch"):
        if not nm.strip():
            st.error(t("নাম লিখুন", "Enter a name"))
            return
        try:
            row = sv.find_or_add_party(c, nm, kind, ph.strip())
        except Exception:
            ui.save_failed_msg()
            return
        st.session_state[f"sel_{kind}"] = row["id"]
        st.rerun()


def _detail(c, kind, party):
    b = party["balance"]
    with st.container(border=True):
        a1, a2 = st.columns([2, 1.2], vertical_alignment="center")
        a1.markdown(f"## {party['name']}" + (f"\n<span class='nm-muted'>📞 {party['phone']}</span>" if party.get("phone") else ""),
                    unsafe_allow_html=True)
        label = t("বর্তমান বাকি (আমরা পাবো)", "Balance (they owe us)") if kind == "buyer" else t("বর্তমান বাকি (আমরা দেবো)", "Balance (we owe)")
        val = money(b) if b >= 0 else t("অগ্রিম ", "Advance ") + money(-b)
        a2.markdown(f"<div style='text-align:right' class='nm-muted'>{label}</div>"
                    f"<div style='text-align:right;font-size:2rem;font-weight:700;color:{'#B3261E' if b > 0.5 else '#14663F'}'>{val}</div>",
                    unsafe_allow_html=True)
        if kind == "buyer":
            opts = [t("📒 খাতা", "📒 Account"), t("💰 টাকা জমা নিন", "💰 Receive money")]
        else:
            opts = [t("📒 খাতা", "📒 Account"), t("💰 টাকা দিন", "💰 Pay money")]
        if c.is_admin:
            opts.append(t("📝 পুরনো বাকি", "📝 Old balance"))
        m1, m2 = st.columns([3, 1.2], vertical_alignment="center")
        mode = m1.segmented_control(" ", opts, default=opts[0], key=f"mode_{kind}", label_visibility="collapsed") or opts[0]
        if kind == "supplier" and m2.button(t("📦 মাল কিনুন", "📦 Buy goods"), type="primary", width="stretch", key="buy_goods"):
            st.session_state["_sup_next"] = party["id"]
            pages = st.session_state.get("_pages", {})
            if "suppliers" in pages:
                st.switch_page(pages["suppliers"])
        if kind == "buyer" and m2.button(t("🧾 মাল দিন", "🧾 Give goods"), type="primary", width="stretch", key="give_goods"):
            st.session_state["_who_next"] = party["id"]
            pages = st.session_state.get("_pages", {})
            if "sales" in pages:
                st.switch_page(pages["sales"])

    if mode == opts[1]:
        with st.container(border=True):
            ui.money_form(c, f"pm_{kind}_{party['id']}", party, "in" if kind == "buyer" else "out")
        return
    if c.is_admin and mode == opts[-1]:
        with st.container(border=True):
            _opening(c, kind, party)
        return
    _ledger(c, kind, party)


def _opening(c, kind, party):
    st.caption(t("খাতা থেকে পুরনো বাকি একবার এখানে তুলুন। স্টক বা আজকের ক্যাশে প্রভাব পড়বে না।",
                 "Carry over an old balance from the paper khata once. It doesn't change stock or today's cash."))
    key = f"po_{kind}_{party['id']}"
    if f"{key}_docid" not in st.session_state:
        st.session_state[f"{key}_docid"] = sv.new_id("T")
    amt = st.number_input(t("পুরনো বাকির পরিমাণ", "Old balance amount"), min_value=0, step=500, key=ui.fkey(key, "_amt"))
    note = st.text_input(t("নোট", "Note"), value=t("খাতা থেকে", "From paper khata"), key=ui.fkey(key, "_note"))
    if st.button(t("✅ পুরনো বাকি সেভ করুন", "✅ Save old balance"), type="primary", key=f"{key}_save", width="stretch"):
        if amt <= 0:
            st.error(t("টাকার পরিমাণ লিখুন।", "Enter an amount."))
            return
        try:
            sv.save_payment(c, st.session_state[f"{key}_docid"], party,
                            "out" if kind == "buyer" else "in", amt, config.OPENING, note)
            c.log("পুরনো বাকি", f"{party['name']}: {amt}")
        except Exception:
            ui.save_failed_msg()
            return
        ui.reset_keys(key)
        ui.flash("ok", t(f"✅ পুরনো বাকি যোগ হয়েছে: {party['name']} {money(amt)}", f"✅ Old balance added: {party['name']} {money(amt)}"))
        st.rerun()


def _ledger(c, kind, party):
    days = sv.ledger_days(c, party["id"], kind)
    with st.container(height=560, border=False):
        if not days:
            ui.empty_state("📒", t("এখনো কোনো লেনদেন নেই", "No transactions yet"))
        for d in days:
            bal = d["balance"]
            bal_txt = money(bal) if bal >= 0 else t("অগ্রিম ", "Advance ") + money(-bal)
            st.markdown(f"<div style='display:flex;align-items:center;gap:10px;margin-top:6px'><b style='font-size:1.05rem'>"
                        f"{ui.date_label(d['date'], with_day=True)}</b><span style='flex:1;height:1px;background:#D9E6E1'></span>"
                        f"<span class='nm-muted'>{t('দিনের শেষে বাকি', 'Balance after the day')}: <b style='color:#13201F'>{bal_txt}</b></span></div>",
                        unsafe_allow_html=True)
            if d["goods"]:
                g = d["goods"]
                tot = sum(x["line_total"] for x in g)
                unpaid = sum(x["line_total"] - x.get("covered", 0) for x in g if x.get("issue") == sv.YES)
                n_items = sum(sv.num(x["qty"]) for x in g)
                if kind == "buyer":
                    title = (t(f"🧾 {ui.qty(n_items)}টি পণ্য নিয়েছে · {money(tot)}", f"🧾 Took {ui.qty(n_items)} items · {money(tot)}")
                             + (t(f"  ·  ⚠ বাকি {money(unpaid)}", f"  ·  ⚠ due {money(unpaid)}") if unpaid else t("  ·  ✓ পুরো টাকা দিয়েছে", "  ·  ✓ fully paid")))
                else:
                    title = t(f"📦 {ui.qty(n_items)}টি পণ্য কিনেছি · {money(tot)}", f"📦 Bought {ui.qty(n_items)} items · {money(tot)}")
                with st.expander(title, expanded=False):
                    pnotes = sv.line_notes(c) if kind == "buyer" else {}
                    for x in g:
                        cols = st.columns([5.4, 1.5, 1.0] if kind == "buyer" else [5.4, 1.5], vertical_alignment="center")
                        status, fully = ui.cover_status(x.get("issue") == sv.YES, x.get("covered", 0), x["line_total"])
                        style = "color:#8A4B00;font-weight:600" if x.get("issue") == sv.YES and not fully else ""
                        note = f"<br><span class='nm-muted'>{x['note']}</span>" if x.get("note") else ""
                        cols[0].markdown(f"<span style='{style}'>{ui.qty(x['qty'])} × {x['product_name']}</span>{status}{note}"
                                         + ui.pay_notes_html(x.get("id", ""), pnotes), unsafe_allow_html=True)
                        cols[1].markdown(f"<div style='text-align:right;font-weight:600'>{money(x['line_total'])}</div>"
                                         + ui.unit_price_note(x['qty'], x['price']), unsafe_allow_html=True)
                        if kind == "buyer":
                            state = sv.issue_state({**x, "remaining": x["line_total"] - x.get("covered", 0)})
                            label = {"open": t("⚠ বাকি", "⚠ Due"), "none": t("✓ দিয়েছে", "✓ Paid"), "solved": t("✓ শোধ", "✓ Paid")}[state]
                            cols[2].button(label, key=f"liss_{ {'open': 'on', 'none': 'off', 'solved': 'ok'}[state] }_{x['id']}", width="stretch",
                                           on_click=lambda x=x: ui.issue_click(c, {**x, "remaining": x["line_total"] - x.get("covered", 0)}))
                    if kind == "buyer":
                        st.caption(t("টাকা জমা নিলে সেটা আগে পুরনো বাকি থেকে, তারপর সবচেয়ে পুরনো ⚠ পণ্য থেকে শোধ হয়।",
                                     "Money received pays the oldest dues first: old balance, then the oldest ⚠ items."))
            for m in d["money"]:
                if m["kind"] == "opening":
                    txt = t(f"📝 পুরনো বাকি (খাতা থেকে) · {money(m['amount'])}", f"📝 Old balance (khata) · {money(m['amount'])}")
                elif m["kind"] == "paid_at_purchase":
                    txt = t(f"💵 কেনার সময় দিয়েছি · {money(m['amount'])}", f"💵 Paid at purchase · {money(m['amount'])}")
                elif kind == "buyer":
                    txt = t(f"💰 টাকা জমা দিয়েছে · {money(m['amount'])}", f"💰 Paid us · {money(m['amount'])}")
                else:
                    txt = t(f"💰 টাকা দিয়েছি · {money(m['amount'])}", f"💰 We paid · {money(m['amount'])}")
                note = f" — <span class='nm-muted'>{m['note']}</span>" if m.get("note") else ""
                st.markdown(f"<div style='background:#fff;border:1px solid #E1ECE8;border-radius:12px;padding:10px 14px;margin:4px 0'>"
                            f"{txt}{note}</div>", unsafe_allow_html=True)


# --------------------------------------------------------------------------
# new stock in: same layout as the day bill
# --------------------------------------------------------------------------
@st.dialog("নতুন সাপ্লায়ার")
def _new_supplier():
    c = ui.ctx()
    nm = st.text_input(t("নাম", "Name"), key="ns_name")
    ph = st.text_input(t("ফোন (ঐচ্ছিক)", "Phone (optional)"), key="ns_phone")
    if st.button(t("✅ যোগ করুন", "✅ Add"), type="primary", width="stretch"):
        if not nm.strip():
            st.error(t("নাম লিখুন", "Enter a name"))
            return
        try:
            row = sv.find_or_add_party(c, nm, "supplier", ph.strip())
        except Exception:
            ui.save_failed_msg()
            return
        st.session_state["_sup_next"] = row["id"]
        st.rerun()


def _stock_in(c):
    ui.flash_show()
    cart = st.session_state.setdefault("si_cart", [])

    def add(pid):
        p = sv.products(c, active_only=False)
        r = p[p["id"] == pid]
        if not len(r):
            return
        r = r.iloc[0]
        uid = sv.new_id("C").replace("-", "")
        ps = sv.price_stats(c)
        last = ps["last_cost"].get(pid, 0) if len(ps) else 0
        avg = ps["avg_cost"].get(pid, 0) if len(ps) else 0
        cart.append({"uid": uid, "id": pid, "name": r["name"], "cat": r["category"], "qty": 1, "price": "",
                     "last": last, "avg": avg})
        st.session_state["_fresh"] = uid
        ui.focus(f"pr_{uid}")

    if "_sup_next" in st.session_state:
        st.session_state["si_sup"] = st.session_state.pop("_sup_next")
    sups = sv.top_parties(c, "supplier")
    bal = sv.balances(c, "supplier")
    due = dict(zip(bal["id"], bal["balance"])) if len(bal) else {}
    names = {"__none__": t("সাপ্লায়ার ছাড়া (শুধু স্টক বাড়ান)", "No supplier (just add stock)")}
    for b in sups:
        names[b["id"]] = b["name"] + (f"   ·  {t('আমাদের বাকি', 'we owe')} {money(due[b['id']])}" if due.get(b["id"], 0) > 0.5 else "")
    if st.session_state.get("si_sup") not in names:
        st.session_state["si_sup"] = "__none__"

    left, right = st.columns([1.0, 2.2], gap="medium")
    with left:
        with st.container(border=True):
            ui.product_search(c, add, key="search")
            ui.product_buttons(c, add, key="pbuy", height=600)
    with right:
        with st.container(border=True):
            from datetime import date as _date
            hh1, hh2 = st.columns([2, 1.3], vertical_alignment="center")
            hh1.markdown(f"### {t('নতুন স্টক', 'New stock')}")
            sdate = hh2.date_input(t("তারিখ", "Date"), value=_date.fromisoformat(sv.today()), key=ui.fkey("si_", "date"),
                                   max_value=_date.fromisoformat(sv.today()), label_visibility="collapsed").isoformat()
            if sdate != sv.today():
                st.warning(t(f"⚠ এই স্টক {ui.date_label(sdate, with_day=True)} তারিখে সেভ হবে (আগের দিনের)।",
                             f"⚠ This stock will be saved for {ui.date_label(sdate, with_day=True)} (an earlier day)."))
            w1, w2, w3 = st.columns([1.2, 2.6, 0.9], vertical_alignment="center")
            w1.markdown(f"**{t('কার কাছ থেকে কেনা?', 'Bought from?')}**")
            w2.selectbox("sup", list(names), format_func=names.get, key="si_sup", label_visibility="collapsed")
            if w3.button(t("+ নতুন", "+ New"), key="new_sup_btn", width="stretch"):
                _new_supplier()
            sup_id = st.session_state.get("si_sup")
            party = None
            if sup_id and sup_id != "__none__":
                df = sv.parties(c, "supplier")
                r = df[df["id"] == sup_id]
                party = r.iloc[0].to_dict() if len(r) else None

            with st.container(height=470, border=False):
                if not cart:
                    st.markdown(f"<div style='text-align:center;padding:60px 0' class='nm-muted'>"
                                f"{t('বাম দিক থেকে যে মাল এসেছে সেটা চাপুন বা খুঁজুন।<br>কেনা দাম লিখে Enter চাপুন।', 'Tap or search the products that arrived.<br>Type the cost and press Enter.')}</div>",
                                unsafe_allow_html=True)
                for it in list(cart):
                    def setq(v, it=it):
                        it["qty"] = v

                    def setp(v, it=it):
                        it["price"] = v

                    def setn(v, it=it):
                        it["note"] = v

                    def rm(it=it):
                        cart.remove(it)
                    name = it["name"][len(it["cat"]):].strip() if it["cat"] and it["name"].startswith(it["cat"]) else it["name"]
                    ui.line_row(it["uid"], it["cat"], name, "", it["qty"], it["price"], it.get("note", ""), False, 0, True,
                                on_qty=setq, on_price=setp, on_note=setn, on_issue=lambda v: None,
                                on_remove=rm, show_issue=False, price_label=t("কেনা দাম", "Cost"), check_low=False)
                    if it.get("last"):
                        st.caption(t(f"সর্বশেষ কেনা দাম: {money(it['last'])} · গড় কেনা দাম: {money(it['avg'])}",
                                     f"Latest cost: {money(it['last'])} · Average cost: {money(it['avg'])}"))
            total = sum(sv.num(i["qty"]) * sv.num(i["price"]) for i in cart)
            n_items = sum(sv.num(i["qty"]) for i in cart)
            f1, f2, f3 = st.columns([1.3, 1.1, 1.6], vertical_alignment="bottom")
            f1.markdown(f"<div class='nm-muted'>{t('মোট', 'Total')} ({ui.qty(n_items)}{t('টি পণ্য', ' items')})</div>"
                        f"<div class='nm-total'>{money(total)}</div>", unsafe_allow_html=True)
            paid = 0
            if party:
                paid = f2.number_input(t("এখন কত দিলেন?", "Paid now"), min_value=0, step=500, value=0, key=ui.fkey("si_", "paid"))
            note = f3.text_input(t("নোট (ঐচ্ছিক)", "Note (optional)"), key=ui.fkey("si_", "note"))
            if party and total - paid > 0:
                st.markdown(f"<div class='nm-due'>{party['name']}-{t('কে বাকি থাকবে', ' will be owed')}: {money(total - paid)}</div>",
                            unsafe_allow_html=True)
            if st.button(t("✅ স্টক সেভ করুন (স্টক বাড়বে)", "✅ Save stock (adds to stock)"), type="primary", width="stretch", key="si_save"):
                if not cart:
                    st.error(t("কোনো পণ্য নেই।", "No items."))
                elif any(sv.num(i["price"]) <= 0 for i in cart):
                    st.error(t("সব পণ্যের কেনা দাম লিখুন।", "Enter the cost of every item."))
                else:
                    try:
                        sv.save_purchase(c, st.session_state.setdefault("si_docid", sv.new_id("K")),
                                         [{"id": i["id"], "name": i["name"], "qty": i["qty"], "price": i["price"], "note": i.get("note", "")} for i in cart],
                                         party, paid if party else total, config.METHODS[0], note, date=sdate)
                    except Exception:
                        ui.save_failed_msg()
                        return
                    for k in ("si_cart", "si_docid"):
                        st.session_state.pop(k, None)
                    st.session_state["_round_si_"] = st.session_state.get("_round_si_", 0) + 1   # fresh paid/note/date boxes
                    ui.flash("ok", t(f"✅ স্টক সেভ হয়েছে — {ui.qty(n_items)}টি পণ্য · {money(total)}",
                                     f"✅ Stock saved — {int(n_items)} items · {money(total)}"))
                    st.rerun()
