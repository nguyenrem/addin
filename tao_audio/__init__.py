"""Add-on: tạo audio bằng Google Cloud Text-to-Speech và ghi [sound:] vào các trường Audio.

Trong Browser chọn note, rồi menu Notes > "Tạo audio..." (hoặc chuột phải, hoặc menu JP_VN trên thanh menu chính:
mở Browser và dùng các note đang chọn ở đó). Trong trình sửa note (Add / Browser / Edit) có nút loa trên thanh công
cụ: tạo ngay cho note đang mở. Quy tắc đặt tên, SSML, giọng mặc định giống tính năng "Tạo Audio" của
TextToImageWebAPI. Chỉ ghi vào trường đang trống; hoàn tác bằng Edit > Undo.
Cài đặt ở Tools > Add-ons > (chọn add-on) > Config.
"""

import sys

import aqt
from aqt import gui_hooks, mw
from aqt.qt import QAction, QKeySequence, QMenu, qconnect
from aqt.utils import tooltip

from . import google_tts

_TEN_MENU = "Tạo audio..."
_MAC_DINH = {
    "khoa_google": "",
    "giong": dict(google_tts.GIONG_MAC_DINH),
    "khoang_lang": 1.0,
    "toc_do": 1.0,
    "song_song": 8,
    "request_moi_phut": 900,
    "phim_tat": "",
    "kieu_note": [],
    "bo_chon": [],
}


def _cau_hinh():
    conf = dict(_MAC_DINH)
    conf.update(mw.addonManager.getConfig(__name__) or {})
    giong = dict(google_tts.GIONG_MAC_DINH)
    giong.update({k: str(v) for k, v in (conf.get("giong") or {}).items() if v})
    conf["giong"] = giong
    return conf


def _luu_cau_hinh(conf):
    mw.addonManager.writeConfig(__name__, conf)


def _mo(browser):
    nids = list(browser.selected_notes())
    if not nids:
        tooltip("Chọn ít nhất 1 note trước.", parent=browser)
        return
    from . import hop_thoai

    hop_thoai.mo(browser, nids, _cau_hinh(), _luu_cau_hinh)


def _mo_tu_menu_chinh():
    if mw.col is None:
        return
    browser = aqt.dialogs.open("Browser", mw)
    if not list(browser.selected_notes()):
        tooltip(f"Chọn note cần tạo audio trong Browser rồi bấm Notes > {_TEN_MENU} (hoặc chuột phải).",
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
    browser._tao_audio_action = action


def _menu_chuot_phai(browser, menu):
    action = getattr(browser, "_tao_audio_action", None)
    if action is not None:
        menu.addSeparator()
        menu.addAction(action)


def _them_nut_soan(buttons, editor):
    from . import nut_soan

    nut_soan.them_nut(buttons, editor, _cau_hinh)


def _dong_profile():
    for ten in ("hop_thoai", "nut_soan"):
        m = sys.modules.get(f"{__name__}.{ten}")
        if m is not None:
            m.dong()


_them_menu_chinh()
gui_hooks.browser_menus_did_init.append(_them_menu)
gui_hooks.browser_will_show_context_menu.append(_menu_chuot_phai)
gui_hooks.editor_did_init_buttons.append(_them_nut_soan)
gui_hooks.profile_will_close.append(_dong_profile)
