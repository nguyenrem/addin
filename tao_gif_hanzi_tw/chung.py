"""Phần chung của các add-on tạo GIF nét chữ (tao_gif_kanji, tao_gif_hanzi, tao_gif_hanzi_tw).

File này giống hệt nhau trong mọi add-on đó; phần riêng từng tiếng nằm ở xu_ly.py.
"""

import html
import os
import re
import time
import unicodedata
import urllib.error
import urllib.request

from aqt import mw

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


def cau_hinh(mac_dinh):
    """Cấu hình của add-on trộn với mặc định: trường nguồn / đích thành list, số kẹp trong giới hạn."""
    cfg = dict(mac_dinh)
    cfg.update(mw.addonManager.getConfig(ten_addon()) or {})
    for khoa in ("truong_nguon", "truong_dich"):
        cfg[khoa] = _danh_sach(cfg[khoa]) or _danh_sach(mac_dinh[khoa])
    for khoa, (thap, cao) in _GIOI_HAN.items():
        try:
            cfg[khoa] = min(cao, max(thap, int(cfg[khoa])))
        except (TypeError, ValueError):
            cfg[khoa] = mac_dinh[khoa]
    cfg["bo_qua"] = str(cfg["bo_qua"] or "")
    return cfg


def luu_tuy_chon(**tuy_chon):
    """Ghi các ô tích của cửa sổ vào cấu hình, giữ nguyên các khoá khác như người dùng đã viết."""
    cfg = dict(mw.addonManager.getConfig(ten_addon()) or {})
    cfg.update(tuy_chon)
    mw.addonManager.writeConfig(ten_addon(), cfg)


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


def lay_nguon(note, cac_truong):
    """Trường nguồn đầu tiên (theo thứ tự cấu hình) có chữ -> (tên trường, chữ thuần)."""
    for ten in cac_truong:
        if ten in note:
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
