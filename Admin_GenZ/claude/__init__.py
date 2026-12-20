"""Điền nội dung thẻ bằng Claude.

Browser: chọn 1 hoặc nhiều thẻ, rồi menu Admin_GenZ > "Điền thẻ bằng Claude..." (hoặc chuột phải > Admin_GenZ).
Thanh menu chính: Admin_GenZ > Tạo thẻ > cùng mục đó (mở Browser, dùng các thẻ đang chọn ở đó). Cửa sổ cho chọn trường
cần điền, chạy Claude, xem trước kết quả, rồi mới ghi vào thẻ (hoàn tác được bằng Edit > Undo).
Config: phần "claude" trong Admin_GenZ > Cài đặt….
"""

import sys

import aqt
from aqt import gui_hooks, mw
from aqt.utils import tooltip

from .. import chung

PHAN = "claude"
_TEN_MENU = "Điền thẻ bằng Claude..."


def _cau_hinh():
    conf = chung.cau_hinh(PHAN)
    truong = conf.get("truong") or []
    if isinstance(truong, dict):
        truong = list(truong.items())
    conf["truong"] = [[str(t[0]), str(t[1])] for t in truong if len(t) == 2]
    return conf


def _luu_cau_hinh(conf):
    chung.ghi_cau_hinh(PHAN, conf)


def _mo(browser):
    nids = list(browser.selected_notes())
    if not nids:
        tooltip("Chọn ít nhất 1 thẻ trước.", parent=browser)
        return
    from . import hop_thoai

    hop_thoai.mo(browser, nids, _cau_hinh(), _luu_cau_hinh)


def _mo_tu_menu_chinh():
    if mw.col is None:
        return
    browser = aqt.dialogs.open("Browser", mw)
    if not list(browser.selected_notes()):
        tooltip(f"Chọn thẻ cần điền trong Browser rồi bấm {chung.TEN} > {_TEN_MENU} (hoặc chuột phải).",
                period=5000, parent=browser)
        return
    _mo(browser)


def _dong_cua_so():
    hop_thoai = sys.modules.get(__name__ + ".hop_thoai")
    if hop_thoai is not None:
        hop_thoai.dong()


chung.them_menu("tao_the", _TEN_MENU, _mo_tu_menu_chinh, thu_tu=20)
chung.them_browser(_TEN_MENU, _mo, thu_tu=20, phim_tat=lambda: _cau_hinh().get("phim_tat"))
gui_hooks.profile_will_close.append(_dong_cua_so)
