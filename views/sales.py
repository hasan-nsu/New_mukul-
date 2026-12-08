"""দিনের বিল — the day bill. Every item is saved the moment it is added."""
from datetime import date as _date

import streamlit as st

from core import services as sv, ui
from core.ui import t, money


def short_name(row) -> str:
    """Product name without the category word (the category shows as a badge)."""
    n, cat = row["product_name"], row.get("category", "")
    return n[len(cat):].strip() if cat and n.startswith(cat) else n


def _safe(fn, *a, **k):
    try:
        fn(*a, **k)
    except Exception:
        ui.flash("err", t("❌ সেভ হয়নি — ইন্টারনেট সমস্যা। একটু পরে আবার চেষ্টা করুন।",
                          "❌ Not saved — internet problem. Try again in a moment."))


def _bill_date(c) -> str:
    if c.is_admin:
        return st.session_state.get("bill_date", sv.today())
    return sv.today()


def _current_party(c):
    pid = st.session_state.get("who_pick", "__normal__")
    if not pid or pid == "__normal__":
        return None
    df = sv.parties(c, "buyer")
    r = df[df["id"] == pid]
    return r.iloc[0].to_dict() if len(r) else None


def _add(pid: str):
    c = ui.ctx()
    p = sv.products(c, active_only=False)
    r = p[p["id"] == pid]
    if not len(r):
        return
    try:
        row = sv.add_line(c, r.iloc[0].to_dict(), _current_party(c), _bill_date(c))
    except Exception:
        ui.flash("err", t("❌ পণ্য যোগ হয়নি — ইন্টারনেট সমস্যা। আবার চাপুন।", "❌ Item not added — internet problem. Tap again."))
        return
    st.session_state["_fresh"] = row["id"]
    ui.focus(f"pr_{row['id']}")


@st.dialog("নতুন ক্রেতা")
def _new_buyer():
    c = ui.ctx()
    nm = st.text_input(t("নাম", "Name"), key="nb_name")
    ph = st.text_input(t("ফোন (ঐচ্ছিক)", "Phone (optional)"), key="nb_phone")
    if st.button(t("✅ যোগ করুন", "✅ Add"), type="primary", width="stretch"):
        if not nm.strip():
            st.error(t("নাম লিখুন", "Enter a name"))
            return
        try:
            row = sv.find_or_add_party(c, nm, "buyer", ph.strip())
        except Exception:
            ui.save_failed_msg()
            return
        st.session_state["_who_next"] = row["id"]
        st.rerun()


def page():
    c = ui.ctx()
    ui.flash_show()
    left, mid = st.columns([1.0, 2.2], gap="medium")

    with left:
        with st.container(border=True):
            ui.product_search(c, _add)
            ui.product_buttons(c, _add, height=600)

    with mid:
        _bill(c)

    _summary(c)



