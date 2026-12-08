"""Add-on Thẻ kanji (JP_KJ / VN_KJ): cửa sổ thêm note kanji còn thiếu, điền trường Expression dạng furigana 漢[かん]
(như "Python Fill > Furigana" của dự án TextToImageWebAPI, xem furigana.py) và âm On / Kun (Onyomi / Kunyomi, đủ mọi âm
theo KANJIDIC2, xem am.py).

Mở ở menu JP_VN > "Thẻ kanji: thêm note, điền Expression, âm On/Kun". Không tự chạy khi mở Anki: chỉ ghi khi bấm Ghi.
Chữ kanji lấy từ tên file trong collection.media (vd 漢.gif, 漢.svg do tao_gif_kanji tạo) và từ note đã có.
Chỉnh ở Tools > Add-ons > (chọn add-on) > Config.
"""

import sys

from aqt import gui_hooks, mw
from aqt.qt import QAction, QMenu, qconnect

_MAC_DINH = {
    "quy_tac": "giu",
    "ghi": "ca",
    "truong_expression": "Expression",
    "truong_on": "Onyomi",
    "truong_kun": "Kunyomi",
    "bo_qua": "",
    "loai": [
        {"kieu_note": "Japanese_JP-KJ", "truong": "Japan", "tag": "JP_KJ", "bo": "Kanji::JP_KJ"},
        {"kieu_note": "Japanese_VN-KJ", "truong": "Japan", "tag": "VN_KJ", "bo": "Kanji::VN_KJ"},
    ],
}
_BO = ("tu_dong",)  # khoá của bản cũ (tự thêm kanji mỗi lần mở hồ sơ): bỏ


def cau_hinh():
    conf = dict(_MAC_DINH)
    conf.update(mw.addonManager.getConfig(__name__) or {})
    for khoa in _BO:
        conf.pop(khoa, None)
    return conf


def luu_cau_hinh(**khoa):
    """Ghi các lựa chọn của cửa sổ vào config, giữ nguyên các khoá khác như người dùng đã viết."""
    conf = dict(mw.addonManager.getConfig(__name__) or {})
    conf.update(khoa)
    for k in _BO:
        conf.pop(k, None)
    mw.addonManager.writeConfig(__name__, conf)


def _mo():
    if mw.col is None:
        return
    from . import hop_thoai

    hop_thoai.mo(cau_hinh, luu_cau_hinh)


def _dong_cua_so():
    hop_thoai = sys.modules.get(__name__ + ".hop_thoai")
    if hop_thoai is not None:
        hop_thoai.dong()


def _menu_rieng():
    """Menu "JP_VN" trên thanh menu chính, dùng chung với các add-on JP_VN khác."""
    menu = getattr(mw, "_menu_jp_vn", None)
    if menu is None:
        menu = QMenu("&JP_VN", mw)
        mw.form.menubar.insertMenu(mw.form.menuHelp.menuAction(), menu)
        mw._menu_jp_vn = menu
    menu.setToolTipsVisible(True)
    return menu


def _them_menu():
    menu = _menu_rieng()
    if menu.actions():
        menu.addSeparator()
    action = QAction("Thẻ kanji: thêm note, điền Expression, âm On/Kun", mw)
    action.setToolTip(
        "Cửa sổ JP_KJ / VN_KJ: thêm note cho kanji mới trong collection.media, điền Expression 漢[かん] "
        "(furigana như code cũ), chọn cách đọc, điền đủ âm On / Kun (KANJIDIC2). Chỉ ghi khi bấm Ghi."
    )
    qconnect(action.triggered, _mo)
    menu.addAction(action)


_them_menu()
gui_hooks.profile_will_close.append(_dong_cua_so)
