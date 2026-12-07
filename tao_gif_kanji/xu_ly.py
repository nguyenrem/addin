"""Phần riêng của add-on tiếng Nhật: tên gọi, cấu hình mặc định, tên file, làm media cho một kanji.

hop_thoai.py, nut.py, __init__.py, chung.py và ve_gif.py giống hệt các add-on tiếng Trung / Đài Loan:
mọi khác biệt nằm ở file này (và kanji.py).
"""

import os

from . import chung
from . import kanji as kj
from .chung import can_lam, la_trong, luu_tuy_chon, ten_addon, ten_dich, truong_dich  # noqa: F401
from .ve_gif import tao_gif

TU = "kanji"  # tên gọi chữ trong giao diện
TIEU_DE = "GIF kanji"  # nhãn nút, tiêu đề cửa sổ, menu
NGUON_NET = "KanjiVG"  # nơi lấy nét chữ
DONG_TU_SVG = "tải"  # SVG được tải nguyên từ KanjiVG

_MAC_DINH = {
    "truong_nguon": ["Japan", "Expression"],
    "truong_dich": ["Image_JP-1"],
    "bo_qua": "一",
    "kich_thuoc": 300,
    "ms_moi_net": 600,
    "ms_giu_cuoi": 2000,
    "ghi_de_gif": False,
    "chi_dien_trong": False,
    "phim_tat": "Ctrl+Alt+G",
}


def cau_hinh():
    return chung.cau_hinh(_MAC_DINH)


def lay_nguon(note, cfg):
    return chung.lay_nguon(note, cfg["truong_nguon"])


def tach(chu, cfg):
    return kj.tach_kanji(chu, cfg["bo_qua"])


def ten_file(k, duoi):
    return f"{k}.{duoi}"


def the_img(k, co_svg=True, co_gif=True):
    return (f'<img src="{ten_file(k, "svg")}">' if co_svg else "") + (
        f'<img src="{ten_file(k, "gif")}">' if co_gif else ""
    )


def biet_khong_co(k):
    return kj.biet_khong_co(k)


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
    """Tạo {k}.gif / tải {k}.svg còn thiếu (chạy ở luồng phụ).
    Trả {"gif": đã tạo GIF, "svg": đã tải SVG, "khong_co": KanjiVG không có, "loi": lỗi mạng hoặc None,
    "so_net": số nét}."""
    kq = {"gif": False, "svg": False, "khong_co": False, "loi": None, "so_net": 0}
    thu_muc = col.media.dir()
    co_svg, co_gif = co_file(thu_muc, k)
    can_gif = cfg["ghi_de_gif"] or not co_gif
    if not (can_gif or not co_svg):
        return kq
    net = []
    if co_svg:
        with open(os.path.join(thu_muc, ten_file(k, "svg")), encoding="utf-8", errors="replace") as f:
            net = kj.doc_net(f.read())
    if not co_svg or (can_gif and not net):
        try:
            tai = kj.tai_svg(k)
        except Exception as e:
            kq["loi"] = str(e) or type(e).__name__
            return kq
        if tai is None:
            kq["khong_co"] = True
            return kq
        if not co_svg:
            chung.ghi_media(col, ten_file(k, "svg"), tai)
            kq["svg"] = True
        if not net:
            net = kj.doc_net(tai.decode("utf-8", errors="replace"))
    if can_gif:
        if not net:
            kq["khong_co"] = True
            return kq
        gif = tao_gif(net, cfg["kich_thuoc"], cfg["ms_moi_net"], cfg["ms_giu_cuoi"])
        chung.ghi_media(col, ten_file(k, "gif"), gif)
        kq["gif"] = True
        kq["so_net"] = len(net)
    return kq