def _bill(c):
    d = _bill_date(c)
    all_lines = sv.with_cover(c, sv.day_lines(c, d))
    # After the evening save the bill box starts empty again; saved items stay
    # visible in a folded list (and in "কার কাছে কত" below).
    if len(all_lines) and d == sv.today():
        lines = all_lines[all_lines["status"] != sv.SAVED]
        saved = all_lines[all_lines["status"] == sv.SAVED]
    else:
        lines, saved = all_lines, all_lines.iloc[0:0] if len(all_lines) else all_lines
    with st.container(border=True):
        h1, h2, h3 = st.columns([1.3, 1.4, 1.6], vertical_alignment="center")
        h1.markdown(f"### {t('আজকের বিল', 'Today’s bill') if d == sv.today() else t('বিল', 'Bill')}")
        if c.is_admin:
            picked = h2.date_input(t("তারিখ", "Date"), value=_date.fromisoformat(d), key="bill_date_pick",
                                   label_visibility="collapsed")
            if picked.isoformat() != d:
                st.session_state["bill_date"] = picked.isoformat()
                st.rerun()
        else:
            h2.markdown(f"<div class='nm-muted'>{ui.date_label(d)}</div>", unsafe_allow_html=True)
        drafts = int((lines["status"] != sv.SAVED).sum()) if len(lines) else 0
        if len(all_lines) and drafts == 0:
            h3.markdown(ui.tag(t("✓ বিল সেভ হয়েছে", "✓ Bill saved"), "#14663F", "#E8F5EE"), unsafe_allow_html=True)
        else:
            h3.markdown(ui.tag(t("✓ খসড়া নিজে থেকেই রাখা হচ্ছে", "✓ Draft is kept automatically"), "#14663F", "#E8F5EE"),
                        unsafe_allow_html=True)

        # customer dropdown
        if "_who_next" in st.session_state:
            st.session_state["who_pick"] = st.session_state.pop("_who_next")
        buyers = sv.top_parties(c, "buyer")
        bal = sv.balances(c, "buyer")
        due = dict(zip(bal["id"], bal["balance"])) if len(bal) else {}
        names = {"__normal__": sv.NORMAL}
        for b in buyers:
            names[b["id"]] = b["name"] + (f"   ·  {t('বাকি', 'due')} {money(due[b['id']])}" if due.get(b["id"], 0) > 0.5 else "")
        if st.session_state.get("who_pick") not in names:
            st.session_state["who_pick"] = "__normal__"
        w1, w2, w3 = st.columns([1.1, 2.6, 0.9], vertical_alignment="center")
        w1.markdown(f"**{t('কার কাছে বিক্রি?', 'Selling to?')}**")
        w2.selectbox("who", list(names), format_func=names.get, key="who_pick", label_visibility="collapsed")
        if w3.button(t("+ নতুন", "+ New"), key="new_buyer_btn", width="stretch"):
            _new_buyer()
        party = _current_party(c)
        if party:
            st.markdown(f"<div class='nm-muted'>{t('পরের সব পণ্য', 'Next items go to')} <b>{party['name']}</b>{t('-এর নামে যাবে', '')}</div>",
                        unsafe_allow_html=True)

        # the lines
        if len(saved):
            with st.expander(t(f"✓ আজ আগে সেভ করা বিক্রি — {ui.qty(saved['qty'].sum())}টি পণ্য · {money(saved['line_total'].sum())}",
                               f"✓ Already saved today — {int(saved['qty'].sum())} items · {money(saved['line_total'].sum())}")):
                for _, r in saved.iterrows():
                    _row(c, r.to_dict())
        with st.container(height=520, border=False):
            if not len(lines):
                ui.empty_state("🧾", t("বিলে এখনো কোনো পণ্য নেই", "No items on the bill yet"),
                               t("বাম দিক থেকে পণ্যে চাপুন বা খুঁজুন।<br>দাম লিখে Enter চাপলে আবার খোঁজার ঘরে ফিরে যাবে।",
                                 "Tap or search a product on the left.<br>Type the price and press Enter to go back to search."))
            for _, r in lines.iterrows():
                _row(c, r.to_dict())

        # totals + save
        total = lines["line_total"].sum() if len(lines) else 0
        flagged = lines[lines["issue"] == sv.YES]["line_total"].sum() if len(lines) else 0
        items = lines["qty"].sum() if len(lines) else 0
        f1, f2, f3 = st.container(key="bill_foot").columns([1.3, 1, 1.2])
        f1.markdown(f"<div class='nm-muted'>{t('এই বিলে মোট', 'This bill')} ({ui.qty(items)}{t('টি পণ্য', ' items')})</div>"
                    f"<div class='nm-total'>{money(total)}</div>", unsafe_allow_html=True)
        f2.markdown(f"<div class='nm-muted'>{t('টাকা পাওয়া', 'Received')}</div>"
                    f"<div style='font-size:1.4rem' class='nm-ok'>{money(total - flagged)}</div>", unsafe_allow_html=True)
        f3.markdown(f"<div class='nm-muted'>⚠ {t('বাকি (সমস্যা মেটা পর্যন্ত)', 'Due (until solved)')}</div>"
                    f"<div style='font-size:1.4rem' class='nm-due'>{money(flagged)}</div>", unsafe_allow_html=True)
        if len(saved):
            st.caption(t(f"আজ সব মিলিয়ে বিক্রি: {money(all_lines['line_total'].sum())}",
                         f"All sales today: {money(all_lines['line_total'].sum())}"))
        missing = int(((lines["price"] <= 0)).sum()) if len(lines) else 0
        if st.button(t("✅ দিনের বিল সেভ করুন", "✅ Save the day’s bill"), type="primary", width="stretch", key="save_day"):
            if missing:
                st.error(t(f"{ui.qty(missing)}টি পণ্যের দাম লেখা হয়নি। দাম লিখে আবার সেভ করুন।",
                           f"{missing} items have no price. Enter the prices and save again."))
            else:
                try:
                    n = sv.save_day(c, d)
                    ui.flash("ok", t(f"✅ দিনের বিল সেভ হয়েছে ({ui.qty(n)}টি নতুন পণ্য)। ধন্যবাদ!",
                                     f"✅ Day bill saved ({n} new items). Thank you!"))
                    st.rerun()
                except Exception:
                    ui.save_failed_msg()


