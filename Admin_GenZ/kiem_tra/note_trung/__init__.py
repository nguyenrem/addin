"""Lọc note trùng: note từ cùng chữ Nhật + cách đọc (mặc định), hoặc note trùng hệt (cùng kiểu note, mọi trường giống
từng kí tự); gộp vào note giữ rồi xoá bản thừa.

Menu Admin_GenZ > Kiểm tra > "Lọc note trùng...". Cửa sổ chỉ quét, không sửa gì; gộp / xoá phải bấm nút và xác nhận,
hoàn tác được bằng Edit > Undo.
"""

from aqt import gui_hooks

from ... import chung
from . import hop_thoai

chung.them_menu("kiem_tra", "Lọc note trùng...", hop_thoai.mo, thu_tu=20)
gui_hooks.profile_will_close.append(hop_thoai.dong)
