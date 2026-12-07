"""স্টক ইন — new stock (like the day bill, stock goes up) and the stock khata
(every stock-in entry by supplier and date: total, paid, still to pay)."""
import streamlit as st

from core import config, services as sv, ui
from core.ui import t, money
from views import parties


def page():
    c = ui.ctx()
    if "_stock_view_next" in st.session_state:
        st.session_state["stock_view"] = st.session_state.pop("_stock_view_next")
    views = [t("📦 নতুন স্টক", "📦 New stock"), t("📒 স্টকের খাতা", "📒 Stock khata")]
    v = st.segmented_control(" ", views, default=views[0], key="stock_view", label_visibility="collapsed") or views[0]
    if v == views[0]:
        parties._stock_in(c)
    else:
        _khata(c)


def _safe(fn, *a, **k):
    try:
        fn(*a, **k)
    except Exception:
        ui.flash("err", t("❌ সেভ হয়নি — ইন্টারনেট সমস্যা। আবার চেষ্টা করুন।", "❌ Not saved — internet problem. Try again."))


def _khata(c):
    ui.flash_show()
    bal = sv.balances(c, "supplier")
    if len(bal):
        order = {p["id"]: i for i, p in enumerate(sv.top_parties(c, "supplier"))}
        bal = bal.assign(_o=bal["id"].map(order).fillna(999)).sort_values("_o")
    sel = st.session_state.get("stk_sel", "__all__")
    left, right = st.columns([1, 2.6], gap="medium")

    with left:
        with st.container(border=True):
            st.markdown("#### " + t("সাপ্লায়ার", "Suppliers"))
            names = {r["id"]: r["name"] + (f"  ·  {money(r['balance'])}" if r["balance"] > 0.5 else "") for _, r in bal.iterrows()} if len(bal) else {}

            def picked():
                v = st.session_state.get("stk_search")
                if v:
                    st.session_state["stk_sel"] = v
                    st.session_state["stk_search"] = None
            st.selectbox("find", list(names), format_func=names.get, index=None, key="stk_search", on_change=picked,
                         label_visibility="collapsed", placeholder=t("🔍 নাম খুঁজুন…", "🔍 Find a name…"))
            tot = bal["balance"].clip(lower=0).sum() if len(bal) else 0
            st.markdown(f"<div style='display:flex;justify-content:space-between' class='nm-muted'><span>{t('মোট দেনা', 'Total we owe')}</span>"
                        f"<span class='nm-due'>{money(tot)}</span></div>", unsafe_allow_html=True)
            with st.container(height=500, border=False):
                if st.button(f"**{t('সব স্টক ইন', 'All stock in')}**", key="who_stk___all__", width="stretch",
                             type="primary" if sel == "__all__" else "secondary"):
                    st.session_state["stk_sel"] = "__all__"
                    st.rerun()
                for _, r in bal.iterrows():
                    due = (t("বাকি নেই", "Nothing owed") if abs(r["balance"]) < 0.5 else
                           (money(r["balance"]) if r["balance"] > 0 else t("অগ্রিম ", "Advance ") + money(-r["balance"])))
                    if st.button(f"**{r['name']}**  \n{due}", key=f"who_stk_{r['id']}", width="stretch",
                                 type="primary" if sel == r["id"] else "secondary"):
                        st.session_state["stk_sel"] = r["id"]
                        st.rerun()
                if st.button(f"**{t('সাপ্লায়ার ছাড়া', 'No supplier')}**  \n{t('শুধু স্টক বাড়ানো', 'stock only')}", key="who_stk___none__",
                             width="stretch", type="primary" if sel == "__none__" else "secondary"):
                    st.session_state["stk_sel"] = "__none__"
                    st.rerun()
            if st.button(t("+ নতুন সাপ্লায়ার", "+ New supplier"), key="stk_new_sup", width="stretch"):
                parties._new_supplier()
            if "_sup_next" in st.session_state and st.session_state.get("stock_view") == t("📒 স্টকের খাতা", "📒 Stock khata"):
                st.session_state["stk_sel"] = st.session_state.pop("_sup_next")
                st.rerun()

    with right:
        party = None
        if sel not in ("__all__", "__none__"):
            r = bal[bal["id"] == sel] if len(bal) else bal
            if not len(r):
                sel = "__all__"
            else:
                party = r.iloc[0].to_dict()
        _header(c, sel, party)
        mode = st.session_state.get(f"stk_mode_{sel}", "khata")
        if party and mode == "pay":
            with st.container(border=True):
                ui.money_form(c, f"pm_supplier_{party['id']}", party, "out")
            return
        if party and mode == "old":
            with st.container(border=True):
                parties._opening(c, "supplier", party)
            return
        _records(c, sel)


