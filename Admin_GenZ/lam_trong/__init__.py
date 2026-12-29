"""Nút "Làm trống trường" trong Browser: xoá nội dung một trường ở mọi note đã chọn (kiểu note nào cũng được), một bước
Edit > Undo. Nút ở thanh menu của Browser, cạnh "Sửa furigana"; cũng có trong menu Admin_GenZ và chuột phải.

Bấm nút: đếm (chỉ đọc) rồi mở hộp chọn trường (hop_thoai.py); chỉ xoá khi bấm nút "Làm trống …" trong hộp. Chỉ xoá chữ
trong trường: note, thẻ, lịch ôn, file âm thanh / ảnh giữ nguyên. Config: phần "lam_trong"."""

import html

from aqt.operations import CollectionOp, QueryOp
from aqt.utils import showWarning, tooltip

from .. import chung
from . import core

PHAN = "lam_trong"
TIEU_DE = "Làm trống trường"


def _loi(browser, e):
    showWarning(f"{TIEU_DE}: lỗi, chưa đổi gì:\n{e!r}", parent=chung.song(browser), title=TIEU_DE)


def _lam(browser, nids):
    QueryOp(parent=browser, op=lambda col: core.thong_ke(col, nids),
            success=lambda cac: _hoi(browser, nids, cac)).failure(
        lambda e: _loi(browser, e)).with_progress("Đang đếm…").run_in_background()


def _hoi(browser, nids, cac):
    from .hop_thoai import HopLamTrong

    if not chung.con_song(browser):  # Browser đã đóng trong lúc đếm
        return
    hop = HopLamTrong(browser, len(nids), cac)
    if not hop.exec():
        return
    ten = hop.chon().ten
    CollectionOp(browser, lambda col: core.ghi(col, nids, ten)).success(
        lambda kq: tooltip(f"Đã làm trống {html.escape(ten)} ở {kq.so_note} note. Edit > Undo để hoàn tác.",
                           parent=chung.song(browser), period=5000)).failure(
        lambda e: _loi(browser, e)).run_in_background()


def _da_chon(browser):
    chung.voi_note_da_chon(browser, lambda nids: _lam(browser, nids))


chung.them_nut_browser(TIEU_DE, _da_chon)
chung.them_browser("Làm trống trường của note đã chọn...", _da_chon, thu_tu=18,
                   phim_tat=lambda: chung.cau_hinh(PHAN).get("phim_tat"))
