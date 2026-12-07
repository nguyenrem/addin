"""Phần riêng của add-on tiếng Trung: tên gọi, cấu hình mặc định, nguồn nét, tên file.

hop_thoai.py, nut.py, __init__.py, chung.py và ve_gif.py giống hệt các add-on tiếng Nhật / Đài Loan;
hanzi.py giống hệt bản Đài Loan. Mọi khác biệt nằm ở khối hằng số dưới đây.
"""

import os

from . import chung
from . import hanzi as hz
from .chung import can_lam, la_trong, luu_tuy_chon, ten_addon, ten_dich, truong_dich  # noqa: F401

TU = "chữ Hán"  # tên gọi chữ trong giao diện
TIEU_DE = "GIF Trung"  # nhãn nút, tiêu đề cửa sổ, menu
NGUON_NET = "Make Me a Hanzi"  # nơi lấy nét chữ
DONG_TU_SVG = "tạo"  # SVG được tạo từ dữ liệu nét tải về
_NGUON = "hanzi_writer"  # xem hanzi.py
_HAU_TO = "_zh"  # 这_zh.gif: không trùng GIF tiếng Nhật / Đài Loan cùng chữ

_MAC_DINH = {
    "truong_nguon": ["Chinese"],
    "truong_dich": ["Image_ZH-1", "Image_ZH"],
    "bo_qua": "",
    "kich_thuoc": 300,
    "ms_moi_net": 600,
    "ms_giu_cuoi": 2000,
    "ghi_de_gif": False,
    "chi_dien_trong": False,
    "phim_tat": "Ctrl+Alt+H",
}


def cau_hinh():
    return chung.cau_hinh(_MAC_DINH)


def lay_nguon(note, cfg):
    return chung.lay_nguon(note, cfg["truong_nguon"])


def tach(chu, cfg):
    return hz.tach(chu, cfg["bo_qua"])


def ten_file(k, duoi):
    return f"{k}{_HAU_TO}.{duoi}"


def the_img(k, co_svg=True, co_gif=True):
    return (f'<img src="{ten_file(k, "svg")}">' if co_svg else "") + (
        f'<img src="{ten_file(k, "gif")}">' if co_gif else ""
    )


def biet_khong_co(k):
    return hz.biet_khong_co(k, _NGUON)


def co_file(thu_muc, k):
    """(có file SVG, có file GIF) của chữ k trong thư mục media."""
    return (
        os.path.exists(os.path.join(thu_muc, ten_file(k, "svg"))),
        os.path.exists(os.path.join(thu_muc, ten_file(k, "gif"))),
    )


def gia_tri(ds, co):
    """Nội dung trường đích theo các file đang có; co: {chữ: (có svg, có gif)}."""
    return "".join(the_img(k, *co[k]) for k in ds if any(co[k]))


def lam(col, k, cfg):
    return hz.lam(col, k, cfg, ten_file, _NGUON)
