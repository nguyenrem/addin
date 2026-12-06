"""Cửa sổ lọc trùng: thẻ JP_VN / VN_JP thiếu cặp và các nhóm thẻ trùng nhau."""

import aqt
from aqt import mw
from aqt.qt import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QStyledItemDelegate,
    QTabWidget,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    Qt,
    qconnect,
)
from aqt.utils import restoreGeom, saveGeom, tooltip

from .core import doi_chieu

_NID = Qt.ItemDataRole.UserRole
_TEN_KICH_THUOC = "loc_trung_jp_vn"
_RONG_TOI_DA = 320
_KHOA_COT = "loc_trung_jp_vn_cot"  # {số tab: {tên cột: độ rộng}} trong profile

_dang_mo = None


class _CanGiua(QStyledItemDelegate):
    """Căn giữa chữ trong mọi ô."""

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        option.displayAlignment = Qt.AlignmentFlag.AlignCenter


def mo(cau_hinh):
    """Mở cửa sổ; nếu đang mở thì làm mới và đưa lên trước."""
    global _dang_mo
    if mw.col is None:
        return
    if _dang_mo is not None:
        _dang_mo.lam_moi()
        _dang_mo.raise_()
        _dang_mo.activateWindow()
        return
    _dang_mo = HopThoaiLocTrung(cau_hinh)
    qconnect(_dang_mo.finished, _da_dong)
    _dang_mo.show()


def dong():
    if _dang_mo is not None:
        _dang_mo.close()


def _da_dong():
    global _dang_mo
    _dang_mo = None


