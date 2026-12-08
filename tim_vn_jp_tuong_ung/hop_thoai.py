"""Cửa sổ "Tạo bộ thẻ lọc" (JP_VN ↔ VN_JP ↔ JP_LS), 4 tab:
- "Tạo thẻ mới": chọn số thẻ theo tag N2–N5 × JP_VN/VN_JP/JP_LS, gom vào một bộ thẻ lọc.
- "Tìm tương ứng": chọn loại gốc (hoặc "Mọi loại": mỗi loại tìm ở các loại còn lại, gộp chung), các loại
  cần tìm (mặc định mọi loại khác) + các điều kiện; xem từng cặp, mở trong Browser, tạo bộ thẻ lọc.
- "Tìm theo điểm": như Tạo thẻ mới nhưng lấy thẻ đã ôn có điểm quên trong một khoảng.
- "Tìm + Tạo (Nghe)": lọc thẻ đã ôn, tạo bộ thẻ lọc, xuất file theo điểm quên.
3 tab đầu có ô "Kèm JP_KJ": bộ thẻ lọc có thẻ JP_VN thì kèm thẻ JP_KJ của mọi chữ kanji trong các thẻ đã chọn
(kanji.KanjiKem)."""

import html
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
from .hop_thoai_chung import CONG_THUC, Diem, cac_loai, chu_ngay, cot_keo_duoc, khoang_ngay, luu_cot, tinh_diem
from .hop_thoai_chung import mo_browser as _mo_browser
from .hop_thoai_chung import chia_theo_tach, loai_cua_note, tao_nhieu_bo_loc, ten_bo_loc, ten_loai, ten_ngay
from .hop_thoai_chung import vua_tieu_de
from .kanji import KanjiKem, o_kem
from .loc_theo_diem import HopThoaiLocTheoDiem
from .tab_on_hom_nay import TabOnHomNay
from .tab_the_moi import ChonTach, TabTheMoi
from .tab_theo_diem import TabTheoDiem
from .xoa_bo_loc import mo_xoa_bo_loc

_TEN_KICH_THUOC = "tim_vn_jp_tuong_ung"
DIEU_KIEN_SAN = [
    ("Again/Hard hôm nay", "(rated:1:1 or rated:1:2)"),
    ("Again hôm nay", "rated:1:1"),
    ("Đã ôn hôm nay", "rated:1"),
    ("Again/Hard hôm qua", "(prop:rated=-1:1 or prop:rated=-1:2)"),
    ("Again hôm qua", "prop:rated=-1:1"),
    ("Đã ôn hôm qua", "prop:rated=-1"),
    ("Again/Hard 7 ngày qua", "(rated:7:1 or rated:7:2)"),
    ("Tất cả thẻ", ""),
]
_TU_GO = "Tự gõ điều kiện…"
_NOI = [("và", "and"), ("hoặc", "or")]  # cách nối một ô điều kiện thêm với các ô phía trên
# loại gốc "Mọi loại" (giá trị lưu ở tim_goc): mỗi loại là gốc, tìm ở các loại đang tích còn lại
_MOI_LOAI = "*"
_MAU_LOI = Qt.GlobalColor.red
_MAU_NHAT = Qt.GlobalColor.gray
_VAI_TRO_NID = Qt.ItemDataRole.UserRole


_dang_mo = None


TAB_MOI, TAB_TIM, TAB_DIEM, TAB_ON = 0, 1, 2, 3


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
    """Câu tìm của một bộ thẻ lọc: mọi thẻ của các note `nids`, thêm các thẻ `cids` (thẻ kanji)."""
    tim = "nid:" + ",".join(map(str, nids))
    return f"{tim} or cid:{','.join(map(str, cids))}" if cids else tim


