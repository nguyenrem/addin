"""Kiểm tra thẻ thiếu cặp / trùng giữa JP_VN, VN_JP, JP_LS.

Menu Admin_GenZ > Kiểm tra > "Kiểm tra thiếu / trùng...". Cửa sổ hiện:
  - số thẻ mỗi tag và chênh lệch,
  - mỗi tag: thẻ không có thẻ tương ứng ở tag khác (cột Thiếu ghi tag nào),
  - các nhóm thẻ trùng nhau trong cùng một tag.
Tag / trường: phần "thieu_trung" trong Config.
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
