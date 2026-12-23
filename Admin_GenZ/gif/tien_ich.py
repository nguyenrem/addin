"""Phần chung của ba kiểu GIF nét chữ (Nhật, Trung, Đài Loan): config, trường nguồn / đích, ghi media, tải.

Phần riêng từng tiếng nằm ở kieu.py (và kanji.py, hanzi.py).
"""

import html
import os
import re
import time
import unicodedata
import urllib.error
import urllib.request

from .. import chung
from ..chung.truong import ten_nguon

_RE_THE_HTML = re.compile(r"<[^>]*>")
_RE_NGOAC = re.compile(r"\[[^\]]*\]")  # furigana 漢字[かんじ], pinyin 汉字[hàn zì] và [sound:…]
_RE_THE_TRU_ANH = re.compile(r"<(?!img\b)[^>]*>", re.I)
_GIOI_HAN = {"kich_thuoc": (100, 600), "ms_moi_net": (100, 5000), "ms_giu_cuoi": (500, 10000)}


def ten_addon():
    return __name__.split(".")[0]


def _danh_sach(v):
    if isinstance(v, str):
        v = [v]
    return [str(x).strip() for x in (v or []) if str(x).strip()]


def cau_hinh(phan, mac_dinh):
    """Config của phần `phan` (gif_nhat…) trộn với mặc định: trường nguồn / đích thành list, số kẹp trong giới hạn."""
    cfg = dict(mac_dinh)
    cfg.update(chung.cau_hinh(phan))
    for khoa in ("truong_nguon", "truong_dich"):
        cfg[khoa] = _danh_sach(cfg[khoa]) or _danh_sach(mac_dinh[khoa])
    for khoa, (thap, cao) in _GIOI_HAN.items():
        try:
            cfg[khoa] = min(cao, max(thap, int(cfg[khoa])))
        except (TypeError, ValueError):
            cfg[khoa] = mac_dinh[khoa]
    cfg["bo_qua"] = str(cfg["bo_qua"] or "")
    return cfg


def luu_tuy_chon(phan, **tuy_chon):
    """Ghi các ô tích của cửa sổ vào config của phần `phan`, giữ nguyên các khoá khác."""
    cfg = chung.cau_hinh(phan)
    cfg.update(tuy_chon)
    chung.ghi_cau_hinh(phan, cfg)


def ten_dich(cfg):
    return " / ".join(cfg["truong_dich"])


def truong_dich(note, cfg):
    """Trường đích đầu tiên (theo thứ tự cấu hình) mà note có, hoặc None."""
    return next((t for t in cfg["truong_dich"] if t in note), None)


def chu_tron(noi_dung):
    """Nội dung trường -> chữ thuần: bỏ thẻ HTML, &nbsp;…, phần trong ngoặc vuông."""
    s = html.unescape(_RE_THE_HTML.sub(" ", noi_dung))
    s = _RE_NGOAC.sub("", s)
    return unicodedata.normalize("NFC", s).strip()


def cac_nguon(note, cac_truong):
    """Tên các trường nguồn của note: các trường trong cấu hình mà kiểu note có, theo thứ tự; kiểu note không có trường
    nào trong đó (vd Japanese_VB): trường sắp xếp của nó (chung.truong)."""
    return ten_nguon(note.note_type(), cac_truong)


def lay_nguon(note, cac_truong):
    """Trường nguồn đầu tiên (cac_nguon) có chữ -> (tên trường, chữ thuần); không trường nào có chữ: (None, "")."""
    for ten in cac_nguon(note, cac_truong):
        chu = chu_tron(note[ten])
        if chu:
            return ten, chu
    return None, ""


def la_trong(noi_dung):
    """Trường chỉ có khoảng trắng, &nbsp; hoặc thẻ HTML rỗng (ảnh vẫn tính là có nội dung)."""
    return not _RE_THE_TRU_ANH.sub("", noi_dung).replace("&nbsp;", "").strip()


def can_lam(co, ghi_de):
    """co = (có SVG, có GIF): còn thiếu file, hoặc đang bật ghi đè."""
    co_svg, co_gif = co
    return ghi_de or not co_gif or not co_svg


def ghi_media(col, ten, du_lieu):
    """Lưu file vào collection.media đúng tên `ten`. File cũ cùng tên (nếu có) vào thùng rác media,
    nên lần đồng bộ sau đưa bản mới lên AnkiWeb."""
    if os.path.exists(os.path.join(col.media.dir(), ten)):
        col.media.trash_files([ten])
    ten_that = col.media.write_data(ten, du_lieu)
    if ten_that != ten:
        raise RuntimeError(f"Anki lưu thành {ten_that} thay vì {ten}")


def tai(url, cho=15):
    """GET url -> bytes, hoặc None nếu 404. Lỗi mạng thử lại 3 lần (chờ 0.6 s, 1.2 s) rồi mới báo."""
    yeu_cau = urllib.request.Request(url, headers={"User-Agent": f"Anki add-on {ten_addon()}"})
    loi = None
    for lan in range(3):
        try:
            with urllib.request.urlopen(yeu_cau, timeout=cho) as tra_loi:
                return tra_loi.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            loi = e
        except Exception as e:  # mạng, SSL, hết giờ
            loi = e
        if lan < 2:
            time.sleep(0.6 * (lan + 1))
    raise loi