class HopThoaiTimThe(QDialog):
    def __init__(self, cau_hinh, luu_cau_hinh):
        super().__init__(mw)
        self.c = cau_hinh
        self.luu_cau_hinh = luu_cau_hinh
        self.cac_loai = cac_loai(cau_hinh)
        self.kanji = KanjiKem(cau_hinh)
        self.kq = None  # {loại gốc: {loại đích: core.KetQua}} của lần tìm gần nhất
        # lần tìm gần nhất: loại gốc đã chọn (hoặc _MOI_LOAI), các loại đích, câu điều kiện đã gộp,
        # các loại thực sự làm gốc (một loại, hoặc mọi loại khi tìm chéo)
        self.goc_tag, self.dich_tags, self.dk_da_tim, self.nguon = "", [], None, []
        self.tim_cheo = False
        self.khoang = None  # khoảng ngày của rated trong điều kiện đã tìm (khoang_ngay)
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

        self.chon_dk = QComboBox()
        self.chon_dk.addItems([ten for ten, _ in DIEU_KIEN_SAN] + [_TU_GO])
        self.o_dk = QLineEdit(c["dieu_kien"])
        self.o_dk.setPlaceholderText("Cú pháp tìm kiếm của Anki, vd: rated:1:1   (để trống = tất cả thẻ)")
        san = [dk for _, dk in DIEU_KIEN_SAN]
        self.chon_dk.setCurrentIndex(san.index(c["dieu_kien"]) if c["dieu_kien"] in san else len(san))
        qconnect(self.chon_dk.activated, self._doi_dieu_kien)
        qconnect(self.o_dk.textEdited, self._go_dieu_kien)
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
        qconnect(self.menu_bo_loc.aboutToShow, self._dung_menu_bo_loc)
        self.nut_bo_loc.setMenu(self.menu_bo_loc)
        # tách note của bộ thẻ lọc theo loại thành nhiều bộ; nằm ngay sau nút tạo
        self.chon_tach = ChonTach(self.cac_loai, c.get("tim_tach"))
        qconnect(self.chon_tach.activated, self._doi_tach)
        # kèm thẻ kanji của các chữ kanji trong các note của mục menu, vào bộ có thẻ JP_VN
        self.o_kanji = o_kem(self.kanji, c.get("tim_kanji", True), "các note của mục menu đã chọn")
        qconnect(self.o_kanji.toggled, self._doi_kanji)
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
            self.nut_mo_dich, self.nut_mo_thieu, self.nut_mo_goc, self.nut_bo_loc, self.chon_tach, self.o_kanji,
            self.nut_xoa_bo_loc,
        ):
            hang_nut.addWidget(nut)
        hang_nut.addStretch()

        trang_tim = QWidget()
        bo_cuc = QVBoxLayout(trang_tim)
        bo_cuc.addLayout(hang_chieu)
        bo_cuc.addLayout(self.luoi_dk)
        bo_cuc.addWidget(self.tom_tat)
        bo_cuc.addWidget(self.bang, 1)  # thêm nhiều ô điều kiện thì bảng thu nhỏ lại
        bo_cuc.addWidget(QLabel("<small>Nháy đúp một dòng để mở riêng cặp đó trong Browser.</small>"))
        bo_cuc.addLayout(hang_nut)

        self.tab_moi = TabTheMoi(c, self.luu_cau_hinh)
        self.tab_diem = TabTheoDiem(c, self.luu_cau_hinh)
        self.tab_on = TabOnHomNay(c, self.luu_cau_hinh)
        self.tabs = QTabWidget()
        self.tabs.addTab(self.tab_moi, "Tạo thẻ mới")
        self.tabs.addTab(trang_tim, "Tìm tương ứng")
        self.tabs.addTab(self.tab_diem, "Tìm theo điểm")
        self.tabs.addTab(self.tab_on, "Tìm + Tạo (Nghe)")
        self.da_dem_diem = self.da_loc_on = self.da_tim = False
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

    def _doi_dieu_kien(self, i):
        if i < len(DIEU_KIEN_SAN):
            self.o_dk.setText(DIEU_KIEN_SAN[i][1])
            self._tim()
        else:
            self.o_dk.setFocus()

    def _go_dieu_kien(self, text):
        san = [dk for _, dk in DIEU_KIEN_SAN]
        self.chon_dk.blockSignals(True)
        self.chon_dk.setCurrentIndex(san.index(text.strip()) if text.strip() in san else len(san))
        self.chon_dk.blockSignals(False)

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

    def _ten_lay(self, t, kem_goc=False, goc=None, kj=False):
        """Phần tên bộ thẻ lọc sau "Tìm"; t: các loại thẻ tương ứng lấy, kem_goc: lấy cả thẻ gốc; goc: loại
        của thẻ gốc (mặc định các loại gốc đã tìm); kj: có kèm thẻ kanji (thêm "+KJ" sau các loại).
        Một loại gốc: "VN+LS" (VN, LS tương ứng), "JP gốc", "JP+VN+LS" (JP gốc + VN, LS tương ứng).
        Mọi loại: "chéo JP+VN+LS", "JP+VN+LS gốc", "chéo JP+VN+LS kèm gốc". Kèm kanji: "JP+KJ gốc"."""
        cac = self.cac_loai
        goc = self.nguon if goc is None else goc
        them = f"+{self.kanji.ngan}" if kj else ""
        if not t:
            return f"{ten_loai(goc, cac)}{them} gốc"
        if self.tim_cheo:
            return f"chéo {ten_loai(t, cac)}{them}" + (" kèm gốc" if kem_goc else "")
        return ten_loai([*goc, *t] if kem_goc else t, cac) + them

    def _ten_phan(self, goc, dich, kj=False):
        """Phần tên sau "Tìm" của một bộ khi tách theo loại, cùng kiểu _ten_lay: goc / dich = loại của các
        note gốc / note tương ứng có trong bộ, kj = bộ có thẻ kanji; vd "chéo JP+KJ", "chéo VN+LS kèm gốc",
        "JP gốc", "VN+LS"."""
        return self._ten_lay(dich, kem_goc=bool(goc), goc=goc, kj=kj)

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
        cheo = goc == _MOI_LOAI
        # Mọi loại: loại nào cũng làm gốc, tìm ở các loại đang tích khác nó (không còn loại nào thì bỏ)
        nguon = [g for g in self.cac_loai if any(l != g for l in dich)] if cheo else [goc]
        self.kanji.lam_moi()  # đọc lại note kanji khi tạo bộ thẻ lọc từ kết quả lần tìm này
        # đánh dấu đã tìm với lựa chọn này (kể cả khi lỗi), để _tim_neu_doi không tìm lại
        self.goc_tag, self.dich_tags, self.dk_da_tim = goc, dich, gop
        self.tim_cheo, self.nguon = cheo, nguon
        try:
            kq = {
                g: {l: tim_ghi_chu_doi(mw.col, g, l, gop, c["truong_ghep"]) for l in dich if l != g}
                for g in nguon
            }
        except SearchError as err:
            self.kq = None
            self.bang.setRowCount(0)
            self._an_cot_dich()
            self._bat_nut()
            self.tom_tat.setText(
                f"<span style='color:#e53935'>Điều kiện bị lỗi: {html.escape(str(err))}</span>"
            )
            return
        c.update(
            dieu_kien=self.o_dk.text().strip(),
            dieu_kien_them=[[n.currentData(), o.text().strip()] for n, o, _ in self.dk_them if o.text().strip()],
            tim_goc=goc,
        )
        for cu in ("chieu", "tim_dich"):  # khoá cũ: chiều tìm cũ; loại đích giờ mặc định mọi loại khác
            c.pop(cu, None)
        self.luu_cau_hinh(c)
        self.kq = kq
        self._hien_ket_qua()

    def _tim_neu_doi(self):
        """Loại gốc / loại đích / điều kiện đang hiện khác lần tìm gần nhất (vd gõ điều kiện chưa bấm
        Enter): tìm lại, để kết quả và menu tạo bộ thẻ lọc khớp với những gì đang chọn."""
        if (self._goc(), self._dich(), self._dieu_kien()) != (self.goc_tag, self.dich_tags, self.dk_da_tim):
            self._tim()

    def _hien_ket_qua(self):
        kq, goc, dich, cheo = self.kq, self.goc_tag, self.dich_tags, self.tim_cheo
        loai_goc = self._loai_goc()
        nids_goc = list(loai_goc)
        chu_goc = self._chu_goc()
        tat_ca = set(nids_goc) | set(self._nids_dich())
        ten = {}
        if tat_ca:
            ten = {
                nid: _chu_thuan(sfld)
                for nid, sfld in mw.col.db.all(f"select id, sfld from notes where id in {ids2str(tat_ca)}")
            }
        # 2 cột đếm số lần bấm Again / Hard của thẻ gốc, trong khoảng ngày của rated trong điều kiện
        # (rated:7 = 7 ngày qua, prop:rated=-1 = hôm qua); không có rated: mọi lúc
        self.khoang = khoang_ngay(self.dk_da_tim)
        ngan = chu_ngay(self.khoang, ngan=True)
        dem = tinh_diem(self.khoang, nids=nids_goc) if nids_goc else {}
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
            o_goc = QTableWidgetItem(f"[{g}] {chu}" if cheo else chu)  # mọi loại: ghi loại của thẻ gốc
            o_goc.setData(_VAI_TRO_NID, nid)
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
            so[-1].setToolTip(d.giai_thich())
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
        # thẻ gốc trống hết các trường ghép (đếm một lần mỗi loại gốc)
        trong = sum(k.so_goc - k.so_goc_co_du_lieu for theo in kq.values() for k in list(theo.values())[:1])
        if trong:
            msg += f"<br>{trong} thẻ trống hết các trường ghép ({html.escape(', '.join(self.c['truong_ghep']))})."
        if len(self._cac_dk()) > 1:  # nhiều ô điều kiện: ghi câu tìm đã gộp để dễ kiểm tra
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
        """Menu theo đúng loại gốc / loại đích đang chọn: mọi tổ hợp lấy được từ chúng. Đang tách theo loại
        (ô chọn cạnh nút) thì mục nào ra nhiều bộ ghi thêm số bộ; đang kèm kanji thì mục nào có note JP_VN ghi
        thêm số thẻ kanji."""
        self._tim_neu_doi()
        menu = self.menu_bo_loc
        menu.clear()
        if not self.kq:
            return
        dich, g = self.dich_tags, self._chu_goc()
        nids_goc = self._nids_goc()
        # các nhóm loại đích: từng loại, rồi tất cả (khi tìm nhiều loại)
        nhom = [[l] for l in dich] + ([list(dich)] if len(dich) > 1 else [])
        # (chữ trong menu, nids, ten(kj) = phần tên bộ lọc sau "Tìm" (kj: có kèm thẻ kanji), vd "Tìm VN 08:30",
        # "Tìm chéo JP+VN+LS 08:30", các note gốc trong nids, cách đặt tên mỗi bộ khi tách: None = _ten_phan);
        # None = vạch ngăn
        lua_chon = [
            (f"Thẻ {' + '.join(t)} tương ứng", self._nids_dich(t), lambda kj, t=t: self._ten_lay(t, kj=kj), (), None)
            for t in nhom
        ]
        lua_chon += [None, (f"Thẻ {g}", nids_goc, lambda kj: self._ten_lay([], kj=kj), nids_goc, None)]
        lua_chon += [
            (
                f"Cả {g} + {' + '.join(t)} tương ứng",
                list(dict.fromkeys([*nids_goc, *self._nids_dich(t)])),
                lambda kj, t=t: self._ten_lay(t, kem_goc=True, kj=kj),
                nids_goc,
                None,
            )
            for t in nhom
        ]
        thieu = self._thieu()
        them = lambda kj: f"+{self.kanji.ngan}" if kj else ""
        khong_cap = lambda kj: f"{ten_loai(self.nguon, self.cac_loai)}{them(kj)} không cặp"
        ten_khong_cap = lambda goc, _dich, kj: f"{ten_loai(goc, self.cac_loai)}{them(kj)} không cặp"
        lua_chon += [None, (f"Thẻ {g} không có cặp", thieu, khong_cap, thieu, ten_khong_cap), None]
        tach = self.chon_tach.tach()
        loai_cua = (
            loai_cua_note({n for m in lua_chon if m for n in m[1]}, self.cac_loai)
            if tach or self._kem_kanji()
            else {}
        )
        for muc in lua_chon:
            if muc is None:
                menu.addSeparator()
                continue
            chu, nids, ten, goc, dat_ten = muc
            so_bo = len(chia_theo_tach(nids, loai_cua, tach)) if tach else 1
            the_kanji = self._the_kanji(nids, loai_cua)
            kanji = f" + {len(the_kanji)} {self.kanji.kj}" if the_kanji else ""
            action = menu.addAction(
                f"{chu} ({len(nids)} note{kanji})" + (f" → {so_bo} bộ" if so_bo > 1 else "") + "…"
            )
            action.setEnabled(bool(nids))
            qconnect(
                action.triggered,
                lambda _c=False, n=nids, t=ten, gc=goc, d=dat_ten: self._tao_bo_loc(n, t, gc, d),
            )
        qconnect(menu.addAction("Theo điểm…").triggered, self._loc_theo_diem)

    def _loc_theo_diem(self):
        if not self.kq:
            return
        hop = HopThoaiLocTheoDiem(
            self, self.diem, self._cap_theo(), self._chu_goc(), self.dich_tags,
            self.c.get("nhom_xuat") or [], self.pham_vi, self._ten_lay,
        )
        if hop.exec() and hop.ket_qua:
            lay, ten, goc, khoang = hop.ket_qua
            # tách theo loại: tên mỗi bộ theo loại của nó, giữ khoảng điểm, vd "chéo VN+LS 2.txt 2.5-4"
            self._tao_bo_loc(
                lay, ten, goc, lambda g, d, kj: " ".join(p for p in (self._ten_phan(g, d, kj), khoang) if p)
            )

    def _doi_tach(self, _i):
        self.c["tim_tach"] = self.chon_tach.luu()
        self.luu_cau_hinh(self.c)

    def _doi_kanji(self, bat):
        self.c["tim_kanji"] = bat
        self.luu_cau_hinh(self.c)

    def _kem_kanji(self):
        return self.o_kanji.isChecked() and self.kanji.co()

    def _the_kanji(self, nids, loai_cua):
        """[cid] thẻ kanji kèm các note `nids`: thẻ JP_KJ của mọi chữ kanji trong các note đó (mọi loại), chỉ khi
        đang kèm kanji và có note JP_VN (loai_cua: {nid: loại}); không thì []."""
        if not self._kem_kanji() or not any(loai_cua.get(n) == self.kanji.tu for n in nids):
            return []
        return self.kanji.kem_note(nids)[1]

    def _tao_bo_loc(self, nids, ten, goc=(), dat_ten=None):
        """Tạo bộ thẻ lọc từ các note `nids`; ten(kj): phần tên sau "Tìm", kj = bộ có thẻ kanji.
        Đang kèm kanji (ô "Kèm JP_KJ") và có note JP_VN: thêm thẻ JP_KJ của mọi chữ kanji trong các note, vào bộ
        có note JP_VN. Đang tách theo loại (ô chọn cạnh nút): chia note theo loại (tag), mỗi phần một bộ, mở lần
        lượt hộp tạo của từng bộ. Tên mỗi bộ = dat_ten(loại các note gốc trong bộ, loại các note tương ứng trong
        bộ, kj) (mặc định _ten_phan); note thuộc `goc` là thẻ gốc."""
        if mw.col is None or not nids:
            return
        tach = self.chon_tach.tach()
        loai_cua = loai_cua_note(nids, self.cac_loai) if tach or self._kem_kanji() else {}
        the_kanji = self._the_kanji(nids, loai_cua)
        cac_bo = [(nids, the_kanji, ten(bool(the_kanji)))]
        if tach:
            phan = chia_theo_tach(nids, loai_cua, tach)
            if len(phan) > 1:
                goc, dat_ten = set(goc), dat_ten or self._ten_phan

                def loai(ns):
                    co = {loai_cua.get(n) for n in ns}
                    return [l for l in self.cac_loai if l in co]

                cac_bo = []
                for ns in phan:
                    # mọi note JP_VN cùng một bộ: thẻ kanji vào bộ đó
                    kj = the_kanji if any(loai_cua.get(n) == self.kanji.tu for n in ns) else []
                    ten_bo = dat_ten(loai([n for n in ns if n in goc]), loai([n for n in ns if n not in goc]), bool(kj))
                    cac_bo.append((ns, kj, ten_bo))
        # tên kèm ngày khi không phải hôm nay, vd "Tìm VN hôm qua 08:30", "Tìm VN 7 ngày 08:30"
        ngay = ten_ngay(self.khoang)
        tao_nhieu_bo_loc([(_cau_tim(ns, kj), ten_bo_loc("Tìm", t, ngay)) for ns, kj, t in cac_bo], parent=self)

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
        # lần đầu mở tab "Tìm tương ứng" / "Tìm theo điểm" / "Tìm + Tạo (Nghe)" thì tự tìm / đếm / lọc luôn
        if i == TAB_TIM and not self.da_tim:
            self.da_tim = True
            if self.kq is None:
                self._tim()
        elif i == TAB_DIEM and not self.da_dem_diem:
            self.da_dem_diem = True
            self.tab_diem.dem()
        elif i == TAB_ON and not self.da_loc_on:
            self.da_loc_on = True
            self.tab_on.loc()

    def done(self, r):
        luu_cot(self.bang, self._khoa_cot)
        for tab in (self.tab_moi, self.tab_diem, self.tab_on):
            tab.luu_cot()
        saveGeom(self, _TEN_KICH_THUOC)
        super().done(r)
