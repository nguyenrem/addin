"""Add-on tạo GIF thứ tự nét chữ và điền trường ảnh của note.

File này giống hệt nhau trong mọi add-on tạo GIF nét chữ (tao_gif_kanji: tiếng Nhật, tao_gif_hanzi:
tiếng Trung, tao_gif_hanzi_tw: tiếng Đài Loan); tiếng, trường, nguồn nét của từng add-on ở xu_ly.py.

Mở cửa sổ bằng:
- nút bên phải nút Preview của trình sửa thẻ (chỉ hiện khi note có trường đích);
- Browser > Notes > mục của add-on, chuột phải, hoặc phím tắt (Config: phim_tat): dùng khi chọn
  nhiều note (lúc đó Browser ẩn trình sửa thẻ).
Trong cửa sổ: xem từng note và chữ của nó, bấm Chạy để tạo GIF / SVG còn thiếu trong
collection.media, xem GIF hiện ra, rồi điền thẻ <img> vào trường đích (hoàn tác được bằng Edit > Undo).
"""

import sys

from aqt import gui_hooks
from aqt.qt import QAction, QKeySequence, qconnect
from aqt.utils import tooltip

from . import nut
from . import xu_ly as xl

_KHOA = f"_{xl.ten_addon()}_action"  # QAction của add-on này, gắn vào Browser
_DANH_DAU = "tao_gif_net_chu"  # đánh dấu QAction của mọi add-on tạo GIF: gom chung một nhóm menu


def _mo_tu_browser(browser):
    nids = list(browser.selected_notes())
    if not nids:
        tooltip("Chọn ít nhất 1 note trước.", parent=browser)
        return
    from . import hop_thoai

    def mo():
        hop_thoai.mo(browser, nids=nids)

    editor = getattr(browser, "editor", None)
    if editor is not None and editor.note is not None:
        editor.call_after_note_saved(mo)  # lưu ô đang sửa trước khi đọc note
    else:
        mo()


def _them_vao(menu, action):
    """Thêm action; chỉ thêm dấu ngăn nếu ngay trước đó chưa phải action của add-on tạo GIF khác."""
    cac = menu.actions()
    if not cac or not cac[-1].property(_DANH_DAU):
        menu.addSeparator()
    menu.addAction(action)


def _them_menu(browser):
    cfg = xl.cau_hinh()
    action = QAction(f"{xl.TIEU_DE} ({xl.ten_dich(cfg)})…", browser)
    action.setProperty(_DANH_DAU, True)
    phim_tat = str(cfg.get("phim_tat") or "").strip()
    if phim_tat:
        action.setShortcut(QKeySequence(phim_tat))
    qconnect(action.triggered, lambda _checked=False, b=browser: _mo_tu_browser(b))
    _them_vao(browser.form.menu_Notes, action)
    setattr(browser, _KHOA, action)


def _menu_chuot_phai(browser, menu):
    action = getattr(browser, _KHOA, None)
    if action is not None:
        _them_vao(menu, action)


def _dong_cua_so():
    hop_thoai = sys.modules.get(__name__ + ".hop_thoai")
    if hop_thoai is not None:
        hop_thoai.dong()


gui_hooks.editor_did_init.append(nut.gan_nut)
gui_hooks.editor_did_load_note.append(nut.cap_nhat_nut)
gui_hooks.browser_menus_did_init.append(_them_menu)
gui_hooks.browser_will_show_context_menu.append(_menu_chuot_phai)
gui_hooks.profile_will_close.append(_dong_cua_so)
