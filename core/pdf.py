"""📄 One date of হিসাবের খাতা as an A4 PDF (sales, summary, stock in, expenses).

Bangla needs proper letter joining (ক্ষ, ন্ত …): fpdf2 does that with
"text shaping" (uharfbuzz). Font: Noto Sans Bengali (SIL Open Font License),
which also has English letters, so product names like "Walton" work too.
"""
from pathlib import Path

from fpdf import FPDF
from fpdf.fonts import FontFace

from core import services as sv, ui
from core.ui import t, money

FONT_DIR = Path(__file__).resolve().parent.parent / "static" / "fonts"
LOGO = Path(__file__).resolve().parent.parent / "assets" / "nme_logo.svg"

TEAL = (14, 77, 74)
SAFFRON = (242, 163, 58)
INK = (22, 48, 46)
MUTED = (91, 107, 105)
LINE = (220, 232, 228)
SOFT = (241, 248, 245)
RED = (179, 38, 30)
RED_BG = (253, 236, 234)
GREEN = (20, 102, 63)
GREEN_BG = (232, 245, 238)


def _hex(h: str):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


class _Doc(FPDF):
    footer_text = ""

    def footer(self):
        self.set_y(-12)
        self.set_font("bn", size=8)
        self.set_text_color(*MUTED)
        self.cell(0, 6, self.footer_text, align="L")
        self.cell(0, 6, f"{ui.digits(self.page_no())} / {ui.digits('{nb}')}", align="R")


def _date_title(d: str) -> str:
    """'৮ ডিসেম্বর ২০২৬ · মঙ্গলবার' (always the weekday, never 'আজ')."""
    from datetime import date as _d
    days = [t("সোমবার", "Monday"), t("মঙ্গলবার", "Tuesday"), t("বুধবার", "Wednesday"), t("বৃহস্পতিবার", "Thursday"),
            t("শুক্রবার", "Friday"), t("শনিবার", "Saturday"), t("রবিবার", "Sunday")]
    return f"{ui.date_label(d)} · {days[_d.fromisoformat(d).weekday()]}"


def _new_doc() -> _Doc:
    pdf = _Doc(orientation="P", unit="mm", format="A4")
    pdf.set_margins(12, 12, 12)
    pdf.set_auto_page_break(True, margin=16)
    pdf.add_font("bn", "", str(FONT_DIR / "NotoSansBengali-Regular.ttf"))
    pdf.add_font("bn", "B", str(FONT_DIR / "NotoSansBengali-Bold.ttf"))
    pdf.set_text_shaping(True)
    pdf.alias_nb_pages("{nb}")
    return pdf


def _section(pdf, title: str):
    if pdf.get_y() > 255:
        pdf.add_page()
    pdf.ln(4)
    pdf.set_font("bn", "B", 12)
    pdf.set_text_color(*TEAL)
    pdf.cell(0, 8, title, new_x="LMARGIN", new_y="NEXT")
    pdf.set_draw_color(*SAFFRON)
    pdf.set_line_width(0.6)
    pdf.line(pdf.l_margin, pdf.get_y(), pdf.l_margin + 18, pdf.get_y())
    pdf.ln(2.5)


def _boxes(pdf, items):
    """Number boxes in one row: [(label, value, colour), ...]"""
    gap = 3
    w = (pdf.w - pdf.l_margin - pdf.r_margin - gap * (len(items) - 1)) / len(items)
    x0, y0 = pdf.l_margin, pdf.get_y()
    for i, (label, value, col) in enumerate(items):
        x = x0 + i * (w + gap)
        pdf.set_fill_color(255, 255, 255)
        pdf.set_draw_color(*LINE)
        pdf.set_line_width(0.3)
        pdf.rect(x, y0, w, 17, style="DF", round_corners=True, corner_radius=2.5)
        pdf.set_fill_color(*col)
        pdf.rect(x, y0, 1.4, 17, style="F")
        pdf.set_xy(x + 4, y0 + 2)
        pdf.set_font("bn", "", 8.5)
        pdf.set_text_color(*MUTED)
        pdf.cell(w - 6, 5, label)
        pdf.set_xy(x + 4, y0 + 7.5)
        pdf.set_font("bn", "B", 13)
        pdf.set_text_color(*col)
        pdf.cell(w - 6, 7, value)
    pdf.set_y(y0 + 20)


