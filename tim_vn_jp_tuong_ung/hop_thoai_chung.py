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


def mo_tao_bo_loc(nids, ten_goi_y):
    """Mở hộp "tạo bộ thẻ lọc" của Anki, điền sẵn tìm kiếm = các note cho trước,
    tên gợi ý và giới hạn đủ lớn để lấy hết thẻ; người dùng chỉnh rồi bấm Build."""
    from aqt import gui_hooks

    tim = "nid:" + ",".join(str(n) for n in nids)
    so_the = len(mw.col.find_cards(tim))

    def da_nap(hop, deck):
        gui_hooks.filtered_deck_dialog_did_load_deck.remove(da_nap)
        if deck.id:  # đang sửa bộ có sẵn thì không đụng
            return
        hop.form.name.setText(ten_goi_y)
        hop.form.limit.setValue(max(hop.form.limit.value(), so_the))
        hop.form.name.selectAll()
        hop.form.name.setFocus()

    gui_hooks.filtered_deck_dialog_did_load_deck.append(da_nap)
    try:
        aqt.dialogs.open("FilteredDeckConfigDialog", mw, search=tim)
    except Exception:
        try:
            gui_hooks.filtered_deck_dialog_did_load_deck.remove(da_nap)
        except ValueError:
            pass
        raise
