"""Phần dùng chung của Admin_GenZ: config theo phần, thư mục dữ liệu riêng (cau_hinh.py); menu chính, menu Browser
và chuột phải (menu.py)."""

from .cau_hinh import ADDON, cau_hinh, ghi_cau_hinh, khi_doi_config, thu_muc_rieng
from .menu import TEN, cac_phim, menu_chinh, mo_cai_dat, them_browser, them_menu

__all__ = ["ADDON", "TEN", "cac_phim", "cau_hinh", "ghi_cau_hinh", "khi_doi_config", "menu_chinh", "mo_cai_dat", "them_browser",
           "them_menu", "thu_muc_rieng"]