def _table(pdf, heads, widths, aligns, rows, styles=None, total_row=None):
    """rows: list of lists of str. styles: per row, per cell FontFace or None."""
    pdf.set_font("bn", "", 8.8)
    pdf.set_text_color(*INK)
    pdf.set_draw_color(*LINE)
    pdf.set_line_width(0.2)
    pdf.set_fill_color(*SOFT)
    head_style = FontFace(emphasis="BOLD", color=(255, 255, 255), fill_color=TEAL)
    with pdf.table(col_widths=widths, text_align=aligns, headings_style=head_style, line_height=5.6,
                   borders_layout="HORIZONTAL_LINES", cell_fill_color=SOFT, cell_fill_mode="EVEN_ROWS",
                   padding=(1.4, 1.6), first_row_as_headings=True, width=pdf.w - pdf.l_margin - pdf.r_margin) as tb:
        r = tb.row()
        for h in heads:
            r.cell(h)
        for i, row in enumerate(rows):
            r = tb.row()
            for j, val in enumerate(row):
                st = styles[i][j] if styles and styles[i] and styles[i][j] else None
                r.cell(val, style=st)
        if total_row:
            bold = FontFace(emphasis="BOLD", fill_color=(226, 240, 235))
            r = tb.row()
            for val in total_row:
                r.cell(val, style=bold)


def _top(pdf, c, d: str, subtitle: str):
    shop = ui.shop_name(c.shop)
    made = sv.now().strftime("%d/%m/%Y %H:%M")
    pdf.footer_text = f"{ui.app_name()} · {shop} · {t('বানিয়েছেন', 'Made by')} {c.staff_name} · {ui.digits(made)}"
    pdf.add_page()
    try:
        pdf.image(str(LOGO), x=pdf.l_margin, y=11, w=15, h=15)
    except Exception:
        pdf.set_fill_color(*SAFFRON)
        pdf.rect(pdf.l_margin, 11, 15, 15, style="F", round_corners=True, corner_radius=3)
    pdf.set_xy(pdf.l_margin + 18, 11)
    pdf.set_font("bn", "B", 15)
    pdf.set_text_color(*TEAL)
    pdf.cell(100, 8, ui.app_name())
    pdf.set_xy(pdf.l_margin + 18, 18.5)
    pdf.set_font("bn", "", 10)
    pdf.set_text_color(*MUTED)
    pdf.cell(100, 6, f"{shop} · {subtitle}")
    pdf.set_xy(pdf.w - pdf.r_margin - 80, 11)
    pdf.set_font("bn", "B", 13)
    pdf.set_text_color(*INK)
    pdf.cell(80, 8, _date_title(d), align="R")
    pdf.set_xy(pdf.w - pdf.r_margin - 80, 18.5)
    pdf.set_font("bn", "", 8.5)
    pdf.set_text_color(*MUTED)
    pdf.cell(80, 6, f"{t('বানিয়েছেন', 'Made by')}: {c.staff_name} · {ui.digits(made)}", align="R")
    pdf.set_draw_color(*TEAL)
    pdf.set_line_width(0.8)
    pdf.line(pdf.l_margin, 29, pdf.w - pdf.r_margin, 29)
    pdf.set_y(33)


def _note_line(pdf, text: str):
    pdf.set_font("bn", "", 10)
    pdf.set_text_color(*MUTED)
    pdf.cell(0, 8, text, new_x="LMARGIN", new_y="NEXT")


