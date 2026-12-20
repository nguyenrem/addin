"""Cửa sổ "Tìm note trùng hệt": các nhóm note trùng hệt nhau; đánh dấu bản thừa rồi xoá (một bước Undo).

Mở cửa sổ chỉ quét (đọc). Mặc định mỗi nhóm giữ note đầu (nhiều lượt ôn nhất / tạo trước), các note còn lại đánh
dấu xoá; bấm ô đầu dòng để đổi. Bấm tiêu đề cột: sắp xếp các nhóm và các note trong nhóm theo cột đó (bấm lại: đảo
chiều). Xoá phải bấm nút và xác nhận.
"""

from collections import Counter

import aqt
from anki.utils import is_win
from aqt import mw
from aqt.operations import CollectionOp, QueryOp
from aqt.qt import (
    QAbstractItemView,
    QBrush,
    QColor,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    Qt,
    qconnect,
)
from aqt.utils import askUser, restoreGeom, saveGeom, tooltip

from ... import chung
from . import core

_NID = Qt.ItemDataRole.UserRole
_KHOA = Qt.ItemDataRole.UserRole + 1  # khoá sắp xếp của mỗi cột (số so như số; chữ đã casefold)
_THU = Qt.ItemDataRole.UserRole + 2  # thứ tự quét: khoá bằng nhau thì theo thứ tự này (sắp lại vẫn y như cũ)
_TEN_KICH_THUOC = "tim_note_trung"
_COT = ["", "Chữ", "Kiểu note", "Deck", "Thẻ", "Lượt ôn", "Ngày tạo", "Tag"]
_RONG_TOI_DA = 320
_XAM = QBrush(QColor("#9e9e9e"))

_dang_mo = None


def mo():
    """Mở cửa sổ; nếu đang mở thì quét lại và đưa lên trước."""
    global _dang_mo
    if mw.col is None:
        return
    if _dang_mo is not None:
        _dang_mo.lam_moi()
        _dang_mo.raise_()
        _dang_mo.activateWindow()
        return
    _dang_mo = HopThoaiTrung()
    qconnect(_dang_mo.finished, _da_dong)
    _dang_mo.show()


def dong():
    if _dang_mo is not None:
        _dang_mo.close()


def _da_dong():
    global _dang_mo
    _dang_mo = None


class _Dong(QTreeWidgetItem):
    """Dòng sắp xếp theo khoá _KHOA của cột đang chọn (Thẻ, Lượt ôn, Ngày tạo so như số, không như chữ); khoá bằng
    nhau thì theo thứ tự quét (_THU)."""

    def __lt__(self, khac):
        cay = self.treeWidget()
        cot = cay.sortColumn() if cay is not None else 0
        a, b = self.data(cot, _KHOA), khac.data(cot, _KHOA)
        if a is None or b is None:
            return super().__lt__(khac)
        return (a, self.data(0, _THU)) < (b, khac.data(0, _THU))


def _khoa(g):
    """Khoá sắp xếp các cột 1..7 của một note (GhiChu): Chữ, Kiểu note, Deck, Thẻ, Lượt ôn, Ngày tạo (nid), Tag."""
    return [g.chu.casefold(), g.kieu.casefold(), g.deck.casefold(), g.so_the, g.luot_on, g.nid, g.tags.casefold()]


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


