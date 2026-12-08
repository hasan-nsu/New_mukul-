"""Login, lock after too many wrong passwords, automatic logout."""
from __future__ import annotations

import threading
import time

import bcrypt
import streamlit as st

from . import config
from .ui import t, app_name


@st.cache_resource
def _attempts():
    return {"lock": threading.Lock(), "fails": {}, "locked_until": {}}


def _is_locked(user: str) -> float:
    reg = _attempts()
    until = reg["locked_until"].get(user, 0)
    return max(0.0, until - time.time())


def _register_fail(user: str):
    reg = _attempts()
    with reg["lock"]:
        n = reg["fails"].get(user, 0) + 1
        reg["fails"][user] = n
        if n >= config.MAX_FAILED_LOGINS:
            reg["locked_until"][user] = time.time() + config.LOCK_MINUTES * 60
            reg["fails"][user] = 0


def _register_ok(user: str):
    reg = _attempts()
    with reg["lock"]:
        reg["fails"].pop(user, None)
        reg["locked_until"].pop(user, None)


def check_password(user: str, password: str) -> bool:
    u = config.users().get(user)
    if not u or not password:
        return False
    try:
        return bcrypt.checkpw(password.encode(), str(u["password_hash"]).encode())
    except Exception:
        return False


def current_user():
    a = st.session_state.get("auth")
    if not a:
        return None
    if time.time() - a["last"] > config.SESSION_TIMEOUT_MIN * 60:
        st.session_state.pop("auth", None)
        st.session_state["_timeout"] = True
        return None
    a["last"] = time.time()
    return a["user"]


def logout():
    keep = {"lang": st.session_state.get("lang", "bn")}
    st.session_state.clear()
    st.session_state.update(keep)


def login_screen():
    users = config.users()
    _, mid0, _ = st.columns([1, 1.6, 1])
    with mid0.container(key="login_card"):
        from .ui import LOGO_SVG
        big = LOGO_SVG.replace('width="42" height="42"', 'width="76" height="76"')
        st.markdown(f"<div style='display:flex;justify-content:center;margin-top:.2rem;filter:drop-shadow(0 8px 16px rgba(242,163,58,.35))'>{big}</div>"
                    f"<h1 style='text-align:center;margin:.3rem 0 0;font-family:Inter;letter-spacing:.08em;color:#0E4D4A'>NME</h1>"
                    f"<h3 style='text-align:center;margin:0;color:#0E4D4A'>{app_name()}</h3>", unsafe_allow_html=True)
        st.markdown(f"<p style='text-align:center' class='nm-muted'>{t('দোকানের হিসাব', 'Shop accounts')}</p>",
                    unsafe_allow_html=True)
        lang = st.segmented_control(" ", ["বাংলা", "English"],
                                    default="English" if st.session_state.get("lang") == "en" else "বাংলা",
                                    key="login_lang", label_visibility="collapsed")
        st.session_state["lang"] = "en" if lang == "English" else "bn"

        if st.session_state.pop("_timeout", False):
            st.info(t("অনেকক্ষণ ব্যবহার না করায় লগআউট হয়েছে। আবার লগইন করুন।",
                      "You were logged out after a period of no use. Please log in again."))
        if config.is_demo():
            st.warning(t("🧪 ডেমো মোড — সব পাসওয়ার্ড: 1234। আসল ডেটা Google Sheet-এ যাবে না।",
                         "🧪 Demo mode — every password is 1234. Nothing goes to Google Sheets."))

        st.markdown(f"**{t('আপনি কে?', 'Who are you?')}**")
        cols = st.columns(len(users))
        sel = st.session_state.get("login_user")
        for i, (k, u) in enumerate(users.items()):
            if cols[i].button(u.get("name", k), key=f"lu_{k}", width="stretch",
                              type="primary" if sel == k else "secondary"):
                st.session_state["login_user"] = k
                st.rerun()
        if not sel:
            return
        with st.form("login_form", clear_on_submit=True):
            pw = st.text_input(t("পাসওয়ার্ড", "Password"), type="password")
            ok = st.form_submit_button(t("🔓 লগইন", "🔓 Log in"), type="primary", width="stretch")
        if ok:
            wait = _is_locked(sel)
            if wait > 0:
                st.error(t(f"অনেকবার ভুল পাসওয়ার্ড। {int(wait // 60) + 1} মিনিট পরে চেষ্টা করুন।",
                           f"Too many wrong passwords. Try again in {int(wait // 60) + 1} minutes."))
            elif check_password(sel, pw):
                _register_ok(sel)
                st.session_state["auth"] = {"user": sel, "last": time.time()}
                st.session_state.pop("login_user", None)
                st.rerun()
            else:
                _register_fail(sel)
                st.error(t("❌ পাসওয়ার্ড ভুল।", "❌ Wrong password."))