def _row(c, row):
    ui.line_row(
        row["id"], row["category"], short_name(row),
        row["party_name"], row["qty"], row["price"], row["note"], sv.issue_state(row),
        row["unit_cost"], sv.can_edit(c, row),
        on_qty=lambda v, row=row: _safe(sv.update_line, c, row, qty=v),
        on_price=lambda v, row=row: _safe(sv.update_line, c, row, price=v),
        on_note=lambda v, row=row: _safe(sv.update_line, c, row, note=v),
        on_issue=lambda v, row=row: ui.issue_click(c, row),
        on_remove=lambda row=row: _safe(sv.delete_line, c, row))


def _summary(c):
    d = _bill_date(c)
    lines = sv.with_cover(c, sv.day_lines(c, d))
    st.markdown(f"#### {t('কার কাছে কত', 'Who bought what')} — {ui.date_label(d)}")
    if not len(lines):
        ui.empty_state("🛒", t("এখনো কিছু বিক্রি হয়নি", "Nothing sold yet"))
        return
    lines = lines.assign(who=lines["party_name"].replace("", sv.NORMAL))
    order = [sv.NORMAL] + [w for w in lines["who"].unique() if w != sv.NORMAL]
    order = [w for w in order if (lines["who"] == w).any()]
    cols = st.columns(4)
    if True:
        for i, w in enumerate(order):
            g = lines[lines["who"] == w]
            if not len(g):
                continue
            tot = g["line_total"].sum()
            due = g["remaining"].sum()
            rows = "".join(
                f"<div style='display:flex;justify-content:space-between;gap:8px;font-size:.92rem;"
                f"{'color:#8A4B00;font-weight:600' if r['issue'] == sv.YES else ''}'>"
                f"<span>{'⚠ ' if r['issue'] == sv.YES else ''}{ui.qty(r['qty'])} × {r['product_name']}</span>"
                f"<span style='color:#5B6B69'>{money(r['line_total'])}</span></div>"
                for _, r in g.iterrows())
            due_html = f"<span style='margin-left:auto' class='nm-due'>{t('বাকি', 'Due')} {money(due)}</span>" if due > 0 else ""
            with cols[i % 4].container(border=True, key=f"sumcard_{i}_{'due' if due > 0.5 else 'ok'}"):
                st.markdown(
                    f"<div style='display:flex;align-items:center;gap:8px'><b style='font-size:1.05rem'>{w}</b>"
                    f"<span class='nm-muted' style='margin-left:auto'>{ui.qty(g['qty'].sum())}{t('টি পণ্য', ' items')}</span></div>"
                    f"{rows}<div style='display:flex;align-items:center;border-top:1px dashed #E1E9E7;margin-top:6px;padding-top:6px'>"
                    f"<b style='font-size:1.05rem'>{money(tot)}</b>{due_html}</div>", unsafe_allow_html=True)
