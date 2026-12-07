"""Phần dùng chung: cấu hình, làm media cho một kanji, giá trị điền vào trường đích."""

import os
import re

from aqt import mw

from . import kanji as kj
from .ve_gif import tao_gif

_MAC_DINH = {
    "truong_nguon": ["Japan", "Expression"],
    "truong_dich": "Image_JP-1",
    "bo_qua": "一",
    "kich_thuoc": 300,
    "ms_moi_net": 600,
    "ms_giu_cuoi": 2000,
    "ghi_de_gif": False,
    "chi_dien_trong": False,
    "phim_tat": "Ctrl+Alt+G",
}
_GIOI_HAN = {"kich_thuoc": (100, 600), "ms_moi_net": (100, 5000), "ms_giu_cuoi": (500, 10000)}
_RE_THE_TRU_ANH = re.compile(r"<(?!img\b)[^>]*>", re.I)


def _ten_addon():
    return __name__.split(".")[0]


def cau_hinh():
    cfg = dict(_MAC_DINH)
    cfg.update(mw.addonManager.getConfig(_ten_addon()) or {})
    if isinstance(cfg["truong_nguon"], str):
        cfg["truong_nguon"] = [cfg["truong_nguon"]]
    for khoa, (thap, cao) in _GIOI_HAN.items():
        try:
            cfg[khoa] = min(cao, max(thap, int(cfg[khoa])))
        except (TypeError, ValueError):
            cfg[khoa] = _MAC_DINH[khoa]
    cfg["bo_qua"] = str(cfg["bo_qua"] or "")
    return cfg


def luu_cau_hinh(cfg):
    mw.addonManager.writeConfig(_ten_addon(), cfg)


def la_trong(noi_dung):
    """Trường chỉ có khoảng trắng, &nbsp; hoặc thẻ HTML rỗng (ảnh vẫn tính là có nội dung)."""
    return not _RE_THE_TRU_ANH.sub("", noi_dung).replace("&nbsp;", "").strip()


def co_file(thu_muc, k):
    """(có {k}.svg, có {k}.gif) trong thư mục media."""
    return os.path.exists(os.path.join(thu_muc, f"{k}.svg")), os.path.exists(os.path.join(thu_muc, f"{k}.gif"))


def can_lam(co, ghi_de):
    co_svg, co_gif = co
    return ghi_de or not co_gif or not co_svg


def gia_tri(ds_kanji, co):
    """Nội dung trường đích theo các file đang có; co: {kanji: (có svg, có gif)}."""
    return "".join(kj.the_img(k, *co[k]) for k in ds_kanji if any(co[k]))


def ghi_media(col, ten, du_lieu):
    """Lưu file vào collection.media đúng tên `ten`. File cũ cùng tên (nếu có) vào thùng rác media,
    nên lần đồng bộ sau đưa bản mới lên AnkiWeb."""
    if os.path.exists(os.path.join(col.media.dir(), ten)):
        col.media.trash_files([ten])
    ten_that = col.media.write_data(ten, du_lieu)
    if ten_that != ten:
        raise RuntimeError(f"Anki lưu thành {ten_that} thay vì {ten}")


def lam_kanji(col, k, cfg):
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
        with open(os.path.join(thu_muc, f"{k}.svg"), encoding="utf-8", errors="replace") as f:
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
            ghi_media(col, f"{k}.svg", tai)
            kq["svg"] = True
        if not net:
            net = kj.doc_net(tai.decode("utf-8", errors="replace"))
    if can_gif:
        if not net:
            kq["khong_co"] = True
            return kq
        ghi_media(col, f"{k}.gif", tao_gif(net, cfg["kich_thuoc"], cfg["ms_moi_net"], cfg["ms_giu_cuoi"]))
        kq["gif"] = True
        kq["so_net"] = len(net)
    return kq
