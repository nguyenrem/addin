"""Tạo GIF thứ tự nét chữ và điền trường ảnh của note: tiếng Nhật, tiếng Trung, tiếng Đài Loan (kieu.py).

Mở cửa sổ bằng:
- nút bên phải nút Preview của trình sửa thẻ (chỉ hiện khi note có trường đích; nhãn theo kiểu: GIF kanji / GIF
  Trung / GIF Đài Loan);
- Browser > Admin_GenZ > "GIF nét chữ...", chuột phải, hoặc phím tắt (phim_tat của gif_nhat / gif_trung /
  gif_dai_loan, mặc định Ctrl+Alt+G / H / W, phím nào cũng như nhau): dùng khi chọn nhiều note (lúc đó Browser ẩn trình
  sửa thẻ). Các note chọn chia theo kiểu (trường đích của kiểu note), mỗi kiểu một cửa sổ.
Trong cửa sổ: xem từng note và chữ của nó, bấm Chạy để tạo GIF / SVG còn thiếu trong collection.media, xem GIF hiện
ra, rồi điền thẻ <img> vào trường đích (hoàn tác được bằng Edit > Undo).
"""

import sys

from anki.utils import ids2str
from aqt import gui_hooks, mw
from aqt.utils import tooltip

from .. import chung
from . import kieu, nut


def mo_nhieu(parent, nids):
    """Chia `nids` theo kiểu (kiểu note có trường đích của kiểu nào: kieu.CAC), mở một cửa sổ cho mỗi kiểu."""
    from . import hop_thoai

    cfg = {x.khoa: x.cau_hinh() for x in kieu.CAC}
    cua_mid, theo_kieu, bo = {}, {}, 0
    thu_tu = {n: i for i, n in enumerate(nids)}
    for nid, mid in sorted(mw.col.db.all(f"select id, mid from notes where id in {ids2str(nids)}"),
                           key=lambda r: thu_tu.get(r[0], 0)):
        if mid not in cua_mid:
            nt = mw.col.models.get(mid)
            ten = {f["name"] for f in nt["flds"]} if nt else set()
            cua_mid[mid] = next((x for x in kieu.CAC if any(t in ten for t in cfg[x.khoa]["truong_dich"])), None)
        x = cua_mid[mid]
        if x is None:
            bo += 1
        else:
            theo_kieu.setdefault(x.khoa, (x, []))[1].append(nid)
    if not theo_kieu:
        dich = ", ".join(t for x in kieu.CAC for t in cfg[x.khoa]["truong_dich"])
        tooltip(f"Các note đã chọn không có trường đích GIF ({dich}).", parent=parent, period=5000)
        return
    for x, cac in theo_kieu.values():
        hop_thoai.mo(parent, x, nids=cac)
    if bo:
        tooltip(f"Bỏ qua {bo} note không có trường đích GIF.", parent=parent)


def _mo_tu_browser(browser):
    nids = list(browser.selected_notes())
    if not nids:
        tooltip("Chọn ít nhất 1 note trước.", parent=browser)
        return
    editor = getattr(browser, "editor", None)
    if editor is not None and editor.note is not None:
        editor.call_after_note_saved(lambda: mo_nhieu(browser, nids))  # lưu ô đang sửa trước khi đọc note
    else:
        mo_nhieu(browser, nids)


def _phim_tat():
    """Phím tắt của cả ba kiểu; phím của tiếng Nhật đứng đầu (hiện cạnh mục menu)."""
    return list(dict.fromkeys(str(x.cau_hinh().get("phim_tat") or "").strip()
                              for x in (kieu.NHAT, kieu.TRUNG, kieu.DAI_LOAN)))


def _dong_cua_so():
    hop_thoai = sys.modules.get(__name__ + ".hop_thoai")
    if hop_thoai is not None:
        hop_thoai.dong()


chung.them_browser("GIF nét chữ...", _mo_tu_browser, thu_tu=40, phim_tat=_phim_tat)
gui_hooks.editor_did_init.append(nut.gan_nut)
gui_hooks.editor_did_load_note.append(nut.cap_nhat_nut)
gui_hooks.profile_will_close.append(_dong_cua_so)
