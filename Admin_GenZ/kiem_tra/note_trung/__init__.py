"""Tìm note trùng hệt nhau (cùng kiểu note, mọi trường giống từng kí tự) và xoá bản thừa.

Menu Admin_GenZ > Kiểm tra > "Tìm note trùng hệt...". Cửa sổ chỉ quét, không sửa gì; xoá phải bấm nút và xác nhận,
hoàn tác được bằng Edit > Undo.
"""

from aqt import gui_hooks

from ... import chung
from . import hop_thoai

chung.them_menu("kiem_tra", "Tìm note trùng hệt...", hop_thoai.mo, thu_tu=20)
gui_hooks.profile_will_close.append(hop_thoai.dong)
