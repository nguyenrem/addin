"""Add-on: tìm note trùng hệt nhau (cùng kiểu note, mọi trường giống từng kí tự) và xoá bản thừa.

Thêm mục "Tìm note trùng hệt..." vào menu JP_VN (thanh menu chính). Mở cửa sổ chỉ quét, không sửa gì;
xoá phải bấm nút và xác nhận, hoàn tác được bằng Edit > Undo.
"""

from aqt import gui_hooks, mw
from aqt.qt import QAction, QMenu, qconnect

from . import hop_thoai


def _menu_rieng():
    """Menu "JP_VN" trên thanh menu chính, dùng chung với các add-on JP_VN khác."""
    menu = getattr(mw, "_menu_jp_vn", None)
    if menu is None:
        menu = QMenu("&JP_VN", mw)
        mw.form.menubar.insertMenu(mw.form.menuHelp.menuAction(), menu)
        mw._menu_jp_vn = menu
    return menu


def _them_menu():
    action = QAction("Tìm note trùng hệt...", mw)
    qconnect(action.triggered, hop_thoai.mo)
    menu = _menu_rieng()
    if menu.actions():
        menu.addSeparator()
    menu.addAction(action)


_them_menu()
gui_hooks.profile_will_close.append(hop_thoai.dong)
