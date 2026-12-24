"""Cửa sổ "Tạo bộ thẻ lọc" (JP_VN ↔ VN_JP ↔ JP_LS), 6 tab:
- "Tạo thẻ mới": chọn số thẻ từ (note không mang tag câu 単文 / 長文) theo tag N2–N5 × JP_VN/VN_JP/JP_LS, gom vào một
  bộ thẻ lọc; có thể kèm thẻ cùng câu của các loại khác (vd chọn JP_VN, kèm VN_JP + JP_LS tương ứng).
- "Câu" (tab_cau): như Tạo thẻ mới cho note câu (単文 / 長文), mỗi tag một bộ riêng; câu 聴解 / Video lấy trước.
- "Tìm tương ứng": chọn loại gốc (hoặc "Mọi loại": mỗi loại tìm ở các loại còn lại, gộp chung), các loại
  cần tìm (mặc định mọi loại khác) + các điều kiện (ô chọn mẫu điền sẵn câu tìm, vd Again/Hard hôm nay, đã từng ôn),
  khoảng điểm quên; xem từng cặp, mở trong Browser, tạo bộ thẻ lọc.
- "Tìm + Tạo (Nghe)": lọc thẻ đã ôn, tạo bộ thẻ lọc, xuất file theo điểm quên.
- "Ngữ pháp" (tab_ngu_phap): n điểm ngữ pháp một bộ thẻ lọc, câu ví dụ của chính các điểm đó một bộ riêng.
- "Chia thể" (tab_chia_the): thẻ chia thể động từ (Japanese_VB), hỏi từ một thể (Hỏi từ thể) ra các thể đã tích
  (て, た…) theo cấp, gộp một bộ hoặc mỗi thể một bộ.
Thẻ tương ứng = thẻ cùng note (một note từ ba loại thẻ JP_VN / VN_JP / JP_LS, loai.py).
Thẻ kanji (JP_KJ) thoả điều kiện ở tab Tìm tương ứng / Tìm + Tạo (Nghe): thay bằng các từ nhóm "Đang ôn" trong Note_
của nó (kanji.tu_cua_kanji), điểm của từ = điểm thẻ kanji nếu cao hơn: chỉ ôn thẻ kanji vẫn tìm được thẻ từ.
3 tab đầu: ô tách bộ thẻ lọc (tab_the_moi.ChonTach) có cả lựa chọn kèm thẻ kanji, vd JP_VN | VN_JP + JP_LS | JP_KJ:
thẻ JP_KJ của mọi chữ kanji trong các thẻ đã chọn (kanji.KanjiKem) luôn là một bộ thẻ lọc riêng.
Tab Tạo thẻ mới, Tìm tương ứng, Tìm + Tạo (Nghe): bộ thẻ từ chia tiếp theo nhóm câu (nhom_cau: từ đơn / câu đơn, câu
dài), mỗi nhóm trong deck chứa của nó; tab Câu: mỗi tag câu một deck trong deck chứa câu (nhom_cau.NhomCauTach)."""

import html
import re
from collections import Counter
from typing import NamedTuple

from anki.errors import SearchError
from anki.utils import ids2str
from aqt import mw
from aqt.qt import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QRegularExpression,
    QRegularExpressionValidator,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    Qt,
    qconnect,
)
from aqt.utils import restoreGeom, saveGeom, tooltip

from .hop_thoai_chung import chu_thuan as _chu_thuan
from .hop_thoai_chung import MOI_LOAI as _MOI_LOAI
from .hop_thoai_chung import CONG_THUC, Diem, cac_loai, chu_ngay, cot_keo_duoc, khoang_ngay, luu_cot, tinh_diem
from .hop_thoai_chung import mo_browser_the as _mo_browser
from .hop_thoai_chung import chia_theo_tach, deck_gom, tao_nhieu_bo_loc, ten_bo_loc, ten_gom, ten_loai
from .hop_thoai_chung import DOI_VN, TEN_KJ_2, VN_2, la_bo_vn, nhan_bo, so_the_doi, ten_bo_doi, ten_cap_vn
from .hop_thoai_chung import ChonDieuKien, canh_bao, du_ba_nut, noi_canh_bao, vua_tieu_de
from .kanji import cac_kanji, ham_dien, kanji_cua_tu, ke_hoach, kem, the_chua_co, tom_tat, tu_cua_kanji, xem_truoc
from .kanji import goi_y as goi_y_kanji
from .loai import loai_cua_the, the_cung_cau, tim_loai
from .nhom_cau import DON, GHEP, KANJI, TEN_NGAN, NhomCau
from .tab_cau import TabCau
from .tab_chia_the import TabChiaThe
from .tab_ngu_phap import TabNguPhap
from .tab_on_hom_nay import TabOnHomNay, _chu_so, _gon, _so
from .tab_the_moi import ChonDienKJ, ChonTach, LienQuan, TabTheMoi
from .tu_lien_quan import NutSo
from .xoa_bo_loc import mo_xoa_bo_loc

_TEN_KICH_THUOC = "tim_vn_jp_tuong_ung"
_NOI = [("và", "and"), ("hoặc", "or")]  # cách nối một ô điều kiện thêm với các ô phía trên
_MAU_LOI = Qt.GlobalColor.red
_MAU_NHAT = Qt.GlobalColor.gray
_VAI_TRO_CID = Qt.ItemDataRole.UserRole


_dang_mo = None


TAB_MOI, TAB_CAU, TAB_TIM, TAB_ON, TAB_GM, TAB_CHIA = 0, 1, 2, 3, 4, 5


def mo(cau_hinh, luu_cau_hinh, tab=None):
    """Mở (hoặc đưa lên trước) cửa sổ; tab=None giữ tab đang mở. Chỉ giữ một cửa sổ mỗi lúc. Trả cửa sổ đó."""
    global _dang_mo
    if _dang_mo is None:
        _dang_mo = HopThoaiTimThe(cau_hinh, luu_cau_hinh)
        qconnect(_dang_mo.destroyed, _da_huy)
        _dang_mo.show()
    else:
        _dang_mo.raise_()
        _dang_mo.activateWindow()
    if tab is not None:
        _dang_mo.tabs.setCurrentIndex(tab)
    return _dang_mo


def dong():
    if _dang_mo is not None:
        _dang_mo.close()


def _da_huy(*_):
    global _dang_mo
    _dang_mo = None


def _cau_tim(cids):
    """Câu tìm của một bộ thẻ lọc: các thẻ `cids`."""
    return f"cid:{','.join(map(str, dict.fromkeys(cids)))}"


def _trong(diem, tu, den):
    """Điểm trong khoảng [tu, den], tính cả hai đầu; den None = không giới hạn."""
    return diem >= tu and (den is None or diem <= den)


def _so_the(cids):
    """{cid: 1} các thẻ `cids` sẽ vào bộ thẻ lọc: không suspend / bury."""
    if not cids:
        return {}
    return dict.fromkeys(mw.col.db.list(f"select id from cards where queue >= 0 and id in {ids2str(cids)}"), 1)


def _so_doi_vn(b):
    """Số thẻ JP-VN_2 sẽ vào bộ đôi của bộ thẻ từ `b` (_cac_bo): bộ có loại JP (la_bo_vn); khác: 0."""
    ns, kj, _, ten, _ = b
    return 0 if kj or not la_bo_vn(ten) else so_the_doi(ns, DOI_VN)


class _KetQua(NamedTuple):
    """Kết quả tìm một loại đích cho các thẻ gốc của một loại gốc."""

    goc: list  # cid thẻ gốc
    dich: list  # cid thẻ đích tìm được (thẻ cùng note), không trùng
    cap: dict  # cid gốc -> [cid đích]


def _tim_doi(goc, dich, c):
    """{loại đích: _KetQua} của các thẻ gốc `goc` (cùng một loại) ở các loại `dich`: thẻ cùng note, kể cả suspend."""
    cung = the_cung_cau(goc, dich, c, ca_tam_dung=True)
    kq = {}
    for l in dich:
        cap = {g: [cung[g][l]] for g in goc if l in cung.get(g, {})}
        kq[l] = _KetQua(goc, list(dict.fromkeys(d for ds in cap.values() for d in ds)), cap)
    return kq


