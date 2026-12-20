"""Cửa sổ "Kiểm tra thiếu / trùng": thẻ JP_VN / VN_JP / JP_LS thiếu cặp và các nhóm thẻ trùng nhau."""

import aqt
from anki.utils import is_win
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


def cac_tag(c):
    """Các tag cần đối chiếu theo thứ tự config (JP_VN, VN_JP, JP_LS); tag để trống thì bỏ."""
    return list(dict.fromkeys(t for t in (c.get("tag_jp_vn"), c.get("tag_vn_jp"), c.get("tag_jp_ls")) if t))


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


def du_ba_nut(hop):
    """Thanh tiêu đề đủ 3 nút: thu nhỏ, phóng to, đóng. Gọi trong __init__, trước lần hiện đầu.

    Hộp có cha trên Windows không có nút ở thanh tác vụ: thu nhỏ thì co thành thanh tí hon ở góc dưới trái
    màn hình. Thêm WS_EX_APPWINDOW trước khi hiện ⇒ thu xuống thanh tác vụ như cửa sổ thường.
    """
    hop.setWindowFlags(hop.windowFlags() | Qt.WindowType.WindowMinMaxButtonsHint)
    if not is_win or hop.parent() is None:
        return
    import ctypes

    u = ctypes.WinDLL("user32")  # bản riêng: đặt argtypes không ảnh hưởng chỗ khác dùng windll.user32
    u.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    u.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    u.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
    h = int(hop.winId())  # tạo cửa sổ ngay; sau đó không đổi cờ nữa: đổi cờ là tạo lại cửa sổ, mất kiểu này
    u.SetWindowLongPtrW(h, -20, u.GetWindowLongPtrW(h, -20) | 0x40000)  # GWL_EXSTYLE |= WS_EX_APPWINDOW


class HopThoaiLocTrung(QDialog):
    def __init__(self, cau_hinh):
        super().__init__(mw)
        du_ba_nut(self)
        self.c = cau_hinh
        self.cac_tag = cac_tag(cau_hinh)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(f"Kiểm tra thiếu / trùng — {' ↔ '.join(self.cac_tag)}")

        self.tong_ket = QLabel()
        self.tabs = QTabWidget()
        # mỗi tag một tab "thiếu" (cột Thiếu: tag nào không có thẻ tương ứng), rồi mỗi tag một tab "trùng"
        self.cac_tab = [("thieu", t) for t in self.cac_tag] + [("trung", t) for t in self.cac_tag]
        # True khi độ rộng cột của tab do người dùng (kéo, hoặc đã lưu lần trước): làm mới không đổi
        self.tu_chinh = [False] * len(self.cac_tab)
        self._dang_can = False
        self.cac_cay = [self._tao_cay(so, loai == "thieu") for so, (loai, _) in enumerate(self.cac_tab)]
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
        kq = doi_chieu(mw.col, self.cac_tag, c["truong_ghep"], c["truong_hien_thi"])

        so = kq.so
        cao, thap = max(so.values(), default=0), min(so.values(), default=0)
        if cao == thap:
            trang_thai = "<span style='color:#43a047'><b>bằng nhau</b></span>"
        else:
            nhieu = " và ".join(t for t in self.cac_tag if so[t] == cao)
            it = " và ".join(t for t in self.cac_tag if so[t] == thap)
            phan = f"{nhieu} nhiều hơn" if len(so) == 2 else f"{nhieu} nhiều nhất, {it} ít nhất"
            trang_thai = f"<span style='color:#e53935'><b>lệch {cao - thap}</b></span> ({phan})"
        self.tong_ket.setText(
            " &nbsp;·&nbsp; ".join([*(f"<b>{t}</b>: {so[t]} thẻ" for t in self.cac_tag), trang_thai])
        )

        for so_tab, (loai, t) in enumerate(self.cac_tab):
            if loai == "thieu":
                self._dien_danh_sach(so_tab, f"{t} thiếu ({len(kq.thieu[t])})", kq.thieu[t])
            else:
                self._dien_nhom(so_tab, f"{t} trùng ({len(kq.trung[t])} nhóm)", kq.trung[t])

    def _tao_cay(self, so, cot_thieu):
        cay = QTreeWidget()
        # tab "thiếu" có thêm cột Thiếu: các tag không có thẻ tương ứng
        cay.setHeaderLabels([*self.c["truong_hien_thi"], *(["Thiếu"] if cot_thieu else []), "Trường ghép"])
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

    def _dong(self, g, thieu=None):
        """Một dòng của ghi chú g; thieu: các tag không có thẻ tương ứng (chỉ tab "thiếu")."""
        ghep = next(
            (f"{t}: {g.khoa[t]}" for t in self.c["truong_ghep"] if t in g.khoa),
            "(trống)",
        )
        dong = QTreeWidgetItem([*g.hien_thi, *([", ".join(thieu)] if thieu is not None else []), ghep])
        dong.setData(0, _NID, g.nid)
        return dong

    def _dien_danh_sach(self, so, ten, ds):
        """ds: [(GhiChu, [tag thiếu])]."""
        cay = self.cac_cay[so]
        cay.clear()
        cay.setRootIsDecorated(False)
        cay.addTopLevelItems([self._dong(g, thieu) for g, thieu in ds])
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
        # còn cột chưa lưu độ rộng (vd cột Thiếu mới thêm): lần làm mới sau vẫn tự vừa chữ cột đó
        self.tu_chinh[so] = bool(da_luu) and all(dau.text(i) in da_luu for i in range(cay.columnCount()))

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