class HopThoaiTrung(QDialog):
    def __init__(self):
        super().__init__(mw)
        du_ba_nut(self)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle("Tìm note trùng hệt")
        self.nhom = []  # [[GhiChu]] lần quét gần nhất
        self.xoa = set()  # nid đánh dấu xoá
        self._dang_dien = False

        self.loc = QComboBox()
        self.loc.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        qconnect(self.loc.currentIndexChanged, lambda _i: self._dien())
        self.tong_ket = QLabel()
        hang_tren = QHBoxLayout()
        hang_tren.addWidget(QLabel("Kiểu note:"))
        hang_tren.addWidget(self.loc)
        hang_tren.addSpacing(12)
        hang_tren.addWidget(self.tong_ket, 1)

        self.cay = QTreeWidget()
        self.cay.setHeaderLabels(_COT)
        # bấm tiêu đề cột để sắp xếp; mở ra theo thứ tự quét (chưa sắp theo cột nào)
        self.cay.header().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
        self.cay.header().setToolTip("Bấm tiêu đề cột để sắp xếp (bấm lại: đảo chiều)")
        self.cay.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        qconnect(self.cay.itemChanged, self._doi_dau)
        qconnect(self.cay.itemDoubleClicked, lambda item, _cot: self._mo([item]))

        self.nut_xoa = QPushButton()
        hang_nut = QHBoxLayout()
        for nut, ham in (
            (QPushButton("Mở mục đã chọn trong Browser"), lambda: self._mo(self.cay.selectedItems())),
            (None, None),
            (QPushButton("Làm mới"), self.lam_moi),
            (self.nut_xoa, self._xoa),
            (QPushButton("Đóng"), self.close),
        ):
            if nut is None:
                hang_nut.addStretch()
                continue
            nut.setAutoDefault(False)
            qconnect(nut.clicked, ham)
            hang_nut.addWidget(nut)

        bo_cuc = QVBoxLayout(self)
        bo_cuc.addLayout(hang_tren)
        bo_cuc.addWidget(QLabel(
            "Trùng hệt = cùng kiểu note, mọi trường giống nhau từng kí tự. Note khác kiểu (JP-VN / VN-JP / JP-LS cùng "
            "một từ) không tính. Bấm ô đầu dòng để đổi giữ / xoá; bấm tiêu đề cột để sắp xếp."))
        bo_cuc.addWidget(self.cay)
        bo_cuc.addLayout(hang_nut)
        self.resize(1000, 600)
        restoreGeom(self, _TEN_KICH_THUOC)
        self.lam_moi()

    def done(self, r):
        saveGeom(self, _TEN_KICH_THUOC)
        super().done(r)

    # ---- quét

    def lam_moi(self):
        if mw.col is None:
            return
        self.nut_xoa.setEnabled(False)
        self.tong_ket.setText("Đang tìm…")
        QueryOp(parent=self, op=core.tim, success=lambda nhom: chung.con_song(self) and self._da_quet(nhom)).run_in_background()

    def _da_quet(self, nhom):
        self.nhom = nhom
        self.xoa = {g.nid for n in nhom for g in n[1:]}
        dem = Counter(n[0].kieu for n in nhom)
        cu = self.loc.currentData()
        self.loc.blockSignals(True)
        self.loc.clear()
        self.loc.addItem(f"Tất cả ({len(nhom)} nhóm)", "")
        for k in sorted(dem):
            self.loc.addItem(f"{k} ({dem[k]} nhóm)", k)
        self.loc.setCurrentIndex(max(self.loc.findData(cu), 0) if cu else 0)
        self.loc.blockSignals(False)
        self._dien()

    def _hien(self):
        k = self.loc.currentData()
        return [n for n in self.nhom if not k or n[0].kieu == k]

    # ---- bảng

    def _dien(self):
        self._dang_dien = True
        self.cay.setSortingEnabled(False)  # đổ hết rồi mới sắp một lần (theo cột đang chọn, nếu có)
        self.cay.clear()
        for i, n in enumerate(self._hien()):
            cha = _Dong([f"{n[0].chu or '(trống)'}  —  {len(n)} note · {n[0].kieu}"])
            cha.setData(0, _THU, i)
            cha.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            # nhóm: số note; chữ / kiểu / deck / tag của note giữ (đầu nhóm); tổng số thẻ, lượt ôn; note tạo sớm nhất
            khoa = _khoa(n[0])
            khoa[3], khoa[4], khoa[5] = sum(g.so_the for g in n), sum(g.luot_on for g in n), min(g.nid for g in n)
            for cot, gia_tri in enumerate([len(n), *khoa]):
                cha.setData(cot, _KHOA, gia_tri)
            for j, g in enumerate(n):
                con = _Dong(["", g.chu, g.kieu, g.deck, str(g.so_the), str(g.luot_on), core.ngay_tao(g.nid), g.tags])
                con.setData(0, _THU, j)
                for cot, gia_tri in enumerate(_khoa(g), 1):
                    con.setData(cot, _KHOA, gia_tri)
                con.setData(0, _NID, g.nid)
                con.setFlags(con.flags() | Qt.ItemFlag.ItemIsUserCheckable)
                con.setCheckState(0, Qt.CheckState.Checked if g.nid in self.xoa else Qt.CheckState.Unchecked)
                self._to(con)
                cha.addChild(con)
            self.cay.addTopLevelItem(cha)
            cha.setFirstColumnSpanned(True)
        self.cay.setSortingEnabled(True)
        self.cay.expandAll()
        for i in range(len(_COT)):
            self.cay.resizeColumnToContents(i)
            self.cay.setColumnWidth(i, min(self.cay.columnWidth(i), _RONG_TOI_DA))
        self._dang_dien = False
        self._tom_tat()

    def _to(self, con):
        """Dòng giữ: chữ đậm; dòng xoá: chữ xám."""
        xoa = con.checkState(0) == Qt.CheckState.Checked
        con.setText(0, "xoá" if xoa else "giữ")
        con.setData(0, _KHOA, int(xoa))
        for c in range(len(_COT)):
            f = con.font(c)
            f.setBold(not xoa)
            con.setFont(c, f)
            con.setForeground(c, _XAM if xoa else QBrush())

    def _doi_dau(self, con, cot):
        nid = con.data(0, _NID)
        if self._dang_dien or cot != 0 or nid is None:
            return
        self._dang_dien = True
        try:
            if con.checkState(0) == Qt.CheckState.Checked:
                cha = con.parent()
                if all(cha.child(i).checkState(0) == Qt.CheckState.Checked for i in range(cha.childCount())):
                    con.setCheckState(0, Qt.CheckState.Unchecked)
                    tooltip("Mỗi nhóm phải giữ ít nhất 1 note.", parent=self)
                    return
                self.xoa.add(nid)
            else:
                self.xoa.discard(nid)
            self._to(con)
        finally:
            self._dang_dien = False
        self._tom_tat()

    def _tom_tat(self):
        hien = self._hien()
        so_xoa = sum(g.nid in self.xoa for n in hien for g in n)
        self.tong_ket.setText(
            f"<b>{len(hien)}</b> nhóm · {sum(map(len, hien))} note · đánh dấu xoá <b>{so_xoa}</b>"
            if hien else "<span style='color:#43a047'><b>Không có note trùng hệt.</b></span>")
        self.nut_xoa.setText(f"Xoá {so_xoa} note đã đánh dấu…")
        self.nut_xoa.setEnabled(so_xoa > 0)

    # ---- việc

    def _mo(self, cac_dong):
        nids = []
        for d in cac_dong:
            nid = d.data(0, _NID)
            nids += [nid] if nid is not None else [d.child(i).data(0, _NID) for i in range(d.childCount())]
        if not nids:
            tooltip("Chọn dòng cần mở trước.", parent=self)
            return
        aqt.dialogs.open("Browser", mw).search_for("nid:" + ",".join(map(str, dict.fromkeys(nids))))

    def _xoa(self):
        cap = []
        for n in self._hien():
            bo = [g.nid for g in n if g.nid in self.xoa]
            if bo:
                cap.append((next(g.nid for g in n if g.nid not in self.xoa), bo))
        so = sum(len(bo) for _, bo in cap)
        if not so or not askUser(
            f"Xoá {so} note trùng hệt ({len(cap)} nhóm)?\n\n"
            "• Mỗi nhóm còn lại note “giữ”.\n"
            "• Tag của note bị xoá được gộp vào note giữ.\n"
            "• Dòng Note_ của thẻ kanji đang trỏ tới note bị xoá sẽ trỏ sang note giữ.\n"
            "• Thẻ và lịch ôn của note bị xoá mất theo.\n\n"
            "Hoàn tác được: Edit › Undo (Ctrl+Z).",
            parent=self, defaultno=True, title="Xoá note trùng"):
            return
        kq = {}

        def op(col):
            changes, kq["xoa"], kq["kj"], kq["bo"] = core.xoa(col, cap)
            return changes

        def xong(_changes):
            chu = f"Đã xoá {kq['xoa']} note trùng"
            if kq["kj"]:
                chu += f" · sửa dòng Note_ ở {kq['kj']} thẻ kanji"
            if kq["bo"]:
                chu += f" · bỏ qua {kq['bo']} note vừa sửa (không còn trùng hệt)"
            tooltip(chu + " (Ctrl+Z: hoàn tác)", parent=chung.song(self))
            if chung.con_song(self):
                self.lam_moi()

        self.nut_xoa.setEnabled(False)
        CollectionOp(parent=self, op=op).success(xong).run_in_background(initiator=self)
