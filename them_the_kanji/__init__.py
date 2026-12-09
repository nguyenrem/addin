"""Add-on Thẻ kanji (JP_KJ): cửa sổ thêm note kanji còn thiếu, điền trường Expression dạng furigana 漢[かん] (như
"Python Fill > Furigana" của dự án TextToImageWebAPI, xem furigana.py; thẻ kanji theo âm On / Kun của KANJIDIC2) và bộ
thủ (Radical, vd 水 Thủy (85)) theo KANJIDIC2, xem am.py.

Mở ở menu JP_VN > "Thẻ kanji: thêm note, điền Expression, bộ thủ".
Không tự chạy khi mở Anki: chỉ ghi khi bấm Ghi.
Chữ kanji lấy từ tên file trong collection.media (vd 漢.gif, 漢.svg do tao_gif_kanji tạo) và từ note đã có.
Chỉnh ở Tools > Add-ons > (chọn add-on) > Config.
"""

from aqt import gui_hooks, mw
from aqt.qt import QAction, QMenu, qconnect

_MAC_DINH = {
    "quy_tac": "giu",
    "ghi": "ca",
    "truong_expression": "Expression",
    "truong_bo": "Radical",
    "dang_bo": "{bo} {ten} ({so})",
    "bo_qua": "",
    "loai": [
        {"kieu_note": "Japanese_JP-KJ", "truong": "Japan", "tag": "JP_KJ", "bo": "Kanji::JP_KJ"},
    ],
}
# khoá của bản cũ: tự thêm kanji mỗi lần mở hồ sơ; điền âm On / Kun (trường Onyomi / Kunyomi); thẻ Cloze âm Kun
_BO = ("tu_dong", "truong_on", "truong_kun", "truong_nghia", "kun_lay", "kun_bo", "kun_tag", "kun_kieu_note")


def _sach(conf):
    """Bỏ khoá cũ (_BO); thẻ VN_KJ đã bỏ: bỏ dòng loai của kiểu note Japanese_VN-KJ / tag VN_KJ; ô Ghi cũ "am" (âm
    On / Kun, bộ thủ) -> "bo" (chỉ bộ thủ)."""
    for khoa in _BO:
        conf.pop(khoa, None)
    if isinstance(conf.get("loai"), list):
        conf["loai"] = [
            l for l in conf["loai"]
            if not (isinstance(l, dict) and (l.get("kieu_note") == "Japanese_VN-KJ" or l.get("tag") == "VN_KJ"))
        ]
    if conf.get("ghi") == "am":
        conf["ghi"] = "bo"
    return conf


def cau_hinh():
    conf = dict(_MAC_DINH)
    conf.update(mw.addonManager.getConfig(__name__) or {})
    return _sach(conf)


def luu_cau_hinh(**khoa):
    """Ghi các lựa chọn của cửa sổ vào config, giữ nguyên các khoá khác như người dùng đã viết."""
    conf = dict(mw.addonManager.getConfig(__name__) or {})
    conf.update(khoa)
    mw.addonManager.writeConfig(__name__, _sach(conf))


def _mo():
    if mw.col is None:
        return
    from . import hop_thoai

    hop_thoai.mo(cau_hinh, luu_cau_hinh)


def _dong_cua_so():
    import sys

    mod = sys.modules.get(f"{__name__}.hop_thoai")
    if mod is not None:
        mod.dong()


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
    action = QAction("Thẻ kanji: thêm note, điền Expression, bộ thủ", mw)
    action.setToolTip(
        "Cửa sổ JP_KJ: thêm note cho kanji mới trong collection.media, điền Expression 漢[かん] (furigana như code "
        "cũ), chọn cách đọc, điền bộ thủ Radical (KANJIDIC2). Chỉ ghi khi bấm Ghi."
    )
    qconnect(action.triggered, _mo)
    menu.addAction(action)


_them_menu()
gui_hooks.profile_will_close.append(_dong_cua_so)