def _header(c, sel, party):
    days = sv.supplier_records(c, sel)
    bought = sum(sv.num(e["head"]["total"]) for d in days for e in d["entries"])
    paid_at = sum(sv.num(e["head"]["paid"]) for d in days for e in d["entries"])
    paid_later = sum(sv.num(m["amount"]) for d in days for m in d["money"]
                     if m["direction"] == "out" and m["method"] != config.OPENING)
    with st.container(border=True):
        a1, a2 = st.columns([1.6, 2], vertical_alignment="center")
        title = party["name"] if party else (t("সব স্টক ইন", "All stock in") if sel == "__all__" else t("সাপ্লায়ার ছাড়া", "No supplier"))
        a1.markdown(f"## {title}")
        if party:
            owe = party["balance"]
            owe_txt = money(owe) if owe >= 0 else t("অগ্রিম ", "Advance ") + money(-owe)
            a2.markdown(
                f"<div style='display:flex;gap:22px;justify-content:flex-end;flex-wrap:wrap;text-align:right'>"
                f"<div><div class='nm-muted'>{t('মোট কেনা', 'Bought')}</div><div style='font-size:1.3rem;font-weight:700'>{money(bought)}</div></div>"
                f"<div><div class='nm-muted'>{t('দিয়েছি', 'Paid')}</div><div style='font-size:1.3rem' class='nm-ok'>{money(paid_at + paid_later)}</div></div>"
                f"<div><div class='nm-muted'>{t('এখনো দিতে হবে', 'Still to pay')}</div><div style='font-size:1.7rem;font-weight:700;color:{'#B3261E' if owe > 0.5 else '#14663F'}'>{owe_txt}</div></div>"
                f"</div>", unsafe_allow_html=True)
            b1, b2, b3, b4 = st.columns([1, 1, 1, 1.2])
            cur = st.session_state.get(f"stk_mode_{sel}", "khata")
            if b1.button(t("📒 খাতা", "📒 Khata"), key="stk_m_khata", width="stretch", type="primary" if cur == "khata" else "secondary"):
                st.session_state[f"stk_mode_{sel}"] = "khata"
                st.rerun()
            if b2.button(t("💰 টাকা দিন", "💰 Pay money"), key="stk_m_pay", width="stretch", type="primary" if cur == "pay" else "secondary"):
                st.session_state[f"stk_mode_{sel}"] = "pay"
                st.rerun()
            if c.is_admin and b3.button(t("📝 পুরনো বাকি", "📝 Old balance"), key="stk_m_old", width="stretch",
                                        type="primary" if cur == "old" else "secondary"):
                st.session_state[f"stk_mode_{sel}"] = "old"
                st.rerun()
            if b4.button(t("📦 নতুন স্টক আনুন", "📦 Add new stock"), key="stk_new_stock", width="stretch"):
                st.session_state["_sup_next"] = party["id"]
                st.session_state["_stock_view_next"] = t("📦 নতুন স্টক", "📦 New stock")
                st.rerun()
        else:
            a2.markdown(f"<div style='text-align:right'><div class='nm-muted'>{t('মোট কেনা', 'Bought')}</div>"
                        f"<div style='font-size:1.5rem;font-weight:700'>{money(bought)}</div></div>", unsafe_allow_html=True)


def _records(c, sel):
    days = sv.supplier_records(c, sel)
    with st.container(height=560, border=False):
        if not days:
            st.caption(t("এখনো কোনো স্টক ইন নেই।", "No stock in yet."))
        for d in days:
            st.markdown(f"<div style='display:flex;align-items:center;gap:10px;margin-top:6px'><b style='font-size:1.05rem'>"
                        f"{ui.date_label(d['date'], with_day=True)}</b><span style='flex:1;height:1px;background:#D9E6E1'></span></div>",
                        unsafe_allow_html=True)
            for e in d["entries"]:
                h = e["head"]
                n_items = sum(sv.num(x["qty"]) for x in e["items"])
                who = f"{h['party_name']} · " if sel == "__all__" and h["party_name"] else ""
                due = sv.num(h["total"]) - sv.num(h["paid"])
                if sv.num(h["total"]) > 0:
                    title = t(f"📦 {who}{ui.qty(n_items)}টি পণ্য এসেছে · মোট {money(h['total'])} · দিয়েছি {money(h['paid'])}"
                              + (f" · বাকি {money(due)}" if due > 0.5 and h["party_id"] else ""),
                              f"📦 {who}{int(n_items)} items · total {money(h['total'])} · paid {money(h['paid'])}"
                              + (f" · due {money(due)}" if due > 0.5 and h["party_id"] else ""))
                else:
                    title = f"📦 {h['party_name'] or t('স্টক', 'Stock')} · {ui.qty(n_items)}{t('টি পণ্য', ' items')}"
                with st.expander(title, expanded=False):
                    _entry(c, h, e["items"])
            for m in d["money"]:
                if m["method"] == config.OPENING:
                    txt = t(f"📝 পুরনো বাকি (খাতা থেকে) · {money(m['amount'])}", f"📝 Old balance · {money(m['amount'])}")
                else:
                    txt = t(f"💰 টাকা দিয়েছি · {money(m['amount'])}", f"💰 We paid · {money(m['amount'])}")
                note = f" — <span class='nm-muted'>{m['note']}</span>" if m.get("note") else ""
                st.markdown(f"<div style='background:#fff;border:1px solid #E1ECE8;border-radius:12px;padding:10px 14px;margin:4px 0'>{txt}{note}</div>",
                            unsafe_allow_html=True)


