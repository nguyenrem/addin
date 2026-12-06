"""Add-on: điền nội dung thẻ bằng Claude.

Trong Browser chọn 1 hoặc nhiều thẻ, rồi vào menu Notes > "Điền thẻ bằng Claude..."
(hoặc chuột phải > "Điền thẻ bằng Claude...", hoặc menu JP_VN trên thanh menu chính:
mở Browser và dùng các thẻ đang chọn ở đó). Cửa sổ cho chọn trường cần điền, chạy
Claude, xem trước kết quả, rồi mới ghi vào thẻ (hoàn tác được bằng Edit > Undo).
Cài đặt ở Tools > Add-ons > (chọn add-on) > Config.
"""

import sys

import aqt
from aqt import gui_hooks, mw
from aqt.qt import QAction, QKeySequence, QMenu, qconnect
from aqt.utils import tooltip

_TEN_MENU = "Điền thẻ bằng Claude..."
_MAC_DINH = {
    "api_key": "",
    "model": "claude-opus-5-5",
    "effort": "medium",
    "so_luong_song_song": 3,
    "chi_dien_truong_trong": True,
    "phim_tat": "",
    "truong": [
        ["Mean_JP", "English"],
        ["Pro_EN", "Phiên Âm IPA (cho cột tiếng Anh)"],
        ["Expression", "日本語[furigana]"],
        ["Japan", "日本語（修正済み）"],
        ["Pro_JP", "Phiên âm Romaji"],
        ["Mean_VI", "Tiếng Việt"],
        ["Note_", "Note"],
    ],
    "truong_chon": [],
}


def _cau_hinh():
    conf = dict(_MAC_DINH)
    conf.update(mw.addonManager.getConfig(__name__) or {})
    truong = conf["truong"]
    if isinstance(truong, dict):
        truong = list(truong.items())
    conf["truong"] = [[str(t[0]), str(t[1])] for t in truong if len(t) == 2]
    return conf


def _luu_cau_hinh(conf):
    mw.addonManager.writeConfig(__name__, conf)


def _mo(browser):
    nids = list(browser.selected_notes())
    if not nids:
        tooltip("Chọn ít nhất 1 thẻ trước.", parent=browser)
        return
    from . import hop_thoai

    hop_thoai.mo(browser, nids, _cau_hinh(), _luu_cau_hinh)


def _mo_tu_menu_chinh():
    if mw.col is None:
        return
    browser = aqt.dialogs.open("Browser", mw)
    if not list(browser.selected_notes()):
        tooltip(f"Chọn thẻ cần điền trong Browser rồi bấm Notes > {_TEN_MENU} (hoặc chuột phải).",
                period=5000, parent=browser)
        return
    _mo(browser)


def _menu_rieng():
    """Menu "JP_VN" trên thanh menu chính, dùng chung với các add-on JP_VN khác."""
    menu = getattr(mw, "_menu_jp_vn", None)
    if menu is None:
        menu = QMenu("&JP_VN", mw)
        mw.form.menubar.insertMenu(mw.form.menuHelp.menuAction(), menu)
        mw._menu_jp_vn = menu
    return menu


def _them_menu_chinh():
    menu = _menu_rieng()
    if menu.actions():
        menu.addSeparator()
    action = QAction(_TEN_MENU, mw)
    qconnect(action.triggered, _mo_tu_menu_chinh)
    menu.addAction(action)


def _them_menu(browser):
    action = QAction(_TEN_MENU, browser)
    phim_tat = str(_cau_hinh().get("phim_tat") or "").strip()
    if phim_tat:
        action.setShortcut(QKeySequence(phim_tat))
    qconnect(action.triggered, lambda _checked=False, b=browser: _mo(b))
    browser.form.menu_Notes.addSeparator()
    browser.form.menu_Notes.addAction(action)
    browser._claude_dien_the_action = action


def _menu_chuot_phai(browser, menu):
    action = getattr(browser, "_claude_dien_the_action", None)
    if action is not None:
        menu.addSeparator()
        menu.addAction(action)


def _dong_cua_so():
    hop_thoai = sys.modules.get(__name__ + ".hop_thoai")
    if hop_thoai is not None:
        hop_thoai.dong()


_them_menu_chinh()
gui_hooks.browser_menus_did_init.append(_them_menu)
gui_hooks.browser_will_show_context_menu.append(_menu_chuot_phai)
gui_hooks.profile_will_close.append(_dong_cua_so)
