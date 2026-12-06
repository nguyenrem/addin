"""Cửa sổ JP_VN ↔ VN_JP, 4 tab:
- "Thẻ Mới": chọn số thẻ theo tag N2–N5 × JP_VN/VN_JP, gom vào một bộ thẻ lọc.
- "Theo điểm": như Thẻ Mới nhưng lấy thẻ đã ôn có điểm quên trong một khoảng.
- "Nghe": lọc thẻ đã ôn, tạo bộ thẻ lọc, xuất file theo điểm quên.
- "Tìm thẻ tương ứng": chọn chiều + điều kiện, bấm Tìm, xem từng cặp, mở trong Browser."""

import html

from anki.errors import SearchError
from anki.utils import ids2str
from aqt import mw
from aqt.qt import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPushButton,
    QRadioButton,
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
from .hop_thoai_chung import CONG_THUC, Diem, cot_keo_duoc, luu_cot, tinh_diem
from .hop_thoai_chung import so_ngay as _so_ngay
from .hop_thoai_chung import mo_browser as _mo_browser
from .hop_thoai_chung import mo_tao_bo_loc, ten_bo_loc, ten_loai
from .loc_theo_diem import HopThoaiLocTheoDiem
from .tab_on_hom_nay import TabOnHomNay
from .tab_the_moi import TabTheMoi
from .tab_theo_diem import TabTheoDiem

_TEN_KICH_THUOC = "tim_vn_jp_tuong_ung"
DIEU_KIEN_SAN = [
    ("Again/Hard hôm nay", "(rated:1:1 or rated:1:2)"),
    ("Again hôm nay", "rated:1:1"),
    ("Đã ôn hôm nay", "rated:1"),
    ("Again/Hard 7 ngày qua", "(rated:7:1 or rated:7:2)"),
    ("Tất cả thẻ", ""),
]
_TU_GO = "Tự gõ điều kiện…"
_MAU_LOI = Qt.GlobalColor.red
_VAI_TRO_NID = Qt.ItemDataRole.UserRole


_dang_mo = None


TAB_MOI, TAB_DIEM, TAB_ON, TAB_TIM = 0, 1, 2, 3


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


