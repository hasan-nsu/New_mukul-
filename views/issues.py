"""পেমেন্ট সমস্যা — every item marked ⚠, by date. Turning ⚠ off here solves
it everywhere (day bill, buyer's khata, this list)."""
from datetime import date as _date, timedelta

import streamlit as st

from core import services as sv, ui
from core.ui import t, money


def _safe(fn, *a, **k):
    try:
        fn(*a, **k)
    except Exception:
        ui.flash("err", t("❌ সেভ হয়নি — ইন্টারনেট সমস্যা। আবার চেষ্টা করুন।", "❌ Not saved — internet problem. Try again."))


def page():
    c = ui.ctx()
    ui.flash_show()
    st.markdown(f"## ⚠ {t('পেমেন্ট সমস্যা', 'Payment issues')}")

    view = st.segmented_control(" ", [t("একটি তারিখ", "One date"), t("সব খোলা সমস্যা", "All open issues")],
                                default=t("একটি তারিখ", "One date"), key="isview", label_visibility="collapsed") \
        or t("একটি তারিখ", "One date")
    one_day = view == t("একটি তারিখ", "One date")
    d = st.session_state.get("iss_date", sv.today())
    if one_day:
        a, b, cc, _ = st.columns([0.5, 2, 0.5, 4], vertical_alignment="center")
        if a.button("‹", key="isprev", width="stretch", help=t("আগের দিন", "Previous day")):
            st.session_state["iss_date"] = (_date.fromisoformat(d) - timedelta(days=1)).isoformat()
            st.rerun()
        picked = b.date_input(" ", value=_date.fromisoformat(d), key=f"ispick_{d}", label_visibility="collapsed")
        if picked.isoformat() != d:
            st.session_state["iss_date"] = picked.isoformat()
            st.rerun()
        if cc.button("›", key="isnext", width="stretch", help=t("পরের দিন", "Next day")):
            st.session_state["iss_date"] = (_date.fromisoformat(d) + timedelta(days=1)).isoformat()
            st.rerun()

        _.markdown(f"<div style='padding-top:.4rem;font-weight:600'>{ui.date_label(d, with_day=True)}</div>", unsafe_allow_html=True)
    iss = sv.open_issues(c, d if one_day else None)
    m = st.columns(3)
    m[0].metric(t("সমস্যার পণ্য", "Items"), ui.qty(iss["qty"].sum() if len(iss) else 0))
    m[1].metric(t("কাস্টমার", "Customers"), ui.qty(iss.assign(w=iss["party_name"].replace("", sv.NORMAL) + iss["date"])["w"].nunique() if len(iss) else 0))
    m[2].metric(t("এখনো বাকি", "Still due"), money(iss["remaining"].sum() if len(iss) else 0))

    if not len(iss):
        st.success(t("কোনো পেমেন্ট সমস্যা নেই ✓", "No payment issues ✓"))
        return

    all_lines = sv.with_cover(c, sv.lines(c))
    for day in sorted(iss["date"].unique(), reverse=True):
        if not one_day:
            st.markdown(f"#### {ui.date_label(day, with_day=True)}")
        di = iss[iss["date"] == day]
        di = di.assign(who=di["party_name"].replace("", sv.NORMAL))
        for who in di["who"].unique():
            g = di[di["who"] == who]
            party_id = g.iloc[0]["party_id"]
            full = all_lines[(all_lines["date"] == day) & (all_lines["party_id"] == party_id)]
            khata = ui.tag(t("খাতায় বাকি হিসেবে আছে", "In their khata as due")) if party_id else ""
            with st.container(border=True):
                st.markdown(f"<div style='display:flex;align-items:center;gap:10px;flex-wrap:wrap'><b style='font-size:1.1rem'>{who}</b> {khata}"
                            f"<span style='margin-left:auto' class='nm-muted'>{t('সমস্যার টাকা', 'Amount')}</span>"
                            f"<b style='color:#B85C00;font-size:1.2rem'>{money(g['remaining'].sum())}</b></div>"
                            f"<div style='color:#8A4B00;font-size:.92rem'>{' · '.join(f'{ui.qty(r.qty)} × {r.product_name}' for r in g.itertuples())}</div>",
                            unsafe_allow_html=True)
                with st.expander(t("পুরো বিবরণ দেখুন", "See the full details"), expanded=one_day and len(di["who"].unique()) <= 3):
                    for _, x in full.iterrows():
                        x = x.to_dict()
                        on = x["issue"] == sv.YES
                        cols = st.columns([4, 1.2, 1.4, 1.5], vertical_alignment="center")
                        status, fully = ui.cover_status(on, x.get("covered", 0), x["line_total"])
                        style = "color:#8A4B00;font-weight:600" if on and not fully else ""
                        note = f"<br><span class='nm-muted'>{t('নোট', 'Note')}: {x['note']}</span>" if x["note"] else ""
                        cols[0].markdown(f"<span style='{style}'>{ui.qty(x['qty'])} × {x['product_name']}</span>{status}{note}", unsafe_allow_html=True)
                        cols[1].markdown(f"<div style='text-align:right' class='nm-muted'>{money(x['price'])}</div>", unsafe_allow_html=True)
                        cols[2].markdown(f"<div style='text-align:right;font-weight:600'>{money(x['line_total'])}</div>", unsafe_allow_html=True)
                        if on and fully:
                            cols[3].markdown(f"<div style='text-align:center' class='nm-ok'>✓ {t('শোধ', 'Paid')}</div>", unsafe_allow_html=True)
                        else:
                            cols[3].button(t("⚠ চালু", "⚠ On") if on else t("বন্ধ", "Off"), key=f"liss_{'on' if on else 'off'}_{x['id']}",
                                           width="stretch", help=t("বন্ধ করলে সমস্যা মিটেছে ধরা হবে", "Turn off when solved"),
                                           on_click=lambda x=x, on=on: _safe(sv.update_line, c, x, issue=sv.NO if on else sv.YES))
                    st.caption(t("⚠ বন্ধ করলে সমস্যা মিটে গেছে ধরা হবে — দিনের বিল, ক্রেতার খাতা আর এই তালিকা, সব জায়গায়।",
                                 "Turning ⚠ off marks it solved everywhere: day bill, the buyer's khata and this list."))
