"""Cửa sổ JP_VN ↔ VN_JP ↔ JP_LS, 4 tab:
- "Thẻ Mới": chọn số thẻ theo tag N2–N5 × JP_VN/VN_JP/JP_LS, gom vào một bộ thẻ lọc.
- "Theo điểm": như Thẻ Mới nhưng lấy thẻ đã ôn có điểm quên trong một khoảng.
- "Nghe": lọc thẻ đã ôn, tạo bộ thẻ lọc, xuất file theo điểm quên.
- "Tìm thẻ tương ứng": chọn loại gốc, các loại cần tìm + điều kiện, bấm Tìm, xem từng cặp, mở trong
  Browser."""

import html

from anki.errors import SearchError
from anki.utils import ids2str
from aqt import mw
from aqt.qt import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QDialog,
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
from .hop_thoai_chung import CONG_THUC, Diem, cac_loai, cot_keo_duoc, luu_cot, tinh_diem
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
        self.cac_loai = cac_loai(cau_hinh)
        self.kq = None  # {loại đích: core.KetQua} của lần tìm gần nhất
        self.goc_tag, self.dich_tags = "", []
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(" ↔ ".join(self.cac_loai))
        self._dung_giao_dien()
        self.resize(900, 700)
        restoreGeom(self, _TEN_KICH_THUOC)

    # ---------- giao diện ----------

    def _dung_giao_dien(self):
        c = self.c
        goc, dich = self._chieu_da_luu()
        self.chon_goc = QComboBox()
        self.chon_goc.addItems(self.cac_loai)
        self.chon_goc.setCurrentIndex(self.cac_loai.index(goc))
        qconnect(self.chon_goc.activated, self._doi_goc)
        hang_chieu = QHBoxLayout()
        hang_chieu.addWidget(QLabel("Từ thẻ"))
        hang_chieu.addWidget(self.chon_goc)
        hang_chieu.addWidget(QLabel("  →  tìm thẻ tương ứng:"))
        self.o_dich = {}  # loại -> ô tích "tìm loại này"; ô của loại gốc bị ẩn
        for l in self.cac_loai:
            o = QCheckBox(l)
            o.setChecked(l in dich)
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

        hang_dk = QHBoxLayout()
        hang_dk.addWidget(QLabel("Điều kiện:"))
        hang_dk.addWidget(self.chon_dk)
        hang_dk.addWidget(self.o_dk, 1)
        hang_dk.addWidget(self.nut_tim)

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
        bo_cuc.addLayout(hang_chieu)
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

    # ---------- chiều tìm ----------

    def _chieu_da_luu(self):
        """(loại gốc, [loại cần tìm]) đã lưu; config cũ chỉ có chieu = "jp_vn" / "vn_jp"."""
        c, cac = self.c, self.cac_loai
        goc = c.get("tim_goc")
        if goc not in cac:
            goc = c.get("tag_vn_jp") if c.get("chieu") == "vn_jp" else c.get("tag_jp_vn")
        if goc not in cac:
            goc = cac[0]
        dich = [l for l in c.get("tim_dich") or [] if l in cac and l != goc]
        return goc, dich or [next(l for l in cac if l != goc)]

    def _dich(self):
        """Các loại đang tích để tìm (trừ loại gốc)."""
        goc = self.chon_goc.currentText()
        return [l for l in self.cac_loai if l != goc and self.o_dich[l].isChecked()]

    def _dat_tich(self, l, bat):
        o = self.o_dich[l]
        o.blockSignals(True)
        o.setChecked(bat)
        o.blockSignals(False)

    def _doi_goc(self, *_):
        """Ẩn ô tích của loại gốc; chưa tích loại nào để tìm thì tích loại đầu tiên khác loại gốc."""
        goc = self.chon_goc.currentText()
        for l, o in self.o_dich.items():
            o.setVisible(l != goc)
            if l == goc:
                self._dat_tich(l, False)
        if not self._dich():
            self._dat_tich(next(l for l in self.cac_loai if l != goc), True)
        if hasattr(self, "bang"):  # lúc dựng giao diện thì bảng chưa có
            self._an_cot_dich()

    def _doi_dich(self, l, bat):
        if not bat and not self._dich():  # phải tìm ít nhất một loại: tích lại
            self._dat_tich(l, True)
        self._an_cot_dich()

    # ---------- kết quả lần tìm gần nhất ----------

    def _nids_goc(self):
        return next(iter(self.kq.values())).nids_goc if self.kq else []

    def _nids_dich(self, cac=None):
        """Thẻ tương ứng tìm được của các loại `cac` (mặc định: mọi loại đã tìm), không trùng."""
        if not self.kq:
            return []
        return list(dict.fromkeys(n for l in (cac or self.dich_tags) for n in self.kq[l].nids))

    def _cap(self):
        """{nid gốc: [nid tương ứng của mọi loại đã tìm]}."""
        cap = {}
        for l in self.dich_tags if self.kq else []:
            for nid, ds in self.kq[l].cap.items():
                cap.setdefault(nid, []).extend(ds)
        return cap

    def _thieu(self):
        """Thẻ gốc thiếu cặp ở ít nhất một loại đã tìm."""
        if not self.kq:
            return []
        return [n for n in self._nids_goc() if any(n not in self.kq[l].cap for l in self.dich_tags)]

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
        goc, dich = self.chon_goc.currentText(), self._dich()
        dieu_kien = self.o_dk.text().strip()
        try:
            kq = {l: tim_ghi_chu_doi(mw.col, goc, l, dieu_kien, c["truong_ghep"]) for l in dich}
        except SearchError as err:
            self.kq = None
            self.bang.setRowCount(0)
            self._bat_nut()
            self.tom_tat.setText(
                f"<span style='color:#e53935'>Điều kiện bị lỗi: {html.escape(str(err))}</span>"
            )
            return
        c.update(dieu_kien=dieu_kien, tim_goc=goc, tim_dich=dich)
        c.pop("chieu", None)  # khoá cũ, thay bằng tim_goc / tim_dich
        self.luu_cau_hinh(c)
        self.kq, self.goc_tag, self.dich_tags, self.dk_da_tim = kq, goc, dich, dieu_kien
        self._hien_ket_qua()

    def _hien_ket_qua(self):
        kq, goc, dich = self.kq, self.goc_tag, self.dich_tags
        nids_goc = self._nids_goc()
        tat_ca = set(nids_goc) | set(self._nids_dich())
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
        dem = tinh_diem(tu_luc, nids=nids_goc) if nids_goc else {}
        cot_diem = self._cot_diem
        self.bang.setHorizontalHeaderLabels(
            [f"Thẻ {goc}", *(f"Thẻ {l} tương ứng" for l in self.cac_loai), *tieu_de, "Điểm"]
        )
        self._an_cot_dich()
        self.pham_vi = f"trong {so_ngay} ngày qua" if so_ngay else "mọi lúc"
        self.diem = {nid: dem.get(nid, Diem()).diem for nid in nids_goc}
        self.bang.horizontalHeaderItem(cot_diem).setToolTip(f"{CONG_THUC}, tính {self.pham_vi}")
        for cot, chu in ((cot_diem - 2, "Again"), (cot_diem - 1, "Hard")):
            self.bang.horizontalHeaderItem(cot).setToolTip(
                f"Số lần bấm {chu} của thẻ {goc}" + (f" trong {so_ngay} ngày qua" if so_ngay else ""))
        self.bang.setUpdatesEnabled(False)
        self.bang.setSortingEnabled(False)  # tắt khi đổ dữ liệu, không thì hàng nhảy lung tung
        self.bang.setRowCount(len(nids_goc))
        for hang, nid in enumerate(nids_goc):
            o_goc = QTableWidgetItem(ten.get(nid, str(nid)))
            o_goc.setData(_VAI_TRO_NID, nid)
            self.bang.setItem(hang, 0, o_goc)
            for l, cot in self._cot_dich.items():
                dich_nids = kq[l].cap.get(nid, []) if l in dich else None
                if dich_nids is None:  # loại không tìm: cột ẩn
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
            msg = f"Không có thẻ {goc} nào thoả điều kiện."
        else:
            tim_duoc = ", ".join(f"<b>{len(kq[l].nids)}</b> thẻ {l}" for l in dich)
            msg = f"<b>{len(nids_goc)}</b> thẻ {goc} → tìm được {tim_duoc}."
            thieu = [(l, len(nids_goc) - len(kq[l].cap)) for l in dich]
            thieu = [(l, n) for l, n in thieu if n]
            if thieu:
                if len(dich) == 1:
                    chu = f"{thieu[0][1]} thẻ {goc} không có cặp"
                else:
                    chu = ", ".join(f"{n} thẻ {goc} không có cặp {l}" for l, n in thieu)
                msg += f" <span style='color:#e53935'>{chu}</span> (tô đỏ)."
            k = kq[dich[0]]
            if k.so_goc_co_du_lieu < k.so_goc:
                msg += (
                    f"<br>{k.so_goc - k.so_goc_co_du_lieu} thẻ trống hết các trường ghép "
                    f"({html.escape(', '.join(self.c['truong_ghep']))})."
                )
        self.tom_tat.setText(msg)
        self._bat_nut()

    # ---------- mở Browser ----------

    def _mo_dich(self):
        nids = self._nids_dich()
        if nids:
            b = _mo_browser(nids)
            tooltip(f"{len(nids)} thẻ {' + '.join(self.dich_tags)}.", parent=b)

    def _mo_thieu(self):
        thieu = self._thieu()
        if thieu:
            b = _mo_browser(thieu)
            tooltip(f"{len(thieu)} thẻ {self.goc_tag} không có cặp.", parent=b)

    def _dung_menu_bo_loc(self):
        menu = self.menu_bo_loc
        menu.clear()
        if not self.kq:
            return
        goc, dich, cac = self.goc_tag, self.dich_tags, self.cac_loai
        nids_goc, nids_dich = self._nids_goc(), self._nids_dich()
        chu_dich = " + ".join(dich)
        g = ten_loai([goc], cac)
        # (chữ trong menu, nids, phần tên bộ lọc sau "Tìm", vd "Tìm VN 08:30", "Tìm VN+LS 08:30")
        lua_chon = [(f"Thẻ {chu_dich} tương ứng", nids_dich, ten_loai(dich, cac))]
        if len(dich) > 1:  # tìm nhiều loại: lấy riêng từng loại
            lua_chon += [(f"Thẻ {l} tương ứng", self._nids_dich([l]), ten_loai([l], cac)) for l in dich]
        lua_chon += [
            (f"Thẻ {goc} gốc", nids_goc, f"{g} gốc"),
            (
                f"Cả {goc} gốc + {chu_dich} tương ứng",
                list(dict.fromkeys([*nids_goc, *nids_dich])),
                ten_loai([goc, *dich], cac),
            ),
            (f"Thẻ {goc} không có cặp", self._thieu(), f"{g} không cặp"),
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
            self, self.diem, self._cap(), self.goc_tag, self.dich_tags, self.cac_loai,
            self.c.get("nhom_xuat") or [], self.pham_vi,
        )
        if hop.exec() and hop.ket_qua:
            self._tao_bo_loc(*hop.ket_qua)

    def _tao_bo_loc(self, nids, ten):
        if mw.col is not None and nids:
            tim = "nid:" + ",".join(str(n) for n in nids)
            mo_tao_bo_loc(tim, ten_bo_loc("Tìm", ten), parent=self)

    def _mo_goc(self):
        nids = self._nids_goc()
        if nids:
            _mo_browser(nids)

    def _mo_dong(self, hang, _cot):
        o = self.bang.item(hang, 0)
        if self.kq and o is not None:
            nid = o.data(_VAI_TRO_NID)
            _mo_browser(list(dict.fromkeys([nid, *self._cap().get(nid, [])])))

    def _doi_tab(self, i):
        # lần đầu mở tab "Theo điểm" / "Nghe" thì tự đếm / lọc luôn
        if i == TAB_DIEM and not self.da_dem_diem:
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
