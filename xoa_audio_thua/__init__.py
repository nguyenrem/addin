"""Add-on: xoá các file audio trong thư mục media (collection.media) mà không note / mẫu thẻ nào dùng.

Thêm mục "Xoá audio không dùng..." vào menu JP_VN (thanh menu chính). Mở cửa sổ chỉ quét, không sửa gì; xoá phải bấm
nút và xác nhận. Xoá = chuyển vào thùng rác media của Anki: khôi phục ở Tools > Check Media > Restore Deleted.
Đuôi file tính là audio: config "duoi_audio" (Tools > Add-ons > (chọn add-on) > Config).
"""

from aqt import gui_hooks, mw
from aqt.qt import QAction, QMenu, qconnect

from . import core, hop_thoai


def _cau_hinh():
    c = {"duoi_audio": list(core.DUOI_AUDIO)}
    c.update(mw.addonManager.getConfig(__name__) or {})
    return c


def _menu_rieng():
    """Menu "JP_VN" trên thanh menu chính, dùng chung với các add-on JP_VN khác."""
    menu = getattr(mw, "_menu_jp_vn", None)
    if menu is None:
        menu = QMenu("&JP_VN", mw)
        mw.form.menubar.insertMenu(mw.form.menuHelp.menuAction(), menu)
        mw._menu_jp_vn = menu
    return menu


def _them_menu():
    action = QAction("Xoá audio không dùng...", mw)
    qconnect(action.triggered, lambda: hop_thoai.mo(_cau_hinh()))
    menu = _menu_rieng()
    if menu.actions():
        menu.addSeparator()
    menu.addAction(action)


_them_menu()
gui_hooks.profile_will_close.append(hop_thoai.dong)
