"""Cửa sổ có thể đã đóng khi việc chạy nền (QueryOp / CollectionOp) hay hộp khác (Build bộ thẻ lọc) xong: widget đã
xoá mà làm cha tooltip / hộp thoại, hay gọi hàm Qt của nó, thì lỗi "wrapped C/C++ object ... has been deleted".
Luật: callback chạy sau đó lấy cha bằng song(w), việc của riêng cửa sổ (nạp lại bảng…) chỉ làm khi con_song(w)."""

from aqt import mw, sip


def con_song(w):
    """True nếu widget w còn (chưa bị xoá)."""
    return w is not None and not sip.isdeleted(w)


def song(w):
    """w nếu còn sống, không thì cửa sổ chính."""
    return w if con_song(w) else mw
