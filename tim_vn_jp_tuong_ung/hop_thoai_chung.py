"""Hàm dùng chung cho các tab."""

import html
import re

import aqt
from aqt import mw

_RE_THE = re.compile(r"<[^>]*>")
_RE_KHOANG_TRANG = re.compile(r"\s+")


def chu_thuan(noi_dung):
    text = html.unescape(_RE_THE.sub(" ", noi_dung or "").replace("&nbsp;", " "))
    return _RE_KHOANG_TRANG.sub(" ", text).strip()


def mo_browser(nids):
    browser = aqt.dialogs.open("Browser", mw)
    browser.search_for("nid:" + ",".join(str(n) for n in nids))
    return browser