def _money_section(pdf, c, d: str, title: str):
    """💰 who gave money on this date for dues, with their comment."""
    mi = sv.money_in(c, d)
    _section(pdf, title)
    if not len(mi):
        _note_line(pdf, t("এই দিনে কেউ বাকির টাকা দেয়নি।", "Nobody paid money for dues on this day."))
        return
    rows, styles = [], []
    for _, r_ in mi.iterrows():
        what = ui.money_what(r_)
        rows.append([ui.digits(r_["time"]), str(r_["who"]), what, str(r_["comment"] or ""), str(r_["method"]),
                     money(r_["amount"])])
        styles.append([None, FontFace(emphasis="BOLD"), FontFace(color=TEAL), FontFace(color=(91, 74, 0)), FontFace(color=MUTED),
                       FontFace(color=GREEN, emphasis="BOLD")])
    _table(pdf, [t("সময়", "Time"), t("কে দিল", "Who"), t("কিসের টাকা", "For"), t("মন্তব্য", "Comment"),
                 t("কীভাবে", "How"), t("টাকা", "Amount")],
           (13, 34, 50, 47, 16, 26), ("CENTER", "LEFT", "LEFT", "LEFT", "LEFT", "RIGHT"), rows, styles,
           ["", t("মোট", "Total"), "", "", "", money(mi["amount"].sum())])