class HopThoaiLocTrung(QDialog):
    def __init__(self, cau_hinh):
        super().__init__(mw)
        self.c = cau_hinh
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(f"Lọc trùng {cau_hinh['tag_jp_vn']} ↔ {cau_hinh['tag_vn_jp']}")

        self.tong_ket = QLabel()
        self.tabs = QTabWidget()
        # True khi độ rộng cột của tab do người dùng (kéo, hoặc đã lưu lần trước): làm mới không đổi
        self.tu_chinh = [False] * 4
        self._dang_can = False
        self.cac_cay = [self._tao_cay(so) for so in range(4)]
        for cay in self.cac_cay:
            self.tabs.addTab(cay, "")

        hang_nut = QHBoxLayout()
        for ten, ham in (
            ("Mở mục đã chọn trong Browser", self._mo_muc_chon),
            ("Mở cả tab trong Browser", self._mo_ca_tab),
            (None, None),
            ("Làm mới", self.lam_moi),
            ("Đóng", self.close),
        ):
            if ten is None:
                hang_nut.addStretch()
                continue
            nut = QPushButton(ten)
            nut.setAutoDefault(False)
            qconnect(nut.clicked, ham)
            hang_nut.addWidget(nut)

        bo_cuc = QVBoxLayout(self)
        bo_cuc.addWidget(self.tong_ket)
        bo_cuc.addWidget(self.tabs)
        bo_cuc.addLayout(hang_nut)
        self.resize(900, 550)
        restoreGeom(self, _TEN_KICH_THUOC)
        self.lam_moi()

    def done(self, r):
        self._luu_cot()
        saveGeom(self, _TEN_KICH_THUOC)
        super().done(r)

    def lam_moi(self):
        if mw.col is None:
            return
        c = self.c
        jp, vn = c["tag_jp_vn"], c["tag_vn_jp"]
        kq = doi_chieu(mw.col, jp, vn, c["truong_ghep"], c["truong_hien_thi"])

        chenh = kq.so_vn_jp - kq.so_jp_vn
        if chenh == 0:
            trang_thai = "<span style='color:#43a047'><b>bằng nhau</b></span>"
        else:
            nhieu_hon = vn if chenh > 0 else jp
            trang_thai = (
                f"<span style='color:#e53935'><b>lệch {abs(chenh)}</b></span>"
                f" ({nhieu_hon} nhiều hơn)"
            )
        self.tong_ket.setText(
            f"<b>{jp}</b>: {kq.so_jp_vn} thẻ &nbsp;·&nbsp; "
            f"<b>{vn}</b>: {kq.so_vn_jp} thẻ &nbsp;·&nbsp; {trang_thai}"
        )

        self._dien_danh_sach(0, f"{jp} thiếu {vn} ({len(kq.thieu_jp_vn)})", kq.thieu_jp_vn)
        self._dien_danh_sach(1, f"{vn} thiếu {jp} ({len(kq.thieu_vn_jp)})", kq.thieu_vn_jp)
        self._dien_nhom(2, f"{jp} trùng ({len(kq.trung_jp_vn)} nhóm)", kq.trung_jp_vn)
        self._dien_nhom(3, f"{vn} trùng ({len(kq.trung_vn_jp)} nhóm)", kq.trung_vn_jp)

    def _tao_cay(self, so):
        cay = QTreeWidget()
        cay.setHeaderLabels([*self.c["truong_hien_thi"], "Trường ghép"])
        cay.setItemDelegate(_CanGiua(cay))
        cay.header().setDefaultAlignment(Qt.AlignmentFlag.AlignCenter)
        cay.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        qconnect(cay.itemDoubleClicked, lambda item, _cot: self._mo([item]))
        qconnect(cay.header().sectionResized, lambda cot, _cu, _moi: self._da_keo(so, cay, cot))
        return cay

    def _da_keo(self, so, cay, cot):
        # cột cuối tự giãn theo cửa sổ, không tính là người dùng kéo
        if not self._dang_can and cot < cay.columnCount() - 1:
            self.tu_chinh[so] = True

    def _dong(self, g):
        ghep = next(
            (f"{t}: {g.khoa[t]}" for t in self.c["truong_ghep"] if t in g.khoa),
            "(trống)",
        )
        dong = QTreeWidgetItem([*g.hien_thi, ghep])
        dong.setData(0, _NID, g.nid)
        return dong

    def _dien_danh_sach(self, so, ten, ds):
        cay = self.cac_cay[so]
        cay.clear()
        cay.setRootIsDecorated(False)
        cay.addTopLevelItems([self._dong(g) for g in ds])
        self._can_cot(so)
        self.tabs.setTabText(so, ten)

    def _dien_nhom(self, so, ten, cac_nhom):
        cay = self.cac_cay[so]
        cay.clear()
        for i, nhom in enumerate(cac_nhom, 1):
            cha = QTreeWidgetItem([f"Nhóm {i}: {len(nhom)} thẻ"])
            cha.addChildren([self._dong(g) for g in nhom])
            cay.addTopLevelItem(cha)
            cha.setFirstColumnSpanned(True)
        cay.expandAll()
        self._can_cot(so)
        self.tabs.setTabText(so, ten)

    def _can_cot(self, so):
        """Mọi cột kéo giãn được. Độ rộng đã kéo (lần này hoặc lưu lần trước) được giữ;
        chưa kéo thì tự vừa chữ (tối đa _RONG_TOI_DA)."""
        if self.tu_chinh[so]:
            return
        cay = self.cac_cay[so]
        da_luu = (mw.pm.profile.get(_KHOA_COT) or {}).get(str(so)) or {}
        dau = cay.headerItem()
        self._dang_can = True
        try:
            for i in range(cay.columnCount()):
                if dau.text(i) in da_luu:
                    cay.setColumnWidth(i, da_luu[dau.text(i)])
                else:
                    cay.resizeColumnToContents(i)
                    cay.setColumnWidth(i, min(cay.columnWidth(i), _RONG_TOI_DA))
        finally:
            self._dang_can = False
        self.tu_chinh[so] = bool(da_luu)

    def _luu_cot(self):
        """Lưu độ rộng cột của các tab người dùng đã kéo."""
        tat_ca = dict(mw.pm.profile.get(_KHOA_COT) or {})
        for so, cay in enumerate(self.cac_cay):
            if self.tu_chinh[so]:
                dau = cay.headerItem()
                tat_ca[str(so)] = {dau.text(i): cay.columnWidth(i) for i in range(cay.columnCount())}
        mw.pm.profile[_KHOA_COT] = tat_ca

    @staticmethod
    def _nids(cac_dong):
        nids = []
        for dong in cac_dong:
            nid = dong.data(0, _NID)
            if nid is None:  # dòng tiêu đề nhóm: lấy mọi thẻ trong nhóm
                nids += [dong.child(i).data(0, _NID) for i in range(dong.childCount())]
            else:
                nids.append(nid)
        return list(dict.fromkeys(nids))

    def _mo_muc_chon(self):
        self._mo(self.tabs.currentWidget().selectedItems())

    def _mo_ca_tab(self):
        cay = self.tabs.currentWidget()
        self._mo(cay.topLevelItem(i) for i in range(cay.topLevelItemCount()))

    def _mo(self, cac_dong):
        nids = self._nids(cac_dong)
        if not nids:
            tooltip("Không có thẻ nào để mở.", parent=self)
            return
        browser = aqt.dialogs.open("Browser", mw)
        browser.search_for("nid:" + ",".join(str(nid) for nid in nids))
