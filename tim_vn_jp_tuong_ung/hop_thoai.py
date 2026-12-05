"""Cửa sổ JP_VN ↔ VN_JP, 2 tab:
- "Tìm thẻ tương ứng": chọn chiều + điều kiện, bấm Tìm, xem từng cặp, mở trong Browser.
- "Đã ôn hôm nay": lọc thẻ đã ôn, tạo bộ thẻ lọc, xuất file theo số lần ôn."""

import html
import time

from anki.errors import SearchError
from anki.utils import ids2str
from aqt import mw
from aqt.qt import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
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
from .hop_thoai_chung import mo_browser as _mo_browser
from .hop_thoai_chung import mo_tao_bo_loc
from .tab_on_hom_nay import TabOnHomNay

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

_dang_mo = None


TAB_TIM, TAB_ON = 0, 1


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

        self.bang = QTableWidget(0, 3)
        self.bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bang.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.bang.verticalHeader().hide()
        dau = self.bang.horizontalHeader()
        dau.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        dau.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        dau.setSectionResizeMode(2, QHeaderView.ResizeMode.ResizeToContents)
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

        self.tab_on = TabOnHomNay(c, self.luu_cau_hinh)
        self.tabs = QTabWidget()
        self.tabs.addTab(trang_tim, "Tìm thẻ tương ứng")
        self.tabs.addTab(self.tab_on, "Đã ôn hôm nay")
        self.da_loc_on = False
        qconnect(self.tabs.currentChanged, self._doi_tab)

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
        self.kq, self.goc_tag, self.dich_tag = kq, goc, dich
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
        self.bang.setHorizontalHeaderLabels([f"Thẻ {goc}", f"Thẻ {dich} tương ứng", "Số cặp"])
        # thẻ không có cặp lên đầu cho dễ thấy
        thu_tu = sorted(kq.nids_goc, key=lambda n: (n in kq.cap, ten.get(n, "")))
        self.bang.setRowCount(len(thu_tu))
        self.dong_nid = thu_tu
        for hang, nid in enumerate(thu_tu):
            dich_nids = kq.cap.get(nid, [])
            o_goc = QTableWidgetItem(ten.get(nid, str(nid)))
            if dich_nids:
                o_dich = QTableWidgetItem(" | ".join(ten.get(n, str(n)) for n in dich_nids))
            else:
                o_dich = QTableWidgetItem("(không tìm thấy)")
                o_dich.setForeground(_MAU_LOI)
                o_goc.setForeground(_MAU_LOI)
            o_so = QTableWidgetItem(str(len(dich_nids)))
            o_so.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            for cot, o in enumerate((o_goc, o_dich, o_so)):
                self.bang.setItem(hang, cot, o)

        if not kq.nids_goc:
            msg = f"Không có thẻ {goc} nào thoả điều kiện."
        else:
            msg = f"<b>{len(kq.nids_goc)}</b> thẻ {goc} → tìm được <b>{len(kq.nids)}</b> thẻ {dich}."
            thieu = len(kq.nids_goc) - len(kq.cap)
            if thieu:
                msg += f" <span style='color:#e53935'>{thieu} thẻ {goc} không có cặp</span> (ở đầu bảng)."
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
        lua_chon = [
            (f"Thẻ {dich} tương ứng", kq.nids, f"{dich} tương ứng"),
            (f"Thẻ {goc} gốc", kq.nids_goc, f"{goc} gốc"),
            (f"Cả {goc} gốc + {dich} tương ứng", list(dict.fromkeys([*kq.nids_goc, *kq.nids])), f"{goc} + {dich}"),
            (f"Thẻ {goc} không có cặp", thieu, f"{goc} không có cặp"),
        ]
        for chu, nids, ten in lua_chon:
            action = menu.addAction(f"{chu} ({len(nids)} note)…")
            action.setEnabled(bool(nids))
            qconnect(action.triggered, lambda _c=False, n=nids, t=ten: self._tao_bo_loc(n, t))

    def _tao_bo_loc(self, nids, ten):
        if mw.col is not None and nids:
            tim = "nid:" + ",".join(str(n) for n in nids)
            mo_tao_bo_loc(tim, f"{ten} {time.strftime('%d-%m %H:%M')}", parent=self)

    def _mo_goc(self):
        if self.kq and self.kq.nids_goc:
            _mo_browser(self.kq.nids_goc)

    def _mo_dong(self, hang, _cot):
        if self.kq and 0 <= hang < len(self.dong_nid):
            nid = self.dong_nid[hang]
            _mo_browser([nid, *self.kq.cap.get(nid, [])])

    def _doi_tab(self, i):
        # lần đầu mở tab "Đã ôn hôm nay" thì tự lọc luôn
        if i == TAB_ON and not self.da_loc_on:
            self.da_loc_on = True
            self.tab_on.loc()

    def done(self, r):
        saveGeom(self, _TEN_KICH_THUOC)
        super().done(r)