def day_pdf(c: sv.Ctx, d: str) -> bytes:
    pdf = _new_doc()
    _top(pdf, c, d, t("হিসাবের খাতা", "Records"))

    # ---- numbers ----
    lines = sv.with_cover(c, sv.day_lines(c, d))
    s = sv.day_summary(c, d)
    total = lines["line_total"].sum() if len(lines) else 0
    due = lines["remaining"].sum() if len(lines) else 0
    _boxes(pdf, [
        (t("মোট বিক্রি", "Sales"), money(total), TEAL),
        (t("টাকা পাওয়া", "Received"), money(total - due), GREEN),
        (t("বাকি", "Due"), money(due), RED),
        (t("খরচ", "Expenses"), money(s["expenses"]), (138, 75, 0)),
        (t("মাল কেনা", "Bought"), money(s["purchases_total"]), (107, 63, 176)),
    ])

    # ---- sales ----
    _section(pdf, t(f"বিক্রি — {ui.qty(lines['qty'].sum() if len(lines) else 0)}টি পণ্য",
                    f"Sales — {int(lines['qty'].sum()) if len(lines) else 0} items"))
    if not len(lines):
        pdf.set_font("bn", "", 10)
        pdf.set_text_color(*MUTED)
        pdf.cell(0, 8, t("এই তারিখে কোনো বিক্রি নেই।", "No sales on this date."), new_x="LMARGIN", new_y="NEXT")
    else:
        rows, styles = [], []
        for _, r in lines.sort_values("time").iterrows():
            who = r["party_name"] or sv.NORMAL
            col = _hex(ui.cat_color(r["category"])[1])
            if r["issue"] == sv.YES:
                if r["covered"] >= r["line_total"] - 0.5:
                    status, sst = t("শোধ", "Paid"), FontFace(color=GREEN, emphasis="BOLD", fill_color=GREEN_BG)
                elif r["covered"] > 0.5:
                    status = t(f"আংশিক শোধ {money(r['covered'])}\nবাকি {money(r['remaining'])}",
                               f"Part paid {money(r['covered'])}\nDue {money(r['remaining'])}")
                    sst = FontFace(color=RED, emphasis="BOLD", fill_color=RED_BG)
                else:
                    status, sst = t(f"বাকি {money(r['remaining'])}", f"Due {money(r['remaining'])}"), \
                        FontFace(color=RED, emphasis="BOLD", fill_color=RED_BG)
            else:
                status, sst = t("পেয়েছি", "Paid"), FontFace(color=GREEN)
            rows.append([ui.digits(r["time"]), who, str(r["product_name"]), ui.qty(r["qty"]),
                         money(r["price"]), money(r["line_total"]), status, str(r["note"] or "")])
            styles.append([None, None, FontFace(color=col), None, None, FontFace(emphasis="BOLD"), sst,
                           FontFace(color=MUTED)])
        _table(pdf,
               [t("সময়", "Time"), t("ক্রেতা", "Customer"), t("পণ্য", "Item"), t("পরিমাণ", "Qty"), t("দাম", "Price"),
                t("মোট", "Total"), t("অবস্থা", "Status"), t("নোট", "Note")],
               (13, 27, 42, 15, 18, 20, 28, 23), ("CENTER", "LEFT", "LEFT", "CENTER", "RIGHT", "RIGHT", "LEFT", "LEFT"),
               rows, styles,
               ["", t("মোট", "Total"), "", ui.qty(lines["qty"].sum()), "", money(total),
                t(f"বাকি {money(due)}", f"Due {money(due)}") if due > 0.5 else "", ""])

        # who bought how much
        by = lines.assign(who=lines["party_name"].replace("", sv.NORMAL)).groupby("who").agg(
            n=("qty", "sum"), tot=("line_total", "sum"), due=("remaining", "sum")).sort_values("tot", ascending=False)
        _section(pdf, t("কার কাছে কত", "Who bought what"))
        _table(pdf, [t("ক্রেতা", "Customer"), t("পণ্য", "Items"), t("মোট", "Total"), t("বাকি", "Due")],
               (90, 25, 37, 34), ("LEFT", "CENTER", "RIGHT", "RIGHT"),
               [[w, ui.qty(g.n), money(g.tot), money(g.due) if g.due > 0.5 else "—"] for w, g in by.iterrows()],
               [[None, None, FontFace(emphasis="BOLD"), FontFace(color=RED, emphasis="BOLD") if g.due > 0.5 else None]
                for _, g in by.iterrows()])

    _money_section(pdf, c, d, t("টাকা জমা (বাকির টাকা)", "Money received (for dues)"))

    # ---- stock in ----
    p, items = sv.purchases(c)
    p = p[p["date"] == d] if len(p) else p
    if len(p):
        _section(pdf, t("স্টক ইন (মাল কেনা)", "Stock in (bought)"))
        rows = []
        for _, h in p.sort_values("time").iterrows():
            its = items[items["purchase_id"] == h["id"]] if len(items) else items
            who = h["party_name"] or t("সাপ্লায়ার ছাড়া", "No supplier")
            for k, (_, it) in enumerate(its.iterrows()):
                rows.append([who if k == 0 else "", str(it["product_name"]), ui.qty(it["qty"]), money(it["unit_cost"]),
                             money(it["line_total"]), money(h["paid"]) if k == 0 else "", str(it.get("note", "") or "")])
        _table(pdf, [t("সাপ্লায়ার", "Supplier"), t("পণ্য", "Item"), t("পরিমাণ", "Qty"), t("কেনা দাম", "Cost"),
                     t("মোট", "Total"), t("দিয়েছি", "Paid"), t("নোট", "Note")],
               (30, 50, 15, 20, 22, 22, 27), ("LEFT", "LEFT", "CENTER", "RIGHT", "RIGHT", "RIGHT", "LEFT"), rows,
               total_row=["", t("মোট", "Total"), "", "", money(p["total"].sum()), money(p["paid"].sum()), ""])

    # ---- expenses ----
    ex = s.get("expense_rows")
    if ex is not None and len(ex):
        _section(pdf, t("খরচ", "Expenses"))
        _table(pdf, [t("কিসের খরচ", "What for"), t("নোট", "Note"), t("টাকা", "Amount")], (60, 90, 36),
               ("LEFT", "LEFT", "RIGHT"),
               [[str(e.get("category", "")), str(e.get("note", "") or ""), money(e["amount"])] for _, e in ex.iterrows()],
               total_row=[t("মোট", "Total"), "", money(ex["amount"].sum())])

    return bytes(pdf.output())


