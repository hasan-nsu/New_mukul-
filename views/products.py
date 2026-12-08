import streamlit as st

from core import config, services as sv, ui
from core.ui import t, money


def page():
    c = ui.ctx()
    st.markdown("## " + t("🗂️ পণ্য", "🗂️ Products") + f" — {ui.shop_name(c.shop)}")
    ui.flash_show()
    tabs = [t("📦 স্টক দেখুন", "📦 View stock"), t("➕ নতুন পণ্য", "➕ New product")]
    if c.is_admin:
        tabs += [t("✏️ পণ্য ঠিক করুন", "✏️ Edit product"), t("🔢 স্টক গণনা", "🔢 Stock count")]
    tb = st.tabs(tabs)
    with tb[0]:
        _stock_view(c)
    with tb[1]:
        _new_product(c)
    if c.is_admin:
        with tb[2]:
            _edit_product(c)
        with tb[3]:
            _stock_count(c)


def _stock_view(c):
    df = sv.stock_table(c)
    if not len(df):
        st.info(t("এখনো কোনো পণ্য নেই।", "No products yet."))
        return
    low = df[df["stock"] <= df["min_stock"]]
    if len(low):
        st.warning(t(f"⚠️ {ui.digits(len(low))}টি পণ্যের স্টক কম বা শেষ", f"⚠️ {len(low)} products are low or out of stock"))
    cats = [t("সব", "All")] + sorted(df["category"].unique().tolist())
    cat = st.pills(t("ধরন", "Type"), cats, default=cats[0], key="sv_cat") or cats[0]
    q = st.text_input(t("🔍 খুঁজুন", "🔍 Search"), key="sv_q",
                      placeholder=t("যেমন: walton ৫৬", "e.g. walton 56"))
    if cat != cats[0]:
        df = df[df["category"] == cat]
    if q.strip():
        for word in q.lower().split():
            df = df[df["name"].str.lower().str.contains(word, regex=False)]
    df = df.sort_values(["category", "name"])

    import pandas as pd
    ps = sv.price_stats(c)
    df = df.copy()
    df["last_cost"] = sv.nmap(df["id"], ps["last_cost"] if len(ps) else {}, float("nan")).fillna(df["buy_price"])
    df["avg_cost"] = sv.nmap(df["id"], ps["avg_cost"] if len(ps) else {}, float("nan")).fillna(df["buy_price"])
    col_p, col_s = t("পণ্য", "Product"), t("স্টক", "Stock")
    data = {col_p: df["name"].tolist(),
            col_s: [ui.qty(x) for x in df["stock"]],
            t("বিক্রয় মূল্য", "Price"): [money(x) for x in df["sell_price"]]}
    if c.is_admin:
        data[t("সর্বশেষ কেনা দাম", "Latest cost")] = [money(x) for x in df["last_cost"]]
        data[t("গড় কেনা দাম", "Average cost")] = [money(x) for x in df["avg_cost"]]
        data[t("স্টকের দাম (গড় দামে)", "Stock value (avg cost)")] = [money(max(a, 0) * b) for a, b in zip(df["stock"], df["avg_cost"])]
    table = pd.DataFrame(data)
    levels = ["out" if r["stock"] <= 0 else ("low" if r["stock"] <= r["min_stock"] else "ok") for _, r in df.iterrows()]
    style = {"out": "background-color:#FDECEA;color:#B3261E;font-weight:700",
             "low": "background-color:#FFF1D6;color:#8A5300;font-weight:700",
             "ok": "background-color:#E8F5EE;color:#14663F;font-weight:700"}
    styled = table.style.apply(lambda col: [style[l] for l in levels] if col.name == col_s else [""] * len(col), axis=0)
    st.dataframe(styled, hide_index=True, width="stretch", height=min(38 * (len(df) + 1) + 4, 700))
    st.caption(t("স্টকের রং: সবুজ = আছে · কমলা = কম · লাল = শেষ", "Stock colour: green = enough · orange = low · red = none"))
    if c.is_admin:
        st.caption(t("মোট স্টকের দাম (গড় কেনা দামে): ", "Total stock value (average cost): ")
                   + money((df["stock"].clip(lower=0) * df["avg_cost"]).sum()))


