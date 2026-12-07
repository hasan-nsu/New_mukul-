"""Storage: Google Sheets (real) or local CSV files (demo / testing).

Design rules
- Records are only ever ADDED (append). Mistakes are fixed by an admin
  "cancel" (void) row, never by editing old rows. Only the products tab is
  edited in place.
- Each spreadsheet is read with ONE API call (batch get) and cached for a
  short time, shared by all users. Any write bumps a version number so the
  next read is fresh.
- Every saved record has a unique id. If a save fails because of the
  internet, the app checks whether the row actually arrived before trying
  again, so a sale is never saved twice.
"""
from __future__ import annotations

import os
import threading
import time
from pathlib import Path

import pandas as pd
import streamlit as st

from . import schema

READ_TABS = [k for k in schema.TABS if k not in schema.SUMMARY_TABS]


class SaveError(Exception):
    """Raised when a save could not be completed after retries."""


def _normalize(tab_key: str, df: pd.DataFrame) -> pd.DataFrame:
    cols = schema.columns(tab_key)
    for c in cols:
        if c not in df.columns:
            df[c] = None
    df = df[cols].copy()
    for c in cols:
        if c in schema.NUMERIC_COLS:
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0.0)
        else:
            df[c] = df[c].fillna("").astype(str)
    return df.reset_index(drop=True)


def _rows_to_df(tab_key: str, values: list[list]) -> pd.DataFrame:
    """values[0] is the header row (Bangla). Match columns by header text."""
    head_to_key = {h: k for k, h in schema.TABS[tab_key][1]}
    if not values:
        return _normalize(tab_key, pd.DataFrame())
    header = [str(h).strip() for h in values[0]]
    records = []
    for row in values[1:]:
        if not any(str(v).strip() for v in row):
            continue
        rec = {}
        for i, h in enumerate(header):
            key = head_to_key.get(h)
            if key is not None and i < len(row):
                rec[key] = row[i]
        records.append(rec)
    return _normalize(tab_key, pd.DataFrame(records))


# --------------------------------------------------------------------------
# Google Sheets backend
# --------------------------------------------------------------------------
@st.cache_resource
def _versions():
    return {"lock": threading.Lock(), "v": {}}


def _bump(sheet_id: str):
    reg = _versions()
    with reg["lock"]:
        reg["v"][sheet_id] = reg["v"].get(sheet_id, 0) + 1


def _version(sheet_id: str) -> int:
    return _versions()["v"].get(sheet_id, 0)


@st.cache_resource
def _gclient():
    import gspread
    info = dict(st.secrets["gcp_service_account"])
    return gspread.service_account_from_dict(info)


@st.cache_resource
def _spreadsheet(sheet_id: str):
    return _gclient().open_by_key(sheet_id)


@st.cache_data(ttl=60, show_spinner=False)
def _snapshot(sheet_id: str, tab_titles: tuple, version: int) -> dict:
    sh = _spreadsheet(sheet_id)
    ranges = [f"'{t}'!A1:Z" for t in tab_titles]
    res = sh.values_batch_get(
        ranges,
        params={"valueRenderOption": "UNFORMATTED_VALUE",
                "dateTimeRenderOption": "FORMATTED_STRING"},
    )
    out = {}
    for t, vr in zip(tab_titles, res.get("valueRanges", [])):
        out[t] = vr.get("values", [])
    return out


