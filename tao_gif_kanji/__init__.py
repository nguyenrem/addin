"""Add-on: tạo GIF thứ tự nét cho kanji và điền Image_JP-1, giống dự án TextToImageWebAPI.

Mở cửa sổ "GIF kanji" bằng:
- nút "GIF kanji" bên phải nút Preview của trình sửa thẻ (cửa sổ Add / Edit: sau "Cards...");
- Browser > Notes > "GIF kanji (Image_JP-1)…", chuột phải, hoặc phím tắt (mặc định Ctrl+Alt+G):
  dùng khi chọn nhiều note (lúc đó Browser ẩn trình sửa thẻ).
Trong cửa sổ: xem từng note và kanji của nó, bấm Chạy để tạo {kanji}.gif còn thiếu trong
collection.media (tải {kanji}.svg từ KanjiVG nếu thiếu), xem GIF hiện ra, rồi điền
<img src="漢.svg"><img src="漢.gif">… vào Image_JP-1 (hoàn tác được bằng Edit > Undo).
Trường nguồn / đích, kích thước, tốc độ, phím tắt chỉnh ở Tools > Add-ons > (chọn add-on) > Config.
"""

import sys

from aqt import gui_hooks
from aqt.qt import QAction, QKeySequence, qconnect
from aqt.utils import tooltip

from . import nut
from . import xu_ly as xl

TEN_MENU = "GIF kanji (Image_JP-1)…"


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


def _them_menu(browser):
    action = QAction(TEN_MENU, browser)
    phim_tat = str(xl.cau_hinh().get("phim_tat") or "").strip()
    if phim_tat:
        action.setShortcut(QKeySequence(phim_tat))
    qconnect(action.triggered, lambda _checked=False, b=browser: _mo_tu_browser(b))
    browser.form.menu_Notes.addSeparator()
    browser.form.menu_Notes.addAction(action)
    browser._tao_gif_kanji_action = action


def _menu_chuot_phai(browser, menu):
    action = getattr(browser, "_tao_gif_kanji_action", None)
    if action is not None:
        menu.addSeparator()
        menu.addAction(action)


def _dong_cua_so():
    hop_thoai = sys.modules.get(__name__ + ".hop_thoai")
    if hop_thoai is not None:
        hop_thoai.dong()


gui_hooks.editor_did_init.append(nut.gan_nut)
gui_hooks.browser_menus_did_init.append(_them_menu)
gui_hooks.browser_will_show_context_menu.append(_menu_chuot_phai)
gui_hooks.profile_will_close.append(_dong_cua_so)