def _choice(label, options, key, other_label=None):
    other = other_label or t("✏️ অন্য", "✏️ Other")
    v = st.pills(label, options + [other], key=key)
    if v == other:
        return st.text_input(t("লিখুন", "Type it"), key=f"{key}_other").strip()
    return v or ""


def _new_product(c):
    p = sv.products(c, active_only=False)
    brands = sorted(set(config.DEFAULT_BRANDS) | set(x for x in p["brand"] if x)) if len(p) else config.DEFAULT_BRANDS
    sizes = list(dict.fromkeys(config.DEFAULT_SIZES + [x for x in p["size"] if x])) if len(p) else config.DEFAULT_SIZES
    cat = _choice(t("১. ধরন", "1. Type"), config.CATEGORIES, ui.fkey("np_", "cat"))
    brand = _choice(t("২. ব্র্যান্ড", "2. Brand"), brands, ui.fkey("np_", "brand"))
    size = _choice(t("৩. সাইজ (না থাকলে বাদ দিন)", "3. Size (skip if none)"), sizes, ui.fkey("np_", "size"))
    model = st.text_input(t("৪. মডেল / বিস্তারিত (ঐচ্ছিক)", "4. Model / details (optional)"), key=ui.fkey("np_", "model"))
    c1, c2, c3 = st.columns(3)
    sell = c1.number_input(t("বিক্রয় মূল্য ৳", "Selling price ৳"), min_value=0, step=50, key=ui.fkey("np_", "sell"))
    buy = c2.number_input(t("ক্রয় মূল্য ৳ (জানা থাকলে)", "Buying price ৳ (if known)"), min_value=0, step=50, key=ui.fkey("np_", "buy"))
    mn = c3.number_input(t("সর্বনিম্ন স্টক (এর নিচে গেলে সতর্ক)", "Minimum stock (warn below)"),
                         min_value=0, step=1, value=2, key=ui.fkey("np_", "min"))
    name = sv.build_name(cat, brand, size, model)
    if not name:
        return
    st.markdown(f"**{t('পণ্যের নাম হবে', 'Product name will be')}:** {name}")
    sim = sv.similar_products(c, name)
    exact = [s for s in sim if s.lower() == name.lower()]
    if exact:
        st.error(t("এই নামে পণ্য আগে থেকেই আছে।", "A product with this name already exists."))
        return
    if sim:
        st.warning(t("এটা কি আগে থেকে আছে? মিল আছে: ", "Does this already exist? Similar: ") + " · ".join(sim))
    if st.button(t("✅ পণ্য সেভ করুন", "✅ Save product"), type="primary", key="np_save", width="stretch"):
        if not cat or sell <= 0:
            st.error(t("ধরন ও বিক্রয় মূল্য দিন।", "Choose a type and enter a selling price."))
            return
        try:
            row = sv.add_product(c, cat, brand, size, model, sell, buy, mn)
        except Exception:
            ui.save_failed_msg()
            return
        ui.flash("ok", t(f"✅ নতুন পণ্য যোগ হয়েছে: {row['name']}", f"✅ Product added: {row['name']}"))
        ui.reset_keys("np_")
        st.rerun()


