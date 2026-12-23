"""Ba kiểu GIF nét chữ: tiếng Nhật (KanjiVG), tiếng Trung (Make Me a Hanzi), tiếng Đài Loan (Bộ Giáo dục Đài Loan).

Mỗi kiểu: tên gọi, config riêng (phần gif_nhat / gif_trung / gif_dai_loan), tên file, cách làm media cho một chữ.
hop_thoai.py, nut.py, __init__.py dùng chung cho cả ba, nhận một Kieu. Note thuộc kiểu nào: theo trường đích nó có
(cua_note; Image_ZH… → Trung, Image_TW… → Đài Loan, Image_JP-1 → Nhật). Tên file giữ như các add-on cũ: 漢.gif,
这_zh.gif, 說_tw.gif.
"""

import os

from . import hanzi as hz
from . import kanji as kj
from . import tien_ich
from .ve_gif import tao_gif

_CHUNG = {"kich_thuoc": 300, "ms_moi_net": 600, "ms_giu_cuoi": 2000, "ghi_de_gif": False, "chi_dien_trong": False}


class Kieu:
    """Một kiểu GIF. khoa: khoá lưu cỡ cửa sổ (tên add-on cũ, giữ cỡ đã lưu); phan: phần config."""

    can_lam = staticmethod(tien_ich.can_lam)
    la_trong = staticmethod(tien_ich.la_trong)
    ten_dich = staticmethod(tien_ich.ten_dich)
    truong_dich = staticmethod(tien_ich.truong_dich)

    def __init__(self, khoa, phan, tu, tieu_de, nguon_net, dong_tu_svg, hau_to, nguon, mac_dinh):
        self.khoa, self.phan = khoa, phan
        self.TU = tu  # tên gọi chữ trong giao diện
        self.TIEU_DE = tieu_de  # nhãn nút, tiêu đề cửa sổ
        self.NGUON_NET = nguon_net  # nơi lấy nét chữ
        self.DONG_TU_SVG = dong_tu_svg  # "tải": SVG tải nguyên (KanjiVG); "tạo": tạo từ dữ liệu nét tải về
        self.hau_to = hau_to  # 这_zh.gif: không trùng GIF kiểu khác cùng chữ
        self.nguon = nguon  # None = KanjiVG; "hanzi_writer" / "moe": xem hanzi.py
        self.mac_dinh = dict(_CHUNG, **mac_dinh)

    def cau_hinh(self):
        return tien_ich.cau_hinh(self.phan, self.mac_dinh)

    def luu_tuy_chon(self, **tuy_chon):
        tien_ich.luu_tuy_chon(self.phan, **tuy_chon)

    def cac_nguon(self, note, cfg):
        return tien_ich.cac_nguon(note, cfg["truong_nguon"])

    def lay_nguon(self, note, cfg):
        return tien_ich.lay_nguon(note, cfg["truong_nguon"])

    def tach(self, chu, cfg):
        return kj.tach_kanji(chu, cfg["bo_qua"]) if self.nguon is None else hz.tach(chu, cfg["bo_qua"])

    def ten_file(self, k, duoi):
        return f"{k}{self.hau_to}.{duoi}"

    def the_img(self, k, co_svg=True, co_gif=True):
        return (f'<img src="{self.ten_file(k, "svg")}">' if co_svg else "") + (
            f'<img src="{self.ten_file(k, "gif")}">' if co_gif else ""
        )

    def biet_khong_co(self, k):
        return kj.biet_khong_co(k) if self.nguon is None else hz.biet_khong_co(k, self.nguon)

    def co_file(self, thu_muc, k):
        """(có file SVG, có file GIF) của chữ k trong thư mục media."""
        return (
            os.path.exists(os.path.join(thu_muc, self.ten_file(k, "svg"))),
            os.path.exists(os.path.join(thu_muc, self.ten_file(k, "gif"))),
        )

    def gia_tri(self, ds, co):
        """Nội dung trường đích theo các file đang có; co: {chữ: (có svg, có gif)}."""
        return "".join(self.the_img(k, *co[k]) for k in ds if any(co[k]))

    def lam(self, col, k, cfg):
        """Tạo GIF / SVG còn thiếu của chữ k (chạy ở luồng phụ). Trả {"gif": đã tạo GIF, "svg": đã tải / tạo SVG,
        "khong_co": nguồn nét không có, "loi": lỗi mạng hoặc None, "so_net": số nét}."""
        if self.nguon is not None:
            return hz.lam(col, k, cfg, self.ten_file, self.nguon)
        return _lam_kanji(self, col, k, cfg)


def _lam_kanji(x, col, k, cfg):
    """Tiếng Nhật: tạo {k}.gif / tải {k}.svg (KanjiVG) còn thiếu."""
    kq = {"gif": False, "svg": False, "khong_co": False, "loi": None, "so_net": 0}
    thu_muc = col.media.dir()
    co_svg, co_gif = x.co_file(thu_muc, k)
    can_gif = cfg["ghi_de_gif"] or not co_gif
    if not (can_gif or not co_svg):
        return kq
    net = []
    if co_svg:
        with open(os.path.join(thu_muc, x.ten_file(k, "svg")), encoding="utf-8", errors="replace") as f:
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
            tien_ich.ghi_media(col, x.ten_file(k, "svg"), tai)
            kq["svg"] = True
        if not net:
            net = kj.doc_net(tai.decode("utf-8", errors="replace"))
    if can_gif:
        if not net:
            kq["khong_co"] = True
            return kq
        gif = tao_gif(net, cfg["kich_thuoc"], cfg["ms_moi_net"], cfg["ms_giu_cuoi"])
        tien_ich.ghi_media(col, x.ten_file(k, "gif"), gif)
        kq["gif"] = True
        kq["so_net"] = len(net)
    return kq


NHAT = Kieu("tao_gif_kanji", "gif_nhat", "kanji", "GIF kanji", "KanjiVG", "tải", "", None, {
    "truong_nguon": ["Japan", "Expression"], "truong_dich": ["Image_JP-1"], "bo_qua": "一", "phim_tat": "Ctrl+Alt+G"})
TRUNG = Kieu("tao_gif_hanzi", "gif_trung", "chữ Hán", "GIF Trung", "Make Me a Hanzi", "tạo", "_zh", "hanzi_writer", {
    "truong_nguon": ["Chinese"], "truong_dich": ["Image_ZH-1", "Image_ZH"], "bo_qua": "", "phim_tat": "Ctrl+Alt+H"})
DAI_LOAN = Kieu("tao_gif_hanzi_tw", "gif_dai_loan", "chữ Hán", "GIF Đài Loan", "Bộ Giáo dục Đài Loan", "tạo", "_tw",
                "moe", {"truong_nguon": ["Taiwan", "Taiwanese", "Traditional"], "truong_dich": ["Image_TW-1", "Image_TW"],
                        "bo_qua": "", "phim_tat": "Ctrl+Alt+W"})
CAC = (TRUNG, DAI_LOAN, NHAT)  # thứ tự dò kiểu của note


def cua_note(note):
    """Kiểu của note: kiểu đầu tiên (CAC) mà note có trường đích; None nếu không có."""
    return next((x for x in CAC if x.truong_dich(note, x.cau_hinh()) is not None), None)
