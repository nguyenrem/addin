"""Phần dùng chung của Admin_GenZ: config theo phần, thư mục dữ liệu riêng (cau_hinh.py); menu chính, menu Browser
và chuột phải (menu.py); cửa sổ đã đóng khi việc chạy nền xong (cua_so.py); chọn trường của note theo tên, kiểu
note không có thì trường sắp xếp (truong.py)."""

from .cau_hinh import ADDON, cau_hinh, ghi_cau_hinh, khi_doi_config, thu_muc_rieng
from .cua_so import con_song, song
from .menu import (TEN, cac_phim, menu_chinh, mo_cai_dat, them_browser, them_menu, them_nut_browser,
                   voi_note_da_chon)

__all__ = ["ADDON", "TEN", "cac_phim", "cau_hinh", "con_song", "ghi_cau_hinh", "khi_doi_config", "menu_chinh", "mo_cai_dat",
           "song", "them_browser", "them_menu", "them_nut_browser", "thu_muc_rieng",
           "voi_note_da_chon"]