class HopThoaiTimThe(QDialog):
    def __init__(self, cau_hinh, luu_cau_hinh):
        super().__init__(mw)
        self.c = cau_hinh
        self.luu_cau_hinh = luu_cau_hinh
        self.kq = None
        self.goc_tag = self.dich_tag = ""
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(f"{cau_hinh['tag_jp_vn']} ↔ {cau_hinh['tag_vn_jp']}")
        self._dung_giao_dien()
        self.resize(900, 700)
        restoreGeom(self, _TEN_KICH_THUOC)

    # ---------- giao diện ----------

    def _dung_giao_dien(self):
        c = self.c
        jp, vn = c["tag_jp_vn"], c["tag_vn_jp"]
        self.chieu_jp = QRadioButton(f"Từ thẻ {jp}  →  tìm {vn} tương ứng")
        self.chieu_vn = QRadioButton(f"Từ thẻ {vn}  →  tìm {jp} tương ứng")
        (self.chieu_vn if c.get("chieu") == "vn_jp" else self.chieu_jp).setChecked(True)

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

        hang_dk = QHBoxLayout()
        hang_dk.addWidget(QLabel("Điều kiện:"))
        hang_dk.addWidget(self.chon_dk)
        hang_dk.addWidget(self.o_dk, 1)
        hang_dk.addWidget(self.nut_tim)

        self.tom_tat = QLabel("Chọn chiều và điều kiện rồi bấm <b>Tìm</b>.")
        self.tom_tat.setWordWrap(True)

        self.bang = QTableWidget(0, 5)
        self.bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bang.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.bang.verticalHeader().hide()
        self.bang.setSortingEnabled(True)  # bấm tiêu đề cột để sắp xếp
        self.bang.sortByColumn(4, Qt.SortOrder.DescendingOrder)
        cot_keo_duoc(self.bang, "tim", [280, 280, 95, 95, 95])
        qconnect(self.bang.cellDoubleClicked, self._mo_dong)

        self.nut_mo_dich = QPushButton("Mở thẻ tương ứng trong Browser")
        self.nut_mo_thieu = QPushButton("Mở thẻ gốc không có cặp")
        self.nut_mo_goc = QPushButton("Mở tất cả thẻ gốc")
        self.nut_bo_loc = QPushButton("Tạo bộ thẻ lọc…")
        self.nut_bo_loc.setAutoDefault(False)
        self.menu_bo_loc = QMenu(self.nut_bo_loc)
        qconnect(self.menu_bo_loc.aboutToShow, self._dung_menu_bo_loc)
        self.nut_bo_loc.setMenu(self.menu_bo_loc)
        for nut, ham in (
            (self.nut_mo_dich, self._mo_dich),
            (self.nut_mo_thieu, self._mo_thieu),
            (self.nut_mo_goc, self._mo_goc),
        ):
            nut.setAutoDefault(False)
            qconnect(nut.clicked, ham)
        self._bat_nut()
        hang_nut = QHBoxLayout()
        for nut in (self.nut_mo_dich, self.nut_mo_thieu, self.nut_mo_goc, self.nut_bo_loc):
            hang_nut.addWidget(nut)
        hang_nut.addStretch()

        trang_tim = QWidget()
        bo_cuc = QVBoxLayout(trang_tim)
        bo_cuc.addWidget(self.chieu_jp)
        bo_cuc.addWidget(self.chieu_vn)
        bo_cuc.addLayout(hang_dk)
        bo_cuc.addWidget(self.tom_tat)
        bo_cuc.addWidget(self.bang, 1)
        bo_cuc.addWidget(QLabel("<small>Nháy đúp một dòng để mở riêng cặp đó trong Browser.</small>"))
        bo_cuc.addLayout(hang_nut)

        self.tab_moi = TabTheMoi(c, self.luu_cau_hinh)
        self.tab_diem = TabTheoDiem(c, self.luu_cau_hinh)
        self.tab_on = TabOnHomNay(c, self.luu_cau_hinh)
        self.tabs = QTabWidget()
        self.tabs.addTab(self.tab_moi, "Thẻ Mới")
        self.tabs.addTab(self.tab_diem, "Theo điểm")
        self.tabs.addTab(self.tab_on, "Nghe")
        self.tabs.addTab(trang_tim, "Tìm thẻ tương ứng")
        self.da_dem_diem = self.da_loc_on = False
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
        else:
            self.o_dk.setFocus()

    def _go_dieu_kien(self, text):
        san = [dk for _, dk in DIEU_KIEN_SAN]
        self.chon_dk.blockSignals(True)
        self.chon_dk.setCurrentIndex(san.index(text.strip()) if text.strip() in san else len(san))
        self.chon_dk.blockSignals(False)

    def _bat_nut(self):
        kq = self.kq
        self.nut_mo_dich.setEnabled(bool(kq and kq.nids))
        self.nut_mo_thieu.setEnabled(bool(kq and len(kq.cap) < len(kq.nids_goc)))
        self.nut_mo_goc.setEnabled(bool(kq and kq.nids_goc))
        self.nut_bo_loc.setEnabled(bool(kq and kq.nids_goc))

    # ---------- tìm ----------

    def _tim(self):
        if mw.col is None:
            return
        c = self.c
        chieu_jp = self.chieu_jp.isChecked()
        goc, dich = (c["tag_jp_vn"], c["tag_vn_jp"]) if chieu_jp else (c["tag_vn_jp"], c["tag_jp_vn"])
        dieu_kien = self.o_dk.text().strip()
        try:
            kq = tim_ghi_chu_doi(mw.col, goc, dich, dieu_kien, c["truong_ghep"])
        except SearchError as err:
            self.kq = None
            self.bang.setRowCount(0)
            self._bat_nut()
            self.tom_tat.setText(
                f"<span style='color:#e53935'>Điều kiện bị lỗi: {html.escape(str(err))}</span>"
            )
            return
        c.update(dieu_kien=dieu_kien, chieu="jp_vn" if chieu_jp else "vn_jp")
        self.luu_cau_hinh(c)
        self.kq, self.goc_tag, self.dich_tag, self.dk_da_tim = kq, goc, dich, dieu_kien
        self._hien_ket_qua()

    def _hien_ket_qua(self):
        kq, goc, dich = self.kq, self.goc_tag, self.dich_tag
        tat_ca = set(kq.nids_goc) | set(kq.nids)
        ten = {}
        if tat_ca:
            ten = {
                nid: _chu_thuan(sfld)
                for nid, sfld in mw.col.db.all(f"select id, sfld from notes where id in {ids2str(tat_ca)}")
            }
        # 2 cột đếm số lần bấm Again / Hard của thẻ gốc, theo số ngày của rated:N trong điều kiện
        so_ngay = _so_ngay(self.dk_da_tim)
        if so_ngay is None:
            tieu_de = ["Again (mọi lúc)", "Hard (mọi lúc)"]
            tu_luc = 0
        else:
            tieu_de = [f"rated:{so_ngay}:1", f"rated:{so_ngay}:2"]
            tu_luc = (mw.col.sched.day_cutoff - 86400 * so_ngay) * 1000
        dem = tinh_diem(tu_luc, nids=kq.nids_goc) if kq.nids_goc else {}
        self.bang.setHorizontalHeaderLabels([f"Thẻ {goc}", f"Thẻ {dich} tương ứng", *tieu_de, "Điểm"])
        self.pham_vi = f"trong {so_ngay} ngày qua" if so_ngay else "mọi lúc"
        self.diem = {nid: dem.get(nid, Diem()).diem for nid in kq.nids_goc}
        self.bang.horizontalHeaderItem(4).setToolTip(f"{CONG_THUC}, tính {self.pham_vi}")
        for cot, chu in ((2, "Again"), (3, "Hard")):
            self.bang.horizontalHeaderItem(cot).setToolTip(
                f"Số lần bấm {chu} của thẻ {goc}" + (f" trong {so_ngay} ngày qua" if so_ngay else ""))
        self.bang.setUpdatesEnabled(False)
        self.bang.setSortingEnabled(False)  # tắt khi đổ dữ liệu, không thì hàng nhảy lung tung
        self.bang.setRowCount(len(kq.nids_goc))
        for hang, nid in enumerate(kq.nids_goc):
            dich_nids = kq.cap.get(nid, [])
            o_goc = QTableWidgetItem(ten.get(nid, str(nid)))
            o_goc.setData(_VAI_TRO_NID, nid)
            if dich_nids:
                o_dich = QTableWidgetItem(" | ".join(ten.get(n, str(n)) for n in dich_nids))
            else:
                o_dich = QTableWidgetItem("(không tìm thấy)")
                o_dich.setForeground(_MAU_LOI)
                o_goc.setForeground(_MAU_LOI)
            d = dem.get(nid, Diem())
            so = []
            for gia_tri in (d.again, d.hard, d.diem):
                o = QTableWidgetItem()
                o.setData(Qt.ItemDataRole.DisplayRole, gia_tri)
                o.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                so.append(o)
            so[-1].setToolTip(d.giai_thich())
            for cot, o in enumerate((o_goc, o_dich, *so)):
                self.bang.setItem(hang, cot, o)
        self.bang.setSortingEnabled(True)
        self.bang.setUpdatesEnabled(True)

        if not kq.nids_goc:
            msg = f"Không có thẻ {goc} nào thoả điều kiện."
        else:
            msg = f"<b>{len(kq.nids_goc)}</b> thẻ {goc} → tìm được <b>{len(kq.nids)}</b> thẻ {dich}."
            thieu = len(kq.nids_goc) - len(kq.cap)
            if thieu:
                msg += f" <span style='color:#e53935'>{thieu} thẻ {goc} không có cặp</span> (tô đỏ)."
            if kq.so_goc_co_du_lieu < kq.so_goc:
                msg += (
                    f"<br>{kq.so_goc - kq.so_goc_co_du_lieu} thẻ trống hết các trường ghép "
                    f"({html.escape(', '.join(self.c['truong_ghep']))})."
                )
        self.tom_tat.setText(msg)
        self._bat_nut()

    # ---------- mở Browser ----------

    def _mo_dich(self):
        if self.kq and self.kq.nids:
            b = _mo_browser(self.kq.nids)
            tooltip(f"{len(self.kq.nids)} thẻ {self.dich_tag}.", parent=b)

    def _mo_thieu(self):
        if self.kq:
            thieu = [n for n in self.kq.nids_goc if n not in self.kq.cap]
            if thieu:
                b = _mo_browser(thieu)
                tooltip(f"{len(thieu)} thẻ {self.goc_tag} không có cặp.", parent=b)

    def _dung_menu_bo_loc(self):
        menu = self.menu_bo_loc
        menu.clear()
        kq = self.kq
        if not kq:
            return
        goc, dich = self.goc_tag, self.dich_tag
        thieu = [n for n in kq.nids_goc if n not in kq.cap]
        cac = [self.c["tag_jp_vn"], self.c["tag_vn_jp"]]
        g, d = ten_loai([goc], cac), ten_loai([dich], cac)
        # (chữ trong menu, nids, phần tên bộ lọc sau "Tìm", vd "Tìm VN 08:30")
        lua_chon = [
            (f"Thẻ {dich} tương ứng", kq.nids, d),
            (f"Thẻ {goc} gốc", kq.nids_goc, f"{g} gốc"),
            (f"Cả {goc} gốc + {dich} tương ứng", list(dict.fromkeys([*kq.nids_goc, *kq.nids])), ten_loai(cac, cac)),
            (f"Thẻ {goc} không có cặp", thieu, f"{g} không cặp"),
        ]
        for chu, nids, ten in lua_chon:
            action = menu.addAction(f"{chu} ({len(nids)} note)…")
            action.setEnabled(bool(nids))
            qconnect(action.triggered, lambda _c=False, n=nids, t=ten: self._tao_bo_loc(n, t))
        menu.addSeparator()
        qconnect(menu.addAction("Theo điểm…").triggered, self._loc_theo_diem)

    def _loc_theo_diem(self):
        if not self.kq:
            return
        hop = HopThoaiLocTheoDiem(
            self, self.diem, self.kq.cap, self.goc_tag, self.dich_tag,
            self.c.get("nhom_xuat") or [], self.pham_vi,
        )
        if hop.exec() and hop.ket_qua:
            self._tao_bo_loc(*hop.ket_qua)

    def _tao_bo_loc(self, nids, ten):
        if mw.col is not None and nids:
            tim = "nid:" + ",".join(str(n) for n in nids)
            mo_tao_bo_loc(tim, ten_bo_loc("Tìm", ten), parent=self)

    def _mo_goc(self):
        if self.kq and self.kq.nids_goc:
            _mo_browser(self.kq.nids_goc)

    def _mo_dong(self, hang, _cot):
        o = self.bang.item(hang, 0)
        if self.kq and o is not None:
            nid = o.data(_VAI_TRO_NID)
            _mo_browser([nid, *self.kq.cap.get(nid, [])])

    def _doi_tab(self, i):
        # lần đầu mở tab "Theo điểm" / "Nghe" thì tự đếm / lọc luôn
        if i == TAB_DIEM and not self.da_dem_diem:
            self.da_dem_diem = True
            self.tab_diem.dem()
        elif i == TAB_ON and not self.da_loc_on:
            self.da_loc_on = True
            self.tab_on.loc()

    def done(self, r):
        luu_cot(self.bang, "tim")
        for tab in (self.tab_moi, self.tab_diem, self.tab_on):
            tab.luu_cot()
        saveGeom(self, _TEN_KICH_THUOC)
        super().done(r)
