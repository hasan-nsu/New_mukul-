"""Shared screen parts: language, numbers, NME look, product search and
buttons, bill lines, focus jumps."""
from __future__ import annotations

import re

import streamlit as st
import streamlit.components.v1 as components

from . import config, services as sv
from .storage import SaveError

BN_DIGITS = str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")


# --------------------------------------------------------------------------
# language & numbers
# --------------------------------------------------------------------------
def lang() -> str:
    return st.session_state.get("lang", "bn")


def t(bn: str, en: str) -> str:
    return en if lang() == "en" else bn


def digits(s) -> str:
    s = str(s)
    return s.translate(BN_DIGITS) if lang() == "bn" else s


def ascii_digits(s) -> str:
    return str(s).translate(str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789"))


def _group(n: int) -> str:
    """Bangladeshi grouping: 12,34,567"""
    s = str(abs(n))
    if len(s) <= 3:
        out = s
    else:
        head, tail = s[:-3], s[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        out = ",".join(parts) + "," + tail
    return ("-" if n < 0 else "") + out


def money(x) -> str:
    return "৳" + digits(_group(int(round(sv.num(x)))))


def qty(x) -> str:
    v = sv.num(x)
    return digits(int(v) if v == int(v) else v)


def date_label(d: str, with_day=False) -> str:
    try:
        from datetime import date as _d
        y, m, dd = (int(x) for x in d.split("-"))
        months = ["জানুয়ারি", "ফেব্রুয়ারি", "মার্চ", "এপ্রিল", "মে", "জুন", "জুলাই", "আগস্ট",
                  "সেপ্টেম্বর", "অক্টোবর", "নভেম্বর", "ডিসেম্বর"]
        days = ["সোমবার", "মঙ্গলবার", "বুধবার", "বৃহস্পতিবার", "শুক্রবার", "শনিবার", "রবিবার"]
        if lang() == "en":
            s = _d(y, m, dd).strftime("%d %b %Y")
            return s + (_d(y, m, dd).strftime(" · %A") if with_day else "")
        s = f"{digits(dd)} {months[m - 1]} {digits(y)}"
        if with_day:
            s += " · " + ("আজ" if d == sv.today() else days[_d(y, m, dd).weekday()])
        return s
    except Exception:
        return d


def shop_name(key: str) -> str:
    s = config.shops().get(key, {})
    return s.get("name_en" if lang() == "en" else "name", key)


def app_name() -> str:
    return t(config.APP_NAME, config.APP_NAME_EN)


def search_label(r) -> str:
    """Product name plus extra words so 'walton 56', 'ceiling', 'ওয়ালটন' all match."""
    extra = [config.CATEGORY_EN.get(r["category"], ""), ascii_digits(r["size"]),
             config.BRAND_BN.get(str(r["brand"]).lower(), "")]
    extra = " ".join(x for x in extra if x)
    return f"{r['name']}   ·  {extra}" if extra else r["name"]


# --------------------------------------------------------------------------
# colours per fan type
# --------------------------------------------------------------------------
CAT_COLORS = [  # (strong, light background, border)
    ("সিলিং ফ্যান", "#1D5FA8", "#EAF2FC", "#C9DDF5"),
    ("টেবিল ফ্যান", "#1E7A44", "#EAF7EF", "#C5E7D2"),
    ("স্ট্যান্ড ফ্যান", "#6B3FB0", "#F3EDFC", "#DCCDF4"),
    ("চার্জার ফ্যান", "#9A5B00", "#FFF4DF", "#F5DDA8"),
    ("ওয়াল ফ্যান", "#A3124F", "#FDEDF3", "#F4C9DA"),
    ("এগজস্ট ফ্যান", "#3D5266", "#EEF2F6", "#D3DCE5"),
]
OTHER_COLOR = ("অন্যান্য", "#4B5856", "#F4F6F6", "#DDE3E2")
CAT_DOTS = ["🔵", "🟢", "🟣", "🟠", "🔴", "⚫", "⚪"]   # same order as the colours, for the search list


def cat_code(cat: str) -> int:
    for i, c in enumerate(CAT_COLORS):
        if c[0] == cat:
            return i
    return len(CAT_COLORS)


def cat_color(cat: str):
    i = cat_code(cat)
    return CAT_COLORS[i] if i < len(CAT_COLORS) else OTHER_COLOR


def badge(cat: str) -> str:
    c = cat_color(cat)
    return (f"<span style='display:inline-block;font-size:.78rem;font-weight:700;color:#fff;background:{c[1]};"
            f"padding:1px 9px;border-radius:999px;white-space:nowrap'>{cat}</span>")


def tag(text: str, fg="#0E4D4A", bg="#E2F0EB") -> str:
    return (f"<span style='display:inline-block;font-size:.8rem;font-weight:600;color:{fg};background:{bg};"
            f"padding:1px 9px;border-radius:999px;white-space:nowrap'>{text}</span>")


# --------------------------------------------------------------------------
# the NME look
# --------------------------------------------------------------------------
LOGO_SVG = """<svg width="42" height="42" viewBox="0 0 42 42" xmlns="http://www.w3.org/2000/svg"><rect width="42" height="42" rx="12" fill="#F2A33A"/><g fill="#0E4D4A"><path d="M21 21c-1-6 1-11 5-12 3 0 3 4 0 7z"/><path d="M21 21c6-1 10 2 10 6-1 3-5 2-7-1z"/><path d="M21 21c-4 5-9 6-12 3-1-3 2-5 6-4z"/></g><circle cx="21" cy="21" r="3.2" fill="#fff"/></svg>"""


def _cat_css() -> str:
    rules = []
    for i, (_, strong, light, border) in enumerate(CAT_COLORS + [OTHER_COLOR]):
        for pre in ("pb", "pbuy"):
            rules.append(
                f"[class*='st-key-{pre}_c{i}_'] button{{background:{light}!important;border:1.5px solid {border}!important;"
                f"color:#13201F!important;text-align:left!important;justify-content:flex-start!important}}"
                f"[class*='st-key-{pre}_c{i}_'] button p:first-child{{color:{strong}}}"
                f"[class*='st-key-{pre}_c{i}_'] button:hover{{border-color:{strong}!important}}")
        # category filter pills: 1 = সব, then the categories in order
        rules.append(
            f".st-key-cat_pills button:nth-of-type({i + 2}){{border-color:{border}!important;background:{light}!important;color:{strong}!important;font-weight:600}}"
            f".st-key-cat_pills button:nth-of-type({i + 2})[aria-checked='true']{{background:{strong}!important;color:#fff!important;border-color:{strong}!important}}")
    return "".join(rules)


CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Hind+Siliguri:wght@400;500;600;700&family=Inter:wght@400;600;700&display=swap');
/* Bangla digits come from NMDigits (clear shapes, set up in .streamlit/config.toml) */
html, body, .stMarkdown, button, input, textarea, label, p {
  font-family: 'NMDigits', 'Hind Siliguri', 'Inter', system-ui, sans-serif !important;
}
[data-testid="stIconMaterial"], .material-symbols-rounded, [class*="material-symbols"] {
  font-family: 'Material Symbols Rounded' !important;
}
.stApp {background:#E8F3EE;}
header[data-testid="stHeader"] {background:#0E4D4A; height:3.6rem;}
header[data-testid="stHeader"] a, header[data-testid="stHeader"] span, header[data-testid="stHeader"] p {color:#D5E6E3 !important;}
header[data-testid="stHeader"] a[aria-current="page"] {background:rgba(255,255,255,.16) !important;}
header[data-testid="stHeader"] a[aria-current="page"] span, header[data-testid="stHeader"] a[aria-current="page"] p {color:#fff !important; font-weight:700;}
header[data-testid="stHeader"] button {color:#fff !important;}
[data-testid="stLogo"], [data-testid="stHeaderLogo"] {height:2.6rem !important; max-width:none !important;}
.block-container {padding-top: 4.4rem; padding-bottom: 1.5rem; max-width: 1600px;}
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) {background:#fff;}
div[data-testid="stVerticalBlockBorderWrapper"] {border-radius:16px;}
.nm-card div[data-testid="stVerticalBlockBorderWrapper"] {background:#fff;}
div.stButton > button {min-height: 2.8rem; border-radius: 11px; transition: transform .12s ease, box-shadow .15s ease;}
div.stButton > button:hover {transform: translateY(-1px); box-shadow: 0 6px 16px rgba(14,77,74,.12);}
div.stButton > button:active {transform: scale(.97);}
div.stButton > button p {font-size: 1rem; font-weight: 600; line-height: 1.3;}
div.stButton > button[kind="primary"] {background:#0E4D4A; border-color:#0E4D4A;}
div.stButton > button[kind="primary"]:hover {background:#0B3F3C;}
[data-testid="stFormSubmitButton"] button[kind*="primary"] {background:#0E4D4A; border-color:#0E4D4A; min-height:2.8rem; border-radius:11px;}
[data-testid="stMetricValue"] {font-size: 1.55rem;}
.nm-total {font-size: 2rem; font-weight: 700; line-height:1.1;}
.nm-due {color: #B3261E; font-weight: 700;}
.nm-ok {color: #14663F; font-weight: 700;}
.nm-muted {color: #5B6B69; font-size: .9rem;}
.nm-title {font-weight:600; font-size:1.02rem; line-height:1.3;}
.nm-low {color:#C62828; font-weight:700; font-size:.92rem;}
[class*="st-key-iss_"] button {width:2.6rem; min-height:2.5rem; padding:0;}
[class*="st-key-iss_on_"] button {background:#FFF1D6 !important; border:1.5px solid #E07A00 !important; color:#B85C00 !important;}
[class*="st-key-iss_off_"] button {background:#E8F5EE !important; border:1.5px solid #9FD0B3 !important; color:#14663F !important; font-weight:700;}
[class*="st-key-iss_ok_"] button {background:#E8F5EE !important; border:1.5px solid #9FD0B3 !important; color:#14663F !important; font-weight:700;}
[class*="st-key-liss_on_"] button {background:#FFF1D6 !important; border:1.5px solid #E07A00 !important; color:#B85C00 !important;}
[class*="st-key-liss_off_"] button {background:#E8F5EE !important; border:1.5px solid #9FD0B3 !important; color:#14663F !important;}
[class*="st-key-liss_ok_"] button {background:#E8F5EE !important; border:1.5px solid #9FD0B3 !important; color:#14663F !important;}
[class*="st-key-part_"] button {background:#E2F0EB !important; border:1.5px solid #B9D8CC !important;}
[class*="st-key-rm_"] button {background:#FDECEA !important; border:0 !important; color:#B3261E !important; width:2.6rem; min-height:2.5rem; padding:0;}
[class*="st-key-qm_"] button, [class*="st-key-qp_"] button {min-height:2.5rem; font-size:1.25rem; padding:0; background:#F1F5F4;}
[class*="st-key-line_"] {transition: background .3s ease;}
.st-key-nm_js {height:0; overflow:hidden; margin:0 !important;}
.nm-mic {position:absolute; right:6px; top:50%; transform:translateY(-50%); width:34px; height:34px; border-radius:50%;
  border:0; background:#E2F0EB; color:#0E4D4A; display:grid; place-items:center; cursor:pointer; z-index:2;}
.nm-mic:hover {background:#CFE6DD;}
li[role="option"][aria-selected="true"], li[role="option"]:hover {outline:2px solid #0E4D4A; outline-offset:-2px; filter:brightness(.96);}
.nm-mic.on {background:#D32F2F; color:#fff; animation: nmPulse 1s ease-in-out infinite;}
@keyframes nmPulse {50%{box-shadow:0 0 0 6px rgba(211,47,47,.25)}}
[class*="st-key-pb"] button p {white-space: normal !important; overflow: visible !important; text-overflow: clip !important;}
[class*="st-key-pr_"] button {display:none !important;}
/* quantity: one box, small ▲ ▼ inside on the right */
[class*="st-key-qt_"] [data-baseweb="input"] > div:last-child, [class*="st-key-qt_"] [data-testid="stNumberInputContainer"] > div:last-child {
  display:flex !important; flex-direction:column !important; width:1.7rem; min-width:1.7rem; height:100%; padding:0 !important;
  border-left:1px solid #E3EAE8; overflow:hidden;}
[class*="st-key-qt_"] button[data-testid="stNumberInputStepUp"], [class*="st-key-qt_"] button[data-testid="stNumberInputStepDown"] {
  flex:1 1 50%; width:100% !important; min-height:0 !important; height:auto !important; padding:0 !important; margin:0 !important;
  border:0 !important; border-radius:0 !important; background:#F1F5F4 !important; color:#0E4D4A !important; display:grid !important; place-items:center;}
[class*="st-key-qt_"] button[data-testid="stNumberInputStepUp"] {order:1; border-bottom:1px solid #E3EAE8 !important;}
[class*="st-key-qt_"] button[data-testid="stNumberInputStepDown"] {order:2;}
[class*="st-key-qt_"] button[data-testid^="stNumberInputStep"] svg {display:none !important;}
[class*="st-key-qt_"] button[data-testid="stNumberInputStepUp"]::before {content:"▲"; font-size:.6rem; line-height:1;}
[class*="st-key-qt_"] button[data-testid="stNumberInputStepDown"]::before {content:"▼"; font-size:.6rem; line-height:1;}
[class*="st-key-qt_"] button[data-testid^="stNumberInputStep"]:hover {background:#DCEFE6 !important;}
[class*="st-key-qt_"] button[data-testid^="stNumberInputStep"]:disabled {opacity:.35;}
[class*="st-key-qt_"] input {text-align:center; font-weight:700; font-size:1.15rem; padding:0 2px;}
[class*="st-key-pr_"] input {font-size:1.1rem; font-weight:700;}
[class*="st-key-who_"] button {justify-content:space-between;}
/* --- product line: one clear card --- */
[class*="st-key-line_"] {background:#fff !important; border:1px solid #DCE8E4 !important; border-radius:14px !important;
  box-shadow:0 1px 2px rgba(14,77,74,.05), 0 4px 14px rgba(14,77,74,.05); padding:.85rem 1rem .8rem 1.05rem !important; gap:.6rem !important;}
[class*="st-key-line_"]:hover {box-shadow:0 2px 4px rgba(14,77,74,.07), 0 8px 22px rgba(14,77,74,.09);}
.nm-lhead {display:flex; justify-content:space-between; align-items:flex-start; gap:12px; padding:2px 2px 4px; line-height:1.7;}
.nm-lhead > div:first-child {display:flex; flex-wrap:wrap; align-items:center; gap:4px 6px;}
.nm-lhead .nm-pill {margin:0;}
.nm-lnote {font-size:.84rem; color:#5B4A00; background:#FFF8DC; border:1px solid #F1E2A6; border-radius:8px; padding:1px 8px; display:inline-block;}
[class*="st-key-line_"] [data-testid="stMarkdownContainer"] {margin-bottom:0 !important;}
[class*="st-key-line_"] [data-testid="stElementContainer"]:has(.nm-lhead) {margin-bottom:.15rem;}
.nm-ltot {font-weight:700; font-size:1.2rem; color:#0E4D4A; white-space:nowrap; font-variant-numeric:tabular-nums;}
.nm-ltot-0 {color:#A9B7B4; font-weight:600;}
[class*="st-key-line_"] input {background:#F6FAF8 !important;}
[class*="st-key-line_"] [data-baseweb="input"], [class*="st-key-line_"] [data-baseweb="base-input"] {border-radius:10px !important;}
[class*="st-key-line_"] [class*="st-key-pr_"] input {background:#fff !important; color:#0E4D4A;}
[class*="st-key-line_"] [class*="st-key-pr_"] [data-baseweb="input"] {border:1.5px solid #9CC9B8 !important;}
[class*="st-key-line_"] [class*="st-key-pr_"] input::placeholder {color:#7FA69A; font-weight:600;}
[class*="st-key-line_"] [class*="st-key-qt_"] input {background:#fff !important;}
[class*="st-key-line_"] div.stButton > button {min-height:2.5rem;}
[class*="st-key-line_"] [class*="st-key-iss_"] button, [class*="st-key-line_"] [class*="st-key-rm_"] button {width:2.7rem !important; min-width:2.7rem;}
.nm-title {color:#16302E;}
.nm-pill {display:inline-block; font-size:.8rem; font-weight:600; border-radius:8px; padding:1px 9px; margin:2px 0 2px 4px;
  border:1px solid; white-space:nowrap; vertical-align:middle; line-height:1.55;}
.nm-pill-ok {background:#E8F5EE; color:#14663F; border-color:#B7DDC6;}
.nm-pill-due {background:#FDECEA; color:#B3261E; border-color:#F2B8B5; font-weight:700;}
[class*="st-key-liss_"] button {min-height:2.1rem !important; padding:2px 14px !important; border-radius:9px !important; width:auto !important; margin-left:auto; display:flex;}
[class*="st-key-liss_"] button p {font-size:.88rem !important;}
/* ================= design polish (look only) ================= */
/* top menu: current page gets a saffron underline */
header[data-testid="stHeader"] a {border-radius:10px !important; transition:background .15s ease;}
header[data-testid="stHeader"] a:hover {background:rgba(255,255,255,.09) !important;}
header[data-testid="stHeader"] a[aria-current="page"] {box-shadow: inset 0 -3px 0 #F2A33A;}
a[data-nm-badge]::after {content:attr(data-nm-badge); display:inline-grid; place-items:center; min-width:1.3rem; height:1.3rem;
  padding:0 5px; margin-left:6px; border-radius:999px; background:#E5484D; color:#fff; font-size:.74rem; font-weight:700;
  line-height:1.3rem; box-shadow:0 0 0 2px #0E4D4A; animation:nmPop .4s ease both;}
@keyframes nmPop {0%{transform:scale(.4)} 70%{transform:scale(1.15)} 100%{transform:none}}
.nm-badge {display:inline-grid; place-items:center; min-width:1.25rem; height:1.25rem; padding:0 5px; margin-left:6px;
  border-radius:999px; background:#E5484D; color:#fff !important; font-size:.72rem; font-weight:700; line-height:1;
  box-shadow:0 0 0 2px #0E4D4A; vertical-align:middle;}
/* page fade-in */
.block-container {animation: nmIn .35s ease both;}
/* white cards: soft shadow, same corners everywhere */
div[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) {
  border-color:#DCE8E4 !important; box-shadow:0 1px 2px rgba(14,77,74,.04), 0 6px 20px rgba(14,77,74,.05);}
/* number boxes at the top of pages */
[data-testid="stMetric"] {background:#fff; border:1px solid #DCE8E4; border-left:4px solid #0E4D4A; border-radius:14px;
  padding:.7rem 1rem; box-shadow:0 1px 2px rgba(14,77,74,.04), 0 6px 18px rgba(14,77,74,.05);}
[data-testid="stMetricLabel"] p {color:#5B6B69 !important; font-size:.9rem !important;}
[data-testid="stMetricValue"] {color:#13201F; font-weight:700;}
/* messages */
[data-testid="stAlert"] {border-radius:12px;}
[data-testid="stAlertContentSuccess"], [data-testid="stAlertContentError"], [data-testid="stAlertContentWarning"], [data-testid="stAlertContentInfo"] {font-weight:500;}
[data-testid="stToast"] {border-radius:12px; border-left:4px solid #1b7f4b; box-shadow:0 10px 30px rgba(14,77,74,.18);}
/* inputs */
[data-baseweb="input"], [data-baseweb="select"] > div, [data-baseweb="textarea"] {border-radius:10px !important;}
[data-baseweb="input"]:focus-within, [data-baseweb="select"] > div:focus-within {box-shadow:0 0 0 3px rgba(27,127,75,.15);}
/* expanders */
[data-testid="stExpander"] details {border-radius:12px !important; border-color:#DCE8E4 !important; background:#fff;}
[data-testid="stExpander"] summary:hover {background:#F4FAF7;}
/* segmented buttons and pills */
[data-testid="stButtonGroup"] button[aria-checked="true"], [data-testid="stButtonGroup"] button[kind*="Active"] {font-weight:700;}
/* tables */
[data-testid="stDataFrame"] {border:1px solid #DCE8E4; border-radius:12px; overflow:hidden; background:#fff;}
/* product buttons */
[class*="st-key-pb_"] button, [class*="st-key-pbuy_"] button {border-radius:12px !important; text-align:left; justify-content:flex-start;
  box-shadow:0 1px 2px rgba(14,77,74,.05);}
[class*="st-key-pb_"] button p, [class*="st-key-pbuy_"] button p {text-align:left;}
/* bill footer: one clear bar */
.st-key-bill_foot {background:#F1F8F5 !important; border:1px solid #CFE3DA !important; border-radius:14px !important; padding:.7rem 1rem !important;}
/* "who bought what" cards */
[class*="st-key-sumcard_"] {border-left:4px solid #1b7f4b !important;}
[class*="st-key-sumcard_"][class*="_due"] {border-left-color:#B3261E !important;}
/* money received rows (দিন শেষ) */
.nm-mrow {display:flex; justify-content:space-between; align-items:flex-start; gap:10px; padding:8px 10px; margin:6px 0;
  background:#fff; border:1px solid #DCE8E4; border-left:4px solid #1b7f4b; border-radius:10px;}
.nm-mamt {font-weight:700; color:#14663F; white-space:nowrap; font-size:1.05rem;}
/* empty pages */
.nm-empty {text-align:center; padding:42px 12px; color:#5B6B69;}
.nm-empty .nm-empty-ic {width:64px; height:64px; margin:0 auto 10px; border-radius:50%; background:#E2F0EB;
  display:grid; place-items:center; font-size:30px;}
.nm-empty b {display:block; color:#16302E; font-size:1.05rem; margin-bottom:2px;}
/* login */
.st-key-login_card {background:#fff !important; border:1px solid #DCE8E4 !important; border-radius:22px !important;
  padding:1.4rem 1.6rem 1.6rem !important; box-shadow:0 20px 50px rgba(14,77,74,.12); margin-top:1.2rem;}
[class*="st-key-lu_"] button {min-height:4.2rem !important; border-radius:16px !important;}
[class*="st-key-lu_"] button p {font-size:1.05rem !important;}
/* phone: keep a product line compact */
@media (max-width: 640px) {
  .block-container {padding-left:.6rem; padding-right:.6rem;}
  [class*="st-key-line_"] [data-testid="stHorizontalBlock"] {flex-wrap:wrap !important; gap:.4rem !important;}
  [class*="st-key-line_"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {flex:1 1 2.9rem !important; min-width:2.9rem !important; width:auto !important;}
  [class*="st-key-line_"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:first-child {flex-basis:100% !important;}
  [class*="st-key-line_"] [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:nth-child(5) {flex-basis:7rem !important;}
}
@keyframes nmIn {from{opacity:0; transform:translateY(8px)} to{opacity:1; transform:none}}
@keyframes nmFlash {0%{box-shadow:0 0 0 4px rgba(46,160,110,.45); background:#E3F6EC} 100%{box-shadow:0 0 0 0 rgba(46,160,110,0)}}
@keyframes nmGlow {50%{box-shadow:0 0 0 5px rgba(211,47,47,.45); border-color:#D32F2F}}
@keyframes nmSpin {to{transform:rotate(360deg)}}
[data-testid="stLogo"]:hover {animation: nmSpin 1.6s linear infinite;}
@media (prefers-reduced-motion: reduce) {*{animation:none !important; transition:none !important}}
</style>
"""


def inject_css():
    st.markdown(CSS + "<style>" + _cat_css() + "</style>", unsafe_allow_html=True)


def extra_css(css: str):
    if css:
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def flash_show():
    f = st.session_state.pop("_flash", None)
    if f:
        kind, msg = f
        (st.success if kind == "ok" else st.error)(msg)
        if kind == "ok":
            st.toast(msg)


def flash(kind: str, msg: str):
    st.session_state["_flash"] = (kind, msg)


def empty_state(icon: str, title: str, hint: str = ""):
    """A friendly picture + one line instead of a blank space."""
    st.markdown(f"<div class='nm-empty'><div class='nm-empty-ic'>{icon}</div><b>{title}</b>{hint}</div>",
                unsafe_allow_html=True)


def save_failed_msg():
    st.error(t("❌ সেভ হয়নি — ইন্টারনেট সমস্যা। একটু পরে আবার চেষ্টা করুন। (লেখা সব রাখা আছে)",
               "❌ Not saved — internet problem. Try again in a moment. (Your entry is kept)"))


def ctx() -> sv.Ctx:
    return st.session_state["_ctx"]


# --------------------------------------------------------------------------
# focus jumps (cursor to the price box; Enter in a price box -> search box)
# --------------------------------------------------------------------------
# Runs inside the page itself (not the hidden frame), so it keeps working
# after Streamlit redraws: Enter-in-price jump and the 🎤 buttons on note boxes.
PAGE_JS = r"""
(function(){
  if (window.__nmPage) return; window.__nmPage = true;
  var d = document;
  // Enter in a price box -> back to the product search
  d.addEventListener('keydown', function(e){
    if (e.key !== 'Enter') return;
    var box = e.target && e.target.closest && e.target.closest('[class*="st-key-pr_"]');
    if (!box) return;
    e.target.blur();
    var go = function(n){ var s = d.querySelector('.st-key-search input'); if (s) s.focus(); if (n > 0) setTimeout(function(){ go(n - 1); }, 400); };
    setTimeout(function(){ go(3); }, 150);
  }, true);

  // 🎤 voice typing for note boxes (Chrome / Edge)
  var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  var NOTE = '[class*="st-key-nt_"] input, [class*="_note"] input, [class*="st-key-ex_newcat"] input';
  var setVal = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
  window.__nmInsert = function(el, text){
    el.focus();
    var v = el.value ? (el.value.replace(/\s+$/, '') + ' ' + text) : text;
    setVal.call(el, v);
    el.dispatchEvent(new Event('input', {bubbles: true}));
    setTimeout(function(){ el.blur(); }, 50);   // blur = save
  };
  function addMic(el){
    if (!SR || el.disabled || el.dataset.nmMic) return;
    var wrap = el.closest('[data-baseweb="input"]') || el.parentElement;
    if (!wrap) return;
    el.dataset.nmMic = '1';
    wrap.style.position = 'relative';
    el.style.paddingRight = '44px';
    var b = d.createElement('button');
    b.type = 'button'; b.className = 'nm-mic'; b.title = 'বলুন / Speak'; b.setAttribute('aria-label', 'বলে লিখুন');
    b.innerHTML = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg>';
    b.addEventListener('mousedown', function(e){ e.preventDefault(); });
    b.addEventListener('click', function(e){
      e.preventDefault(); e.stopPropagation();
      if (b.classList.contains('on')) { try { b._rec.stop(); } catch(err) {} return; }
      var rec = new SR();
      rec.lang = d.documentElement.getAttribute('data-nm-lang') || 'bn-BD';
      rec.interimResults = false; rec.maxAlternatives = 1;
      b._rec = rec; b.classList.add('on');
      rec.onresult = function(ev){ var txt = ev.results[0][0].transcript; if (txt) window.__nmInsert(el, txt); };
      rec.onerror = function(){ b.classList.remove('on'); };
      rec.onend = function(){ b.classList.remove('on'); };
      try { rec.start(); } catch(err) { b.classList.remove('on'); }
    });
    wrap.appendChild(b);
  }
  // colour the rows of the product search list by fan type
  var CATS = __NM_CATS__;
  function colourOptions(){
    d.querySelectorAll('[role="option"]').forEach(function(o){
      var txt = (o.textContent || '').trim(), hit = null;
      for (var i = 0; i < CATS.length; i++) { if (txt.indexOf(CATS[i][0]) === 0) { hit = CATS[i]; break; } }
      if (hit) {
        o.style.color = hit[1]; o.style.backgroundColor = hit[2]; o.style.fontWeight = '600';
        o.style.borderBottom = '1px solid #fff'; o.dataset.nmCol = '1';
      } else if (o.dataset.nmCol) {
        o.style.color = ''; o.style.backgroundColor = ''; o.style.fontWeight = ''; o.style.borderBottom = ''; delete o.dataset.nmCol;
      }
    });
  }
  // red circle with the number of open payment issues on the menu
  function badge(){
    var n = d.documentElement.getAttribute('data-nm-issues') || '';
    d.querySelectorAll('header a[href$="/issues"], [data-testid="stSidebarNav"] a[href$="/issues"]').forEach(function(a){
      if ((a.dataset.nmBadge || '') !== n) { if (n) a.dataset.nmBadge = n; else delete a.dataset.nmBadge; }
    });
  }
  function scan(){ d.querySelectorAll(NOTE).forEach(addMic); colourOptions(); badge(); }
  new MutationObserver(function(){ scan(); }).observe(d.body, {childList: true, subtree: true});
  scan();
})();
"""


def focus_script():
    import json
    target = st.session_state.pop("_focus", "")
    voice_lang = "en-US" if lang() == "en" else "bn-BD"
    n_iss = st.session_state.get("_n_issues", 0)
    cats = [[name, strong, light] for name, strong, light, _ in CAT_COLORS + [OTHER_COLOR]]
    js = """
<script>
const d = window.parent.document;
d.documentElement.setAttribute('data-nm-lang', %s);
d.documentElement.setAttribute('data-nm-issues', %s);
if (!d.getElementById('nm-page-js')) {
  const s = d.createElement('script'); s.id = 'nm-page-js'; s.textContent = %s; d.head.appendChild(s);
}
const target = %s;
if (target) {
  let tries = 0;
  const go = function(){
    const el = d.querySelector('.st-key-' + target + ' input');
    if (el) { el.focus(); el.scrollIntoView({block:'nearest'}); }
    else if (tries++ < 20) setTimeout(go, 100);
  };
  setTimeout(go, 120);
}
</script>""" % (json.dumps(voice_lang), json.dumps(qty(n_iss) if n_iss else ""), json.dumps(PAGE_JS.replace("__NM_CATS__", json.dumps(cats, ensure_ascii=False))),
       json.dumps(target) if target else "null")
    with st.container(key="nm_js"):
        if hasattr(st, "iframe"):
            st.iframe(js, height=1)
        else:
            components.html(js, height=0)


def focus(key: str):
    st.session_state["_focus"] = key


# --------------------------------------------------------------------------
# product search (dropdown: type, ↑ ↓, Enter) and coloured product buttons
# --------------------------------------------------------------------------
def product_search(c: sv.Ctx, on_pick, key="search"):
    p = sv.products(c)
    if not len(p):
        st.info(t("এখনো কোনো পণ্য নেই। **পণ্য** পাতায় পণ্য যোগ করুন।",
                  "No products yet. Add products on the **Products** page."))
        return
    labels = {r["id"]: search_label(r) for _, r in p.iterrows()}

    def changed():
        pid = st.session_state.get(key)
        if pid:
            st.session_state[key] = None
            on_pick(pid)

    st.selectbox(t("🔍 পণ্য খুঁজুন", "🔍 Search product"), options=list(labels),
                 format_func=lambda x: labels.get(x, x), index=None, key=key, on_change=changed,
                 placeholder=t("লিখুন: walton, ৫৬, চার্জার…  (↑ ↓ দিয়ে বাছুন, Enter)",
                               "Type: walton, 56, charger…  (↑ ↓ to choose, Enter)"))


def product_buttons(c: sv.Ctx, on_pick, key="pb", height=520):
    p = sv.products(c)
    if not len(p):
        return
    cats = [t("সব", "All")] + [x[0] for x in CAT_COLORS] + [OTHER_COLOR[0]]
    pick = st.pills(t("ধরন", "Type"), cats, default=cats[0], key="cat_pills", label_visibility="collapsed") or cats[0]
    known = [x[0] for x in CAT_COLORS]
    if pick == OTHER_COLOR[0]:
        p = p[~p["category"].isin(known)]
    elif pick != cats[0]:
        p = p[p["category"] == pick]
    stock = sv.stock(c)
    order = {pid: i for i, pid in enumerate(sv.best_sellers(c, n=500))}
    p = p.assign(_o=sv.nmap(p["id"], order, 9999)).sort_values(["_o", "name"])
    faded = []
    with st.container(height=height, border=False):
        cols = st.columns(2)
        for i, (_, r) in enumerate(p.iterrows()):
            have = stock.get(r["id"], 0)
            mn = sv.num(r.get("min_stock", 0))
            if have <= 0:
                faded.append(f".st-key-{key}_c{cat_code(r['category'])}_{r['id']} button{{opacity:.62}}")
                st_txt = "🔴 :red[**" + t("স্টক নেই", "Out of stock") + "**]"
            elif have <= mn:
                st_txt = "🟠 :orange[**" + t(f"স্টক {qty(have)} · কম", f"Stock {qty(have)} · low") + "**]"
            else:
                st_txt = "🟢 :green[**" + t(f"স্টক {qty(have)}", f"Stock {qty(have)}") + "**]"
            label = f"{r['category']}  \n**{sv.product_title(r)}**  \n{st_txt}"
            cols[i % 2].button(label, key=f"{key}_c{cat_code(r['category'])}_{r['id']}", width="stretch",
                               on_click=on_pick, args=(r["id"],))
    extra_css("".join(faded))


# --------------------------------------------------------------------------
# one line of a bill (works for saved sale lines and for a purchase cart)
# --------------------------------------------------------------------------
def line_row(lid: str, cat: str, title: str, who: str, qty_v, price_v, note_v, issue: bool,
             cost: float, editable: bool, on_qty, on_price, on_note, on_issue, on_remove,
             show_issue=True, price_label=None, check_low=True, sub: str = ""):
    """Draws one item line. Callbacks receive the new value."""
    css = []
    state = issue if isinstance(issue, str) else ("open" if issue else "none")
    issue = state == "open"
    low = check_low and cost > 0 and sv.num(price_v) > 0 and sv.num(price_v) < cost
    if st.session_state.get("_fresh") == lid:
        css.append(f".st-key-line_{lid}{{animation:nmIn .35s ease both, nmFlash 1.4s ease both}}")
    if issue:
        css.append(f".st-key-line_{lid}{{background:#FFFAF0 !important;border-color:#F0C98A !important}}")
    elif state == "solved":
        css.append(f".st-key-line_{lid}{{background:#F3FAF5 !important;border-color:#CFE6D8 !important}}")
    if low:
        css.append(f".st-key-pr_{lid} input{{border:2px solid #D32F2F !important;color:#C62828}}"
                   f".st-key-line_{lid}{{background:#FFF5F5 !important;border-color:#F2B8B5 !important}}")
        if st.session_state.get("_glow") == lid:
            css.append(f".st-key-pr_{lid} [data-baseweb='input']{{animation:nmGlow 1s ease-in-out 3; border-radius:8px}}")
    col = cat_color(cat)
    css.append(f".st-key-line_{lid}{{border-left:5px solid {col[1]} !important}}")
    extra_css("".join(css))
    with st.container(border=True, key=f"line_{lid}"):
        who_html = (" " + tag(who)) if who and who != sv.NORMAL else ""
        sub_html = f" <span class='nm-muted'>· {sub}</span>" if sub else ""
        line_total = sv.num(qty_v) * sv.num(price_v)
        tot_cls = "nm-ltot" if line_total > 0 else "nm-ltot nm-ltot-0"
        st.markdown(f"<div class='nm-lhead'><div>{badge(cat)} <span class='nm-title'>{title}</span>{who_html}{sub_html}</div>"
                    f"<div class='{tot_cls}'>{money(line_total)}</div></div>", unsafe_allow_html=True)
        n, qv, pr, cbtn, d = st.columns([4.0, 1.45, 2.0, 0.72, 0.72], vertical_alignment="center", gap="small")
        if show_issue:
            kname = {"open": "on", "none": "off", "solved": "ok"}[state]
            cbtn.button("⚠" if state == "open" else "✓", key=f"iss_{kname}_{lid}",
                        help={"open": t("টাকা পেলে চাপুন", "Tap when the money is paid"),
                              "none": t("✓ টাকা পেয়েছি — না পেলে চাপুন (⚠)", "✓ Paid — tap if not paid (⚠)"),
                              "solved": t("শোধ হয়েছে — ভুল হলে চাপুন", "Paid — tap if this was a mistake")}[state],
                        on_click=on_issue, args=(not issue,))
        d.button("✕", key=f"rm_{lid}", help=t("সরান", "Remove"), on_click=on_remove, disabled=not editable)
        n.text_input("note", value=note_v, key=f"nt_{lid}", label_visibility="collapsed",
                     placeholder=t("লিখুন: নাম, সমস্যা, যেকোনো কিছু…", "Write: name, problem, anything…"),
                     on_change=lambda: on_note(st.session_state.get(f"nt_{lid}", "")), disabled=not editable)
        qk = f"qt_{lid}"
        if qk not in st.session_state or st.session_state.get(f"_qt_src_{lid}") != sv.num(qty_v):
            st.session_state[qk] = max(1, int(sv.num(qty_v)))
            st.session_state[f"_qt_src_{lid}"] = sv.num(qty_v)

        def set_qty(v):
            v = max(1, int(v or 1))
            st.session_state[qk] = v
            st.session_state[f"_qt_src_{lid}"] = v
            on_qty(v)

        def typed_qty():
            set_qty(st.session_state.get(qk) or 1)
        qv.number_input("qty", min_value=1, step=1, key=qk, label_visibility="collapsed", on_change=typed_qty,
                        disabled=not editable, help=None)
        pv = int(sv.num(price_v)) if sv.num(price_v) > 0 else None

        def price_changed():
            v = st.session_state.get(f"pr_{lid}")
            st.session_state["_glow"] = lid
            on_price(v if v is not None else "")
        pr.number_input(price_label or t("দাম", "Price"), value=pv, min_value=0, step=50, key=f"pr_{lid}",
                        placeholder=price_label or t("দাম", "Price"), label_visibility="collapsed",
                        on_change=price_changed, disabled=not editable)
        if low:
            st.markdown(f"<div class='nm-low'>{t('দাম কেনা দামের চেয়ে কম! ভুল হলে ঠিক করুন।', 'Price is below the buying price! Fix it if it is a mistake.')}</div>",
                        unsafe_allow_html=True)


# --------------------------------------------------------------------------
# simple money form (receive / pay)
# --------------------------------------------------------------------------
def money_form(c: sv.Ctx, key: str, party: dict, direction: str):
    id_key = f"{key}_docid"
    if id_key not in st.session_state:
        st.session_state[id_key] = sv.new_id("T")
    rnd = st.session_state.get(f"_round_{key}", 0)   # new boxes after each save, so they come back empty
    amt = st.number_input(t("টাকার পরিমাণ", "Amount"), min_value=0, step=500, key=f"{key}_amt_{rnd}")
    note = st.text_input(t("নোট (ঐচ্ছিক)", "Note (optional)"), key=f"{key}_note_{rnd}")
    label = t("💰 টাকা জমা সেভ করুন", "💰 Save money received") if direction == "in" else t("💰 টাকা দেওয়া সেভ করুন", "💰 Save money paid")
    if st.button(label, key=f"{key}_save", type="primary", width="stretch"):
        if amt <= 0:
            st.error(t("টাকার পরিমাণ লিখুন।", "Enter an amount."))
            return
        doc_id = st.session_state[id_key]
        done = st.session_state.setdefault("_saved_ids", set())
        if doc_id in done:
            return
        try:
            sv.save_payment(c, doc_id, party, direction, amt, config.METHODS[0], note)
        except Exception:
            save_failed_msg()
            return
        done.add(doc_id)
        flash("ok", t(f"✅ সেভ হয়েছে — {party['name']}: {money(amt)}", f"✅ Saved — {party['name']}: {money(amt)}"))
        for k in [k for k in st.session_state if k.startswith(f"{key}_")]:
            del st.session_state[k]
        st.session_state[f"_round_{key}"] = rnd + 1
        st.rerun()


def cover_status(issue: bool, covered: float, total: float):
    """For a ⚠ item: (small boxes shown right after the product name, fully paid?).
    green = part paid, red = still due, green ✓ = fully paid."""
    if not issue:
        return "", False
    if covered >= total - 0.5:
        return f" <span class='nm-pill nm-pill-ok'>{t('✓ শোধ', '✓ Paid')}</span>", True
    part = (f" <span class='nm-pill nm-pill-ok'>{t('আংশিক শোধ', 'Part paid')} {money(covered)}</span>"
            if covered > 0.5 else "")
    return part + f" <span class='nm-pill nm-pill-due'>{t('বাকি', 'Due')} {money(total - covered)}</span>", False


def money_what(row) -> str:
    """What a payment was for: 'পুরনো বাকি / জমা' or 'item (date sold)'."""
    if row["what"] == "পুরনো বাকি / জমা":
        return t("পুরনো বাকি / জমা", "Old dues / payment")
    return f"{row['what']} ({date_label(row['line_date'])})" if row.get("line_date") else str(row["what"])


def pay_notes_html(line_id: str, notes: dict) -> str:
    """💬 comments written when money was taken for this item (shown under the item)."""
    return "".join(f"<br><span class='nm-lnote'>💬 {n}</span>" for n in notes.get(line_id, []))


def unit_price_note(qty_v, price_v) -> str:
    """'৩ × ৳৪,৫০০' under the total when more than one was sold."""
    return (f"<div class='nm-muted' style='text-align:right;font-size:.8rem'>{qty(qty_v)} × {money(price_v)}</div>"
            if sv.num(qty_v) > 1 else "")


# --------------------------------------------------------------------------
# ⚠ button: same rule everywhere
#   no ⚠  -> turn it on
#   ⚠ open (money still due) -> ask "বাকি ৳x পেয়েছেন?" -> records only what is due
#   ⚠ solved -> ask whether to turn it on again (cancels the automatic payment)
# --------------------------------------------------------------------------
def issue_click(c: sv.Ctx, row: dict):
    state = sv.issue_state(row)
    if state == "none":
        try:
            sv.update_line(c, row, issue=sv.YES)
        except Exception:
            flash("err", t("❌ সেভ হয়নি — আবার চেষ্টা করুন।", "❌ Not saved — try again."))
        return
    st.session_state["_issue_dialog"] = {"mode": "settle" if state == "open" else "reopen", "line": dict(row)}


def ask_part_pay(row: dict):
    st.session_state["_issue_dialog"] = {"mode": "part", "line": dict(row)}


@st.dialog(" ")
def _issue_dialog(mode: str, line: dict):
    c = ctx()
    who = line.get("party_name") or sv.NORMAL
    left = sv.line_remaining(c, line)
    st.markdown(f"**{who}** · {line.get('product_name', '')} · {date_label(line.get('date', ''))}")
    if mode == "settle":
        st.markdown(f"<div style='font-size:1.3rem'>{t('বাকি', 'Still due')} <b class='nm-due'>{money(left)}</b> "
                    f"{t('পেয়েছেন?', 'received?')}</div>", unsafe_allow_html=True)
        st.caption(t("হ্যাঁ চাপলে শুধু এই বাকি টাকাটা আজ পাওয়া হিসেবে লেখা হবে।",
                     "Yes records only this remaining amount as received today."))
        note = st.text_input(t("💬 কিছু লিখুন বা 🎤 বলুন (ঐচ্ছিক)", "💬 Type or 🎤 say something (optional)"),
                             key="dlg_settle_note", placeholder=t("যেমন: বিকাশে দিল", "e.g. paid by bKash"))
        a, b = st.columns(2)
        if a.button(t("✅ হ্যাঁ, পেয়েছি", "✅ Yes, received"), type="primary", width="stretch", key="dlg_yes"):
            try:
                amt = sv.settle_line(c, line, note)
                st.session_state.pop("dlg_settle_note", None)
                flash("ok", t(f"✅ শোধ হয়েছে — {who}: {money(amt)}", f"✅ Paid — {who}: {money(amt)}"))
            except Exception:
                flash("err", t("❌ সেভ হয়নি — আবার চেষ্টা করুন।", "❌ Not saved — try again."))
            st.rerun()
        if b.button(t("না", "No"), width="stretch", key="dlg_no"):
            st.session_state.pop("dlg_settle_note", None)
            st.rerun()
    elif mode == "reopen":
        sp = sv.settle_payments(c, line["id"])
        if len(sp):
            st.markdown(t(f"আবার ⚠ চালু করবেন? এই পণ্যের জন্য লেখা **{money(sp['amount'].sum())} টাকা জমা** বাতিল হবে।",
                          f"Turn ⚠ on again? The **{money(sp['amount'].sum())} received** for this item will be cancelled."))
            a, b = st.columns(2)
            if a.button(t("হ্যাঁ, আবার চালু", "Yes, turn on"), type="primary", width="stretch", key="dlg_re_yes"):
                try:
                    sv.reopen_line(c, line)
                    flash("ok", t("⚠ আবার চালু হয়েছে", "⚠ is on again"))
                except Exception:
                    flash("err", t("❌ সেভ হয়নি — আবার চেষ্টা করুন।", "❌ Not saved — try again."))
                st.rerun()
            if b.button(t("না", "No"), width="stretch", key="dlg_re_no"):
                st.rerun()
        else:
            st.info(t("এটা ক্রেতার টাকা জমা থেকে শোধ হয়েছে। ভুল হলে খাতায় সেই টাকা জমাটা ঠিক করুন।",
                      "This was paid from money the buyer gave. If that was wrong, fix that payment in the khata."))
            if st.button(t("ঠিক আছে", "OK"), width="stretch", key="dlg_ok"):
                st.rerun()
    else:  # part payment
        st.markdown(t(f"এখনো বাকি: **{money(left)}**", f"Still due: **{money(left)}**"))
        amt = st.number_input(t("কত টাকা দিল?", "How much was paid?"), min_value=0, max_value=int(left) if left else 0,
                              step=100, value=None, key="dlg_part_amt", placeholder=t("টাকা", "Amount"))
        note = st.text_input(t("💬 কিছু লিখুন বা 🎤 বলুন (ঐচ্ছিক)", "💬 Type or 🎤 say something (optional)"),
                             key="dlg_part_note", placeholder=t("যেমন: বাকি ১০০০ কাল দেবে", "e.g. rest tomorrow"))
        if st.button(t("💰 টাকা জমা সেভ করুন", "💰 Save payment"), type="primary", width="stretch", key="dlg_part_save"):
            if not amt:
                st.error(t("টাকার পরিমাণ লিখুন।", "Enter an amount."))
            else:
                try:
                    sv.part_pay_line(c, line, amt, note)
                    for k in ("dlg_part_amt", "dlg_part_note"):
                        st.session_state.pop(k, None)
                    rest = left - amt
                    flash("ok", t(f"✅ জমা হয়েছে {money(amt)} — বাকি {money(rest)}", f"✅ Saved {money(amt)} — {money(rest)} left"))
                except Exception:
                    flash("err", t("❌ সেভ হয়নি — আবার চেষ্টা করুন।", "❌ Not saved — try again."))
                st.rerun()


def issue_dialogs():
    """Opens a pending ⚠ question. Called once per page run (from app.py)."""
    req = st.session_state.pop("_issue_dialog", None)
    if req:
        _issue_dialog(req["mode"], req["line"])


def reset_keys(prefix: str):
    """Clear a form after saving. The round number makes the boxes brand new,
    so the browser can't put the old value back."""
    for k in [k for k in st.session_state if k.startswith(prefix)]:
        del st.session_state[k]
    st.session_state[f"_round_{prefix}"] = st.session_state.get(f"_round_{prefix}", 0) + 1


def fkey(prefix: str, name: str) -> str:
    """Widget key for a form that is cleared with reset_keys(prefix)."""
    return f"{prefix}{name}__r{st.session_state.get(f'_round_{prefix}', 0)}"


def items_display(text: str) -> str:
    return re.sub(r"(^|; )(-?\d+) ×", lambda m: m.group(1) + digits(m.group(2)) + " ×", str(text))
