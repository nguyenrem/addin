"""Add-on: lọc trùng JP_VN ↔ VN_JP ↔ JP_LS.

Thêm mục "Lọc trùng JP_VN ↔ VN_JP ↔ JP_LS..." vào menu JP_VN (thanh menu chính). Cửa sổ hiện:
  - số thẻ mỗi tag và chênh lệch,
  - mỗi tag: thẻ không có thẻ tương ứng ở tag khác (cột Thiếu ghi tag nào),
  - các nhóm thẻ trùng nhau trong cùng một tag.
Chỉnh tag / trường ở Tools > Add-ons > (chọn add-on) > Config.
"""

from aqt import gui_hooks, mw
from aqt.qt import QAction, QMenu, qconnect

from . import hop_thoai

_MAC_DINH = {
    "tag_jp_vn": "JP_VN",
    "tag_vn_jp": "VN_JP",
    "tag_jp_ls": "JP_LS",  # để trống = bỏ loại này
    "truong_ghep": ["Audio_EN", "Audio_JP", "Audio_VN", "MP4"],
    "truong_hien_thi": ["Japan", "Mean_VI"],
}


def _cau_hinh():
    conf = dict(_MAC_DINH)
    conf.update(mw.addonManager.getConfig(__name__) or {})
    for khoa in ("truong_ghep", "truong_hien_thi"):
        if isinstance(conf[khoa], str):
            conf[khoa] = [conf[khoa]]
    return conf


def _mo_hop_thoai():
    hop_thoai.mo(_cau_hinh())


def _menu_rieng():
    """Menu "JP_VN" trên thanh menu chính, dùng chung với các add-on JP_VN khác."""
    menu = getattr(mw, "_menu_jp_vn", None)
    if menu is None:
        menu = QMenu("&JP_VN", mw)
        mw.form.menubar.insertMenu(mw.form.menuHelp.menuAction(), menu)
        mw._menu_jp_vn = menu
    return menu


def _them_menu():
    c = _cau_hinh()
    action = QAction(f"Lọc trùng {' ↔ '.join(hop_thoai.cac_tag(c))}...", mw)
    qconnect(action.triggered, _mo_hop_thoai)
    menu = _menu_rieng()
    if menu.actions():
        menu.addSeparator()
    menu.addAction(action)


_them_menu()
gui_hooks.profile_will_close.append(hop_thoai.dong)