class HopThoaiTimThe(QDialog):
    def __init__(self, cau_hinh, luu_cau_hinh):
        super().__init__(mw)
        du_ba_nut(self)
        self.c = cau_hinh
        self.luu_cau_hinh = luu_cau_hinh
        self.cac_loai = cac_loai(cau_hinh)
        self.kanji = cac_kanji(cau_hinh)  # JP_KJ
        self.nhom_cau = NhomCau(cau_hinh)  # bộ thẻ từ chia theo nhóm câu (từ / câu)
        self.kq = None  # {loại gốc: {loại đích: _KetQua}} của lần tìm gần nhất
        # lần tìm gần nhất: loại gốc đã chọn (hoặc _MOI_LOAI), các loại đích, câu điều kiện đã gộp,
        # các loại thực sự làm gốc (một loại, hoặc mọi loại khi tìm chéo)
        self.goc_tag, self.dich_tags, self.dk_da_tim, self.nguon = "", [], None, []
        self.tim_cheo = False
        self.da_chon = None  # mọi lựa chọn của lần tìm gần nhất (_lua_chon)
        self.khoang = None  # khoảng ngày đã tìm (rated trong điều kiện; khoang_ngay)
        self.kj_cua = {}  # cid thẻ gốc là thẻ của từ "Đang ôn" của thẻ kanji thoả điều kiện -> [nid note kanji]
        # lần tìm gần nhất (_chon_goc): {cid gốc: Diem}, {cid từ: nid note kanji cho điểm}, {cid: điểm} trước khi lọc
        # khoảng điểm (số trên nút khoảng điểm), số thẻ bị lọc điểm bỏ, chữ của hàng điểm
        self.dem_diem, self.diem_kj, self.diem_ung, self.so_bo, self.chu_loc = {}, {}, {}, 0, ""
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(f"Tạo bộ thẻ lọc — {' ↔ '.join(self.cac_loai)}")
        self._dung_giao_dien()
        self.resize(900, 700)
        restoreGeom(self, _TEN_KICH_THUOC)

    # ---------- giao diện ----------

    def _dung_giao_dien(self):
        c = self.c
        self.chon_goc = QComboBox()
        for l in self.cac_loai:
            self.chon_goc.addItem(l, l)
        self.chon_goc.addItem("Mọi loại", _MOI_LOAI)
        self.chon_goc.setItemData(
            len(self.cac_loai),
            "Thẻ thoả điều kiện của mọi loại, mỗi thẻ tìm thẻ tương ứng ở các loại đang tích khác loại của nó,"
            " gộp chung (vd JP_VN → VN_JP + JP_LS, VN_JP → JP_VN + JP_LS, JP_LS → JP_VN + VN_JP)",
            Qt.ItemDataRole.ToolTipRole,
        )
        self.chon_goc.setCurrentIndex(self.chon_goc.findData(self._goc_da_luu()))
        qconnect(self.chon_goc.activated, self._doi_goc_va_tim)
        hang_chieu = QHBoxLayout()
        hang_chieu.addWidget(QLabel("Từ thẻ"))
        hang_chieu.addWidget(self.chon_goc)
        hang_chieu.addWidget(QLabel("  →  tìm thẻ tương ứng:"))
        self.o_dich = {}  # loại -> ô tích "tìm loại này"; ô của loại gốc bị ẩn
        for l in self.cac_loai:
            o = QCheckBox(l)
            qconnect(o.toggled, lambda bat, l=l: self._doi_dich(l, bat))
            hang_chieu.addWidget(o)
            self.o_dich[l] = o
        hang_chieu.addStretch()
        self._doi_goc()

        self.o_dk = QLineEdit(c.get("dieu_kien") or "")
        self.o_dk.setPlaceholderText("Cú pháp tìm kiếm của Anki, vd: rated:1:1   (để trống = tất cả thẻ)")
        self.chon_dk = ChonDieuKien(self.o_dk, self._tim)  # chọn mẫu: điền câu tìm vào ô rồi tìm luôn
        qconnect(self.o_dk.returnPressed, self._tim)

        self.nut_tim = QPushButton("Tìm")
        self.nut_tim.setAutoDefault(False)
        qconnect(self.nut_tim.clicked, self._tim)

        # ô điều kiện đầu (có mẫu chọn nhanh) + các ô thêm, mỗi ô thêm nối với phần trên bằng và / hoặc
        self.luoi_dk = QGridLayout()
        self.luoi_dk.addWidget(QLabel("Điều kiện:"), 0, 0)
        self.luoi_dk.addWidget(self.chon_dk, 0, 1)
        self.luoi_dk.addWidget(self.o_dk, 0, 2)
        self.luoi_dk.addWidget(self.nut_tim, 0, 3)
        self.luoi_dk.setColumnStretch(2, 1)
        self.dk_them = []  # [(ô và / hoặc, ô điều kiện, nút bỏ)]
        self.nut_them_dk = QPushButton("+ Thêm điều kiện")
        self.nut_them_dk.setAutoDefault(False)
        self.nut_them_dk.setToolTip("Thêm một ô điều kiện nữa (cú pháp tìm kiếm của Anki, vd tag:N2)")
        qconnect(self.nut_them_dk.clicked, lambda: self._them_dk(chon=True))
        for noi, dk in self._dk_them_da_luu():
            self._them_dk(noi, dk)
        self._xep_dk()

        # hàng điểm: chỉ lấy thẻ gốc có Điểm trong khoảng
        so_le = QRegularExpression(r"\d{0,4}([.,]\d{0,2})?")
        self.o_tu = QLineEdit(_chu_so(c.get("tim_diem_tu")))
        self.o_tu.setPlaceholderText("0")
        self.o_den = QLineEdit(_chu_so(c.get("tim_diem_den")))
        self.o_den.setPlaceholderText("∞")
        for o in (self.o_tu, self.o_den):
            o.setValidator(QRegularExpressionValidator(so_le, o))
            o.setMaximumWidth(50)
            qconnect(o.editingFinished, self._tim_neu_doi)  # Enter / rời ô: tìm lại nếu khoảng đã đổi
        nhan_diem = QLabel("Điểm từ")
        nhan_diem.setToolTip(
            f"Chỉ lấy thẻ gốc có Điểm ({CONG_THUC}, tính trong khoảng ngày của rated trong điều kiện, không có rated: "
            "mọi lúc) trong khoảng này, tính cả hai đầu; để trống = 0 / không giới hạn. "
            "Nút bên phải: các khoảng chia file của tab Tìm + Tạo (Nghe), trong ngoặc = số thẻ gốc có điểm trong "
            "khoảng đó."
        )
        hang_loc = QHBoxLayout()
        for w in (nhan_diem, self.o_tu, QLabel("đến"), self.o_den):
            hang_loc.addWidget(w)
        self.nut_nhanh = []  # [(nút, từ, đến, chữ)]
        for tu, den, chu, goi_y in self._khoang_nhanh():
            nut = QPushButton(chu)
            nut.setAutoDefault(False)
            nut.setToolTip(goi_y)
            qconnect(nut.clicked, lambda _c=False, a=tu, b=den: self._chon_khoang(a, b))
            hang_loc.addWidget(nut)
            self.nut_nhanh.append((nut, tu, den, chu))
        hang_loc.addStretch()

        self.tom_tat = QLabel("Chọn loại thẻ gốc, loại cần tìm và điều kiện rồi bấm <b>Tìm</b>.")
        self.tom_tat.setWordWrap(True)
        self._canh = {}  # khoá câu cảnh báo của tom_tat -> [cid] (noi_canh_bao)
        noi_canh_bao(self.tom_tat, lambda: self._canh)

        # cột: thẻ gốc, thẻ tương ứng của từng loại (chỉ hiện các loại đã tìm), Again, Hard, Điểm
        n = len(self.cac_loai)
        self._cot_dich = {l: 1 + i for i, l in enumerate(self.cac_loai)}
        self._cot_diem = n + 3
        self.bang = QTableWidget(0, n + 4)
        self.bang.setHorizontalHeaderLabels(
            ["Thẻ gốc", *(f"Thẻ {l} tương ứng" for l in self.cac_loai), "Again", "Hard", "Điểm"]
        )
        self.bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bang.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.bang.verticalHeader().hide()
        self.bang.setSortingEnabled(True)  # bấm tiêu đề cột để sắp xếp
        self.bang.sortByColumn(self._cot_diem, Qt.SortOrder.DescendingOrder)
        self._khoa_cot = f"tim{n}"  # bảng cũ ("tim") có 5 cột, xếp khác: không nạp độ rộng của nó
        cot_keo_duoc(self.bang, self._khoa_cot, [280] * (n + 1) + [95, 95, 95])
        self._an_cot_dich()
        qconnect(self.bang.cellDoubleClicked, self._mo_dong)

        self.nut_mo_dich = QPushButton("Mở thẻ tương ứng trong Browser")
        self.nut_mo_thieu = QPushButton("Mở thẻ gốc không có cặp")
        self.nut_mo_goc = QPushButton("Mở tất cả thẻ gốc")
        # thẻ từ gộp 1 bộ: nút mở menu các lựa chọn (_dung_menu_bo_loc); tách theo loại: bấm là tạo mọi bộ, như tab
        # Tạo thẻ mới (_tao_tat_ca), số thẻ từng bộ ở dòng tong_bo (_cap_nhat_bo_loc)
        self.nut_bo_loc = QPushButton("Tạo bộ thẻ lọc…")
        self.nut_bo_loc.setAutoDefault(False)
        self.menu_bo_loc = QMenu(self.nut_bo_loc)
        self.menu_bo_loc.setToolTipsVisible(True)  # rê chuột vào mục: các bộ sẽ tạo (_chu_thich)
        qconnect(self.menu_bo_loc.aboutToShow, self._dung_menu_bo_loc)
        qconnect(self.nut_bo_loc.clicked, self._tao_tat_ca)
        self.tong_bo = QLabel()
        self.tong_bo.setWordWrap(True)
        self._canh_bo = {}  # như _canh, của tong_bo
        noi_canh_bao(self.tong_bo, lambda: self._canh_bo)
        # tách thẻ của bộ thẻ lọc theo loại thành nhiều bộ, kèm thẻ kanji của các chữ kanji trong các thẻ sẽ vào
        # bộ (một bộ riêng); nằm ngay sau nút tạo
        self.chon_tach = ChonTach(self.cac_loai, c.get("tim_tach"), self.kanji, "các thẻ sẽ vào bộ thẻ lọc",
                                  self.nhom_cau)
        self.chon_tach.setToolTip(
            f"{self.chon_tach.toolTip()}\nCó | (tách): bấm nút là tạo các bộ từ thẻ gốc + thẻ tương ứng, chia theo "
            "loại; chỉ thẻ gốc, chỉ thẻ tương ứng, thẻ không có cặp: chọn lựa chọn không có | (nút có menu)."
        )
        qconnect(self.chon_tach.activated, self._doi_tach)
        # điền Expression / Note_ của thẻ kanji theo từ khi bộ có thẻ kanji đã tạo; cạnh ô tách
        self.chon_dien = ChonDienKJ(c.get("tim_dien_kj"), LienQuan(c, self.luu_cau_hinh))
        self.chon_dien.cap_nhat(bool(self.chon_tach.kanji()))
        qconnect(self.chon_dien.activated, self._doi_dien)
        self.nut_xoa_bo_loc = QPushButton("Xoá bộ thẻ lọc…")
        for nut, ham in (
            (self.nut_mo_dich, self._mo_dich),
            (self.nut_mo_thieu, self._mo_thieu),
            (self.nut_mo_goc, self._mo_goc),
            (self.nut_xoa_bo_loc, lambda: mo_xoa_bo_loc(self, "Tìm")),
        ):
            nut.setAutoDefault(False)
            qconnect(nut.clicked, ham)
        self._bat_nut()
        hang_nut = QHBoxLayout()
        for nut in (
            self.nut_mo_dich, self.nut_mo_thieu, self.nut_mo_goc, self.nut_bo_loc, self.chon_tach, self.chon_dien,
            self.chon_dien.hoc_nhieu, NutSo(c, self.luu_cau_hinh), self.nut_xoa_bo_loc,
        ):
            hang_nut.addWidget(nut)
        hang_nut.addStretch()

        trang_tim = QWidget()
        bo_cuc = QVBoxLayout(trang_tim)
        bo_cuc.addLayout(hang_chieu)
        bo_cuc.addLayout(self.luoi_dk)
        bo_cuc.addLayout(hang_loc)
        bo_cuc.addWidget(self.tom_tat)
        bo_cuc.addWidget(self.bang, 1)  # thêm nhiều ô điều kiện thì bảng thu nhỏ lại
        bo_cuc.addWidget(QLabel("<small>Nháy đúp một dòng để mở riêng cặp đó trong Browser.</small>"))
        bo_cuc.addWidget(self.tong_bo)
        bo_cuc.addLayout(hang_nut)

        self.tab_moi = TabTheMoi(c, self.luu_cau_hinh)
        self.tab_cau = TabCau(c, self.luu_cau_hinh)
        self.tab_on = TabOnHomNay(c, self.luu_cau_hinh)
        self.tab_gm = TabNguPhap(c, self.luu_cau_hinh)
        self.tab_chia = TabChiaThe(c, self.luu_cau_hinh)
        self.tabs = QTabWidget()
        self.tabs.addTab(self.tab_moi, "Tạo thẻ mới")
        self.tabs.addTab(self.tab_cau, "Câu")
        self.tabs.addTab(trang_tim, "Tìm tương ứng")
        self.tabs.addTab(self.tab_on, "Tìm + Tạo (Nghe)")
        self.tabs.addTab(self.tab_gm, "Ngữ pháp")
        self.tabs.addTab(self.tab_chia, "Chia thể")
        self.da_loc_on = self.da_tim = self.da_dem_gm = self.da_dem_chia = self.da_dem_cau = False
        qconnect(self.tabs.currentChanged, self._doi_tab)
        self.tab_moi.dem()  # tab đầu tiên: đếm luôn

        nut_dong = QPushButton("Đóng")
        nut_dong.setAutoDefault(False)
        qconnect(nut_dong.clicked, self.close)
        hang_dong = QHBoxLayout()
        hang_dong.addStretch()
        hang_dong.addWidget(nut_dong)

        chinh = QVBoxLayout(self)
        chinh.addWidget(self.tabs, 1)
        chinh.addLayout(hang_dong)

    # ---------- chiều tìm ----------

    def _goc_da_luu(self):
        """Loại gốc đã lưu (hoặc _MOI_LOAI); config cũ chỉ có chieu = "jp_vn" / "vn_jp"."""
        c, cac = self.c, self.cac_loai
        goc = c.get("tim_goc")
        if goc == _MOI_LOAI:
            return goc
        if goc not in cac:
            goc = c.get("tag_vn_jp") if c.get("chieu") == "vn_jp" else c.get("tag_jp_vn")
        return goc if goc in cac else cac[0]

    def _goc(self):
        """Loại gốc đang chọn, hoặc _MOI_LOAI."""
        return self.chon_goc.currentData()

    def _dich(self):
        """Các loại đang tích để tìm (trừ loại gốc)."""
        goc = self._goc()
        return [l for l in self.cac_loai if l != goc and self.o_dich[l].isChecked()]

    def _dat_tich(self, l, bat):
        o = self.o_dich[l]
        o.blockSignals(True)
        o.setChecked(bat)
        o.blockSignals(False)

    def _doi_goc(self):
        """Ẩn ô tích của loại gốc; mặc định tích mọi loại còn lại (Mọi loại: tích cả)."""
        goc = self._goc()
        for l, o in self.o_dich.items():
            o.setVisible(l != goc)
            self._dat_tich(l, l != goc)

    def _doi_goc_va_tim(self, _i):
        self._doi_goc()
        self._tim()

    def _doi_dich(self, l, bat):
        if not bat and not self._dich():  # phải tìm ít nhất một loại: tích lại
            self._dat_tich(l, True)
            return
        self._tim()

    # ---------- các ô điều kiện ----------

    def _dk_them_da_luu(self):
        """[(cách nối, điều kiện)] các ô điều kiện thêm đã lưu."""
        kq = []
        for dong in self.c.get("dieu_kien_them") or []:
            noi, dk = (dong if isinstance(dong, (list, tuple)) and len(dong) == 2 else ("and", dong))
            if isinstance(dk, str) and dk.strip():
                kq.append(("or" if noi == "or" else "and", dk.strip()))
        return kq

    def _them_dk(self, noi="and", dk="", chon=False):
        """Thêm một ô điều kiện ở cuối; chon=True: đặt con trỏ vào ô mới."""
        o_noi = QComboBox()
        for chu, khoa in _NOI:
            o_noi.addItem(chu, khoa)
        o_noi.setCurrentIndex(1 if noi == "or" else 0)
        o_noi.setToolTip("Nối ô này với mọi ô điều kiện phía trên nó: (phía trên) và / hoặc (ô này)")
        o = QLineEdit(dk)
        o.setPlaceholderText("Thêm điều kiện, cú pháp tìm kiếm của Anki, vd: tag:N2   (để trống = bỏ qua)")
        bo = QPushButton("×")
        bo.setAutoDefault(False)
        bo.setToolTip("Bỏ ô điều kiện này")
        hang = (o_noi, o, bo)
        qconnect(o.returnPressed, self._tim)
        qconnect(o_noi.activated, lambda _i, o=o: self._tim() if o.text().strip() else None)
        qconnect(bo.clicked, lambda _c=False, h=hang: self._bo_dk(h))
        self.dk_them.append(hang)
        if chon:
            self._xep_dk()
            o.setFocus()

    def _bo_dk(self, hang):
        co_chu = bool(hang[1].text().strip())
        self.dk_them.remove(hang)
        for w in hang:
            self.luoi_dk.removeWidget(w)
            w.hide()  # deleteLater chỉ xoá khi về vòng lặp sự kiện
            w.deleteLater()
        self._xep_dk()
        if co_chu:  # ô có điều kiện: tìm lại theo các ô còn lại
            self._tim()

    def _xep_dk(self):
        """Xếp lại các ô điều kiện thêm dưới ô đầu, nút "+ Thêm điều kiện" ngay dưới ô cuối."""
        for w in [w for hang in self.dk_them for w in hang] + [self.nut_them_dk]:
            self.luoi_dk.removeWidget(w)
        for i, (o_noi, o, bo) in enumerate(self.dk_them, 1):
            self.luoi_dk.addWidget(o_noi, i, 1, Qt.AlignmentFlag.AlignRight)
            self.luoi_dk.addWidget(o, i, 2)
            self.luoi_dk.addWidget(bo, i, 3)
        self.luoi_dk.addWidget(self.nut_them_dk, len(self.dk_them) + 1, 2, Qt.AlignmentFlag.AlignLeft)

    def _cac_dk(self):
        """[(cách nối, điều kiện)] mọi ô không trống, từ trên xuống; ô đầu không có cách nối."""
        cac = [("", self.o_dk.text().strip())] + [(n.currentData(), o.text().strip()) for n, o, _ in self.dk_them]
        return [(noi, dk) for noi, dk in cac if dk]

    def _dieu_kien(self):
        """Câu tìm gộp các ô điều kiện: ghép lần lượt từ trên xuống, mỗi ô nối với cả phần phía trên,
        vd A, rồi (A) and (B), rồi ((A) and (B)) or (C)."""
        gop = ""
        for noi, dk in self._cac_dk():
            gop = f"({gop}) {noi or 'and'} ({dk})" if gop else dk
        return gop

    # ---------- hàng điểm ----------

    def _khoang_diem(self):
        """(từ, đến) của ô điểm; trống: 0 / None (không giới hạn)."""
        return _so(self.o_tu.text()) or 0, _so(self.o_den.text())

    def _lua_chon(self):
        """Mọi lựa chọn quyết định kết quả tìm: loại gốc, loại đích, điều kiện, khoảng điểm."""
        return self._goc(), self._dich(), self._dieu_kien(), self._khoang_diem()

    def _khoang_nhanh(self):
        """[(từ, đến, chữ trên nút, gợi ý)]: các khoảng chia file của tab Tìm + Tạo (Nghe), thêm "Tất cả"."""
        kq = []
        for dong in self.c.get("nhom_xuat") or []:
            tu, den = dong[0], dong[1]
            goi_y = (dong[3] if len(dong) > 3 else "") or dong[2]
            kq.append((tu, den, f"{_chu_so(tu) or 0}–{_chu_so(den) or '∞'}", goi_y))
        kq.append((None, None, "Tất cả", "Mọi điểm"))
        return kq

    def _chon_khoang(self, tu, den):
        self.o_tu.setText(_chu_so(tu))
        self.o_den.setText(_chu_so(den))
        self._tim()

    def _cap_nhat_nut_nhanh(self):
        """Ghi lên từng nút khoảng điểm số thẻ gốc có điểm trong khoảng đó (trước khi lọc điểm)."""
        diem = None if self.kq is None else list(self.diem_ung.values())
        for nut, tu, den, chu in self.nut_nhanh:
            nut.setText(chu if diem is None else f"{chu} ({sum(_trong(d, tu or 0, den) for d in diem)})")

    # ---------- kết quả lần tìm gần nhất ----------

    def _loai_goc(self):
        """{cid gốc: loại của nó}, theo thứ tự loại."""
        return {n: g for g, theo in (self.kq or {}).items() for k in list(theo.values())[:1] for n in k.goc}

    def _cids_goc(self):
        return list(self._loai_goc())

    def _cids_dich(self, cac=None):
        """Thẻ tương ứng tìm được thuộc các loại `cac` (mặc định: mọi loại đã tìm), không trùng."""
        cac = cac or self.dich_tags
        return list(
            dict.fromkeys(n for theo in (self.kq or {}).values() for l, k in theo.items() if l in cac for n in k.dich)
        )

    def _cap_theo(self):
        """{loại đích: {cid gốc: [cid tương ứng]}}, gộp mọi loại gốc."""
        cap = {l: {} for l in self.dich_tags}
        for theo in (self.kq or {}).values():
            for l, k in theo.items():
                cap[l].update(k.cap)
        return cap

    def _cap(self):
        """{cid gốc: [cid tương ứng của mọi loại đã tìm]}."""
        cap = {}
        for theo_loai in self._cap_theo().values():
            for nid, ds in theo_loai.items():
                cap.setdefault(nid, []).extend(ds)
        return cap

    def _thieu(self):
        """Thẻ gốc thiếu cặp ở ít nhất một loại đã tìm cho nó."""
        return [n for n, g in self._loai_goc().items() if any(n not in k.cap for k in self.kq[g].values())]

    def _chu_goc(self):
        """Cách gọi thẻ gốc trong chữ hiện ra: "JP_VN gốc", hoặc "gốc (mọi loại)" khi tìm mọi loại."""
        return "gốc (mọi loại)" if self.tim_cheo else f"{self.goc_tag} gốc"

    def _an_cot_dich(self):
        """Chỉ hiện cột thẻ tương ứng của các loại đã tìm (chưa tìm: các loại đang tích)."""
        dich = self.dich_tags if self.kq else self._dich()
        for l, cot in self._cot_dich.items():
            self.bang.setColumnHidden(cot, l not in dich)

    def _bat_nut(self):
        goc = self._cids_goc()
        self.nut_mo_dich.setEnabled(bool(self._cids_dich()))
        self.nut_mo_thieu.setEnabled(bool(self._thieu()))
        self.nut_mo_goc.setEnabled(bool(goc))
        self.nut_bo_loc.setEnabled(bool(goc))
        self._cap_nhat_bo_loc()

    # ---------- tìm ----------

    def _tim(self):
        if mw.col is None:
            return
        c = self.c
        goc, dich, gop = self._goc(), self._dich(), self._dieu_kien()
        cheo = goc == _MOI_LOAI
        # Mọi loại: loại nào cũng làm gốc, tìm ở các loại đang tích khác nó (không còn loại nào thì bỏ)
        nguon = [g for g in self.cac_loai if any(l != g for l in dich)] if cheo else [goc]
        for k in self.kanji:  # đọc lại note kanji khi tạo bộ thẻ lọc từ kết quả lần tìm này
            k.lam_moi()
        # đánh dấu đã tìm với lựa chọn này (kể cả khi lỗi), để _tim_neu_doi không tìm lại
        self.goc_tag, self.dich_tags, self.dk_da_tim, self.da_chon = goc, dich, gop, self._lua_chon()
        # khoảng ngày của rated trong điều kiện (rated:7 = 7 ngày qua, prop:rated=-1 = hôm qua; không có: mọi lúc):
        # Again / Hard / Điểm chỉ tính các lần bấm trong khoảng này
        self.tim_cheo, self.nguon, self.khoang = cheo, nguon, khoang_ngay(gop)
        try:
            goc_cua = self._chon_goc(gop, nguon, cheo)
            kq = {g: _tim_doi(goc_cua[g], [l for l in dich if l != g], c) for g in nguon}
        except SearchError as err:
            self.kq, self.kj_cua = None, {}
            self.bang.setRowCount(0)
            self._an_cot_dich()
            self._bat_nut()
            self._cap_nhat_nut_nhanh()
            self.tom_tat.setText(
                f"<span style='color:#e53935'>Điều kiện bị lỗi: {html.escape(str(err))}</span>"
            )
            return
        c.update(
            dieu_kien=self.o_dk.text().strip(),
            dieu_kien_them=[[n.currentData(), o.text().strip()] for n, o, _ in self.dk_them if o.text().strip()],
            tim_goc=goc,
            tim_diem_tu=_gon(_so(self.o_tu.text())),
            tim_diem_den=_gon(_so(self.o_den.text())),
        )
        for cu in ("chieu", "tim_dich"):  # khoá cũ: chiều tìm cũ; loại đích giờ mặc định mọi loại khác
            c.pop(cu, None)
        self.luu_cau_hinh(c)
        self.kq = kq
        self._hien_ket_qua()
        self._cap_nhat_nut_nhanh()

    def _chon_goc(self, cau, nguon, cheo):
        """Thẻ gốc mỗi loại gốc, {loại gốc: [cid]}: thẻ loại đó thoả câu tìm `cau`, thêm thẻ của các từ "Đang ôn" của
        thẻ kanji thoả nó (_tu_kanji, xếp sau, dù không thoả), rồi lọc theo khoảng điểm (điểm của thẻ kanji nếu cao
        hơn). Ghi lại self.dem_diem, diem_kj, diem_ung, so_bo, chu_loc, kj_cua."""
        tu, den = self._khoang_diem()
        tu_kj, dem_kj = self._tu_kanji(cau, nguon)
        goc_cua = {
            g: list(dict.fromkeys([*mw.col.find_cards(tim_loai(g, self.c) + (f" ({cau})" if cau else "")),
                                   *tu_kj.get(g, ())]))
            for g in nguon
        }
        kj_cua = {n: ks for theo in tu_kj.values() for n, ks in theo.items()}
        tat_ca = list(dict.fromkeys(n for ds in goc_cua.values() for n in ds))
        dem = tinh_diem(self.khoang, cids=tat_ca, theo_the=True) if tat_ca else {}
        diem_kj = {}  # thẻ từ của thẻ kanji: điểm của note kanji cao nhất có nó, nếu cao hơn điểm của chính nó
        for n, ks in kj_cua.items():
            k = max(ks, key=lambda x: dem_kj.get(x, Diem()).diem)
            if dem_kj.get(k, Diem()).diem > dem.get(n, Diem()).diem:
                dem[n], diem_kj[n] = dem_kj[k], k
        self.diem_ung = {n: dem.get(n, Diem()).diem for n in tat_ca}
        giu = {n for n in tat_ca if _trong(self.diem_ung[n], tu, den)}
        self.so_bo = len(tat_ca) - len(giu)
        self.chu_loc = f"điểm {_chu_so(tu) or 0}–{_chu_so(den) or '∞'}" if tu or den is not None else ""
        self.dem_diem = {n: d for n, d in dem.items() if n in giu}
        self.diem_kj = {n: k for n, k in diem_kj.items() if n in giu}
        self.kj_cua = {n: ks for n, ks in kj_cua.items() if n in giu}
        return {g: [n for n in ds if n in giu] for g, ds in goc_cua.items()}

    def _tu_kanji(self, cau, nguon):
        """Chỉ ôn thẻ kanji (tag_jp_kj, không thuộc loại từ) cũng tìm được, như tab Tìm + Tạo (Nghe): note kanji thoả
        câu tìm `cau` thay bằng các từ nhóm "Đang ôn" trong Note_ của nó (kanji.tu_cua_kanji), thẻ của từ ở mỗi loại
        gốc làm gốc thêm: ({loại gốc: {cid thẻ từ: [nid note kanji]}}, {nid note kanji: Diem trong khoảng ngày
        self.khoang}). Câu tìm xét thẻ JP-KJ_1 (card:1, như thẻ kanji trước khi tách). Không có câu tìm: mọi thẻ đã là
        gốc."""
        kj = (self.c.get("tag_jp_kj") or "").strip()
        if not cau or not kj or kj in self.cac_loai:
            return {}, {}
        nids_kj = list(mw.col.find_notes(f'"tag:{kj}" card:1 ({cau})'))
        if not nids_kj:
            return {}, {}
        tu = tu_cua_kanji(self.c, nids_kj, nguon)
        return {g: kanji_cua_tu(tu, g) for g in nguon}, tinh_diem(self.khoang, nids=nids_kj)

    def _tim_neu_doi(self):
        """Lựa chọn đang hiện (loại gốc / loại đích / điều kiện / khoảng điểm) khác lần tìm gần nhất (vd gõ điều kiện chưa
        bấm Enter): tìm lại, để kết quả và menu tạo bộ thẻ lọc khớp với những gì đang chọn."""
        if self._lua_chon() != self.da_chon:
            self._tim()

    def _hien_ket_qua(self):
        kq, goc, dich, cheo = self.kq, self.goc_tag, self.dich_tags, self.tim_cheo
        loai_goc = self._loai_goc()
        cids_goc = list(loai_goc)
        chu_goc = self._chu_goc()
        kj_cua, kj = self.kj_cua, (self.c.get("tag_jp_kj") or "").strip()
        nids_kj = {k for ks in kj_cua.values() for k in ks}
        tat_ca = set(cids_goc) | set(self._cids_dich())
        ten = {}  # cid thẻ từ -> chữ; ten_kj: nid note kanji -> chữ
        if tat_ca:
            ten = {
                cid: _chu_thuan(sfld)
                for cid, sfld in mw.col.db.all(
                    f"select c.id, n.sfld from cards c join notes n on n.id = c.nid where c.id in {ids2str(tat_ca)}")
            }
        ten_kj = {}
        if nids_kj:
            ten_kj = {
                nid: _chu_thuan(sfld)
                for nid, sfld in mw.col.db.all(f"select id, sfld from notes where id in {ids2str(nids_kj)}")
            }
        # 2 cột đếm số lần bấm Again / Hard của thẻ gốc trong khoảng ngày đã tìm (rated:7 = 7 ngày qua,
        # prop:rated=-1 = hôm qua; không có: mọi lúc), Điểm; từ của thẻ kanji: của thẻ kanji nếu cao hơn (_chon_goc)
        ngan = chu_ngay(self.khoang, ngan=True)
        dem, diem_kj = self.dem_diem, self.diem_kj
        cot_diem = self._cot_diem
        self.bang.setHorizontalHeaderLabels(
            ["Thẻ gốc" if cheo else f"Thẻ {goc}", *(f"Thẻ {l} tương ứng" for l in self.cac_loai),
             f"Again {ngan}", f"Hard {ngan}", "Điểm"]
        )
        vua_tieu_de(self.bang, cot_diem - 2, cot_diem - 1)
        self._an_cot_dich()
        self.pham_vi = chu_ngay(self.khoang)
        self.bang.horizontalHeaderItem(cot_diem).setToolTip(f"{CONG_THUC}, tính {self.pham_vi}")
        for cot, chu in ((cot_diem - 2, "Again"), (cot_diem - 1, "Hard")):
            self.bang.horizontalHeaderItem(cot).setToolTip(f"Số lần bấm {chu} của thẻ {chu_goc} {self.pham_vi}")
        self.bang.setUpdatesEnabled(False)
        self.bang.setSortingEnabled(False)  # tắt khi đổ dữ liệu, không thì hàng nhảy lung tung
        self.bang.setRowCount(len(cids_goc))
        for hang, cid in enumerate(cids_goc):
            g = loai_goc[cid]
            chu = ten.get(cid, str(cid))
            if cid in kj_cua:  # từ "Đang ôn" của thẻ kanji: ghi các chữ kanji
                chu += f" ({kj}: {', '.join(ten_kj.get(k, str(k)) for k in kj_cua[cid])})"
            o_goc = QTableWidgetItem(f"[{g}] {chu}" if cheo else chu)  # mọi loại: ghi loại của thẻ gốc
            o_goc.setData(_VAI_TRO_CID, cid)
            if cid in kj_cua:
                o_goc.setToolTip(f"Từ \"Đang ôn\" trong Note_ của thẻ {kj} thoả điều kiện")
            self.bang.setItem(hang, 0, o_goc)
            for l, cot in self._cot_dich.items():
                dich_cids = kq[g][l].cap.get(cid, []) if l in kq[g] else None
                if l == g:  # cột của chính loại thẻ gốc (chỉ hiện khi tìm mọi loại)
                    o = QTableWidgetItem("(gốc)")
                    o.setForeground(_MAU_NHAT)
                elif dich_cids is None:  # loại không tìm: cột ẩn
                    o = QTableWidgetItem()
                elif dich_cids:
                    o = QTableWidgetItem(" | ".join(ten.get(n, str(n)) for n in dich_cids))
                else:
                    o = QTableWidgetItem("(không tìm thấy)")
                    o.setForeground(_MAU_LOI)
                    o_goc.setForeground(_MAU_LOI)
                self.bang.setItem(hang, cot, o)
            d = dem.get(cid, Diem())
            so = []
            for gia_tri in (d.again, d.hard, d.diem):
                o = QTableWidgetItem()
                o.setData(Qt.ItemDataRole.DisplayRole, gia_tri)
                o.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                so.append(o)
            if cid in diem_kj:  # điểm của thẻ kanji
                for o in so:
                    o.setToolTip(f"Theo thẻ {kj} {ten_kj.get(diem_kj[cid], '')}")
            so[-1].setToolTip(" · ".join(x for x in (d.giai_thich(), so[0].toolTip()) if x))
            for cot, o in enumerate(so, cot_diem - 2):
                self.bang.setItem(hang, cot, o)
        self.bang.setSortingEnabled(True)
        self.bang.setUpdatesEnabled(True)

        self._canh = {}
        if not cids_goc:
            msg = f"Không có thẻ {', '.join(self.nguon)} nào thoả điều kiện."
        elif cheo:
            dem_goc = Counter(loai_goc.values())
            tim_duoc = ", ".join(f"<b>{len(self._cids_dich([l]))}</b> thẻ {l}" for l in dich)
            msg = (
                f"<b>{len(cids_goc)}</b> thẻ gốc ({', '.join(f'{dem_goc[g]} {g}' for g in self.nguon)})"
                f" → tìm được {tim_duoc}"
                + (f", gộp lại <b>{len(self._cids_dich())}</b> thẻ tương ứng." if len(dich) > 1 else ".")
            )
            thieu = self._thieu()
            if thieu:
                self._canh["thieu"] = thieu
                msg += f" {canh_bao(f'{len(thieu)} thẻ gốc thiếu cặp', 'thieu')} (tô đỏ)."
        else:
            k_goc = kq[goc]
            tim_duoc = ", ".join(f"<b>{len(k_goc[l].dich)}</b> thẻ {l}" for l in dich)
            msg = f"<b>{len(cids_goc)}</b> thẻ {goc} → tìm được {tim_duoc}."
            thieu = [(l, [cid for cid in cids_goc if cid not in k_goc[l].cap]) for l in dich]
            thieu = [(l, ds) for l, ds in thieu if ds]
            if thieu:
                phan = []
                for l, ds in thieu:  # mỗi loại một câu, bấm: mở Browser các thẻ gốc đó
                    self._canh[f"thieu:{l}"] = ds
                    chu = f"{len(ds)} thẻ {goc} không có cặp" + (f" {l}" if len(dich) > 1 else "")
                    phan.append(canh_bao(html.escape(chu), f"thieu:{l}"))
                msg += f" {', '.join(phan)} (tô đỏ)."
        if kj_cua:  # gốc thêm từ thẻ kanji
            msg += f"<br>Gồm <b>{len(kj_cua)}</b> thẻ của từ \"Đang ôn\" của <b>{len(nids_kj)}</b> thẻ {kj} thoả điều kiện."
        if self.chu_loc:  # hàng điểm
            msg += f"<br>Lọc {html.escape(self.chu_loc)} ({self.pham_vi}): bỏ <b>{self.so_bo}</b> thẻ gốc."
        if len(self._cac_dk()) > 1:  # nhiều ô điều kiện: ghi câu tìm đã gộp để dễ kiểm tra
            msg += f"<br><small>Điều kiện đã gộp: {html.escape(self.dk_da_tim)}</small>"
        self.tom_tat.setText(msg)
        self._bat_nut()

    # ---------- mở Browser ----------

    def _mo_dich(self):
        self._tim_neu_doi()
        cids = self._cids_dich()
        if cids:
            b = _mo_browser(cids)
            tooltip(f"{len(cids)} thẻ {' + '.join(self.dich_tags)}.", parent=b)

    def _mo_thieu(self):
        self._tim_neu_doi()
        thieu = self._thieu()
        if thieu:
            b = _mo_browser(thieu)
            tooltip(f"{len(thieu)} thẻ {self._chu_goc()} không có cặp.", parent=b)

    def _cids_tat_ca(self):
        """Thẻ gốc + thẻ tương ứng của mọi loại đã tìm, không trùng."""
        return list(dict.fromkeys([*self._cids_goc(), *self._cids_dich()]))

    def _cap_nhat_bo_loc(self):
        """Nút tạo bộ thẻ lọc theo ô tách. Thẻ từ tách theo loại: như tab Tạo thẻ mới, nút "Tạo N bộ thẻ lọc…" (bấm là
        tạo, _tao_tat_ca) và dòng tong_bo, vd "Sẽ lấy 438 thẻ + 209 thẻ JP_KJ (…) vào 8 bộ: từ: JP 146, VN 146, LS 146
        · câu: … · JP-KJ_1 209, JP-KJ_2 209"; rê chuột: tên và số thẻ từng loại của từng bộ (_chu_thich), chữ kanji
        chưa có thẻ, ✎ KJ. Gộp 1 bộ: nút có menu (_dung_menu_bo_loc), không có dòng tổng."""
        nut, tach = self.nut_bo_loc, self.chon_tach.tach()
        nut.setMenu(None if tach else self.menu_bo_loc)
        self.tong_bo.setVisible(bool(tach))
        cids = self._cids_tat_ca() if tach else []
        if not cids:
            nut.setText("Tạo bộ thẻ lọc…")
            self.tong_bo.setText("Bấm <b>Tìm</b> để đếm thẻ." if tach else "")
            self.tong_bo.setToolTip("")
            return
        loai_cua, so, kem_ = loai_cua_the(cids, self.cac_loai, self.c), _so_the(cids), self._kanji_cua(cids)
        cac_bo = self._cac_bo(cids, loai_cua, kem_)
        so_bo = len(cac_bo) + sum(1 for b in cac_bo if b[1] or _so_doi_vn(b))  # thêm bộ đôi JP-KJ_2 / JP-VN_2
        the = sum(so.get(n, 0) for ns, _, _, _, _ in cac_bo for n in ns)
        self._canh_bo = {"kj_thieu": lambda: the_chua_co(kem_, cids)}
        self.tong_bo.setText(
            f"Sẽ lấy <b>{the} thẻ</b>{tom_tat(kem_, 'kj_thieu')} vào {so_bo} bộ: {self._chu_bo(cac_bo, so)}")
        goi_y = [self._chu_thich(cac_bo, loai_cua, so), goi_y_kanji(kem_) if kem_ else "",
                 *self._xem_dien(cids, cac_bo)]
        self.tong_bo.setToolTip("\n".join(x for x in goi_y if x))
        nut.setText(f"Tạo {so_bo} bộ thẻ lọc…" if so_bo > 1 else "Tạo bộ thẻ lọc…")

    def _tao_tat_ca(self):
        """Bấm nút tạo khi thẻ từ tách theo loại: tạo các bộ từ thẻ gốc + thẻ tương ứng của mọi loại đã tìm (thẻ gốc
        không bị bỏ: bộ của loại gốc gồm thẻ gốc). Gộp 1 bộ: nút mở menu, không làm gì."""
        if self.nut_bo_loc.menu() is not None:
            return
        self._tim_neu_doi()
        self._tao_bo_loc(self._cids_tat_ca())

    def _dung_menu_bo_loc(self):
        """Menu khi thẻ từ gộp 1 bộ (ô tách chỉ có thể có | JP_KJ), theo đúng loại gốc / loại đích đang chọn: mọi tổ
        hợp lấy được từ chúng; mục nào có kèm thẻ kanji (bộ riêng) thì ghi thêm "| số thẻ kanji".
        Chia nhóm câu (nhom_cau): mục ghi thêm số thẻ mỗi nhóm, vd "(40 thẻ: từ 25, câu 15 | 52 JP_KJ)".
        Chữ luôn đủ, không "…"; rê chuột vào một mục: tên và số thẻ từng loại của các bộ sẽ tạo (_chu_thich)."""
        self._tim_neu_doi()
        menu = self.menu_bo_loc
        menu.clear()
        if not self.kq:
            return
        dich, g, cids_goc = self.dich_tags, self._chu_goc(), self._cids_goc()
        # (chữ trong menu, cids); None = vạch ngăn. Tên bộ theo các loại trong bộ (_cac_bo)
        # các nhóm loại đích: từng loại, rồi tất cả (khi tìm nhiều loại)
        nhom = [[l] for l in dich] + ([list(dich)] if len(dich) > 1 else [])
        lua_chon = [(f"Thẻ {' + '.join(t)} tương ứng", self._cids_dich(t)) for t in nhom]
        lua_chon += [None, (f"Thẻ {g}", cids_goc)]
        lua_chon += [
            (f"Cả {g} + {' + '.join(t)} tương ứng", list(dict.fromkeys([*cids_goc, *self._cids_dich(t)])))
            for t in nhom
        ]
        lua_chon += [None, (f"Thẻ {g} không có cặp", self._thieu()), None]
        # loại, nhóm câu và số thẻ vào bộ của mọi thẻ trong menu, đọc một lần
        tat_ca = list({n for m in lua_chon if m for n in m[1]})
        loai_cua, so = loai_cua_the(tat_ca, self.cac_loai, self.c), _so_the(tat_ca)
        nc_cua = self.nhom_cau.cua_the(tat_ca)
        for muc in lua_chon:
            if muc is None:
                menu.addSeparator()
                continue
            chu, cids = muc
            kem_ = self._kanji_cua(cids)
            cac_bo = self._cac_bo(cids, loai_cua, kem_, nc_cua) if cids else []
            kanji = "".join(f" | {len(t)} {k.kj}" for _, kj, _, _, _ in cac_bo for k, t in kj)  # bộ riêng, ngăn |
            action = menu.addAction(f"{chu} ({len(cids)} thẻ{self._chu_nhom(cac_bo)}{kanji})")
            action.setEnabled(bool(cids))
            goi_y = [self._chu_thich(cac_bo, loai_cua, so), *self._dong_kanji(kem_), *self._xem_dien(cids, cac_bo)]
            action.setToolTip("\n".join(x for x in goi_y if x))
            qconnect(action.triggered, lambda _c=False, n=cids: self._tao_bo_loc(n))

    def _doi_tach(self, _i):
        self.c["tim_tach"] = self.chon_tach.luu()
        self.chon_dien.cap_nhat(bool(self.chon_tach.kanji()))
        self.luu_cau_hinh(self.c)
        self._cap_nhat_bo_loc()

    def _doi_dien(self, _i):
        self.c["tim_dien_kj"] = self.chon_dien.luu()
        self.luu_cau_hinh(self.c)
        self._cap_nhat_bo_loc()

    def _xem_dien(self, cids, cac_bo):
        """Chú thích ✎ KJ của một mục menu / dòng tổng (kanji.xem_truoc): Expression / Note_ thẻ kanji sẽ đổi khi tạo."""
        kieu = self.chon_dien.kieu()
        cids_kj = [c for _, kj, _, _, _ in cac_bo for _, t in kj for c in t]
        if kieu == "khong" or not cids_kj:
            return []
        dong = []
        for k in self._kem_kanji():
            chu, dong_k = xem_truoc(ke_hoach(k, k.nids_tu(cids), cids_kj, kieu))
            dong += [chu.replace("<b>", "").replace("</b>", "").strip(" ·")] + dong_k if chu else []
        return dong

    def _kanji_cua(self, cids):
        """kanji.kem của các loại kanji đang kèm cho các thẻ từ `cids`."""
        return kem(self._kem_kanji(), cids) if cids else []

    @staticmethod
    def _dong_kanji(kem_):
        """Chú thích thẻ kanji kèm như dòng tổng tab Tạo thẻ mới (kanji.tom_tat, kanji.goi_y), vd "Kèm 75 thẻ JP_KJ
        (120 chữ kanji, chưa có thẻ: 45 JP_KJ)", rồi các chữ chưa có thẻ."""
        if not kem_:
            return []
        tom = html.unescape(re.sub(r"<[^>]*>", "", tom_tat(kem_))).strip(" +")
        return [f"Kèm {tom}", *goi_y_kanji(kem_).split("\n")]

    def _kem_kanji(self):
        """Các loại thẻ kanji đang kèm (theo lựa chọn của ô tách, vd JP_VN | VN_JP + JP_LS | JP_KJ)."""
        kem_ = self.chon_tach.kanji()
        return [k for k in self.kanji if k.co() and k.kj in kem_]

    def _cac_bo(self, cids, loai_cua=None, kem_=None, nc_cua=None):
        """Các bộ thẻ lọc sẽ tạo từ các thẻ `cids`: [(cids của bộ, [(KanjiKem, [cid thẻ kanji])], [loại có trong bộ],
        tên loại ở đầu tên bộ, nhóm câu)]. Thẻ từ chia theo nhóm câu (nhom_cau: từ trước, rồi câu; tắt = một nhóm
        None), trong mỗi nhóm: thẻ từ gộp 1 bộ; tách theo loại (ô tách có | giữa các loại từ): mỗi phần một bộ (bỏ
        phần rỗng). Tên loại: các loại có trong cả `cids` thuộc phần tách của bộ, vd "JP+VN" (JP_VN gốc + VN_JP tương
        ứng), "VN+LS": các nhóm câu cùng tên (nhom_cau.cap_nhat ghép thành một họ), kèm deck gom ở đầu (deck_gom, vd
        "VN+LS::VN"). Thẻ kanji của các loại đang kèm
        (theo ô tách; kanji.kem: mọi chữ kanji trong các thẻ): mỗi loại một bộ riêng sau cùng, không có thẻ từ, nhóm
        nhom_cau.KANJI, tên loại kanji KJ_1 (Build xong tự thêm bộ đôi KJ_2). loai_cua: {cid: loại} đã đọc (None =
        đọc); kem_: kanji.kem đã tính cho `cids` (None = tính); nc_cua: {cid: nhóm câu} đã đọc (None = đọc)."""
        tach = self.chon_tach.tach()
        if loai_cua is None:
            loai_cua = loai_cua_the(cids, self.cac_loai, self.c)
        if kem_ is None:
            kem_ = self._kanji_cua(cids)
        if nc_cua is None:
            nc_cua = self.nhom_cau.cua_the(cids)
        kq, co_het, gom = [], {loai_cua.get(n) for n in cids}, deck_gom(tach, self.cac_loai)
        for nc in self.nhom_cau.cac_nhom():
            cua_nhom = [n for n in cids if nc_cua.get(n) == nc]
            for p, ns in (chia_theo_tach(cua_nhom, loai_cua, tach) if tach else [(self.cac_loai, cua_nhom)]):
                if not ns:
                    continue
                co = {loai_cua.get(n) for n in ns}
                loai = [l for l in self.cac_loai if l in co]
                ten = ten_loai([l for l in p if l in co_het], self.cac_loai) or ten_loai(loai, self.cac_loai)
                kq.append((ns, [], loai, ten_gom(gom, p, ten or "Khác"), nc))
        return kq + [([], [(k, t)], [], k.ngan, KANJI) for k, _, t, _ in kem_ if t]

    def _chu_nhom(self, cac_bo):
        """Số thẻ mỗi nhóm câu trong các bộ thẻ từ (_cac_bo), vd ": từ 25, câu 15" (bỏ nhóm không có thẻ); không chia
        nhóm: ""."""
        dem = Counter()
        for ns, _, _, _, nc in cac_bo:
            if nc in TEN_NGAN:
                dem[nc] += len(ns)
        return (": " + ", ".join(f"{TEN_NGAN[g]} {dem[g]}" for g in (DON, GHEP) if dem[g])) if dem else ""

    @staticmethod
    def _chu_bo(cac_bo, so):
        """Số thẻ từng bộ sẽ tạo (_cac_bo) như dòng tổng tab Tạo thẻ mới, gom theo nhóm câu, vd "từ: <b>JP_1 300</b>,
        <b>JP_2 300</b>, <b>VN+LS 900</b> · câu: <b>JP+VN 200</b>, <b>JP_2 200</b> · <b>JP_1 541</b>, <b>JP_2
        541</b>" (bộ thẻ kanji, bộ có loại JP rồi bộ đôi JP_2 của nó; bỏ deck gom ở đầu: nhan_bo); so: {cid: số thẻ
        vào bộ} (_so_the)."""
        gom = []  # [(nhóm câu, [chữ từng bộ])], các bộ liền nhau cùng nhóm câu
        for b in cac_bo:
            ns, kj, _, ten, nc = b
            chu = [f"{nhan_bo(ten)} {sum(so.get(x, 0) for x in ns) + sum(len(t) for _, t in kj)}"]
            if kj:  # bộ thẻ kanji và bộ đôi của nó
                chu.append(f"{TEN_KJ_2} {so_the_doi([c for _, t in kj for c in t])}")
            elif _so_doi_vn(b):  # bộ JP và bộ đôi JP_2 (thẻ JP-VN_2)
                chu.append(f"{TEN_KJ_2} {_so_doi_vn(b)}")
            if gom and gom[-1][0] == nc:
                gom[-1][1].extend(chu)
            else:
                gom.append((nc, chu))
        return " · ".join(
            (f"{TEN_NGAN[nc]}: " if nc in TEN_NGAN else "") + ", ".join(f"<b>{html.escape(c)}</b>" for c in ds)
            for nc, ds in gom
        )

    def _chu_thich(self, cac_bo, loai_cua, so):
        """Chú thích (tooltip) một mục menu / dòng tổng: mỗi bộ sẽ tạo một dòng, tên (chưa có giờ; deck chứa nhóm câu / kanji ở
        đầu) và số thẻ từng loại, vd "2. 漢字_語彙::JP+VN+LS: JP_VN 500 + VN_JP 480 + JP_LS 460 = 1440 thẻ",
        "1. JP_KJ::JP_1: JP_KJ 540 thẻ" và dòng của bộ đôi "1. JP_KJ::JP_2: JP_KJ 540 thẻ"; bộ có loại JP: trong
        deck cặp (ten_cap_vn), dòng bộ đôi "2. 漢字_語彙::JP_1+JP_2::JP_2: JP-VN_2 500 thẻ"."""
        dong = []
        for b in cac_bo:
            ns, kj, loai, ten, nc = b
            phan = [(l, sum(so.get(n, 0) for n in ns if loai_cua.get(n) == l)) for l in loai]
            phan += [(k.kj, len(t)) for k, t in kj]
            tong = f" = {sum(n for _, n in phan)} thẻ" if len(phan) > 1 else " thẻ"
            ten_bo = self.nhom_cau.trong_nhom(nc, ten)
            ten_bo = ten_cap_vn(ten_bo) if not kj and la_bo_vn(ten) else ten_bo
            dong.append(f"{ten_bo}: {' + '.join(f'{l} {n}' for l, n in phan)}{tong}")
            if kj:
                n2 = so_the_doi([c for _, t in kj for c in t])
                dong.append(f"{ten_bo_doi(ten_bo)}: {' + '.join(k.kj for k, _ in kj)} {n2} thẻ")
            elif _so_doi_vn(b):
                dong.append(f"{ten_bo_doi(ten_bo, DOI_VN)}: {VN_2} {_so_doi_vn(b)} thẻ")
        return "\n".join(dong)

    def _tao_bo_loc(self, cids):
        """Tạo các bộ thẻ lọc từ các thẻ `cids` (_cac_bo), mở lần lượt hộp tạo của từng bộ, vd
        "2. 漢字_語彙::JP+VN_08:30", "5. 単文_長文::JP+VN_08:30", "1. JP_KJ::JP_1_08:30" (Build xong tự thêm bộ đôi
        "1. JP_KJ::JP_2_08:30"); tab Tìm ghi nhớ (ghi_tab)."""
        if mw.col is None or not cids:
            return
        kieu, cac_k = self.chon_dien.kieu(), self._kem_kanji()
        cac_bo = []
        for ns, kj, _, t, nc in self._cac_bo(cids):
            cids_kj = [c for _, t_ in kj for c in t_]
            # bộ thẻ kanji: âm / Note_ thẻ kanji theo mọi thẻ từ sẽ vào bộ (cids), ghi sau khi bộ tạo xong
            dien = ham_dien(cac_k, cids, cids_kj, kieu, self)
            cac_bo.append((_cau_tim(ns + cids_kj), self.nhom_cau.trong_nhom(nc, ten_bo_loc(t)), dien))
        tao_nhieu_bo_loc(cac_bo, parent=self, viec="Tìm")

    def _mo_goc(self):
        self._tim_neu_doi()
        cids = self._cids_goc()
        if cids:
            _mo_browser(cids)

    def _mo_dong(self, hang, _cot):
        o = self.bang.item(hang, 0)
        if self.kq and o is not None:
            cid = o.data(_VAI_TRO_CID)
            _mo_browser(list(dict.fromkeys([cid, *self._cap().get(cid, [])])))

    def _doi_tab(self, i):
        # lần đầu mở tab "Câu" / "Tìm tương ứng" / "Tìm + Tạo (Nghe)" / "Ngữ pháp" / "Chia thể" thì tự tìm / lọc / đếm
        if i == TAB_CAU and not self.da_dem_cau:
            self.da_dem_cau = True
            self.tab_cau.dem()
        elif i == TAB_TIM and not self.da_tim:
            self.da_tim = True
            if self.kq is None:
                self._tim()
        elif i == TAB_ON and not self.da_loc_on:
            self.da_loc_on = True
            self.tab_on.loc()
        elif i == TAB_GM and not self.da_dem_gm:
            self.da_dem_gm = True
            self.tab_gm.dem()
        elif i == TAB_CHIA and not self.da_dem_chia:
            self.da_dem_chia = True
            self.tab_chia.dem()

    def done(self, r):
        luu_cot(self.bang, self._khoa_cot)
        for tab in (self.tab_moi, self.tab_cau, self.tab_on, self.tab_gm, self.tab_chia):
            tab.luu_cot()
        saveGeom(self, _TEN_KICH_THUOC)
        super().done(r)