class GSheetStore:
    kind = "gsheet"

    def __init__(self, sheet_ids: dict, products_shop: str):
        self.sheet_ids = sheet_ids  # shop_key -> spreadsheet id
        self.products_shop = products_shop

    # ---- setup -----------------------------------------------------------
    def ensure_tabs(self, shop_key: str, with_products: bool):
        """Create missing tabs and header rows. Safe to run many times."""
        return _ensure_tabs_cached(self.sheet_ids[shop_key], with_products)

    # ---- read ------------------------------------------------------------
    def _tabs_for(self, shop_key):
        keys = [k for k in READ_TABS if k != "products" or shop_key == self.products_shop]
        return tuple(schema.title(k) for k in keys)

    def read(self, shop_key: str, tab_key: str) -> pd.DataFrame:
        sid = self.sheet_ids[shop_key]
        titles = self._tabs_for(shop_key)
        try:
            snap = _snapshot(sid, titles, _version(sid))
        except Exception:
            # e.g. products tab missing in shop2 sheet -> read tabs one by one
            snap = {}
            sh = _spreadsheet(sid)
            for t in titles:
                try:
                    snap[t] = sh.worksheet(t).get_all_values()
                except Exception:
                    snap[t] = []
        return _rows_to_df(tab_key, snap.get(schema.title(tab_key), []))

    # ---- write -----------------------------------------------------------
    def _ws(self, shop_key, tab_key):
        return _spreadsheet(self.sheet_ids[shop_key]).worksheet(schema.title(tab_key))

    def _ordered(self, ws, tab_key, rows):
        header = ws.row_values(1)
        key_by_head = {h: k for k, h in schema.TABS[tab_key][1]}
        order = [key_by_head.get(h) for h in header]
        out = []
        for r in rows:
            out.append([("" if k is None else r.get(k, "")) for k in order])
        return out, header

    def append(self, shop_key: str, tab_key: str, rows: list[dict], id_col: str = "id"):
        if not rows:
            return
        sid = self.sheet_ids[shop_key]
        last_err = None
        for attempt in range(3):
            try:
                ws = self._ws(shop_key, tab_key)
                if attempt > 0 and id_col:
                    # Did the previous attempt actually arrive?
                    header = ws.row_values(1)
                    head = dict(schema.TABS[tab_key][1])[id_col]
                    if head in header:
                        col = ws.col_values(header.index(head) + 1)
                        if str(rows[0].get(id_col)) in col:
                            _bump(sid)
                            return
                values, _ = self._ordered(ws, tab_key, rows)
                ws.append_rows(values, value_input_option="RAW",
                               insert_data_option="INSERT_ROWS")
                _bump(sid)
                return
            except Exception as e:  # network / quota
                last_err = e
                time.sleep(1.5 * (attempt + 1))
        raise SaveError(str(last_err))

    def update_row(self, shop_key: str, tab_key: str, row_id: str, values: dict):
        self.update_rows(shop_key, tab_key, {row_id: values})

    def update_rows(self, shop_key: str, tab_key: str, changes: dict):
        """changes: {row_id: {col_key: value}}. Uses the cached copy of the
        sheet to find rows (rows never move: we only ever add at the end), so
        an edit normally costs ONE call to Google."""
        if not changes:
            return
        import gspread
        sid = self.sheet_ids[shop_key]
        key_by_head = {h: k for k, h in schema.TABS[tab_key][1]}
        id_head = dict(schema.TABS[tab_key][1])["id"]
        values = []
        try:
            snap = _snapshot(sid, self._tabs_for(shop_key), _version(sid))
            values = snap.get(schema.title(tab_key), [])
        except Exception:
            pass
        header = [str(h) for h in values[0]] if values else []
        ids = []
        if header and id_head in header:
            ci = header.index(id_head)
            ids = [str(r[ci]) if ci < len(r) else "" for r in values]
        ws = self._ws(shop_key, tab_key)
        if not header or any(str(k) not in ids for k in changes):
            header = ws.row_values(1)
            ids = ws.col_values(header.index(id_head) + 1)
        cells = []
        for row_id, vals in changes.items():
            if str(row_id) not in ids:
                raise SaveError(f"row not found: {row_id}")
            r = ids.index(str(row_id)) + 1
            for ci, h in enumerate(header, start=1):
                k = key_by_head.get(h)
                if k in vals:
                    cells.append(gspread.Cell(r, ci, vals[k]))
        last_err = None
        for attempt in range(3):
            try:
                if cells:
                    ws.update_cells(cells, value_input_option="RAW")
                _bump(sid)
                return
            except Exception as e:
                last_err = e
                time.sleep(1.5 * (attempt + 1))
        raise SaveError(str(last_err))

    def overwrite(self, shop_key: str, tab_key: str, rows: list[dict]):
        ws = self._ws(shop_key, tab_key)
        cols = schema.columns(tab_key)
        data = [schema.headers(tab_key)] + [[r.get(c, "") for c in cols] for r in rows]
        ws.clear()
        ws.update(data, "A1", value_input_option="RAW")


