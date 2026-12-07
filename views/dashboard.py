from datetime import date, timedelta

import pandas as pd
import streamlit as st

from core import config, services as sv, ui
from core.ui import t, money


def _period():
    opts = [t("আজ", "Today"), t("গত ৭ দিন", "Last 7 days"), t("এই মাস", "This month"),
            t("গত মাস", "Last month"), t("নিজে বাছুন", "Custom")]
    p = st.pills(t("সময়", "Period"), opts, default=opts[2], key="db_period") or opts[2]
    today = sv.now().date()
    if p == opts[0]:
        a, b = today, today
    elif p == opts[1]:
        a, b = today - timedelta(days=6), today
    elif p == opts[2]:
        a, b = today.replace(day=1), today
    elif p == opts[3]:
        last_end = today.replace(day=1) - timedelta(days=1)
        a, b = last_end.replace(day=1), last_end
    else:
        r = st.date_input(t("তারিখ থেকে – পর্যন্ত", "From – to"), value=(today.replace(day=1), today), key="db_range")
        a, b = (r if isinstance(r, tuple) and len(r) == 2 else (today, today))
    return a.isoformat(), b.isoformat()


def page():
    c = ui.ctx()
    st.markdown("## " + t("📊 ড্যাশবোর্ড", "📊 Dashboard"))
    ui.flash_show()
    shops = list(config.shops())
    choice = st.pills(t("দোকান", "Shop"), [t("দুই দোকান একসাথে", "Both shops")] + [ui.shop_name(s) for s in shops],
                      default=t("দুই দোকান একসাথে", "Both shops"), key="db_shop") or t("দুই দোকান একসাথে", "Both shops")
    start, end = _period()
    sel = shops if choice == t("দুই দোকান একসাথে", "Both shops") else [s for s in shops if ui.shop_name(s) == choice]

    reps = {s: sv.period_report(c, s, start, end) for s in sel}
    internal = sum(r["internal_sales"] for r in reps.values())
    sales_total = sum(r["sales"] for r in reps.values())
    real_sales = sales_total - (internal if len(sel) > 1 else 0)
    profit = sum(r["profit"] for r in reps.values())
    exp = sum(r["expenses"] for r in reps.values())

    m = st.columns(5)
    m[0].metric(t("বিক্রি", "Sales"), money(real_sales))
    m[1].metric(t("লাভ (খরচের আগে)", "Gross profit"), money(profit))
    m[2].metric(t("খরচ", "Expenses"), money(exp))
    m[3].metric(t("নিট লাভ", "Net profit"), money(profit - exp))
    m[4].metric(t("বাকি আদায়", "Dues collected"), money(sum(r["collected"] for r in reps.values())))
    if len(sel) > 1 and internal:
        st.caption(t(f"শাকিবের দোকানকে দেওয়া মাল ({money(internal)}) মোট বিক্রিতে দুইবার গোনা হয়নি।",
                     f"Goods given to Shakib's shop ({money(internal)}) are not counted twice in total sales."))

    # per shop table
    st.subheader(t("দোকান অনুযায়ী", "By shop"))
    rows = []
    for s, r in reps.items():
        rows.append({t("দোকান", "Shop"): ui.shop_name(s),
                     t("বিক্রি", "Sales"): money(r["sales"]),
                     t("সাধারণ কাস্টমার", "Normal customers"): money(r["normal_sales"]),
                     t("নিয়মিত ক্রেতা", "Regular buyers"): money(r["party_sales"].sum() if len(r["party_sales"]) else 0),
                     t("শাকিবের দোকানকে", "To Shakib's shop"): money(r["internal_sales"]),
                     t("লাভ", "Profit"): money(r["profit"]),
                     t("খরচ", "Expenses"): money(r["expenses"]),
                     t("পণ্য", "Items"): ui.qty(r["items"]),
                     t("⚠ খোলা সমস্যা", "⚠ Open issues"): money(r["open_issues"])})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")

    # daily chart
    daily = pd.DataFrame({ui.shop_name(s): r["daily"] for s, r in reps.items()}).fillna(0)
    if len(daily) > 1:
        st.subheader(t("দৈনিক বিক্রি", "Daily sales"))
        st.bar_chart(daily, stack=False, height=280, color=["#0E4D4A", "#F2A33A"][:len(daily.columns)])

    a, b = st.columns(2, gap="large")
    with a:
        st.subheader(t("⭐ বেশি বিক্রি হওয়া পণ্য", "⭐ Best-selling products"))
        tp = pd.concat([r["top_products"] for r in reps.values() if len(r["top_products"])]) if any(
            len(r["top_products"]) for r in reps.values()) else pd.DataFrame()
        if len(tp):
            tp = tp.groupby(level=0).sum().sort_values("qty", ascending=False).head(10)
            st.dataframe({t("পণ্য", "Product"): tp.index.tolist(), t("কতটি", "Qty"): [ui.qty(x) for x in tp["qty"]],
                          t("টাকা", "Amount"): [money(x) for x in tp["amount"]]}, hide_index=True, width="stretch")
        else:
            st.caption(t("এই সময়ে কোনো বিক্রি নেই।", "No sales in this period."))
        st.subheader(t("নিয়মিত ক্রেতাদের কাছে বিক্রি", "Sales to regular buyers"))
        ps = pd.concat([r["party_sales"] for r in reps.values()]) if reps else pd.Series(dtype=float)
        if len(ps):
            ps = ps.groupby(level=0).sum().sort_values(ascending=False)
            st.dataframe({t("ক্রেতা", "Buyer"): ps.index.tolist(), t("টাকা", "Amount"): [money(x) for x in ps]},
                         hide_index=True, width="stretch")
        else:
            st.caption("—")
    with b:
        st.subheader(t("💰 বাকি", "💰 Dues"))
        drow = []
        for s in sel:
            bb = sv.balances(c, "buyer", s)
            sp = sv.balances(c, "supplier", s)
            drow.append({t("দোকান", "Shop"): ui.shop_name(s),
                         t("আমরা পাবো", "Owed to us"): money(bb["balance"].clip(lower=0).sum() if len(bb) else 0),
                         t("আমরা দেবো", "We owe"): money(sp["balance"].clip(lower=0).sum() if len(sp) else 0)})
        st.dataframe(pd.DataFrame(drow), hide_index=True, width="stretch")
        if "shop1" in sel:
            bb = sv.balances(c, "buyer", "shop1")
            sh = bb[bb["id"] == "P-SHAKIB"]
            if len(sh):
                st.markdown(f"<div class='nm-card'>🏪 {t('শাকিবের দোকানের কাছে মূল দোকানের পাওনা', 'Shakib’s shop owes the main shop')}: "
                            f"<b class='nm-due'>{money(sh.iloc[0]['balance'])}</b></div>", unsafe_allow_html=True)
            top = bb[bb["balance"] > 0.5].sort_values("balance", ascending=False).head(8)
            if len(top):
                st.markdown(f"**{t('সবচেয়ে বেশি বাকি', 'Biggest dues')}**")
                st.dataframe({t("নাম", "Name"): top["name"].tolist(), t("বাকি", "Due"): [money(x) for x in top["balance"]],
                              t("শেষ লেনদেন", "Last"): [ui.date_label(x) for x in top["last_activity"]]},
                             hide_index=True, width="stretch")

        st.subheader(t("⚠️ স্টক কম", "⚠️ Low stock"))
        for s in sel:
            tb = sv.stock_table(c, s)
            low = tb[tb["stock"] <= tb["min_stock"]] if len(tb) else tb
            if len(low):
                st.markdown(f"**{ui.shop_name(s)}**")
                st.dataframe({t("পণ্য", "Product"): low["name"].tolist(), t("স্টক", "Stock"): [ui.qty(x) for x in low["stock"]]},
                             hide_index=True, width="stretch")
        st.subheader(t("🐢 ৬০ দিনে বিক্রি হয়নি", "🐢 Not sold in 60 days"))
        for s in sel:
            sl = sv.slow_movers(c, s)
            if len(sl):
                st.markdown(f"**{ui.shop_name(s)}**")
                st.dataframe({t("পণ্য", "Product"): sl["name"].tolist(), t("স্টক", "Stock"): [ui.qty(x) for x in sl["stock"]]},
                             hide_index=True, width="stretch")

    st.subheader(t("🌙 দিন শেষের হিসাব", "🌙 Day closings"))
    crow = []
    for s in sel:
        cl = c.read("closings", s)
        cl = cl[(cl["date"] >= start) & (cl["date"] <= end)] if len(cl) else cl
        for _, r in cl.sort_values("created_at", ascending=False).iterrows():
            crow.append({t("তারিখ", "Date"): ui.date_label(r["date"]), t("দোকান", "Shop"): ui.shop_name(s),
                         t("কে", "By"): r["staff"], t("থাকার কথা", "Expected"): money(r["expected"]),
                         t("গুনে পাওয়া", "Counted"): money(r["counted"]),
                         t("পার্থক্য", "Difference"): ("🔴 " if r["difference"] < -0.5 else "") + money(r["difference"])})
    if crow:
        st.dataframe(pd.DataFrame(crow), hide_index=True, width="stretch")
    else:
        st.caption("—")

    if c.store.kind == "gsheet":
        if st.button(t("🔄 Google Sheet-এর ⭐ সারাংশ ট্যাব আপডেট করুন", "🔄 Update the ⭐ summary tabs in Google Sheets")):
            try:
                for s in sel:
                    sv.refresh_summaries(c, s)
                st.success(t("✅ আপডেট হয়েছে", "✅ Updated"))
            except Exception:
                ui.save_failed_msg()