def _edit_product(c):
    p = sv.products(c, active_only=False)
    if not len(p):
        return
    names = dict(zip(p["id"], p["name"]))
    pid = st.selectbox(t("🔍 পণ্য খুঁজুন", "🔍 Find product"), list(names), format_func=names.get,
                       index=None, key="ep_pick")
    if not pid:
        return
    r = p[p["id"] == pid].iloc[0]
    with st.form(f"ep_form_{pid}"):
        c1, c2, c3 = st.columns(3)
        sell = c1.number_input(t("বিক্রয় মূল্য", "Selling price"), min_value=0, step=50, value=int(r["sell_price"]))
        buy = c2.number_input(t("ক্রয় মূল্য", "Buying price"), min_value=0, step=50, value=int(r["buy_price"]))
        mn = c3.number_input(t("সর্বনিম্ন স্টক", "Minimum stock"), min_value=0, step=1, value=int(r["min_stock"]))
        name = st.text_input(t("নাম", "Name"), value=r["name"])
        active = st.toggle(t("চালু (বন্ধ করলে বিক্রির তালিকায় দেখাবে না)", "Active (off = hidden from sales)"),
                           value=r["active"] != "না")
        if st.form_submit_button(t("✅ সেভ", "✅ Save"), type="primary"):
            try:
                sv.update_product(c, pid, {"sell_price": sell, "buy_price": buy, "min_stock": mn,
                                           "name": name.strip() or r["name"], "active": "হ্যাঁ" if active else "না"})
                ui.flash("ok", t("✅ পণ্য আপডেট হয়েছে", "✅ Product updated"))
                st.rerun()
            except Exception:
                ui.save_failed_msg()


def _stock_count(c):
    st.caption(t("দোকানে আসলে কতগুলো আছে গুনে লিখুন। অ্যাপ পার্থক্যটা ঠিক করে নেবে। শুরুর স্টক দিতেও এটা ব্যবহার করুন।",
                 "Count what is really on the shelf. The app records the difference. Use this for the opening stock too."))
    df = sv.stock_table(c)
    if not len(df):
        return
    names = dict(zip(df["id"], df["name"]))
    pid = st.selectbox(t("🔍 পণ্য", "🔍 Product"), list(names), format_func=names.get, index=None, key="sc_pick")
    if not pid:
        return
    r = df[df["id"] == pid].iloc[0]
    st.markdown(f"{t('অ্যাপে স্টক', 'Stock in app')}: **{ui.qty(r['stock'])}**")
    real = st.number_input(t("গুনে পাওয়া সংখ্যা", "Counted"), min_value=0, step=1, value=max(int(r["stock"]), 0), key=f"sc_real_{pid}")
    diff = real - r["stock"]
    if diff == 0:
        st.success(t("মিলে গেছে ✓", "Matches ✓"))
        return
    st.warning(t(f"পার্থক্য: {ui.qty(diff)}", f"Difference: {diff:+g}"))
    if st.button(t("✅ স্টক ঠিক করুন", "✅ Fix stock"), type="primary", key=f"sc_save_{pid}"):
        cost = sv.unit_cost(c, pid)
        doc = sv.new_id("K")
        cart = [{"id": pid, "name": r["name"], "qty": diff, "price": cost}]
        try:
            c.store.append(c.shop, "purchase_items", [{
                "id": sv.new_id("I"), "deleted": sv.NO, "purchase_id": doc, "date": sv.today(), "product_id": pid, "product_name": r["name"],
                "qty": diff, "unit_cost": cost, "line_total": 0}], id_col="purchase_id")
            c.store.append(c.shop, "purchases", [{
                "id": doc, "date": sv.today(), "time": sv.now().strftime("%H:%M"), "staff": c.staff_name,
                "party_id": "", "party_name": t("স্টক গণনা", "Stock count"), "items_text": sv.items_text(cart),
                "total": 0, "paid": 0, "due": 0, "method": "", "note": t("স্টক সমন্বয়", "Stock adjustment")}])
            c.log("স্টক গণনা", f"{r['name']}: {r['stock']} → {real}")
        except Exception:
            ui.save_failed_msg()
            return
        ui.flash("ok", t(f"✅ স্টক ঠিক হয়েছে: {r['name']} = {ui.qty(real)}", f"✅ Stock fixed: {r['name']} = {real}"))
        st.rerun()