def closing_pdf(c: sv.Ctx, d: str) -> bytes:
    """🌙 দিন শেষ of one date: numbers, who paid, cash box, closing count, sales by customer, expenses."""
    pdf = _new_doc()
    _top(pdf, c, d, t("দিন শেষের হিসাব", "Day closing"))
    s = sv.day_summary(c, d)
    _boxes(pdf, [
        (t("আজকের বিক্রি", "Sales"), money(s["sales_total"]), TEAL),
        (t("নতুন বাকি", "New dues"), money(s["due_created"]), RED),
        (t("বাকি আদায়", "Dues collected"), money(s["collected"] + s["solved_today"]), GREEN),
        (t("খরচ", "Expenses"), money(s["expenses"]), (138, 75, 0)),
        (t("বাক্সে থাকার কথা", "Should be in box"), money(s["expected"]), INK),
    ])

    _section(pdf, t("ক্যাশ বাক্সের হিসাব", "Cash box"))
    cash = [
        (t("আগের দিন বাক্সে রেখে যাওয়া", "Left in box yesterday"), s["opening"]),
        (t("+ আজকের বিক্রিতে টাকা পাওয়া (বাকি ছাড়া)", "+ Received from today's sales (not due)"), s["received_sales"]),
        (t("+ পুরনো বাকি পণ্য মিটে টাকা পাওয়া", "+ Old due items solved today"), s["solved_today"]),
        (t("+ ক্রেতার টাকা জমা (নিচে নাম সহ)", "+ Money received from buyers (names below)"), s["collected"]),
        (t("− সাপ্লায়ারকে দেওয়া", "− Paid to suppliers"), s["purchase_paid"] + s["paid_out"]),
        (t("− খরচ", "− Expenses"), s["expenses"]),
    ]
    _table(pdf, [t("হিসাব", "Item"), t("টাকা", "Amount")], (140, 46), ("LEFT", "RIGHT"),
           [[a, money(v)] for a, v in cash], None,
           [t("বাক্সে থাকার কথা", "Should be in box"), money(s["expected"])])

    prev = sv.closing_for(c, d)
    if prev:
        diff = sv.num(prev["difference"])
        col = GREEN if abs(diff) < 1 else RED
        pdf.ln(2)
        rows = [[t("গুনে পাওয়া", "Counted"), money(prev["counted"])],
                [t("পার্থক্য", "Difference"), t("মিলে গেছে", "Matches") if abs(diff) < 1 else
                 (t(f"কম আছে {money(-diff)}", f"Short by {money(-diff)}") if diff < 0 else t(f"বেশি আছে {money(diff)}", f"Extra {money(diff)}"))],
                [t("কালকের জন্য বাক্সে রাখা", "Left in box for tomorrow"), money(prev["left_in_box"])],
                [t("দিন শেষ করেছেন", "Closed by"), str(prev.get("staff", ""))]]
        if str(prev.get("note", "") or "").strip():
            rows.append([t("নোট", "Note"), str(prev["note"])])
        _table(pdf, [t("দিন শেষ", "Closing"), ""], (140, 46), ("LEFT", "RIGHT"), rows,
               [[None, None], [None, FontFace(color=col, emphasis="BOLD")], [None, None], [None, None]] + ([[None, None]] if len(rows) > 4 else []))
    else:
        _note_line(pdf, t("এই দিন এখনো দিন শেষ করা হয়নি (বাক্স গোনা হয়নি)।", "This day has not been closed yet (box not counted)."))

    _money_section(pdf, c, d, t("আজ কে কত টাকা দিল (বাকির টাকা)", "Who paid money today (for dues)"))

    if s["by_party"]:
        _section(pdf, t("কার কাছে কত বিক্রি", "Sales by customer"))
        _table(pdf, [t("কাকে", "To"), t("টাকা", "Amount")], (140, 46), ("LEFT", "RIGHT"),
               [[k, money(v)] for k, v in s["by_party"].items()], None,
               [t("মোট", "Total"), money(s["sales_total"])])

    ex = s.get("expense_rows")
    if ex is not None and len(ex):
        _section(pdf, t("খরচ", "Expenses"))
        _table(pdf, [t("কিসের খরচ", "What for"), t("নোট", "Note"), t("টাকা", "Amount")], (60, 90, 36),
               ("LEFT", "LEFT", "RIGHT"),
               [[str(e.get("category", "")), str(e.get("note", "") or ""), money(e["amount"])] for _, e in ex.iterrows()],
               None, [t("মোট", "Total"), "", money(ex["amount"].sum())])
    return bytes(pdf.output())