@st.cache_resource(show_spinner=False)
def _ensure_tabs_cached(sheet_id: str, with_products: bool):
    sh = _spreadsheet(sheet_id)
    existing = {ws.title: ws for ws in sh.worksheets()}
    wanted = list(schema.SHOP_TABS)
    if with_products:
        wanted = ["products"] + wanted
    for k in wanted:
        t = schema.title(k)
        heads = schema.headers(k)
        if t not in existing:
            ws = sh.add_worksheet(title=t, rows=1000, cols=max(len(heads), 8))
            ws.update([heads], "A1", value_input_option="RAW")
            ws.freeze(rows=1)
            ws.format("1:1", {"textFormat": {"bold": True},
                              "backgroundColor": {"red": 0.85, "green": 0.92, "blue": 0.83}})
        else:
            ws = existing[t]
            cur = ws.row_values(1)
            missing = [h for h in heads if h not in cur]
            if missing:
                new = cur + missing
                if ws.col_count < len(new):
                    ws.add_cols(len(new) - ws.col_count)
                ws.update([new], "A1", value_input_option="RAW")
    # remove the default empty "Sheet1" if present and unused
    for name in ("Sheet1", "শীট1"):
        if name in existing and len(sh.worksheets()) > 1:
            try:
                if not any(existing[name].get_all_values()):
                    sh.del_worksheet(existing[name])
            except Exception:
                pass
    return True


# --------------------------------------------------------------------------
# Local CSV backend (demo mode, testing)
# --------------------------------------------------------------------------
_local_lock = threading.Lock()


class LocalStore:
    kind = "local"

    def __init__(self, root: str):
        self.root = Path(root)

    def _path(self, shop_key, tab_key):
        return self.root / shop_key / f"{tab_key}.csv"

    def ensure_tabs(self, shop_key: str, with_products: bool):
        (self.root / shop_key).mkdir(parents=True, exist_ok=True)
        return True

    def read(self, shop_key, tab_key):
        p = self._path(shop_key, tab_key)
        if not p.exists():
            return _normalize(tab_key, pd.DataFrame())
        df = pd.read_csv(p, dtype=str, keep_default_na=False)
        return _normalize(tab_key, df)

    def append(self, shop_key, tab_key, rows, id_col="id"):
        if not rows:
            return
        with _local_lock:
            p = self._path(shop_key, tab_key)
            p.parent.mkdir(parents=True, exist_ok=True)
            cols = schema.columns(tab_key)
            df = pd.DataFrame([{c: r.get(c, "") for c in cols} for r in rows])
            if p.exists():
                old = pd.read_csv(p, dtype=str, keep_default_na=False)
                if id_col and id_col in old.columns and str(rows[0].get(id_col)) in set(old[id_col]):
                    return  # already saved
                df = pd.concat([old, df.astype(str)], ignore_index=True)
            df.to_csv(p, index=False)

    def update_row(self, shop_key, tab_key, row_id, values):
        self.update_rows(shop_key, tab_key, {row_id: values})

    def update_rows(self, shop_key, tab_key, changes):
        if not changes:
            return
        with _local_lock:
            p = self._path(shop_key, tab_key)
            df = pd.read_csv(p, dtype=str, keep_default_na=False)
            for row_id, values in changes.items():
                m = df["id"] == str(row_id)
                if not m.any():
                    raise SaveError("row not found")
                for k, v in values.items():
                    if k not in df.columns:
                        df[k] = ""
                    df.loc[m, k] = str(v)
            df.to_csv(p, index=False)

    def overwrite(self, shop_key, tab_key, rows):
        with _local_lock:
            p = self._path(shop_key, tab_key)
            p.parent.mkdir(parents=True, exist_ok=True)
            cols = schema.columns(tab_key)
            pd.DataFrame([{c: r.get(c, "") for c in cols} for r in rows], columns=cols).to_csv(p, index=False)


def get_store():
    """Google Sheets if configured in secrets, otherwise local demo files."""
    try:
        shops = st.secrets.get("shops", {})
        has_google = "gcp_service_account" in st.secrets and all(
            s.get("sheet_id") for s in shops.values()) and len(shops) > 0
    except Exception:
        has_google = False
        shops = {}
    if has_google:
        return GSheetStore({k: v["sheet_id"] for k, v in shops.items()},
                           st.secrets.get("products_shop", "shop1"))
    root = os.environ.get("NM_DATA_DIR", str(Path(__file__).resolve().parent.parent / "demo_data"))
    return LocalStore(root)