def _entry(c, h, items):
    editable = sv.can_edit_purchase(c, h) and sv.num(h["total"]) > 0
    st.markdown(f"<div class='nm-muted'>{ui.digits(h['time'])} · {t('লিখেছেন', 'by')} {h['staff']}"
                + (f" · {t('নোট', 'note')}: {h['note']}" if h.get("note") else "") + "</div>", unsafe_allow_html=True)
    hd = st.columns([3.4, 1.1, 1.4, 1.4, 0.6])
    for col, label in zip(hd, [t("পণ্য", "Item"), t("পরিমাণ", "Qty"), t("কেনা দাম", "Cost"), t("মোট", "Total"), ""]):
        col.markdown(f"<span class='nm-muted'>{label}</span>", unsafe_allow_html=True)
    for it in items:
        cols = st.columns([3.4, 1.1, 1.4, 1.4, 0.6], vertical_alignment="center")
        cols[0].markdown(it["product_name"])
        if editable:
            qk, ck = f"eq_{it['id']}", f"ec_{it['id']}"
            if st.session_state.get(f"_eq_src_{it['id']}") != sv.num(it["qty"]):
                st.session_state[qk] = int(sv.num(it["qty"]))
                st.session_state[f"_eq_src_{it['id']}"] = sv.num(it["qty"])
            if st.session_state.get(f"_ec_src_{it['id']}") != sv.num(it["unit_cost"]):
                st.session_state[ck] = int(sv.num(it["unit_cost"]))
                st.session_state[f"_ec_src_{it['id']}"] = sv.num(it["unit_cost"])
            cols[1].number_input("q", min_value=1, step=1, key=qk, label_visibility="collapsed",
                                 on_change=lambda it=it, qk=qk: _safe(sv.update_purchase_item, c, it, qty=st.session_state[qk]))
            cols[2].number_input("c", min_value=0, step=50, key=ck, label_visibility="collapsed",
                                 on_change=lambda it=it, ck=ck: _safe(sv.update_purchase_item, c, it, cost=st.session_state[ck]))
            cols[4].button("✕", key=f"rm_pi_{it['id']}", help=t("এই পণ্য মুছুন", "Delete this item"),
                           on_click=lambda it=it: _safe(sv.delete_purchase_item, c, it))
        else:
            cols[1].markdown(ui.qty(it["qty"]))
            cols[2].markdown(money(it["unit_cost"]))
        cols[3].markdown(f"**{money(sv.num(it['qty']) * sv.num(it['unit_cost']))}**")
    if editable and h["party_id"]:
        pk = f"ep_{h['id']}"
        if st.session_state.get(f"_ep_src_{h['id']}") != sv.num(h["paid"]):
            st.session_state[pk] = int(sv.num(h["paid"]))
            st.session_state[f"_ep_src_{h['id']}"] = sv.num(h["paid"])
        p1, p2 = st.columns([2, 3], vertical_alignment="center")
        p1.markdown(f"**{t('এই বিলে দিয়েছি', 'Paid on this bill')}**")
        p2.number_input("paid", min_value=0, step=500, key=pk, label_visibility="collapsed",
                        on_change=lambda h=h, pk=pk: _safe(sv.set_purchase_paid, c, h, st.session_state[pk]))
    if not editable and sv.num(h["total"]) > 0:
        st.caption(t("আগের দিনের স্টক ইন শুধু মালিক ঠিক করতে পারবেন।", "Only the owner can change older stock entries."))
