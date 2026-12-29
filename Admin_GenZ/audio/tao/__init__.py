"""Tạo audio bằng Google Cloud Text-to-Speech (hoặc bản sao file mẫu ReName.mp3, cùng quy tắc tên) và ghi [sound:]
vào các trường Audio; xoá audio của các trường đã chọn (xoá xong tạo lại); đổi tên audio có sẵn theo quy tắc tên đó
(tab Đổi tên audio).

Browser: chọn note, rồi menu Admin_GenZ > "Tạo audio..." (hoặc chuột phải > Admin_GenZ). Thanh menu chính: Admin_GenZ >
Tạo thẻ > cùng mục đó (mở Browser, dùng các note đang chọn ở đó). Trong trình sửa note (Add / Browser / Edit) có nút
loa trên thanh công cụ: tạo ngay cho note đang mở. Quy tắc đặt tên, SSML, giọng mặc định giống tính năng "Tạo Audio"
của TextToImageWebAPI. Chỉ ghi vào trường đang trống; hoàn tác bằng Edit > Undo.
Config: phần "audio". Giọng đã dùng, bộ đếm tháng: Admin_GenZ/user_files/audio/.
"""

import sys

import aqt
from aqt import gui_hooks, mw
from aqt.utils import tooltip

from ... import chung
from . import google_tts

PHAN = "audio"
_TEN_MENU = "Tạo audio..."


def _cau_hinh():
    conf = chung.cau_hinh(PHAN)
    giong = dict(google_tts.GIONG_MAC_DINH)
    giong.update({k: str(v) for k, v in (conf.get("giong") or {}).items() if v})
    conf["giong"] = giong
    return conf


def _luu_cau_hinh(conf):
    chung.ghi_cau_hinh(PHAN, conf)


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
        tooltip(f"Chọn note cần tạo audio trong Browser rồi bấm {chung.TEN} > {_TEN_MENU} (hoặc chuột phải).",
                period=5000, parent=browser)
        return
    _mo(browser)


def _them_nut_soan(buttons, editor):
    from . import nut_soan

    nut_soan.them_nut(buttons, editor, _cau_hinh)


def _dong_profile():
    for ten in ("hop_thoai", "tab_doi_ten", "nut_soan"):
        m = sys.modules.get(f"{__name__}.{ten}")
        if m is not None:
            m.dong()


chung.them_menu("tao_the", _TEN_MENU, _mo_tu_menu_chinh, thu_tu=40)
chung.them_browser(_TEN_MENU, _mo, thu_tu=30, phim_tat=lambda: _cau_hinh().get("phim_tat"))
gui_hooks.editor_did_init_buttons.append(_them_nut_soan)
gui_hooks.profile_will_close.append(_dong_profile)
