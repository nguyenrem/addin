"""Kiểm tra thẻ thiếu / trùng giữa JP_VN, VN_JP, JP_LS.

Menu Admin_GenZ > Kiểm tra > "Kiểm tra thiếu / trùng...". Cửa sổ hiện:
  - số note mỗi loại và chênh lệch,
  - mỗi loại: note không có thẻ loại khác (cột Thiếu ghi loại nào; Sinh thẻ thêm thẻ còn thiếu),
  - các nhóm note trùng nhau trong cùng một loại.
Loại / trường: phần "thieu_trung" trong Config (core.py).
"""

from aqt import gui_hooks

from ... import chung
from . import hop_thoai

PHAN = "thieu_trung"


def _cau_hinh():
    conf = chung.cau_hinh(PHAN)
    for khoa in ("truong_ghep", "truong_hien_thi"):
        if isinstance(conf.get(khoa), str):
            conf[khoa] = [conf[khoa]]
    return conf


def _mo_hop_thoai():
    hop_thoai.mo(_cau_hinh())


chung.them_menu("kiem_tra", "Kiểm tra thiếu / trùng...", _mo_hop_thoai, thu_tu=10)
gui_hooks.profile_will_close.append(hop_thoai.dong)
