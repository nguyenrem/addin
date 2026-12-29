"""Nút "Sửa furigana" trong Browser: thêm dấu cách còn thiếu trước cụm furigana `chữ[cách đọc]` ở các note đã chọn, vd
あんなに練習[れんしゅう] -> あんなに 練習[れんしゅう] (cách tìm gốc: core.py; config: phần "sua_furigana").

Bấm là sửa ngay, không hỏi: chỉ thêm dấu cách, một bước Edit > Undo. Nút ở thanh menu của Browser, cạnh "Sinh thẻ";
cũng có trong menu Admin_GenZ và chuột phải."""

from aqt.operations import CollectionOp
from aqt.utils import showWarning, tooltip

from .. import chung
from . import core

PHAN = "sua_furigana"
TIEU_DE = "Sửa furigana"


def _cac_truong():
    t = chung.cau_hinh(PHAN).get("truong") or ["Expression"]
    return [t] if isinstance(t, str) else list(t)


def _bao(browser, kq, so_chon):
    if kq.so_note:
        chu = f"Đã thêm {kq.so_cho} dấu cách ở {kq.so_note} note (đã xét {so_chon}). Edit > Undo để hoàn tác."
    else:
        chu = f"Đã xét {so_chon} note: không có chỗ nào cần sửa."
    tooltip(chu, parent=chung.song(browser), period=5000)


def _sua(browser, nids):
    cac_truong = _cac_truong()
    CollectionOp(browser, lambda col: core.ghi(col, nids, cac_truong)).success(
        lambda kq: _bao(browser, kq, len(nids))).failure(
        lambda e: showWarning(f"{TIEU_DE}: lỗi, chưa đổi gì:\n{e!r}", parent=chung.song(browser),
                              title=TIEU_DE)).run_in_background()


def _da_chon(browser):
    chung.voi_note_da_chon(browser, lambda nids: _sua(browser, nids))


chung.them_nut_browser(TIEU_DE, _da_chon)
chung.them_browser("Sửa dấu cách furigana note đã chọn", _da_chon, thu_tu=17,
                   phim_tat=lambda: chung.cau_hinh(PHAN).get("phim_tat"))
