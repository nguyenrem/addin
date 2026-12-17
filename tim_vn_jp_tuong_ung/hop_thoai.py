"""Cửa sổ "Tạo bộ thẻ lọc" (JP_VN ↔ VN_JP ↔ JP_LS), 3 tab:
- "Tạo thẻ mới": chọn số thẻ theo tag N2–N5 × JP_VN/VN_JP/JP_LS, gom vào một bộ thẻ lọc; có thể kèm thẻ cùng câu
  của các loại khác (vd chọn JP_VN, kèm VN_JP + JP_LS tương ứng).
- "Tìm tương ứng": chọn loại gốc (hoặc "Mọi loại": mỗi loại tìm ở các loại còn lại, gộp chung), các loại
  cần tìm (mặc định mọi loại khác) + các điều kiện, hàng lọc: đã ôn lúc nào (hôm nay / hôm qua / N ngày qua / mọi
  lúc), nút đã bấm (bất kỳ / có Again hoặc Hard / có Again), khoảng điểm quên; xem từng cặp, mở trong Browser, tạo
  bộ thẻ lọc.
- "Tìm + Tạo (Nghe)": lọc thẻ đã ôn, tạo bộ thẻ lọc, xuất file theo điểm quên.
Thẻ kanji (JP_KJ) thoả điều kiện ở tab Tìm tương ứng / Tìm + Tạo (Nghe): thay bằng các từ nhóm "Đang ôn" trong Note_
của nó (kanji.tu_cua_kanji), điểm của từ = điểm thẻ kanji nếu cao hơn: chỉ ôn thẻ kanji vẫn tìm được thẻ từ.
2 tab đầu: ô tách bộ thẻ lọc (tab_the_moi.ChonTach) có cả lựa chọn kèm thẻ kanji, vd JP_VN | VN_JP + JP_LS | JP_KJ:
thẻ JP_KJ của mọi chữ kanji trong các thẻ đã chọn (kanji.KanjiKem) luôn là một bộ thẻ lọc riêng.
Cả 3 tab: bộ thẻ từ chia tiếp theo nhóm câu (nhom_cau: từ, câu đơn / câu ghép), mỗi nhóm trong deck chứa của nó."""

import html
import re
from collections import Counter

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
    QSpinBox,
    QTabWidget,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    Qt,
    qconnect,
)
from aqt.utils import restoreGeom, saveGeom, tooltip

from .core import tim_ghi_chu_doi
from .hop_thoai_chung import chu_thuan as _chu_thuan
from .hop_thoai_chung import MOI_LOAI as _MOI_LOAI
from .hop_thoai_chung import CONG_THUC, Diem, cac_loai, chu_ngay, cot_keo_duoc, khoang_ngay, luu_cot, tinh_diem
from .hop_thoai_chung import mo_browser as _mo_browser
from .hop_thoai_chung import chia_theo_tach, loai_cua_note, tao_nhieu_bo_loc, ten_bo_loc, ten_loai
from .hop_thoai_chung import ChonDieuKien, du_ba_nut, vua_tieu_de
from .kanji import cac_kanji, ham_dien, kanji_cua_tu, ke_hoach, kem, tom_tat, tu_cua_kanji, xem_truoc
from .kanji import goi_y as goi_y_kanji
from .loc_theo_diem import HopThoaiLocTheoDiem
from .nhom_cau import DON, GHEP, KANJI, TEN_NGAN, NhomCau
from .tab_on_hom_nay import TabOnHomNay, _chu_so, _gon, _so
from .tab_the_moi import ChonDienKJ, ChonTach, SoHocNhieu, TabTheMoi
from .xoa_bo_loc import mo_xoa_bo_loc

_TEN_KICH_THUOC = "tim_vn_jp_tuong_ung"
_NOI = [("và", "and"), ("hoặc", "or")]  # cách nối một ô điều kiện thêm với các ô phía trên
_MAU_LOI = Qt.GlobalColor.red
_MAU_NHAT = Qt.GlobalColor.gray
_VAI_TRO_NID = Qt.ItemDataRole.UserRole
# hàng lọc: đã ôn lúc nào (chữ hiện, khoá config tim_thoi_gian); "" = không lọc thêm, khoảng ngày theo rated trong các
# ô điều kiện; "n_ngay" = trong tim_ngay ngày qua, tính cả hôm nay; "moi_luc" = mọi thẻ đã từng ôn, điểm tính mọi lần bấm
THOI_GIAN = [
    ("Không lọc", ""), ("Hôm nay", "hom_nay"), ("Hôm qua", "hom_qua"), ("Trong N ngày qua", "n_ngay"),
    ("Mọi lúc", "moi_luc"),
]
# đã bấm nút nào trong khoảng ngày đó (chữ hiện, khoá config tim_bam)
BAM = [("Bất kỳ nút nào", ""), ("Có Again hoặc Hard", "again_hard"), ("Có Again", "again")]


_dang_mo = None


TAB_MOI, TAB_TIM, TAB_ON = 0, 1, 2


def mo(cau_hinh, luu_cau_hinh, tab=None):
    """Mở (hoặc đưa lên trước) cửa sổ; tab=None giữ tab đang mở. Chỉ giữ một cửa sổ mỗi lúc."""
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


def dong():
    if _dang_mo is not None:
        _dang_mo.close()


def _da_huy(*_):
    global _dang_mo
    _dang_mo = None


def _cau_tim(nids, cids=()):
    """Câu tìm của một bộ thẻ lọc: mọi thẻ của các note `nids` và các thẻ `cids` (bộ thẻ kanji: chỉ cids)."""
    phan = ([f"nid:{','.join(map(str, nids))}"] if nids else []) + ([f"cid:{','.join(map(str, cids))}"] if cids else [])
    return " or ".join(phan)


