"""Tab "Tìm + Tạo (Nghe)": lọc thẻ theo điều kiện (mặc định đã ôn hôm nay; ô chọn mẫu như tab Tìm tương ứng:
Again/Hard, Again, Đã ôn × hôm nay / hôm qua, Again/Hard 7 ngày qua, Đã từng ôn, Tất cả thẻ, hoặc tự gõ), tạo bộ thẻ lọc, xuất ra
nhiều file .txt theo điểm (xem hop_thoai_chung.Diem: Again + 0.5 × Hard, +1 nếu cuối khoảng vẫn chưa nhớ ra), mỗi
khoảng điểm một file. Điểm tính các lần bấm trong khoảng ngày của rated trong điều kiện; không có rated: mọi lúc.
Mỗi note một dòng: note từ có ba thẻ (JP_VN, VN_JP, JP_LS) thì điểm cộng các thẻ khớp điều kiện.
Thẻ kanji (tag_jp_kj) không có audio: không xuất note kanji mà xuất các note từ có thẻ JP_VN (note trong hệ thống,
loai.py) của từ nhóm "Đang ôn" trong Note_ (✎ KJ ghi), vào file theo điểm thẻ kanji. Một note xuất từ nhiều dòng
(dòng của nó, các thẻ kanji) vào file của điểm cao nhất.
Thẻ chia thể (note chia_kieu_note, mặc định Japanese_VB) có âm cho từng thể: không xuất cả note (13 âm) mà mỗi thẻ đã
lọc một dòng theo cột note từ (kieu_tu): Audio_JP = âm mặt trước (thể hỏi, như mẫu thẻ chọn: tab_chia_the.the_hoi, thể
ngẫu nhiên theo ngày của lần bấm cuối), Audio_VN = âm mặt sau (thể đích); Expression / Japan = dạng mặt trước, Mean_VI
= dạng mặt sau · nghĩa. Thẻ thiếu một trong hai âm: không xuất (câu cảnh báo).
Bộ thẻ lọc: thẻ từ chia theo nhóm câu (nhom_cau), trong mỗi nhóm tách theo loại như ô tách cạnh nút tạo (on_tach, mặc
định mỗi loại một bộ: JP_VN | VN_JP | JP_LS); thẻ kanji một bộ riêng."""

import csv
import html
import io
import os
import re
import tempfile
from datetime import date, datetime
from typing import NamedTuple

from anki.collection import NoteIdsLimit
from anki.decks import DeckId
from anki.errors import SearchError
from anki.utils import ids2str
from aqt import mw
from aqt.operations import QueryOp
from aqt.qt import (
    QAbstractItemView,
    QCheckBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QRegularExpression,
    QRegularExpressionValidator,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    Qt,
    qconnect,
)
from aqt.utils import showWarning, tooltip

from .. import chung
from .hop_thoai_chung import (
    CONG_THUC,
    ChonDieuKien,
    Diem,
    bo_the_phu,
    cac_loai,
    canh_bao,
    chia_theo_tach,
    chu_ngay,
    chu_thuan,
    cot_keo_duoc,
    deck_gom,
    khoang_ngay,
    lan_bam_cuoi,
    luu_cot,
    mo_browser,
    noi_canh_bao,
    tao_nhieu_bo_loc,
    ten_bo_loc,
    ten_gom,
    ten_loai,
    tinh_diem,
    vua_tieu_de,
)
from .kanji import tu_cua_kanji, tu_dang_on, tu_dang_on_tho
from .loai import kieu_tu, loai_cua_the
from .nhom_cau import KANJI, NhomCau
from .tab_chia_the import KIEU_NOTE, THE_CUA_LOAI, loai_the, the_hoi, truong_am, truong_nghia
from .tab_the_moi import ChonTach
from .tu_lien_quan import NutSo
from .xoa_bo_loc import mo_xoa_bo_loc

# (khoá config, chữ hiện, mặc định) — giống hộp Export của Anki
TUY_CHON_XUAT = [
    ("html", "Include HTML and media references", True),
    ("tags", "Include tags", True),
    ("deck", "Include deck name", False),
    ("notetype", "Include note type name", False),
    ("guid", "Include unique identifier", False),
]
_DO = Qt.GlobalColor.red
_KJ = "Thẻ kanji không có audio: xuất note JP_VN của các từ nhóm “Đang ôn” trong Note_. "
# note kanji không có note JP_VN nào để xuất thay (_tim_jp_vn): lý do -> (câu cảnh báo, gợi ý ở ô File)
_LY_DO = {
    "trong": ("{n} note kanji chưa có từ “Đang ôn” trong Note_ (chưa điền ✎ KJ), không xuất.",
              _KJ + "Note_ chưa có khối “Đang ôn” (chưa điền ✎ KJ, hoặc mọi từ đã sang “Đã học nhiều”) nên không xuất."),
    "cau": ("{n} note kanji có Note_ cũ chỉ ghi câu, chưa có từ đơn (bấm ✎ KJ để điền lại), không xuất.",
            _KJ + "Khối “Đang ôn” chỉ có câu (Note_ điền từ trước khi thẻ kanji chỉ lấy từ đơn): bấm ✎ KJ để điền lại."),
    "the": ("{n} note kanji có từ “Đang ôn” nhưng các từ đó không có thẻ JP_VN, không xuất.",
            _KJ + "Các từ đơn trong khối “Đang ôn” không có thẻ JP_VN (ngoài hệ thống) nên không xuất."),
}
_VB = "Thẻ chia thể: mỗi thẻ một dòng, Audio_JP = âm mặt trước (thể hỏi), Audio_VN = âm mặt sau (thể đích)"
_VB_THIEU = "{n} thẻ chia thể thiếu âm mặt trước hoặc mặt sau (trường Audio_<thể> trống), không xuất."
# cột note từ khi không có kiểu note từ (kieu_tu) trong collection
_COT_TU = ("Mean_JP", "Pro_EN", "Expression", "Japan", "Pro_JP", "Mean_VI", "Note_", "Image_JP-1", "Audio_EN",
           "Audio_JP", "Audio_VN", "MP4", "Image_Anime_JP", "Image_JP-2", "Image_JP-3", "Audio_Example_JP1",
           "Audio_Example_JP2", "VN_JP", "JP_LS", "Tu_KJ")
