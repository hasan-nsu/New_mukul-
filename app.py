"""NME — নিউ মুকুল ইলেকট্রনিক্স: shop accounts app.

Run locally:   streamlit run app.py
"""
from pathlib import Path

import streamlit as st

HERE = Path(__file__).resolve().parent
st.set_page_config(page_title="NME — নিউ মুকুল ইলেকট্রনিক্স", page_icon=str(HERE / "assets" / "nme_logo.svg"),
                   layout="wide", initial_sidebar_state="collapsed")

from core import auth, config, services as sv, ui  # noqa: E402
from core.storage import get_store  # noqa: E402
from core.ui import t  # noqa: E402
from views import admin, closing, dashboard, issues, parties, products, records, sales  # noqa: E402

ui.inject_css()
st.logo(str(HERE / "assets" / "nme_logo_wide.svg"), size="large", icon_image=str(HERE / "assets" / "nme_logo_wide.svg"))
store = get_store()

user_key = auth.current_user()
if not user_key:
    auth.login_screen()
    st.stop()

user = config.users()[user_key]
is_admin = user.get("role") == "admin"
shops = config.shops()

# ---- sidebar: who, which shop, language, logout -----------------------------
with st.sidebar:
    st.markdown(f"### {ui.app_name()}")
    st.markdown(f"👤 **{user.get('name', user_key)}**" + (f" · {t('অ্যাডমিন', 'Admin')}" if is_admin else ""))
    if is_admin or user.get("shop") == "all":
        names = {k: ui.shop_name(k) for k in shops}
        shop = st.segmented_control(t("দোকান", "Shop"), list(shops), format_func=names.get,
                                    default=st.session_state.get("shop_pick", list(shops)[0]), key="shop_pick")
        shop = shop or list(shops)[0]
    else:
        shop = user["shop"]
        st.markdown(f"🏪 {ui.shop_name(shop)}")
    lang = st.segmented_control(t("ভাষা", "Language"), ["বাংলা", "English"],
                                default="English" if ui.lang() == "en" else "বাংলা", key="lang_pick")
    st.session_state["lang"] = "en" if lang == "English" else "bn"
    if config.is_demo():
        st.caption(t("🧪 ডেমো মোড", "🧪 Demo mode"))
    if st.button(t("🚪 লগআউট", "🚪 Log out"), width="stretch"):
        auth.logout()
        st.rerun()

# ---- prepare the sheets once per session ----------------------------------
ready = st.session_state.setdefault("_ready", set())
if shop not in ready:
    try:
        with st.spinner(t("তথ্য আনা হচ্ছে…", "Loading…")):
            if store.kind == "local":
                for s in shops:
                    sv.ensure_ready(store, s)
                sv.seed_demo(store)
            else:
                sv.ensure_ready(store, config.products_shop())
                sv.ensure_ready(store, shop)
        ready.add(shop)
    except Exception as e:
        st.error(t("Google Sheet-এর সাথে যোগাযোগ হচ্ছে না। ইন্টারনেট দেখে পাতাটা আবার খুলুন।",
                   "Cannot reach Google Sheets. Check the internet and reload the page."))
        st.caption(str(e)[:300])
        st.stop()

ctx = sv.Ctx(store, shop, user_key, user)
st.session_state["_ctx"] = ctx

# ---- pages -------------------------------------------------------------------
try:
    n_issues = len(sv.open_issues(ctx))
except Exception:
    n_issues = 0
pages = {
    "sales": st.Page(sales.page, title=t("দিনের বিল", "Day bill"), icon="🧾", url_path="bill", default=True),
    "buyers": st.Page(parties.buyers_page, title=t("ক্রেতা ও বাকি", "Buyers & dues"), icon="👥", url_path="buyers"),
    "suppliers": st.Page(parties.suppliers_page, title=t("স্টক ইন", "Stock in"), icon="📦", url_path="suppliers"),
    "issues": st.Page(issues.page, title=t("পেমেন্ট সমস্যা", "Payment issues"),
                      icon="⚠️", url_path="issues"),
    "products": st.Page(products.page, title=t("পণ্য", "Products"), icon="🗂️", url_path="products"),
    "closing": st.Page(closing.page, title=t("দিন শেষ", "Day closing"), icon="🌙", url_path="closing"),
}
if is_admin:
    pages["records"] = st.Page(records.page, title=t("হিসাবের খাতা", "Records"), icon="📋", url_path="records")
    pages["dashboard"] = st.Page(dashboard.page, title=t("ড্যাশবোর্ড", "Dashboard"), icon="📊", url_path="dashboard")
    pages["admin"] = st.Page(admin.page, title=t("অ্যাডমিন", "Admin"), icon="⚙️", url_path="admin")
st.session_state["_pages"] = pages
st.session_state["_n_issues"] = n_issues   # shown as a red circle on the menu
st.navigation(list(pages.values()), position="top").run()
ui.issue_dialogs()  # the ⚠ "পেয়েছেন?" question, on every page
ui.focus_script()   # cursor jumps + 🎤 on note boxes, on every page