def _bam_hop(d, bam):
    """Điểm d (Diem) có bấm nút `bam` (khoá của BAM; "" = bất kỳ) không."""
    return not bam or d.again > 0 or (bam == "again_hard" and d.hard > 0)


def _trong(diem, tu, den):
    """Điểm trong khoảng [tu, den], tính cả hai đầu; den None = không giới hạn."""
    return diem >= tu and (den is None or diem <= den)


def _so_the(nids):
    """{nid: số thẻ sẽ vào bộ thẻ lọc}: thẻ không suspend / bury của các note `nids`."""
    if not nids:
        return {}
    return dict(
        mw.col.db.all(f"select nid, count() from cards where queue >= 0 and nid in {ids2str(nids)} group by nid")
    )


class HopThoaiTimThe(QDialog):
    def __init__(self, cau_hinh, luu_cau_hinh):
        super().__init__(mw)
        du_ba_nut(self)
        self.c = cau_hinh
        self.luu_cau_hinh = luu_cau_hinh
        self.cac_loai = cac_loai(cau_hinh)
        self.kanji = cac_kanji(cau_hinh)  # JP_KJ
        self.nhom_cau = NhomCau(cau_hinh)  # bộ thẻ từ chia theo nhóm câu (đơn / ghép)
        self.kq = None  # {loại gốc: {loại đích: core.KetQua}} của lần tìm gần nhất
        # lần tìm gần nhất: loại gốc đã chọn (hoặc _MOI_LOAI), các loại đích, câu điều kiện đã gộp,
        # các loại thực sự làm gốc (một loại, hoặc mọi loại khi tìm chéo)
        self.goc_tag, self.dich_tags, self.dk_da_tim, self.nguon = "", [], None, []
        self.tim_cheo = False
        self.da_chon = None  # mọi lựa chọn của lần tìm gần nhất (_lua_chon)
        self.khoang = None  # khoảng ngày đã tìm (_ngay: ô Đã ôn, hoặc rated trong điều kiện; khoang_ngay)
        self.kj_cua = {}  # nid note gốc là từ "Đang ôn" của thẻ kanji thoả điều kiện -> [nid note kanji] (_tu_kanji)
        # lần tìm gần nhất (_chon_goc): {nid gốc: Diem}, {nid từ: nid note kanji cho điểm}, {nid: điểm} trước khi lọc
        # khoảng điểm (số trên nút khoảng điểm), số note bị hàng lọc bỏ, chữ của hàng lọc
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

        self.o_dk = QLineEdit(c["dieu_kien"])
        self.o_dk.setPlaceholderText("Cú pháp tìm kiếm của Anki, vd: rated:1:1   (để trống = tất cả thẻ)")
        self.chon_dk = ChonDieuKien(self.o_dk, self._tim)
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
        self.nut_them_dk.setToolTip("Thêm một ô điều kiện nữa (cú pháp tìm kiếm của Anki)")
        qconnect(self.nut_them_dk.clicked, lambda: self._them_dk(chon=True))
        for noi, dk in self._dk_them_da_luu():
            self._them_dk(noi, dk)
        self._xep_dk()

        # hàng lọc: đã ôn lúc nào (thêm vào câu tìm), nút đã bấm, khoảng điểm (lọc thẻ gốc theo cột Điểm)
        self.chon_ngay = QComboBox()
        self.chon_ngay.addItems([chu for chu, _ in THOI_GIAN])
        khoa = [k for _, k in THOI_GIAN]
        self.chon_ngay.setCurrentIndex(khoa.index(c.get("tim_thoi_gian")) if c.get("tim_thoi_gian") in khoa else 0)
        self.chon_ngay.setToolTip(
            "Chỉ lấy thẻ đã ôn trong khoảng này (hôm nay = rated:1, hôm qua = prop:rated=-1, N ngày qua = rated:N; mọi "
            "lúc = mọi thẻ đã từng ôn), cùng các ô điều kiện; Again / Hard / Điểm cũng chỉ tính các lần bấm trong "
            "khoảng này.\nKhông lọc: theo các ô điều kiện, Again / Hard / Điểm tính trong khoảng ngày của rated trong "
            "điều kiện (không có rated: mọi lúc)."
        )
        qconnect(self.chon_ngay.activated, self._doi_ngay)
        self.o_ngay = QSpinBox()
        self.o_ngay.setRange(2, 365)
        n = int(c.get("tim_ngay") or 0)
        self.o_ngay.setValue(n if n >= 2 else 7)
        self.o_ngay.setSuffix(" ngày")
        self.o_ngay.setToolTip("Tính cả hôm nay, vd 2 = hôm nay và hôm qua (giống rated:2).")
        self.o_ngay.setKeyboardTracking(False)  # gõ xong (Enter / rời ô) mới tìm lại
        qconnect(self.o_ngay.valueChanged, lambda _n: self._tim())
        self.o_ngay.setVisible(self._thoi_gian() == "n_ngay")
        self.chon_bam = QComboBox()
        self.chon_bam.addItems([chu for chu, _ in BAM])
        khoa = [k for _, k in BAM]
        self.chon_bam.setCurrentIndex(khoa.index(c.get("tim_bam")) if c.get("tim_bam") in khoa else 0)
        self.chon_bam.setToolTip(
            "Thẻ gốc có bấm nút này trong khoảng ngày bên trái (Không lọc: khoảng ngày của rated trong điều kiện, "
            "không có rated: mọi lúc). Từ \"Đang ôn\" của thẻ kanji: thẻ kanji bấm đúng nút."
        )
        qconnect(self.chon_bam.activated, lambda _i: self._tim())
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
            f"Chỉ lấy thẻ gốc có Điểm ({CONG_THUC}) trong khoảng này, tính cả hai đầu; để trống = 0 / không giới hạn. "
            "Nút bên phải: các khoảng chia file của tab Tìm + Tạo (Nghe), trong ngoặc = số thẻ gốc có điểm trong "
            "khoảng đó."
        )
        hang_loc = QHBoxLayout()
        for w in (QLabel("Đã ôn:"), self.chon_ngay, self.o_ngay, QLabel("Bấm:"), self.chon_bam):
            hang_loc.addWidget(w)
        hang_loc.addSpacing(20)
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
        self.nut_bo_loc = QPushButton("Tạo bộ thẻ lọc…")
        self.nut_bo_loc.setAutoDefault(False)
        self.menu_bo_loc = QMenu(self.nut_bo_loc)
        self.menu_bo_loc.setToolTipsVisible(True)  # rê chuột vào mục: các bộ sẽ tạo (_chu_thich)
        qconnect(self.menu_bo_loc.aboutToShow, self._dung_menu_bo_loc)
        self.nut_bo_loc.setMenu(self.menu_bo_loc)
        # tách note của bộ thẻ lọc theo loại thành nhiều bộ, kèm thẻ kanji của các chữ kanji trong các note của mục
        # menu (một bộ riêng); nằm ngay sau nút tạo
        self.chon_tach = ChonTach(self.cac_loai, c.get("tim_tach"), self.kanji, "các note của mục menu đã chọn",
                                  self.nhom_cau)
        self.chon_tach.setToolTip(
            f"{self.chon_tach.toolTip()}\nCó | (tách) thì menu chỉ có một mục: thẻ gốc + thẻ tương ứng, chia theo loại; "
            "chỉ thẻ gốc, chỉ thẻ tương ứng, thẻ không có cặp, theo điểm: chọn lựa chọn không có |."
        )
        qconnect(self.chon_tach.activated, self._doi_tach)
        # điền Expression / Note_ của thẻ kanji theo từ khi bộ có thẻ kanji đã tạo; cạnh ô tách
        self.chon_dien = ChonDienKJ(c.get("tim_dien_kj"), SoHocNhieu(c, self.luu_cau_hinh))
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
            self.chon_dien.hoc_nhieu, self.nut_xoa_bo_loc,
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
        bo_cuc.addLayout(hang_nut)

        self.tab_moi = TabTheMoi(c, self.luu_cau_hinh)
        self.tab_on = TabOnHomNay(c, self.luu_cau_hinh)
        self.tabs = QTabWidget()
        self.tabs.addTab(self.tab_moi, "Tạo thẻ mới")
        self.tabs.addTab(trang_tim, "Tìm tương ứng")
        self.tabs.addTab(self.tab_on, "Tìm + Tạo (Nghe)")
        self.da_loc_on = self.da_tim = False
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

    # ---------- hàng lọc ----------

    def _thoi_gian(self):
        return THOI_GIAN[self.chon_ngay.currentIndex()][1]

    def _bam(self):
        return BAM[self.chon_bam.currentIndex()][1]

    def _ngay(self):
        """(khoảng ngày như hop_thoai_chung.khoang_ngay, None = mọi lúc; câu tìm) của ô Đã ôn: hôm nay (1, 0) rated:1,
        hôm qua (2, 1) prop:rated=-1, N ngày qua (N, 0) rated:N, mọi lúc (None, -is:new); Không lọc: khoảng ngày của
        rated trong các ô điều kiện, câu tìm trống."""
        tg = self._thoi_gian()
        if tg == "hom_nay":
            return (1, 0), "rated:1"
        if tg == "hom_qua":
            return (2, 1), "prop:rated=-1"
        if tg == "n_ngay":
            n = self.o_ngay.value()
            return (n, 0), f"rated:{n}"
        if tg == "moi_luc":
            return None, "-is:new"
        return khoang_ngay(self._dieu_kien()), ""

    def _khoang_diem(self):
        """(từ, đến) của ô điểm; trống: 0 / None (không giới hạn)."""
        return _so(self.o_tu.text()) or 0, _so(self.o_den.text())

    def _lua_chon(self):
        """Mọi lựa chọn quyết định kết quả tìm: loại gốc, loại đích, điều kiện, hàng lọc."""
        return self._goc(), self._dich(), self._dieu_kien(), self._ngay(), self._bam(), self._khoang_diem()

    def _doi_ngay(self, _i):
        self.o_ngay.setVisible(self._thoi_gian() == "n_ngay")
        self._tim()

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
        """Ghi lên từng nút khoảng điểm số thẻ gốc có điểm trong khoảng đó (đã lọc nút bấm, chưa lọc điểm)."""
        diem = None if self.kq is None else list(self.diem_ung.values())
        for nut, tu, den, chu in self.nut_nhanh:
            nut.setText(chu if diem is None else f"{chu} ({sum(_trong(d, tu or 0, den) for d in diem)})")

    # ---------- kết quả lần tìm gần nhất ----------

    def _loai_goc(self):
        """{nid gốc: loại của nó}, theo thứ tự loại."""
        return {n: g for g, theo in (self.kq or {}).items() for k in list(theo.values())[:1] for n in k.nids_goc}

    def _nids_goc(self):
        return list(self._loai_goc())

    def _nids_dich(self, cac=None):
        """Thẻ tương ứng tìm được thuộc các loại `cac` (mặc định: mọi loại đã tìm), không trùng."""
        cac = cac or self.dich_tags
        return list(
            dict.fromkeys(n for theo in (self.kq or {}).values() for l, k in theo.items() if l in cac for n in k.nids)
        )

    def _cap_theo(self):
        """{loại đích: {nid gốc: [nid tương ứng]}}, gộp mọi loại gốc."""
        cap = {l: {} for l in self.dich_tags}
        for theo in (self.kq or {}).values():
            for l, k in theo.items():
                cap[l].update(k.cap)
        return cap

    def _cap(self):
        """{nid gốc: [nid tương ứng của mọi loại đã tìm]}."""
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
        goc = self._nids_goc()
        self.nut_mo_dich.setEnabled(bool(self._nids_dich()))
        self.nut_mo_thieu.setEnabled(bool(self._thieu()))
        self.nut_mo_goc.setEnabled(bool(goc))
        self.nut_bo_loc.setEnabled(bool(goc))

    # ---------- tìm ----------

    def _tim(self):
        if mw.col is None:
            return
        c = self.c
        goc, dich, gop = self._goc(), self._dich(), self._dieu_kien()
        khoang, ngay = self._ngay()
        cau = f"{ngay} ({gop})" if ngay and gop else ngay or gop  # câu tìm: ô Đã ôn và các ô điều kiện
        cheo = goc == _MOI_LOAI
        # Mọi loại: loại nào cũng làm gốc, tìm ở các loại đang tích khác nó (không còn loại nào thì bỏ)
        nguon = [g for g in self.cac_loai if any(l != g for l in dich)] if cheo else [goc]
        for k in self.kanji:  # đọc lại note kanji khi tạo bộ thẻ lọc từ kết quả lần tìm này
            k.lam_moi()
        # đánh dấu đã tìm với lựa chọn này (kể cả khi lỗi), để _tim_neu_doi không tìm lại
        self.goc_tag, self.dich_tags, self.dk_da_tim, self.da_chon = goc, dich, cau, self._lua_chon()
        self.tim_cheo, self.nguon, self.khoang = cheo, nguon, khoang
        try:
            goc_cua = self._chon_goc(cau, nguon, cheo)
            kq = {
                g: {l: tim_ghi_chu_doi(mw.col, g, l, None, c["truong_ghep"], nids_goc=goc_cua[g])
                    for l in dich if l != g}
                for g in nguon
            }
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
            tim_thoi_gian=self._thoi_gian(),
            tim_ngay=self.o_ngay.value(),
            tim_bam=self._bam(),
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
        """Thẻ gốc mỗi loại gốc, {loại gốc: [nid]}: note thoả câu tìm `cau`, thêm các từ "Đang ôn" của thẻ kanji thoả
        nó (_tu_kanji, xếp sau, dù không thoả), rồi lọc theo ô Bấm (từ của thẻ kanji: còn thẻ kanji bấm đúng nút) và
        khoảng điểm (điểm của thẻ kanji nếu cao hơn). Ghi lại self.dem_diem, diem_kj, diem_ung, so_bo, chu_loc, kj_cua."""
        bam, (tu, den) = self._bam(), self._khoang_diem()
        tu_kj, dem_kj = self._tu_kanji(cau, nguon, cheo)
        goc_cua = {
            g: list(dict.fromkeys([*mw.col.find_notes(f'"tag:{g}"' + (f" ({cau})" if cau else "")), *tu_kj.get(g, ())]))
            for g in nguon
        }
        kj_cua = {}  # từ -> các thẻ kanji có nó bấm đúng nút
        for theo in tu_kj.values():
            for n, ks in theo.items():
                ks = [k for k in ks if _bam_hop(dem_kj.get(k, Diem()), bam)]
                if ks:
                    kj_cua[n] = ks
        tat_ca = list(dict.fromkeys(n for ds in goc_cua.values() for n in ds))
        dem = tinh_diem(self.khoang, nids=tat_ca) if tat_ca else {}
        hop = [n for n in tat_ca if n in kj_cua or _bam_hop(dem.get(n, Diem()), bam)]
        diem_kj = {}  # từ của thẻ kanji: điểm của note kanji cao nhất có nó, nếu cao hơn điểm của chính nó
        for n, ks in kj_cua.items():
            k = max(ks, key=lambda x: dem_kj.get(x, Diem()).diem)
            if dem_kj.get(k, Diem()).diem > dem.get(n, Diem()).diem:
                dem[n], diem_kj[n] = dem_kj[k], k
        self.diem_ung = {n: dem.get(n, Diem()).diem for n in hop}
        giu = {n for n in hop if _trong(self.diem_ung[n], tu, den)}
        self.so_bo = len(tat_ca) - len(giu)
        chu = BAM[[k for _, k in BAM].index(bam)][0]
        phan = [chu[0].lower() + chu[1:]] if bam else []
        if tu or den is not None:
            phan.append(f"điểm {_chu_so(tu) or 0}–{_chu_so(den) or '∞'}")
        self.chu_loc = ", ".join(phan)
        self.dem_diem = {n: d for n, d in dem.items() if n in giu}
        self.diem_kj = {n: k for n, k in diem_kj.items() if n in giu}
        self.kj_cua = {n: ks for n, ks in kj_cua.items() if n in giu}
        return {g: [n for n in ds if n in giu] for g, ds in goc_cua.items()}

    def _tu_kanji(self, cau, nguon, cheo):
        """Chỉ ôn thẻ kanji (tag_jp_kj, không thuộc loại từ) cũng tìm được, như tab Tìm + Tạo (Nghe): note kanji thoả
        câu tìm `cau` thay bằng các từ nhóm "Đang ôn" trong Note_ của nó (kanji.tu_cua_kanji), làm gốc thêm: ({loại
        gốc: {nid note từ: [nid note kanji]}}, {nid note kanji: Diem trong khoảng ngày self.khoang}).
        Một loại gốc: từ loại khác lấy note ghép cặp ở loại gốc; mọi loại: từ làm gốc ở chính loại của nó (như thẻ từ
        đã ôn). Không có câu tìm: mọi note đã là gốc."""
        kj = (self.c.get("tag_jp_kj") or "").strip()
        if not cau or not kj or kj in self.cac_loai:
            return {}, {}
        nids_kj = list(mw.col.find_notes(f'"tag:{kj}" ({cau})'))
        if not nids_kj:
            return {}, {}
        tu = tu_cua_kanji(self.c, nids_kj, nguon, ghep=not cheo)
        return {g: kanji_cua_tu(tu, g) for g in nguon}, tinh_diem(self.khoang, nids=nids_kj)

    def _tim_neu_doi(self):
        """Lựa chọn đang hiện (loại gốc / loại đích / điều kiện / hàng lọc) khác lần tìm gần nhất (vd gõ điều kiện chưa
        bấm Enter): tìm lại, để kết quả và menu tạo bộ thẻ lọc khớp với những gì đang chọn."""
        if self._lua_chon() != self.da_chon:
            self._tim()

    def _hien_ket_qua(self):
        kq, goc, dich, cheo = self.kq, self.goc_tag, self.dich_tags, self.tim_cheo
        loai_goc = self._loai_goc()
        nids_goc = list(loai_goc)
        chu_goc = self._chu_goc()
        kj_cua, kj = self.kj_cua, (self.c.get("tag_jp_kj") or "").strip()
        nids_kj = {k for ks in kj_cua.values() for k in ks}
        tat_ca = set(nids_goc) | set(self._nids_dich()) | nids_kj
        ten = {}
        if tat_ca:
            ten = {
                nid: _chu_thuan(sfld)
                for nid, sfld in mw.col.db.all(f"select id, sfld from notes where id in {ids2str(tat_ca)}")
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
        self.diem = {nid: dem.get(nid, Diem()).diem for nid in nids_goc}
        self.bang.horizontalHeaderItem(cot_diem).setToolTip(f"{CONG_THUC}, tính {self.pham_vi}")
        for cot, chu in ((cot_diem - 2, "Again"), (cot_diem - 1, "Hard")):
            self.bang.horizontalHeaderItem(cot).setToolTip(f"Số lần bấm {chu} của thẻ {chu_goc} {self.pham_vi}")
        self.bang.setUpdatesEnabled(False)
        self.bang.setSortingEnabled(False)  # tắt khi đổ dữ liệu, không thì hàng nhảy lung tung
        self.bang.setRowCount(len(nids_goc))
        for hang, nid in enumerate(nids_goc):
            g = loai_goc[nid]
            chu = ten.get(nid, str(nid))
            if nid in kj_cua:  # từ "Đang ôn" của thẻ kanji: ghi các chữ kanji
                chu += f" ({kj}: {', '.join(ten.get(k, str(k)) for k in kj_cua[nid])})"
            o_goc = QTableWidgetItem(f"[{g}] {chu}" if cheo else chu)  # mọi loại: ghi loại của thẻ gốc
            o_goc.setData(_VAI_TRO_NID, nid)
            if nid in kj_cua:
                o_goc.setToolTip(f"Từ \"Đang ôn\" trong Note_ của thẻ {kj} thoả điều kiện")
            self.bang.setItem(hang, 0, o_goc)
            for l, cot in self._cot_dich.items():
                dich_nids = kq[g][l].cap.get(nid, []) if l in kq[g] else None
                if l == g:  # cột của chính loại thẻ gốc (chỉ hiện khi tìm mọi loại)
                    o = QTableWidgetItem("(gốc)")
                    o.setForeground(_MAU_NHAT)
                elif dich_nids is None:  # loại không tìm: cột ẩn
                    o = QTableWidgetItem()
                elif dich_nids:
                    o = QTableWidgetItem(" | ".join(ten.get(n, str(n)) for n in dich_nids))
                else:
                    o = QTableWidgetItem("(không tìm thấy)")
                    o.setForeground(_MAU_LOI)
                    o_goc.setForeground(_MAU_LOI)
                self.bang.setItem(hang, cot, o)
            d = dem.get(nid, Diem())
            so = []
            for gia_tri in (d.again, d.hard, d.diem):
                o = QTableWidgetItem()
                o.setData(Qt.ItemDataRole.DisplayRole, gia_tri)
                o.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                so.append(o)
            if nid in diem_kj:  # điểm của thẻ kanji
                for o in so:
                    o.setToolTip(f"Theo thẻ {kj} {ten.get(diem_kj[nid], '')}")
            so[-1].setToolTip(" · ".join(x for x in (d.giai_thich(), so[0].toolTip()) if x))
            for cot, o in enumerate(so, cot_diem - 2):
                self.bang.setItem(hang, cot, o)
        self.bang.setSortingEnabled(True)
        self.bang.setUpdatesEnabled(True)

        if not nids_goc:
            msg = f"Không có thẻ {', '.join(self.nguon)} nào thoả điều kiện."
        elif cheo:
            dem_goc = Counter(loai_goc.values())
            tim_duoc = ", ".join(f"<b>{len(self._nids_dich([l]))}</b> thẻ {l}" for l in dich)
            msg = (
                f"<b>{len(nids_goc)}</b> thẻ gốc ({', '.join(f'{dem_goc[g]} {g}' for g in self.nguon)})"
                f" → tìm được {tim_duoc}"
                + (f", gộp lại <b>{len(self._nids_dich())}</b> thẻ tương ứng." if len(dich) > 1 else ".")
            )
            thieu = len(self._thieu())
            if thieu:
                msg += f" <span style='color:#e53935'>{thieu} thẻ gốc thiếu cặp</span> (tô đỏ)."
        else:
            k_goc = kq[goc]
            tim_duoc = ", ".join(f"<b>{len(k_goc[l].nids)}</b> thẻ {l}" for l in dich)
            msg = f"<b>{len(nids_goc)}</b> thẻ {goc} → tìm được {tim_duoc}."
            thieu = [(l, len(nids_goc) - len(k_goc[l].cap)) for l in dich]
            thieu = [(l, n) for l, n in thieu if n]
            if thieu:
                if len(dich) == 1:
                    chu = f"{thieu[0][1]} thẻ {goc} không có cặp"
                else:
                    chu = ", ".join(f"{n} thẻ {goc} không có cặp {l}" for l, n in thieu)
                msg += f" <span style='color:#e53935'>{chu}</span> (tô đỏ)."
        if kj_cua:  # gốc thêm từ thẻ kanji
            msg += f"<br>Gồm <b>{len(kj_cua)}</b> từ \"Đang ôn\" của <b>{len(nids_kj)}</b> thẻ {kj} thoả điều kiện."
        if self.chu_loc:  # hàng lọc: nút đã bấm, khoảng điểm
            msg += f"<br>Lọc {html.escape(self.chu_loc)} ({self.pham_vi}): bỏ <b>{self.so_bo}</b> thẻ gốc."
        # thẻ gốc trống hết các trường ghép (đếm một lần mỗi loại gốc)
        trong = sum(k.so_goc - k.so_goc_co_du_lieu for theo in kq.values() for k in list(theo.values())[:1])
        if trong:
            msg += f"<br>{trong} thẻ trống hết các trường ghép ({html.escape(', '.join(self.c['truong_ghep']))})."
        if len(self._cac_dk()) + bool(self._ngay()[1]) > 1:  # gộp nhiều phần: ghi câu tìm đã gộp để dễ kiểm tra
            msg += f"<br><small>Điều kiện đã gộp: {html.escape(self.dk_da_tim)}</small>"
        self.tom_tat.setText(msg)
        self._bat_nut()

    # ---------- mở Browser ----------

    def _mo_dich(self):
        self._tim_neu_doi()
        nids = self._nids_dich()
        if nids:
            b = _mo_browser(nids)
            tooltip(f"{len(nids)} thẻ {' + '.join(self.dich_tags)}.", parent=b)

    def _mo_thieu(self):
        self._tim_neu_doi()
        thieu = self._thieu()
        if thieu:
            b = _mo_browser(thieu)
            tooltip(f"{len(thieu)} thẻ {self._chu_goc()} không có cặp.", parent=b)

    def _dung_menu_bo_loc(self):
        """Menu theo đúng loại gốc / loại đích đang chọn. Thẻ từ gộp 1 bộ (ô tách chỉ có thể có | JP_KJ): mọi tổ
        hợp lấy được từ chúng, rồi "Theo điểm"; mục nào có kèm thẻ kanji (bộ riêng) thì ghi thêm "| số thẻ kanji".
        Thẻ từ tách theo loại: chỉ một mục, thẻ gốc + thẻ tương ứng của mọi loại đã tìm (thẻ gốc không bị bỏ: bộ của
        loại gốc gồm thẻ gốc), chữ là các bộ sẽ tạo (_chu_phan_bo).
        Chia nhóm câu (nhom_cau): mục ghi thêm số note mỗi nhóm, vd "(40 note: đơn 25, ghép 15 | 52 JP_KJ)".
        Chữ luôn đủ, không "…"; rê chuột vào một mục: tên và số thẻ từng loại của các bộ sẽ tạo (_chu_thich)."""
        self._tim_neu_doi()
        menu = self.menu_bo_loc
        menu.clear()
        if not self.kq:
            return
        dich, tach = self.dich_tags, self.chon_tach.tach()
        # (chữ trong menu, nids); chữ None = các bộ sẽ tạo; None = vạch ngăn. Tên bộ theo các loại trong bộ (_cac_bo)
        if tach:  # một mục: thẻ gốc + thẻ tương ứng của mọi loại đã tìm
            lua_chon = [(None, list(dict.fromkeys([*self._nids_goc(), *self._nids_dich()])))]
        else:
            g, nids_goc = self._chu_goc(), self._nids_goc()
            # các nhóm loại đích: từng loại, rồi tất cả (khi tìm nhiều loại)
            nhom = [[l] for l in dich] + ([list(dich)] if len(dich) > 1 else [])
            lua_chon = [(f"Thẻ {' + '.join(t)} tương ứng", self._nids_dich(t)) for t in nhom]
            lua_chon += [None, (f"Thẻ {g}", nids_goc)]
            lua_chon += [
                (f"Cả {g} + {' + '.join(t)} tương ứng", list(dict.fromkeys([*nids_goc, *self._nids_dich(t)])))
                for t in nhom
            ]
            lua_chon += [None, (f"Thẻ {g} không có cặp", self._thieu()), None]
        # loại, nhóm câu và số thẻ vào bộ của mọi note trong menu, đọc một lần
        tat_ca = list({n for m in lua_chon if m for n in m[1]})
        loai_cua, so = loai_cua_note(tat_ca, self.cac_loai), _so_the(tat_ca)
        nc_cua = self.nhom_cau.cua_note(tat_ca)
        for muc in lua_chon:
            if muc is None:
                menu.addSeparator()
                continue
            chu, nids = muc
            kem_ = self._kanji_cua(nids)
            cac_bo = self._cac_bo(nids, loai_cua, kem_, nc_cua) if nids else []
            if chu is None:
                co = [l for l in self.cac_loai if l in self.nguon or l in dich]
                chu = self._chu_phan_bo(cac_bo, so) if nids else f"{' + '.join(co)} (0)"
            else:  # thẻ kanji: bộ riêng, ngăn bằng |
                kanji = "".join(f" | {len(t)} {k.kj}" for _, kj, _, _, _ in cac_bo for k, t in kj)
                chu = f"{chu} ({len(nids)} note{self._chu_nhom(cac_bo)}{kanji})"
            action = menu.addAction(chu)
            action.setEnabled(bool(nids))
            goi_y = [self._chu_thich(cac_bo, loai_cua, so), *self._dong_kanji(kem_), *self._xem_dien(nids, cac_bo)]
            action.setToolTip("\n".join(x for x in goi_y if x))
            qconnect(action.triggered, lambda _c=False, n=nids: self._tao_bo_loc(n))
        if not tach:  # theo điểm chỉ khi thẻ từ gộp 1 bộ (mỗi nhóm câu)
            action = menu.addAction("Theo điểm")
            action.setToolTip("Chọn khoảng điểm quên và loại thẻ lấy, rồi tạo bộ thẻ lọc")
            qconnect(action.triggered, self._loc_theo_diem)

    def _loc_theo_diem(self):
        if not self.kq:
            return
        hop = HopThoaiLocTheoDiem(
            self, self.diem, self._cap_theo(), self._chu_goc(), self.dich_tags, self.c.get("nhom_xuat") or [],
            self.pham_vi, self._xem_kanji_lay,
        )
        if hop.exec() and hop.ket_qua:
            self._tao_bo_loc(hop.ket_qua)

    def _doi_tach(self, _i):
        self.c["tim_tach"] = self.chon_tach.luu()
        self.chon_dien.cap_nhat(bool(self.chon_tach.kanji()))
        self.luu_cau_hinh(self.c)

    def _doi_dien(self, _i):
        self.c["tim_dien_kj"] = self.chon_dien.luu()
        self.luu_cau_hinh(self.c)

    def _xem_dien(self, nids, cac_bo):
        """Chú thích ✎ KJ của một mục menu (kanji.xem_truoc): Expression / Note_ thẻ kanji sẽ đổi khi tạo."""
        kieu = self.chon_dien.kieu()
        cids_kj = [c for _, kj, _, _, _ in cac_bo for _, t in kj for c in t]
        if kieu == "khong" or not cids_kj:
            return []
        dong = []
        for k in self._kem_kanji():
            chu, dong_k = xem_truoc(ke_hoach(k, nids, cids_kj, kieu))
            dong += [chu.replace("<b>", "").replace("</b>", "").strip(" ·")] + dong_k if chu else []
        return dong

    def _kanji_cua(self, nids):
        """kanji.kem của các loại kanji đang kèm cho note `nids`."""
        return kem(self._kem_kanji(), nids, theo_the=False) if nids else []

    @staticmethod
    def _dong_kanji(kem_):
        """Chú thích thẻ kanji kèm như dòng tổng tab Tạo thẻ mới (kanji.tom_tat, kanji.goi_y), vd "Kèm 75 thẻ JP_KJ
        (120 chữ kanji, chưa có thẻ: 45 JP_KJ)", rồi các chữ chưa có thẻ."""
        if not kem_:
            return []
        tom = html.unescape(re.sub(r"<[^>]*>", "", tom_tat(kem_))).strip(" +")
        return [f"Kèm {tom}", *goi_y_kanji(kem_).split("\n")]

    def _xem_kanji_lay(self, nids):
        """Phần sau số note của hộp "Theo điểm" (thẻ từ gộp 1 bộ mỗi nhóm câu), như dòng tổng tab Tạo thẻ mới: (chữ
        HTML: số note mỗi nhóm câu, thẻ kanji, ✎ KJ, vd ": đơn 25, ghép 15 + <b>75 thẻ JP_KJ</b> (120 chữ kanji, …) ·
        ✎ KJ: Expression 4, Note_ 8"; chú thích: chữ chưa có thẻ, ✎ KJ sẽ đổi)."""
        loai_cua = loai_cua_note(nids, self.cac_loai)
        kem_ = self._kanji_cua(nids)
        cac_bo = self._cac_bo(nids, loai_cua, kem_)
        dien = self._xem_dien(nids, cac_bo)
        chu = html.escape(self._chu_nhom(cac_bo)) + tom_tat(kem_) + (f" · {html.escape(dien[0])}" if dien else "")
        return chu, "\n".join(x for x in [goi_y_kanji(kem_), *dien[1:]] if x)

    def _kem_kanji(self):
        """Các loại thẻ kanji đang kèm (theo lựa chọn của ô tách, vd JP_VN | VN_JP + JP_LS | JP_KJ)."""
        kem_ = self.chon_tach.kanji()
        return [k for k in self.kanji if k.co() and k.kj in kem_]

    def _cac_bo(self, nids, loai_cua=None, kem_=None, nc_cua=None):
        """Các bộ thẻ lọc sẽ tạo từ note `nids`: [(nids của bộ, [(KanjiKem, [cid thẻ kanji])], [loại có trong bộ],
        tên loại ở đầu tên bộ, nhóm câu)]. Note từ chia theo nhóm câu (nhom_cau: đơn trước, rồi ghép; tắt = một nhóm
        None), trong mỗi nhóm: thẻ từ gộp 1 bộ; tách theo loại (ô tách có | giữa các loại từ): mỗi phần một bộ (bỏ
        phần rỗng). Tên loại: các loại có trong cả `nids` thuộc phần tách của bộ, vd "JP+VN" (JP_VN gốc + VN_JP tương
        ứng), "VN+LS": các nhóm câu cùng tên (nhom_cau.cap_nhat ghép thành một họ). Thẻ kanji của các loại đang kèm
        (theo ô tách; kanji.kem: mọi chữ kanji trong các note): mỗi loại một bộ riêng sau cùng, không có note từ, nhóm
        nhom_cau.KANJI, tên loại kanji, vd "KJ". loai_cua: {nid: loại} đã đọc (None = đọc); kem_: kanji.kem đã tính
        cho `nids` (None = tính); nc_cua: {nid: nhóm câu} đã đọc (None = đọc)."""
        tach = self.chon_tach.tach()
        if loai_cua is None:
            loai_cua = loai_cua_note(nids, self.cac_loai)
        if kem_ is None:
            kem_ = self._kanji_cua(nids)
        if nc_cua is None:
            nc_cua = self.nhom_cau.cua_note(nids)
        kq, co_het = [], {loai_cua.get(n) for n in nids}
        for nc in self.nhom_cau.cac_nhom():
            cua_nhom = [n for n in nids if nc_cua.get(n) == nc]
            for p, ns in (chia_theo_tach(cua_nhom, loai_cua, tach) if tach else [(self.cac_loai, cua_nhom)]):
                if not ns:
                    continue
                co = {loai_cua.get(n) for n in ns}
                loai = [l for l in self.cac_loai if l in co]
                ten = ten_loai([l for l in p if l in co_het], self.cac_loai) or ten_loai(loai, self.cac_loai)
                kq.append((ns, [], loai, ten or "Khác", nc))
        return kq + [([], [(k, t)], [], k.ngan, KANJI) for k, _, t, _ in kem_ if t]

    def _chu_nhom(self, cac_bo):
        """Số note mỗi nhóm câu trong các bộ thẻ từ (_cac_bo), vd ": đơn 25, ghép 15" (bỏ nhóm không có note); không chia
        nhóm: ""."""
        dem = Counter()
        for ns, _, _, _, nc in cac_bo:
            if nc in TEN_NGAN:
                dem[nc] += len(ns)
        return (": " + ", ".join(f"{TEN_NGAN[g]} {dem[g]}" for g in (DON, GHEP) if dem[g])) if dem else ""

    def _chu_phan_bo(self, cac_bo, so):
        """Chữ các bộ sẽ tạo (_cac_bo): mỗi bộ "các loại (số thẻ)", ngăn bởi " | ", gom theo nhóm câu, vd
        "đơn: JP_VN (300) | VN_JP + JP_LS (900) · ghép: JP_VN (200) | VN_JP + JP_LS (600) · JP_KJ (541)"; so: {nid: số
        thẻ vào bộ} (_so_the)."""
        gom = []  # [(nhóm câu, [chữ từng bộ])], các bộ liền nhau cùng nhóm câu
        for ns, kj, loai, _, nc in cac_bo:
            n = sum(so.get(x, 0) for x in ns) + sum(len(t) for _, t in kj)
            chu = f"{' + '.join([*loai, *(k.kj for k, _ in kj)])} ({n})"
            if gom and gom[-1][0] == nc:
                gom[-1][1].append(chu)
            else:
                gom.append((nc, [chu]))
        return " · ".join((f"{TEN_NGAN[nc]}: " if nc in TEN_NGAN else "") + " | ".join(ds) for nc, ds in gom)

    def _chu_thich(self, cac_bo, loai_cua, so):
        """Chú thích (tooltip) một mục menu: mỗi bộ sẽ tạo một dòng, tên (chưa có giờ; deck chứa nhóm câu / kanji ở
        đầu) và số thẻ từng loại, vd "漢字_語彙::JP+VN+LS_Tìm: JP_VN 500 + VN_JP 480 + JP_LS 460 = 1440 thẻ",
        "JP_KJ::KJ_Tìm: JP_KJ 540 thẻ"."""
        dong = []
        for ns, kj, loai, ten, nc in cac_bo:
            phan = [(l, sum(so.get(n, 0) for n in ns if loai_cua.get(n) == l)) for l in loai]
            phan += [(k.kj, len(t)) for k, t in kj]
            tong = f" = {sum(n for _, n in phan)} thẻ" if len(phan) > 1 else " thẻ"
            ten_bo = self.nhom_cau.trong_nhom(nc, f"{ten}_Tìm")
            dong.append(f"{ten_bo}: {' + '.join(f'{l} {n}' for l, n in phan)}{tong}")
        return "\n".join(dong)

    def _tao_bo_loc(self, nids):
        """Tạo các bộ thẻ lọc từ note `nids` (_cac_bo), mở lần lượt hộp tạo của từng bộ, vd "漢字_語彙::JP+VN_Tìm_08:30",
        "長文::JP+VN_Tìm_08:30", "JP_KJ::KJ_Tìm_08:30"."""
        if mw.col is None or not nids:
            return
        kieu, cac_k = self.chon_dien.kieu(), self._kem_kanji()
        cac_bo = []
        for ns, kj, _, t, nc in self._cac_bo(nids):
            cids_kj = [c for _, t_ in kj for c in t_]
            # bộ thẻ kanji: âm / Note_ thẻ kanji theo mọi note từ của mục menu (nids), ghi sau khi bộ tạo xong
            dien = ham_dien(cac_k, nids, cids_kj, kieu, self, theo_the=False)
            cac_bo.append((_cau_tim(ns, cids_kj), self.nhom_cau.trong_nhom(nc, ten_bo_loc(t, "Tìm")), dien))
        tao_nhieu_bo_loc(cac_bo, parent=self)

    def _mo_goc(self):
        self._tim_neu_doi()
        nids = self._nids_goc()
        if nids:
            _mo_browser(nids)

    def _mo_dong(self, hang, _cot):
        o = self.bang.item(hang, 0)
        if self.kq and o is not None:
            nid = o.data(_VAI_TRO_NID)
            _mo_browser(list(dict.fromkeys([nid, *self._cap().get(nid, [])])))

    def _doi_tab(self, i):
        # lần đầu mở tab "Tìm tương ứng" / "Tìm + Tạo (Nghe)" thì tự tìm / lọc luôn
        if i == TAB_TIM and not self.da_tim:
            self.da_tim = True
            if self.kq is None:
                self._tim()
        elif i == TAB_ON and not self.da_loc_on:
            self.da_loc_on = True
            self.tab_on.loc()

    def done(self, r):
        luu_cot(self.bang, self._khoa_cot)
        for tab in (self.tab_moi, self.tab_on):
            tab.luu_cot()
        saveGeom(self, _TEN_KICH_THUOC)
        super().done(r)
