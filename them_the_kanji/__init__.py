"""Add-on: thêm toàn bộ kanji có trong collection.media vào kiểu note Japanese_JP-KJ và Japanese_VN-KJ.

Mỗi chữ kanji có file tên đúng một chữ (vd 漢.gif, 漢.svg do tao_gif_kanji tạo) thành một note mỗi kiểu note: chỉ
điền trường Japan, tag JP_KJ / VN_KJ (add-on Tìm tương ứng tìm thẻ kanji theo tag này), bộ Kanji::JP_KJ /
Kanji::VN_KJ. Chữ đã có note thì bỏ qua. Tự chạy mỗi lần mở hồ sơ (config tu_dong), chạy tay ở menu JP_VN >
"Thêm kanji vào JP_KJ / VN_KJ". Chỉnh ở Tools > Add-ons > (chọn add-on) > Config.
"""

from aqt import gui_hooks, mw
from aqt.operations import CollectionOp
from aqt.qt import QAction, QMenu, qconnect
from aqt.utils import showInfo, tooltip

from . import them

_MAC_DINH = {
    "tu_dong": True,
    "bo_qua": "",
    "loai": [
        {"kieu_note": "Japanese_JP-KJ", "truong": "Japan", "tag": "JP_KJ", "bo": "Kanji::JP_KJ"},
        {"kieu_note": "Japanese_VN-KJ", "truong": "Japan", "tag": "VN_KJ", "bo": "Kanji::VN_KJ"},
    ],
}

_dang_chay = False  # đang thêm ở luồng phụ: không chạy chồng (hai lần cùng đọc rồi cùng thêm sẽ trùng note)


def _cau_hinh():
    conf = dict(_MAC_DINH)
    conf.update(mw.addonManager.getConfig(__name__) or {})
    return conf


def chay(tu_dong=False):
    """Thêm kanji còn thiếu ở luồng phụ. Chạy tay: luôn báo kết quả; tự động: chỉ báo khi có thêm hoặc có lỗi."""
    global _dang_chay
    if mw.col is None:
        return
    if _dang_chay:
        if not tu_dong:
            tooltip("Đang thêm kanji, đợi chút")
        return
    _dang_chay = True
    cfg, kq = _cau_hinh(), {}

    def op(col):
        global _dang_chay
        try:
            changes, kq["so_kanji"], kq["loai"] = them.them(col, cfg)
            return changes
        finally:
            _dang_chay = False

    def xong(_changes):
        chu = them.bao_cao(kq["so_kanji"], kq["loai"])
        if not tu_dong:
            showInfo(chu, parent=mw, title="Thêm kanji")
        elif any(so or gan or loi for _, so, _, _, _, gan, loi in kq["loai"]):
            tooltip(chu.replace("\n", "<br>"), period=8000)

    CollectionOp(parent=mw, op=op).success(xong).run_in_background()


def _khi_mo_ho_so():
    if _cau_hinh().get("tu_dong", True):
        mw.progress.single_shot(1500, lambda: chay(tu_dong=True))


def _menu_rieng():
    """Menu "JP_VN" trên thanh menu chính, dùng chung với các add-on JP_VN khác."""
    menu = getattr(mw, "_menu_jp_vn", None)
    if menu is None:
        menu = QMenu("&JP_VN", mw)
        mw.form.menubar.insertMenu(mw.form.menuHelp.menuAction(), menu)
        mw._menu_jp_vn = menu
    return menu


def _them_menu():
    menu = _menu_rieng()
    if menu.actions():
        menu.addSeparator()
    action = QAction("Thêm kanji vào JP_KJ / VN_KJ", mw)
    qconnect(action.triggered, lambda: chay(tu_dong=False))
    menu.addAction(action)


_them_menu()
gui_hooks.profile_did_open.append(_khi_mo_ho_so)