_RE_DOC = re.compile(r" ?([^ >]+?)\[(.+?)\]")  # 会[あ]う -> 会う, như {{kanji:}} của Anki
_COT_DIEM, _COT_FILE = 4, 5
# Khoảng gợi ý: điểm càng cao = hôm nay quên càng nhiều = chưa thuộc = cần lặp nhiều hơn.
# Tên file = mức lặp (0 ít nhất, 3 nhiều nhất). Điểm luôn là bội của 0.5.
# [từ, đến, tên file, ý nghĩa] — giữ giống _KHOANG_MOI trong __init__.py
KHOANG_GOI_Y = [
    [0, 1, "0.txt", "Gần thuộc: chỉ Hard, hoặc quên 1 lần rồi nhớ ra"],
    [1.5, 2, "1.txt", "Quên 1 lần chưa nhớ ra, hoặc quên 2 lần rồi nhớ ra"],
    [2.5, 4, "2.txt", "Quên 2–4 lần"],
    [4.5, None, "3.txt", "Quên nhiều lần: chưa thuộc"],
]


def _so(chu):
    """'1,5' / '1.5' / '' -> 1.5 / None."""
    chu = chu.strip().replace(",", ".")
    if not chu or chu == ".":
        return None
    return float(chu)


def _gon(so):
    """1.0 -> 1 cho config dễ đọc."""
    return int(so) if so is not None and float(so).is_integer() else so


def _chu_so(so):
    if so is None:
        return ""
    so = float(so)
    return str(int(so)) if so.is_integer() else str(so)

_VAI_TRO_NID = Qt.ItemDataRole.UserRole


class DongVB(NamedTuple):
    """Một thẻ chia thể đã lọc: một dòng của file nghe."""
    cid: int
    the: str  # thể đích (mặt sau)
    goc: str  # thể hỏi (mặt trước, tab_chia_the.the_hoi)
    truoc: str  # dạng mặt trước, bỏ cách đọc, vd 会う
    sau: str  # dạng mặt sau, vd 会って
    co_am: bool  # cả hai trường âm (Audio_<thể hỏi>, Audio_<thể đích>) có nội dung


def _o(s):
    """Một ô như export_note_csv: có tab, ngoặc kép, xuống dòng hoặc # thì bọc ngoặc kép."""
    return '"' + s.replace('"', '""') + '"' if re.search(r'[\t"\r\n#]', s) else s


def _doc_xuat(duong):
    """Các hàng (list ô) của file export_note_csv, bỏ các dòng đầu "#…"."""
    with open(duong, encoding="utf-8", newline="") as f:
        s = f.read()
    while s.startswith("#"):
        s = s.partition("\n")[2]
    return list(csv.reader(io.StringIO(s), delimiter="\t"))


def _dong_vb(x, f):
    """{cột note từ: ô} dòng của thẻ chia thể `x` (DongVB) từ các ô `f` ({trường: ô}) của note."""
    truoc, sau, nghia = f.get(loai_the(x.goc), ""), f.get(loai_the(x.the), ""), f.get(truong_nghia(x.the), "").strip()
    sau = _RE_DOC.sub(r"\1", sau)
    return {"Expression": truoc, "Japan": _RE_DOC.sub(r"\1", truoc), "Mean_VI": f"{sau} · {nghia}" if nghia else sau,
            "Image_JP-1": f.get("Image_JP-1", ""), "Audio_JP": f.get(truong_am(x.goc), ""),
            "Audio_VN": f.get(truong_am(x.the), "")}


def _ghi_co_vb(col, duong, thuong, vb, ten_vb, cot, chon):
    """Ghi file `duong` như export_note_csv với tuỳ chọn `chon` (dòng đầu, cột guid / notetype / deck, các trường,
    tags): các note `thuong` nguyên note, rồi mỗi thẻ của `vb` ({nid note chia thể: [DongVB]}) một dòng theo cột note
    từ `cot` (_dong_vb). Ô của note chia thể lấy từ export_note_csv của chính note (cùng tuỳ chọn HTML; trường theo
    `ten_vb`). Trả (số note thường, số dòng chia thể)."""
    def xuat(ra, nids, guid):
        return col.export_note_csv(
            out_path=ra, limit=NoteIdsLimit(note_ids=nids), with_html=chon["html"], with_tags=chon["tags"],
            with_deck=chon["deck"], with_notetype=chon["notetype"], with_guid=guid)

    truoc = sum(1 for k in ("guid", "notetype", "deck") if chon[k])  # số cột trước các trường
    duoi = 1 if chon["tags"] else 0
    hang = []  # [(ô trước, ô trường, ô tags)]
    if thuong:
        xuat(duong, thuong, chon["guid"])
        hang = [(h[:truoc], h[truoc:len(h) - duoi], h[len(h) - duoi:]) for h in _doc_xuat(duong)]
    so_vb = 0
    if vb:
        nid_cua = dict(col.db.all(f"select guid, id from notes where id in {ids2str(vb)}"))
        fd, tam = tempfile.mkstemp(suffix=".txt")
        os.close(fd)
        try:
            xuat(tam, list(vb), True)  # cột 1 là guid: biết hàng của note nào
            cua = {}
            for h in _doc_xuat(tam):
                cua[nid_cua.get(h[0])] = h
        finally:
            os.remove(tam)
        p = truoc + (0 if chon["guid"] else 1)
        for nid, ds in vb.items():
            h = cua.get(nid)
            if h is None:
                continue
            f = dict(zip(ten_vb, h[p:]))
            for x in ds:
                o = _dong_vb(x, f)
                hang.append((h[1 - chon["guid"]:p], [o.get(t, "") for t in cot], h[len(h) - duoi:]))
                so_vb += 1
    rong = max([len(cot)] + [len(t) for _, t, _ in hang])
    dau = ["#separator:tab", f"#html:{'true' if chon['html'] else 'false'}"]
    for k in ("guid", "notetype", "deck"):
        if chon[k]:
            dau.append(f"#{k} column:{len(dau) - 1}")
    if duoi:
        dau.append(f"#tags column:{truoc + rong + 1}")
    with open(duong, "w", encoding="utf-8", newline="") as f:
        f.write("\n".join(dau) + "\n")
        for a, t, b in hang:
            f.write("\t".join(map(_o, [*a, *t, *[""] * (rong - len(t)), *b])) + "\n")
    return len(thuong), so_vb


