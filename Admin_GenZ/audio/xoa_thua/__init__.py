"""Xoá các file audio trong thư mục media (collection.media) mà không note / mẫu thẻ nào dùng.

Menu Admin_GenZ > Dọn dẹp > "Xoá audio không dùng...". Cửa sổ chỉ quét, không sửa gì; xoá phải bấm nút và xác nhận.
Xoá = chuyển vào thùng rác media của Anki: khôi phục ở Tools > Check Media > Restore Deleted.
Đuôi file tính là audio: "duoi_audio" trong phần "xoa_audio" của Config.
"""

from aqt import gui_hooks

from ... import chung
from . import core, hop_thoai

PHAN = "xoa_audio"


def _cau_hinh():
    c = {"duoi_audio": list(core.DUOI_AUDIO)}
    c.update(chung.cau_hinh(PHAN))
    return c


chung.them_menu("don_dep", "Xoá audio không dùng...", lambda: hop_thoai.mo(_cau_hinh()), thu_tu=10)
gui_hooks.profile_will_close.append(hop_thoai.dong)