class Dong(NamedTuple):
    nid: int
    ten: str
    deck: str
    again: int  # số lần bấm Again trong khoảng ngày của rated trong điều kiện (không có rated: mọi lúc)
    hard: int  # số lần bấm Hard, cùng khoảng ngày
    chua_nho: int  # số thẻ có lần bấm cuối vẫn là Again

    @property
    def tinh(self):
        return Diem(self.again, self.hard, self.chua_nho)

    @property
    def diem(self):
        return self.tinh.diem


def _thu_muc_mac_dinh():
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    return desktop if os.path.isdir(desktop) else os.path.expanduser("~")


def _ten_file(ten):
    ten = ten.strip()
    if ten and not os.path.splitext(ten)[1]:
        ten += ".txt"
    return ten


class TabOnHomNay(QWidget):
    def __init__(self, cau_hinh, luu_cau_hinh, parent=None):
        super().__init__(parent)
        self.c = cau_hinh
        self.luu_cau_hinh = luu_cau_hinh
        self.ds = []  # [Dong], đã lọc
        self.theo_nid = {}
        self.jp_vn = {}  # nid note kanji trong ds -> [nid note JP_VN xuất thay] (_tim_jp_vn)
        self.ten_jv = {}  # nid các note JP_VN đó -> tên
        self.ly_do = {}  # nid note kanji không có note JP_VN nào -> lý do (_LY_DO)
        self.the_cua = {}  # nid -> [cid] các thẻ đã lọc của note
        self.vb = {}  # nid note chia thể (chia_kieu_note) -> [DongVB] các thẻ đã lọc (_tim_vb)
        self._canh = {}  # khoá câu cảnh báo -> [cid] (noi_canh_bao)
        self.khoang = (1, 0)  # khoảng ngày tính điểm của lần lọc gần nhất (khoang_ngay; None = mọi lúc)
        self._dung_giao_dien()

    def luu_cot(self):
        luu_cot(self.bang, "nghe")
        luu_cot(self.bang_nhom, "nhom_xuat")

    # ---------- giao diện ----------

    def _dung_giao_dien(self):
        c = self.c
        self.o_dk = QLineEdit(c["on_dieu_kien"])
        self.o_dk.setPlaceholderText("Cú pháp tìm kiếm của Anki, vd: rated:1 (đã ôn hôm nay)   (để trống = tất cả thẻ)")
        qconnect(self.o_dk.returnPressed, self.loc)
        self.chon_dk = ChonDieuKien(self.o_dk, self.loc)  # mẫu như tab Tìm tương ứng: chọn là lọc luôn
        nut_loc = QPushButton("Lọc")
        nut_loc.setAutoDefault(False)
        qconnect(nut_loc.clicked, self.loc)
        hang_dk = QHBoxLayout()
        hang_dk.addWidget(QLabel("Điều kiện:"))
        hang_dk.addWidget(self.chon_dk)
        hang_dk.addWidget(self.o_dk, 1)
        hang_dk.addWidget(nut_loc)

        self.tom_tat = QLabel("Chọn điều kiện hoặc bấm <b>Lọc</b> để lấy thẻ.")
        self.tom_tat.setWordWrap(True)
        noi_canh_bao(self.tom_tat, lambda: self._canh)

        self.bang = QTableWidget(0, 6)
        self.bang.setHorizontalHeaderLabels(["Thẻ", "Deck", "Again hôm nay", "Hard hôm nay", "Điểm", "File"])
        self.bang.horizontalHeaderItem(_COT_DIEM).setToolTip(f"{CONG_THUC}. Dùng để chia file.")
        self.bang.setSortingEnabled(True)  # bấm tiêu đề cột để sắp xếp
        self.bang.sortByColumn(_COT_DIEM, Qt.SortOrder.DescendingOrder)
        self.bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bang.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.bang.verticalHeader().hide()
        # mọi cột kéo giãn được, lần sau nhớ độ rộng (không dùng ResizeToContents: rất giật)
        cot_keo_duoc(self.bang, "nghe", [280, 200, 105, 105, 75, 110])
        qconnect(self.bang.cellDoubleClicked, self._mo_dong)

        self.nut_browser = QPushButton("Mở trong Browser")
        self.nut_bo_loc = QPushButton("Tạo bộ thẻ lọc…")
        nut_xoa_bo_loc = QPushButton("Xoá bộ thẻ lọc…")
        for nut, ham in (
            (self.nut_browser, self._mo_browser),
            (self.nut_bo_loc, self._tao_bo_loc),
            (nut_xoa_bo_loc, lambda: mo_xoa_bo_loc(self.window(), "Nghe")),
        ):
            nut.setAutoDefault(False)
            qconnect(nut.clicked, ham)
        # tách thẻ từ theo loại thành nhiều bộ thẻ lọc, như 2 tab kia; thẻ kanji luôn một bộ riêng
        self.chon_tach = ChonTach(cac_loai(c), c.get("on_tach"), nguon="các thẻ khớp điều kiện", nhom_cau=NhomCau(c))
        if (c.get("tag_jp_kj") or "").strip():
            self.chon_tach.setToolTip(self.chon_tach.toolTip() + f"\n{c['tag_jp_kj']} khớp điều kiện: luôn một bộ riêng "
                                      "(JP-KJ_1, Build xong tự thêm bộ đôi JP-KJ_2).")
        qconnect(self.chon_tach.activated, lambda _i: self._luu())
        hang_nut = QHBoxLayout()
        hang_nut.addWidget(self.nut_browser)
        hang_nut.addWidget(self.nut_bo_loc)
        hang_nut.addWidget(self.chon_tach)
        hang_nut.addWidget(NutSo(c, self.luu_cau_hinh))  # từ liên quan trên thẻ JP_VN
        hang_nut.addWidget(nut_xoa_bo_loc)
        hang_nut.addStretch()

        bo_cuc = QVBoxLayout(self)
        bo_cuc.addLayout(hang_dk)
        bo_cuc.addWidget(self.tom_tat)
        bo_cuc.addWidget(self.bang, 1)
        bo_cuc.addLayout(hang_nut)
        bo_cuc.addWidget(self._khung_xuat())
        self._bat_nut()

    def _khung_xuat(self):
        c = self.c
        khung = QGroupBox("Xuất file")

        hang_tc = QLabel(
            f"Chia file theo <b>điểm = {html.escape(CONG_THUC)}</b>. Điểm càng cao = hôm nay quên càng "
            "nhiều = càng chưa thuộc. Rê chuột lên ô Điểm để xem cách tính. Khoảng tính cả hai đầu."
        )
        hang_tc.setWordWrap(True)

        self.o_thu_muc = QLineEdit(c["thu_muc_xuat"] or _thu_muc_mac_dinh())
        nut_chon = QPushButton("Chọn…")
        nut_chon.setAutoDefault(False)
        qconnect(nut_chon.clicked, self._chon_thu_muc)
        hang_tm = QHBoxLayout()
        hang_tm.addWidget(QLabel("Thư mục:"))
        hang_tm.addWidget(self.o_thu_muc, 1)
        hang_tm.addWidget(nut_chon)

        self.bang_nhom = QTableWidget(0, 4)
        self.bang_nhom.setHorizontalHeaderLabels(["Từ", "đến (để trống = ∞)", "Tên file", "Ý nghĩa"])
        self.bang_nhom.verticalHeader().hide()
        cot_keo_duoc(self.bang_nhom, "nhom_xuat", [60, 130, 160, 300], gian_cot_cuoi=True)
        self.bang_nhom.setMinimumHeight(140)
        for dong in c["nhom_xuat"]:
            self._them_nhom(*dong)
        nut_them = QPushButton("Thêm khoảng")
        nut_xoa = QPushButton("Xoá khoảng đang chọn")
        nut_goi_y = QPushButton("Khoảng gợi ý")
        nut_goi_y.setToolTip("0–1 → 0.txt, 1.5–2 → 1.txt, 2.5–4 → 2.txt, từ 4.5 → 3.txt")
        nut_ap_dung = QPushButton("Áp dụng")
        nut_ap_dung.setToolTip("Chia lại cột File theo các khoảng vừa sửa. Bấm Xuất cũng tự áp dụng.")
        for nut, ham in (
            (nut_them, lambda: self._them_nhom(None, None, "", "")),
            (nut_xoa, self._xoa_nhom),
            (nut_goi_y, self._khoang_goi_y),
            (nut_ap_dung, self._ap_dung),
        ):
            nut.setAutoDefault(False)
            qconnect(nut.clicked, ham)
        hang_nhom = QHBoxLayout()
        hang_nhom.addWidget(nut_them)
        hang_nhom.addWidget(nut_xoa)
        hang_nhom.addWidget(nut_goi_y)
        hang_nhom.addStretch()
        hang_nhom.addWidget(nut_ap_dung)

        self.tuy_chon = {}
        luoi = QGridLayout()
        chon = c["tuy_chon_xuat"]
        for i, (khoa, chu, mac_dinh) in enumerate(TUY_CHON_XUAT):
            o = QCheckBox(chu)
            o.setChecked(bool(chon.get(khoa, mac_dinh)))
            self.tuy_chon[khoa] = o
            luoi.addWidget(o, i // 3, i % 3)

        self.nut_xuat = QPushButton("Xuất tất cả")
        self.nut_xuat.setAutoDefault(False)
        qconnect(self.nut_xuat.clicked, self._xuat)
        hang_xuat = QHBoxLayout()
        hang_xuat.addWidget(QLabel("<small>Định dạng: Notes in Plain Text (.txt). File trùng tên sẽ bị ghi đè. "
                                   "Thẻ kanji: xuất note JP_VN của các từ trong Note_ (có audio).</small>"))
        hang_xuat.addStretch()
        hang_xuat.addWidget(self.nut_xuat)

        bo_cuc = QVBoxLayout(khung)
        bo_cuc.addLayout(hang_tm)
        bo_cuc.addWidget(hang_tc)
        bo_cuc.addWidget(self.bang_nhom)
        bo_cuc.addLayout(hang_nhom)
        bo_cuc.addLayout(luoi)
        bo_cuc.addLayout(hang_xuat)
        return khung

    def _them_nhom(self, tu, den, ten, y_nghia=""):
        hang = self.bang_nhom.rowCount()
        self.bang_nhom.insertRow(hang)
        o_tu = QLineEdit(_chu_so(tu))
        o_tu.setPlaceholderText("0")
        o_den = QLineEdit(_chu_so(den))
        o_den.setPlaceholderText("∞")  # trống = không giới hạn
        for cot, o in enumerate((o_tu, o_den)):
            o.setValidator(QRegularExpressionValidator(QRegularExpression(r"\d{0,4}([.,]\d{0,2})?"), o))
            o.setFrame(False)
            o.setAlignment(Qt.AlignmentFlag.AlignCenter)
            self.bang_nhom.setCellWidget(hang, cot, o)
        self.bang_nhom.setItem(hang, 2, QTableWidgetItem(ten))
        self.bang_nhom.setItem(hang, 3, QTableWidgetItem(y_nghia or ""))

    def _khoang_goi_y(self):
        self.bang_nhom.setRowCount(0)
        for dong in KHOANG_GOI_Y:
            self._them_nhom(*dong)
        self._cap_nhat_file()

    def _xoa_nhom(self):
        hang = self.bang_nhom.currentRow()
        if hang >= 0:
            self.bang_nhom.removeRow(hang)

    def _chon_thu_muc(self):
        tm = QFileDialog.getExistingDirectory(self, "Chọn thư mục xuất", self.o_thu_muc.text())
        if tm:
            self.o_thu_muc.setText(tm)

    def _nhom_luu(self):
        """Các dòng bảng khoảng để lưu config: [từ, đến, tên file, ý nghĩa]."""
        kq = []
        for hang in range(self.bang_nhom.rowCount()):
            ten = _ten_file((self.bang_nhom.item(hang, 2) or QTableWidgetItem()).text())
            if not ten:
                continue
            tu = _so(self.bang_nhom.cellWidget(hang, 0).text()) or 0
            den = _so(self.bang_nhom.cellWidget(hang, 1).text())
            y_nghia = (self.bang_nhom.item(hang, 3) or QTableWidgetItem()).text().strip()
            kq.append([_gon(tu), _gon(den), ten, y_nghia])
        return kq

    def nhom(self):
        """[(tu, den hoặc None, ten_file)] theo bảng; bỏ dòng không có tên file."""
        kq = []
        for hang in range(self.bang_nhom.rowCount()):
            o = self.bang_nhom.item(hang, 2)
            ten = _ten_file(o.text() if o else "")
            if not ten:
                continue
            tu = self.bang_nhom.cellWidget(hang, 0).text().strip()
            den = self.bang_nhom.cellWidget(hang, 1).text().strip()
            kq.append((_so(tu) or 0, _so(den), ten))
        return kq

    @staticmethod
    def _file_cua(diem, nhom):
        for tu, den, ten in nhom:
            if diem >= tu and (den is None or diem <= den):
                return ten
        return None

    def _ke_hoach(self, nhom):
        """{nid note xuất: file}. Dòng thẻ kanji xuất các note JP_VN tương ứng (self.jp_vn) thay note kanji; một note
        xuất từ nhiều dòng (dòng của nó, các thẻ kanji) vào file của dòng điểm cao nhất (trong các dòng có file)."""
        chon = {}  # nid -> (điểm, file)
        for d in self.ds:
            file = self._file_cua(d.diem, nhom)
            if file:
                for n in self.jp_vn.get(d.nid, (d.nid,)):
                    if n not in chon or d.diem > chon[n][0]:
                        chon[n] = (d.diem, file)
        return {n: f for n, (_, f) in chon.items()}

    def _luu(self):
        c = self.c
        c["on_dieu_kien"] = self.o_dk.text().strip()
        c["on_tach"] = self.chon_tach.luu()
        c["thu_muc_xuat"] = self.o_thu_muc.text().strip()
        c["nhom_xuat"] = self._nhom_luu()
        c["tuy_chon_xuat"] = {k: o.isChecked() for k, o in self.tuy_chon.items()}
        self.luu_cau_hinh(c)

    def _bat_nut(self):
        co = bool(self.ds)
        for nut in (self.nut_browser, self.nut_bo_loc, self.nut_xuat):
            nut.setEnabled(co)

    # ---------- lọc ----------

    def loc(self):
        if mw.col is None:
            return
        dk = self.o_dk.text().strip()  # trống = tất cả thẻ
        try:  # thẻ kanji: chỉ thẻ JP-KJ_1 (bo_the_phu), như trước khi tách hai loại thẻ
            cids = mw.col.find_cards(bo_the_phu(dk, (self.c.get("tag_jp_kj") or "").strip()))
        except SearchError as err:
            self.ds, self.jp_vn, self.ten_jv, self.ly_do, self.the_cua, self.vb = [], {}, {}, {}, {}, {}
            self._hien_bang()
            self.tom_tat.setText(f"<span style='color:#e53935'>Điều kiện bị lỗi: {html.escape(str(err))}</span>")
            return
        self.dk_da_loc = dk
        did_cua, self.the_cua = {}, {}  # nid -> deck (thẻ đầu tiên); nid -> [cid] (câu cảnh báo)
        if cids:
            for cid, nid, did in mw.col.db.all(
                f"select id, nid, case when odid then odid else did end from cards where id in {ids2str(cids)}"
            ):
                did_cua.setdefault(nid, did)
                self.the_cua.setdefault(nid, []).append(cid)
        ten = {}
        if did_cua:
            ten = {nid: chu_thuan(s) for nid, s in mw.col.db.all(
                f"select id, sfld from notes where id in {ids2str(did_cua)}")}
        # điểm từ các lần bấm trong khoảng ngày của rated trong điều kiện (rated:N = N ngày qua,
        # prop:rated=-1 = hôm qua; không có rated, vd Tất cả thẻ = mọi lúc), cộng các thẻ của cùng note
        self.khoang = khoang_ngay(dk)
        ngan = chu_ngay(self.khoang, ngan=True)
        self.bang.horizontalHeaderItem(2).setText(f"Again {ngan}")
        self.bang.horizontalHeaderItem(3).setText(f"Hard {ngan}")
        vua_tieu_de(self.bang, 2, 3)
        dem = tinh_diem(self.khoang, cids=cids) if cids else {}
        ten_deck = {}
        for did in set(did_cua.values()):
            ten_deck[did] = mw.col.decks.name_if_exists(DeckId(did)) or "?"
        self.so_the = len(cids)
        self.ds = [
            Dong(nid, ten.get(nid, str(nid)), ten_deck[did], *dem.get(nid, Diem()))
            for nid, did in did_cua.items()
        ]
        self.theo_nid = {d.nid: d for d in self.ds}
        self.jp_vn, self.ten_jv, self.ly_do = self._tim_jp_vn(list(did_cua))
        self.vb = self._tim_vb()
        self._luu()
        self._hien_bang()

    def _tim_jp_vn(self, nids):
        """Thẻ kanji (tag_jp_kj) không có audio, file nghe cần audio: ({nid note kanji trong `nids`: [nid note JP_VN xuất
        thay]}, {nid các note JP_VN đó: tên}, {nid note kanji không có note JP_VN nào: lý do _LY_DO}). Note JP_VN = note
        có thẻ JP_VN của các từ nhóm "Đang ôn" trong Note_ (kanji.tu_cua_kanji); note không có thẻ JP_VN (ngoài hệ
        thống) thì bỏ."""
        c = self.c
        kj, jv = (c.get("tag_jp_kj") or "").strip(), (c.get("tag_jp_vn") or "").strip()
        if not nids or not kj or not jv or kj in cac_loai(c):
            return {}, {}, {}
        co_kj = set(mw.col.find_notes(f'"tag:{kj}"'))
        tu = tu_cua_kanji(c, [n for n in nids if n in co_kj], [jv])
        cids = [x for theo in tu.values() for x in theo[jv]]
        nid_cua = dict(mw.col.db.all(f"select id, nid from cards where id in {ids2str(cids)}")) if cids else {}
        kq = {k: list(dict.fromkeys(nid_cua[x] for x in theo[jv] if x in nid_cua)) for k, theo in tu.items()}
        tat = {n for ds in kq.values() for n in ds}
        ten = mw.col.db.all(f"select id, sfld from notes where id in {ids2str(tat)}") if tat else []
        rong = [k for k, ds in kq.items() if not ds]
        tho, don = (tu_dang_on_tho(c, rong), tu_dang_on(c, rong)) if rong else ({}, {})
        ly_do = {k: "the" if don.get(k) else "cau" if tho.get(k) else "trong" for k in rong}
        return kq, {n: chu_thuan(s) for n, s in ten}, ly_do

    def _tim_vb(self):
        """{nid note chia thể (chia_kieu_note) trong ds: [DongVB] các thẻ đã lọc, theo thứ tự thể}. Thể mặt trước như mẫu
        thẻ (the_hoi), thể ngẫu nhiên: theo ngày của lần bấm cuối trong khoảng tính điểm (chưa bấm: hôm nay)."""
        m = mw.col.models.by_name(self.c.get("chia_kieu_note") or KIEU_NOTE)
        cids = [x for ds in self.the_cua.values() for x in ds]
        if not m or not cids:
            return {}
        ten = [f["name"] for f in m["flds"]]
        the_cua_ord = [THE_CUA_LOAI.get(t["name"]) for t in m["tmpls"]]
        hang = mw.col.db.all(
            "select c.id, c.nid, c.ord, n.flds from cards c join notes n on n.id = c.nid "
            f"where c.id in {ids2str(cids)} and n.mid = ? order by c.nid, c.ord", m["id"])
        bam = lan_bam_cuoi(self.khoang, [h[0] for h in hang])
        kq = {}
        for cid, nid, ord_, flds in hang:
            the = the_cua_ord[ord_] if ord_ < len(the_cua_ord) else None
            if not the:
                continue
            truong = dict(zip(ten, flds.split("\x1f")))
            goc = the_hoi(truong, the, datetime.fromtimestamp(bam[cid] / 1000).date() if cid in bam else date.today())
            truoc, sau = (_RE_DOC.sub(r"\1", chu_thuan(truong.get(loai_the(t)))) for t in (goc, the))
            co_am = all(chu_thuan(truong.get(truong_am(t))) for t in (goc, the))
            kq.setdefault(nid, []).append(DongVB(cid, the, goc, truoc, sau, co_am))
        return kq

    def _ap_dung(self):
        self._cap_nhat_file()

    def _hien_bang(self):
        """Dựng lại cả bảng; chỉ gọi sau khi lọc."""
        self.bang.setUpdatesEnabled(False)
        self.bang.setSortingEnabled(False)  # tắt khi đổ dữ liệu, không thì hàng nhảy lung tung
        self.bang.setRowCount(len(self.ds))
        for hang, d in enumerate(self.ds):
            o_ten = QTableWidgetItem(d.ten)
            o_ten.setData(_VAI_TRO_NID, d.nid)
            so = []
            for gia_tri in (d.again, d.hard, d.diem):
                o = QTableWidgetItem()
                o.setData(Qt.ItemDataRole.DisplayRole, gia_tri)
                o.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                so.append(o)
            so[-1].setToolTip(d.tinh.giai_thich())
            for cot, o in enumerate((o_ten, QTableWidgetItem(d.deck), *so, QTableWidgetItem())):
                self.bang.setItem(hang, cot, o)
        self.bang.setUpdatesEnabled(True)
        self._cap_nhat_file()  # bật lại sắp xếp trong đó

    def _cap_nhat_file(self):
        """Chỉ tính lại cột File và dòng tóm tắt theo các khoảng hiện tại. Dòng thẻ kanji: file + số note JP_VN xuất
        thay (rê chuột: các từ); dòng thường vào file khác vì là từ của thẻ kanji điểm cao hơn: "(theo kanji)"."""
        nhom = self.nhom()
        ke = self._ke_hoach(nhom)
        nguoc = {}  # nid note JP_VN -> [nid note kanji xuất nó]
        for k, ds in self.jp_vn.items():
            for n in ds:
                nguoc.setdefault(n, []).append(k)
        canh = {k: [] for k in ("khong_file", *_LY_DO, "vb_am")}  # khoá câu cảnh báo -> [nid] (vb_am: [cid])
        chu_thuong = self.bang.palette().text()
        self.bang.setUpdatesEnabled(False)
        self.bang.setSortingEnabled(False)
        for hang in range(self.bang.rowCount()):
            d = self.theo_nid[self.bang.item(hang, 0).data(_VAI_TRO_NID)]
            file, jv, goi_y = self._file_cua(d.diem, nhom), self.jp_vn.get(d.nid), ""
            if jv is None:  # note thường: xuất chính nó
                chu, vb = ke.get(d.nid), self.vb.get(d.nid)
                if not chu:
                    chu = "(không xuất)"
                    canh["khong_file"].append(d.nid)
                elif vb is not None:  # thẻ chia thể: mỗi thẻ một dòng
                    canh["vb_am"] += [x.cid for x in vb if not x.co_am]
                    so = sum(x.co_am for x in vb)
                    chu = f"{chu} ← {so} thẻ" if so else "(thiếu âm)"
                    goi_y = _VB + ":\n" + "\n".join(
                        f"• {loai_the(x.the)}: {x.truoc} → {x.sau}" + ("" if x.co_am else "  (thiếu âm, không xuất)")
                        for x in vb)
                elif chu != file:
                    goi_y = (f"Theo điểm: {file or 'không xuất'}. Note là từ “Đang ôn” của thẻ kanji "
                             f"{', '.join(self.theo_nid[k].ten for k in nguoc.get(d.nid, ()))} (điểm cao hơn): "
                             f"xuất vào {chu}.")
                    chu += " (theo kanji)"
            elif not file:
                chu = "(không xuất)"
                canh["khong_file"].append(d.nid)
            elif not jv:
                ly = self.ly_do.get(d.nid, "trong")
                chu, goi_y = "(không có từ JP_VN)", _LY_DO[ly][1]
                canh[ly].append(d.nid)
            else:
                chu = f"{file} ← {len(jv)} JP_VN"
                goi_y = "Thẻ kanji không có audio: xuất note JP_VN của các từ nhóm “Đang ôn” trong Note_:\n" + "\n".join(
                    f"• {self.ten_jv.get(n, n)}" + (f"  → {ke[n]}" if ke.get(n, file) != file else "") for n in jv)
            o_file = self.bang.item(hang, _COT_FILE)
            o_file.setText(chu)
            o_file.setToolTip(goi_y)
            o_file.setForeground(_DO if chu.startswith("(") else chu_thuong)
        self.bang.setSortingEnabled(True)
        self.bang.setUpdatesEnabled(True)
        self._canh = {k: ds if k == "vb_am" else [cid for n in ds for cid in self.the_cua.get(n, ())]
                      for k, ds in canh.items() if ds}
        if not self.ds:
            if hasattr(self, "dk_da_loc"):
                self.tom_tat.setText("Không có thẻ nào thoả điều kiện.")
        else:
            msg = f"<b>{len(self.ds)}</b> note ({self.so_the} thẻ); điểm tính các lần bấm {chu_ngay(self.khoang)}."
            dem = {}
            for f in ke.values():
                dem[f] = dem.get(f, 0) + 1
            if dem:
                msg += " Xuất: " + ", ".join(f"<b>{html.escape(f)}</b> {dem[f]}" for f in dict.fromkeys(t for *_, t in nhom) if f in dem) + "."
            if self.jp_vn:
                so_jv = len(nguoc.keys() & ke.keys())
                msg += (f" Thẻ kanji: {len(self.jp_vn)} note, không có audio nên xuất <b>{so_jv}</b> note JP_VN của các "
                        "từ “Đang ôn” trong Note_ thay vào.")
            vb = [n for n in self.vb if n in ke]
            if vb:
                msg += (f" Thẻ chia thể: {len(vb)} note, mỗi thẻ một dòng (<b>{sum(x.co_am for n in vb for x in self.vb[n])}"
                        "</b> dòng): Audio_JP = âm mặt trước, Audio_VN = âm mặt sau.")
            for khoa, chu in (("khong_file", "{n} note không thuộc khoảng nào, sẽ không xuất."),
                              *((k, v[0]) for k, v in _LY_DO.items()), ("vb_am", _VB_THIEU)):
                if canh[khoa]:  # bấm: mở Browser các thẻ đó
                    msg += " " + canh_bao(html.escape(chu.format(n=len(canh[khoa]))), khoa)
            self.tom_tat.setText(msg)
        self._bat_nut()

    # ---------- Browser / bộ thẻ lọc ----------

    def _mo_browser(self):
        if self.ds:
            mo_browser([x[0] for x in self.ds])

    def _mo_dong(self, hang, _cot):
        o = self.bang.item(hang, 0)
        if o is not None:
            mo_browser([o.data(_VAI_TRO_NID)])

    def _tao_bo_loc(self):
        """Bộ thẻ lọc của các thẻ khớp điều kiện, tên <các loại thẻ từ>_<giờ>, vd "JP_22:00", "LS_22:00"
        (tách theo ô tách: mỗi phần một bộ, tên = các loại của phần có thẻ khớp, VN, LS tách riêng thì chung deck gom
        "VN+LS::VN_22:00", "VN+LS::LS_22:00" (deck_gom); gộp: "JP+VN+LS_22:00"); thẻ kanji
        (tag_jp_kj) khớp điều kiện thành một bộ riêng trong deck chứa kanji ("1. JP_KJ::JP_1_22:00", chỉ thẻ JP-KJ_1;
        Build xong tự thêm bộ đôi "1. JP_KJ::JP_2_22:00"), như các tab khác; tab Nghe ghi nhớ (ghi_tab).
        Chia nhóm câu (nhom_cau): thẻ từ mỗi nhóm câu một bộ trong deck chứa của nhóm (cùng tên lá), thẻ khác (không
        phải thẻ từ, không phải kanji) một bộ thẳng trong deck chứa bộ thẻ lọc ("Khác_22:00"); câu tìm là danh
        sách thẻ. Điều kiện trống (Tất cả thẻ): bộ thẻ lọc cần câu tìm, deck:* = mọi thẻ."""
        if not self.ds:
            return
        dk, nc = self.dk_da_loc or "deck:*", NhomCau(self.c)
        kj = (self.c.get("tag_jp_kj") or "").strip()
        khong_kj = f'({dk}) -"tag:{kj}"' if kj else dk
        cids = mw.col.find_cards(khong_kj)
        nhom = nc.cua_the(cids)  # {} khi nhóm câu tắt
        loai_cua = loai_cua_the(cids, nc.loai, self.c)
        # tên mỗi phần: các loại của phần có thẻ khớp (thẻ từ ở mọi nhóm câu), các nhóm câu cùng tên (cap_nhat ghép họ)
        co = {loai_cua.get(c) for c in cids if c in nhom or not nc.bat}
        tach = self.chon_tach.tach()
        gom = deck_gom(tach, nc.loai)
        cac_bo = []
        for g in nc.cac_nhom():
            ds = [c for c in cids if nhom.get(c) == g]
            if not ds:
                continue
            if g is None and nc.bat:  # thẻ không phải thẻ từ (vd ngữ pháp): một bộ thẳng trong deck chứa bộ lọc
                cac_bo.append((f"cid:{','.join(map(str, ds))}", ten_bo_loc("Khác")))
                continue
            for p, phan in chia_theo_tach(ds, loai_cua, tach or [nc.loai]):
                ten = ten_bo_loc(ten_gom(gom, p, ten_loai([l for l in p if l in co], nc.loai) or "Khác"))
                cac_bo.append((f"cid:{','.join(map(str, phan))}", nc.trong_nhom(g, ten) if g else ten))
        if kj:
            cac_bo.append((f'({dk}) "tag:{kj}"', nc.trong_nhom(KANJI, ten_bo_loc(nc.kj_ngan))))
        cac_bo = [b for b in cac_bo if mw.col.find_cards(b[0])]  # bỏ bộ không có thẻ
        tao_nhieu_bo_loc(cac_bo, parent=self.window(), viec="Nghe")

    # ---------- xuất ----------

    def _xuat(self):
        if not self.ds:
            return
        self._luu()
        thu_muc = self.o_thu_muc.text().strip()
        if not thu_muc:
            showWarning("Chọn thư mục xuất trước.", parent=self.window())
            return
        nhom = self.nhom()
        if not nhom:
            showWarning("Chưa có khoảng nào có tên file.", parent=self.window())
            return
        self._ap_dung()  # bảng khớp với các khoảng đang dùng để xuất
        theo_file = {}  # thẻ kanji: các note JP_VN thay note kanji (_ke_hoach)
        for nid, file in self._ke_hoach(nhom).items():
            theo_file.setdefault(file, []).append(nid)
        chon = {k: o.isChecked() for k, o in self.tuy_chon.items()}
        vb = {n: [x for x in ds if x.co_am] for n, ds in self.vb.items()}  # thẻ chia thể: mỗi thẻ có đủ âm một dòng
        m_vb, m_tu = (mw.col.models.by_name(t) for t in (self.c.get("chia_kieu_note") or KIEU_NOTE, kieu_tu(self.c)))
        ten_vb = [f["name"] for f in m_vb["flds"]] if m_vb else []
        cot = [f["name"] for f in m_tu["flds"]] if m_tu else list(_COT_TU)

        def chay(col):
            os.makedirs(thu_muc, exist_ok=True)
            kq = []  # [(file, số note, số dòng chia thể)]
            for file, nids in theo_file.items():
                duong = os.path.join(thu_muc, file)
                thuong = [n for n in nids if n not in vb]
                if len(thuong) == len(nids):
                    so = col.export_note_csv(
                        out_path=duong,
                        limit=NoteIdsLimit(note_ids=nids),
                        with_html=chon["html"],
                        with_tags=chon["tags"],
                        with_deck=chon["deck"],
                        with_notetype=chon["notetype"],
                        with_guid=chon["guid"],
                    )
                    kq.append((file, so, 0))
                    continue
                co_vb = {n: vb[n] for n in nids if vb.get(n)}
                if thuong or co_vb:  # chỉ có thẻ chia thể thiếu âm: không ghi
                    kq.append((file, *_ghi_co_vb(col, duong, thuong, co_vb, ten_vb, cot, chon)))
            return kq

        def xong(kq):
            da = {f for f, *_ in kq}
            bo_trong = [ten for _, _, ten in nhom if ten not in da]
            msg = "Đã xuất: " + ", ".join(
                f"{f} (" + ", ".join(p for p in (f"{n} note" if n or not v else "", f"{v} thẻ chia thể" if v else "") if p)
                + ")" for f, n, v in kq)
            if bo_trong:
                msg += "<br>Không có note, không ghi: " + ", ".join(bo_trong)
            tooltip(msg, period=6000, parent=chung.song(cha))
            if chung.con_song(self):
                self.tom_tat.setText(msg + f"<br><small>Thư mục: {html.escape(thu_muc)}</small>")

        cha = self.window()
        QueryOp(parent=cha, op=chay, success=xong).with_progress("Đang xuất…").run_in_background()
