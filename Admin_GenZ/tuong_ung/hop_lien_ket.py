"""Hộp "Liên kết ngữ pháp": nối câu ví dụ (JP_VN / VN_JP / JP_LS) với điểm ngữ pháp (note gm_kieu_note) bằng tay;
lõi: ngu_phap.py. Không chặn cửa sổ khác, mỗi lúc một hộp, nằm trên cửa sổ mở nó.

Mở từ: Browser > chuột phải > "Liên kết ngữ pháp..." (note đang chọn: câu; note ngữ pháp -> các câu của nó, chọn sẵn
điểm đó), màn ôn > chuột phải (câu đang ôn), menu Admin_GenZ > Ôn tập > "Liên kết ngữ pháp..." (các câu chưa
liên kết).
Trái: các câu (nguồn: đã chọn / chưa liên kết / mọi câu; ô lọc), chọn nhiều. Phải: điểm ngữ pháp đã liên kết với các
câu đang chọn (Bỏ liên kết), ô tìm điểm ngữ pháp, biến thể, nút Liên kết; "Thêm điểm ngữ pháp..." mở cửa sổ Add.
Bấm là ghi ngay, mỗi lần một bước hoàn tác "Liên kết ngữ pháp" (Edit > Undo). Sửa ở chỗ khác (Browser, Add, Undo…)
thì hộp tự đọc lại.
"""

from typing import NamedTuple

import aqt
from aqt import gui_hooks, mw
from aqt.operations import CollectionOp, QueryOp
from aqt.qt import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QItemSelection,
    QItemSelectionModel,
    QLabel,
    QLineEdit,
    QPushButton,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QTimer,
    QVBoxLayout,
    QWidget,
    Qt,
    qconnect,
    sip,
)
from aqt.utils import restoreGeom, restoreSplitter, saveGeom, saveSplitter, tooltip

from . import ngu_phap
from .hop_thoai_chung import cot_keo_duoc, du_ba_nut, luu_cot, mo_browser

_TEN = "tim_vn_jp_tuong_ung_lien_ket"  # khoá lưu kích thước cửa sổ, chỗ chia đôi
CHON, CHUA, MOI = "chon", "chua", "moi"  # nguồn danh sách câu
_dang_mo = None


class DuLieu(NamedTuple):
    cau: list  # [ngu_phap.Cau], mới thêm trước
    khoa_cau: list  # khoa_tim từng câu (ô lọc)
    vi_tri: dict  # {nid: vị trí câu}
    diem: list  # [ngu_phap.Diem], theo tên
    khoa_diem: list  # khoa_tim(tên + nghĩa) từng điểm (ô tìm)
    lien: dict  # {vị trí câu: {nid note ngữ pháp: biến thể}}
    so_cau: dict  # {nid note ngữ pháp: số câu đã liên kết}


def doc(col, c):
    """Đọc (luồng phụ) mọi câu, mọi điểm ngữ pháp và các liên kết."""
    cau, vi_tri = ngu_phap.doc_cau(col, c)
    diem = ngu_phap.doc_diem(col, c)
    lien, so_cau = {}, {}
    for d in diem:
        da = set()
        for nids, bt in d.lk:
            i = next((vi_tri[n] for n in nids if n in vi_tri), None)
            if i is not None and i not in da:
                da.add(i)
                lien.setdefault(i, {})[d.nid] = bt
        so_cau[d.nid] = len(da)
    return DuLieu(cau, [ngu_phap.khoa_tim(x.chu) for x in cau], vi_tri, diem,
                  [ngu_phap.khoa_tim(d.ten + " " + d.nghia) for d in diem], lien, so_cau)


def mo(c, chon=None, parent=None):
    """Mở hộp (đang mở: đưa lên trước, thay các câu đã chọn). chon: nid các note đang chọn (câu; note ngữ pháp: các câu
    của nó); rỗng: các câu chưa liên kết. parent: cửa sổ mở hộp (Browser / cửa sổ chính)."""
    global _dang_mo
    if mw.col is None:
        return
    parent = parent or mw
    if ngu_phap.kieu_gm(mw.col, c) is None:
        tooltip(f"Chưa có kiểu note {c.get('gm_kieu_note') or ngu_phap.KIEU_NOTE} (config gm_kieu_note).", parent=parent)
        return
    if _dang_mo is not None and _dang_mo.parentWidget() is not parent:
        _dang_mo.close()  # mở từ cửa sổ khác: hộp mới nằm trên cửa sổ đó
        _dang_mo = None
    if _dang_mo is None:
        _dang_mo = HopLienKet(c, parent)
        qconnect(_dang_mo.destroyed, lambda *_, h=_dang_mo: _da_huy(h))
    _dang_mo.dat_chon(list(chon or []))
    _dang_mo.show()
    _dang_mo.raise_()
    _dang_mo.activateWindow()


def dong():
    if _dang_mo is not None and not sip.isdeleted(_dang_mo):
        _dang_mo.close()


def _da_huy(hop):
    global _dang_mo
    if _dang_mo is hop:
        _dang_mo = None


def _khi_doi(changes, handler):
    """operation_did_execute: sửa ở chỗ khác thì hộp đang mở đọc lại."""
    if _dang_mo is not None and not sip.isdeleted(_dang_mo):
        _dang_mo.khi_doi(changes, handler)


gui_hooks.operation_did_execute.append(_khi_doi)


class HopLienKet(QDialog):
    def __init__(self, c, parent):
        super().__init__(parent)
        du_ba_nut(self)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.c = c
        self.du = None  # DuLieu đang hiện
        self._cho = None  # nid các note vừa chọn, chờ đọc xong
        self.chon_nids = []  # các câu nguồn "Câu đã chọn" (nids từng câu)
        self.ds_cau, self.ds_diem, self.ds_da = [], [], []  # vị trí câu / Diem / Diem từng dòng của 3 bảng
        self.gm_chon = None  # nid note ngữ pháp đang chọn (đang hiện trong bảng)
        # lựa chọn người dùng bấm (nid các câu, nid note ngữ pháp): ô lọc / ô tìm tạm ẩn thì hiện lại vẫn chọn
        self.nho_cau, self.nho_gm = set(), None
        self._diem_cua = {}  # {nid: Diem}
        self._lan = 0  # lần đọc: kết quả đọc cũ hơn thì bỏ
        self.setWindowTitle("Liên kết ngữ pháp")
        self._dung()
        self._hen_doc = QTimer(self)
        self._hen_doc.setSingleShot(True)
        qconnect(self._hen_doc.timeout, self._doc)
        self._hen_loc = QTimer(self)
        self._hen_loc.setSingleShot(True)
        qconnect(self._hen_loc.timeout, lambda: self.du and self._ve_cau(self.nho_cau))
        self.resize(1000, 600)
        restoreGeom(self, _TEN)
        restoreSplitter(self.chia, _TEN)
        self._doc()

    # ---------- giao diện ----------

    def _bang(self, tieu_de, khoa, rong, nhieu):
        bang = QTableWidget(0, len(tieu_de))
        bang.setHorizontalHeaderLabels(tieu_de)
        bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        bang.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        bang.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection if nhieu
                              else QAbstractItemView.SelectionMode.SingleSelection)
        bang.verticalHeader().hide()
        bang.setWordWrap(False)
        cot_keo_duoc(bang, khoa, rong, gian_cot_cuoi=True)
        return bang

    def _nut(self, chu, ham):
        nut = QPushButton(chu)
        nut.setAutoDefault(False)  # Enter trong ô lọc / ô tìm không bấm nút nào
        qconnect(nut.clicked, ham)
        return nut

    def _dung(self):
        # trái: các câu
        self.o_nguon = QComboBox()
        self.o_nguon.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)  # chữ (có số câu) đặt sau
        for ma in (CHON, CHUA, MOI):
            self.o_nguon.addItem("", ma)
        qconnect(self.o_nguon.activated, lambda *_: self.du and self._ve_cau(self.nho_cau))
        self.o_loc = QLineEdit()
        self.o_loc.setPlaceholderText("Lọc câu…")
        self.o_loc.setClearButtonEnabled(True)
        qconnect(self.o_loc.textChanged, lambda *_: self._hen_loc.start(200))
        self.bang_cau = self._bang(["Câu", "Ngữ pháp đã liên kết"], "lien_ket_cau", [260, 180], True)
        qconnect(self.bang_cau.itemSelectionChanged, self._chon_cau)
        qconnect(self.bang_cau.cellDoubleClicked, lambda h, _c: mo_browser(self.du.cau[self.ds_cau[h]].nids))
        self.nhan_cau = QLabel()
        trai = QWidget()
        bo_trai = QVBoxLayout(trai)
        bo_trai.setContentsMargins(0, 0, 0, 0)
        hang = QHBoxLayout()
        hang.addWidget(QLabel("Câu:"))
        hang.addWidget(self.o_nguon)
        hang.addWidget(self.o_loc, 1)
        bo_trai.addLayout(hang)
        bo_trai.addWidget(self.bang_cau, 1)
        bo_trai.addWidget(self.nhan_cau)

        # phải: điểm đã liên kết, tìm điểm, liên kết
        self.nhan_da = QLabel()
        self.bang_da = self._bang(["Điểm ngữ pháp", "Biến thể", "Câu"], "lien_ket_da", [240, 100, 60], True)
        qconnect(self.bang_da.itemSelectionChanged, self._doi_nut)
        qconnect(self.bang_da.cellClicked, self._chon_tu_da)
        qconnect(self.bang_da.cellDoubleClicked, lambda h, _c: mo_browser([self.ds_da[h].nid]))
        self.nut_bo = self._nut("Bỏ liên kết", self._bo)
        self.o_tim = QLineEdit()
        self.o_tim.setPlaceholderText("Tìm điểm ngữ pháp (tên, nghĩa)…")
        self.o_tim.setClearButtonEnabled(True)
        qconnect(self.o_tim.textChanged, lambda *_: self.du and self._ve_diem(self.nho_gm))
        self.bang_diem = self._bang(["Điểm ngữ pháp", "Nghĩa", "Câu"], "lien_ket_diem", [240, 220, 50], False)
        qconnect(self.bang_diem.itemSelectionChanged, self._chon_diem)
        qconnect(self.bang_diem.cellDoubleClicked, lambda h, _c: mo_browser([self.ds_diem[h].nid]))
        self.o_bt = QComboBox()
        self.o_bt.setEditable(True)
        self.o_bt.setMinimumContentsLength(10)
        self.o_bt.lineEdit().setPlaceholderText("(không)")
        self.o_bt.setToolTip("Biến thể của điểm ngữ pháp trong các câu này, vd ちゅう / じゅう; để trống nếu không có."
                             "\nCâu đã liên kết với điểm này: bấm Liên kết để đổi biến thể.")
        self.nut_lk = self._nut("Liên kết", self._lien_ket)
        self.nut_them = self._nut("Thêm điểm ngữ pháp...", self._them_diem)
        self.nut_them.setToolTip("Mở cửa sổ Add: kiểu note ngữ pháp, tên lấy từ ô tìm")
        self.nhan_kq = QLabel()
        self.nhan_kq.setWordWrap(True)
        phai = QWidget()
        bo_phai = QVBoxLayout(phai)
        bo_phai.setContentsMargins(0, 0, 0, 0)
        bo_phai.addWidget(self.nhan_da)
        bo_phai.addWidget(self.bang_da, 2)
        hang = QHBoxLayout()
        hang.addStretch()
        hang.addWidget(self.nut_bo)
        bo_phai.addLayout(hang)
        bo_phai.addWidget(QLabel("<b>Điểm ngữ pháp</b>"))
        bo_phai.addWidget(self.o_tim)
        bo_phai.addWidget(self.bang_diem, 3)
        hang = QHBoxLayout()
        hang.addWidget(QLabel("Biến thể:"))
        hang.addWidget(self.o_bt)
        hang.addWidget(self.nut_lk)
        hang.addStretch()
        hang.addWidget(self.nut_them)
        bo_phai.addLayout(hang)
        bo_phai.addWidget(self.nhan_kq)

        self.chia = QSplitter(Qt.Orientation.Horizontal)
        self.chia.addWidget(trai)
        self.chia.addWidget(phai)
        self.chia.setStretchFactor(0, 1)
        self.chia.setStretchFactor(1, 1)
        self.chia.setChildrenCollapsible(False)
        bo_cuc = QVBoxLayout(self)
        bo_cuc.addWidget(self.chia)
        self._doi_nut()

    # ---------- dữ liệu ----------

    def _doc(self):
        self._lan += 1
        lan, c = self._lan, self.c
        QueryOp(parent=mw, op=lambda col: doc(col, c), success=lambda du: self._nap(lan, du)).run_in_background()

    def dat_chon(self, nids):
        """Các note vừa chọn (Browser / màn ôn): nguồn "Câu đã chọn", chọn sẵn mọi câu đó."""
        self._cho = nids
        if self.du is not None:
            self._nap(self._lan, self.du)

    def khi_doi(self, changes, handler):
        if handler is self or not (changes.note or changes.note_text or changes.notetype or changes.tag):
            return
        self._hen_doc.start(400)

    def _nap(self, lan, du):
        if sip.isdeleted(self) or lan != self._lan:
            return
        self.du = du
        if self._cho is not None:
            cau, gm = self._giai(self._cho)
            self._cho = None
            self.chon_nids = [du.cau[i].nids for i in cau]
            self.nho_cau = {n for i in cau for n in du.cau[i].nids}
            if gm:
                self.nho_gm = gm[0]
                if self.o_tim.text():
                    self.o_tim.blockSignals(True)
                    self.o_tim.clear()
                    self.o_tim.blockSignals(False)
            self.o_nguon.setCurrentIndex(self.o_nguon.findData(CHON if cau else CHUA))
        self._dem_nguon()
        self._ve_cau(self.nho_cau)
        self._ve_diem(self.nho_gm)

    def _giai(self, nids):
        """Note đã chọn -> (vị trí các câu, nid các note ngữ pháp): note ngữ pháp góp các câu của nó."""
        du, cau, gm = self.du, [], []
        cua_diem = {d.nid for d in du.diem}
        for n in nids:
            if n in du.vi_tri:
                cau.append(du.vi_tri[n])
            elif n in cua_diem:
                gm.append(n)
                cau += [i for i, l in sorted(du.lien.items()) if n in l]
        return list(dict.fromkeys(cau)), gm

    def _vi_tri_chon(self):
        """Vị trí các câu nguồn "Câu đã chọn" trong dữ liệu đang hiện (theo note bất kỳ còn của câu)."""
        du, ra = self.du, []
        for nids in self.chon_nids:
            i = next((du.vi_tri[n] for n in nids if n in du.vi_tri), None)
            if i is not None and i not in ra:
                ra.append(i)
        return ra

    def _dem_nguon(self):
        du = self.du
        chua = sum(1 for i in range(len(du.cau)) if i not in du.lien)
        for ma, chu in ((CHON, f"Câu đã chọn ({len(self._vi_tri_chon())})"), (CHUA, f"Câu chưa liên kết ({chua})"),
                        (MOI, f"Mọi câu ({len(du.cau)})")):
            self.o_nguon.setItemText(self.o_nguon.findData(ma), chu)

    def _ten_diem(self, gm, bt):
        d = self._diem_cua.get(gm)
        ten = d.ten if d else str(gm)
        return f"{ten} [{bt}]" if bt else ten

    # ---------- vẽ bảng ----------

    def _ve_cau(self, giu):
        """Bảng câu theo nguồn và ô lọc; chọn lại các câu có note trong `giu`."""
        du = self.du
        self._diem_cua = {d.nid: d for d in du.diem}
        nguon = self.o_nguon.currentData()
        if nguon == CHON:
            ds = self._vi_tri_chon()
        elif nguon == CHUA:
            ds = [i for i in range(len(du.cau)) if i not in du.lien]
        else:
            ds = list(range(len(du.cau)))
        loc = ngu_phap.khoa_tim(self.o_loc.text())
        if loc:
            ds = [i for i in ds if loc in du.khoa_cau[i]]
        self.ds_cau = ds
        bang = self.bang_cau
        bang.blockSignals(True)
        bang.clearSelection()
        bang.setRowCount(len(ds))
        chon = {du.vi_tri[n] for n in giu if n in du.vi_tri}
        hang_chon = []
        for hang, i in enumerate(ds):
            x = du.cau[i]
            o = QTableWidgetItem(x.chu)
            o.setToolTip(x.chu)
            ten = " · ".join(self._ten_diem(gm, bt) for gm, bt in du.lien.get(i, {}).items())
            o2 = QTableWidgetItem(ten)
            o2.setToolTip(ten)
            bang.setItem(hang, 0, o)
            bang.setItem(hang, 1, o2)
            if i in chon:
                hang_chon.append(hang)
        self._chon_hang(bang, hang_chon)
        bang.blockSignals(False)
        self._doi_cau()

    def _chon_hang(self, bang, cac_hang):
        sel = QItemSelection()
        mo_hinh = bang.model()
        for h in cac_hang:
            sel.select(mo_hinh.index(h, 0), mo_hinh.index(h, bang.columnCount() - 1))
        bang.selectionModel().select(sel, QItemSelectionModel.SelectionFlag.ClearAndSelect)
        if cac_hang:
            bang.scrollToItem(bang.item(cac_hang[0], 0))

    def _ve_diem(self, giu):
        """Bảng điểm ngữ pháp theo ô tìm; chọn lại điểm `giu`."""
        du = self.du
        loc = ngu_phap.khoa_tim(self.o_tim.text())
        self.ds_diem = [d for k, d in zip(du.khoa_diem, du.diem) if not loc or loc in k]
        bang = self.bang_diem
        bang.blockSignals(True)
        bang.clearSelection()
        bang.setRowCount(len(self.ds_diem))
        hang_chon = []
        for hang, d in enumerate(self.ds_diem):
            for cot, chu in enumerate((d.ten, d.nghia, str(du.so_cau.get(d.nid, 0)))):
                o = QTableWidgetItem(chu)
                o.setToolTip(chu)
                bang.setItem(hang, cot, o)
            if d.nid == giu:
                hang_chon.append(hang)
        self._chon_hang(bang, hang_chon)
        bang.blockSignals(False)
        self._doi_diem()

    def _cau_dang_chon(self):
        return [self.ds_cau[i.row()] for i in sorted(self.bang_cau.selectionModel().selectedRows(), key=lambda i: i.row())]

    def _nids_dang_chon(self):
        if self.du is None:
            return set()
        return {n for i in self._cau_dang_chon() for n in self.du.cau[i].nids}

    def _chon_cau(self):
        """Người dùng đổi câu đang chọn: nhớ lại để vẽ lại bảng (đọc lại, lọc, đổi nguồn) vẫn chọn các câu đó."""
        self.nho_cau = self._nids_dang_chon()
        self._doi_cau()

    def _chon_diem(self):
        hang = self.bang_diem.selectionModel().selectedRows()
        self.nho_gm = self.ds_diem[hang[0].row()].nid if hang else None
        self._doi_diem()

    def _doi_cau(self):
        """Đổi câu đang chọn: bảng đã liên kết, biến thể mặc định, nút."""
        du, cac = self.du, self._cau_dang_chon()
        if du is None:
            return
        gop = {}  # nid note ngữ pháp -> [số câu, các biến thể]
        for i in cac:
            for gm, bt in du.lien.get(i, {}).items():
                g = gop.setdefault(gm, [0, []])
                g[0] += 1
                if bt and bt not in g[1]:
                    g[1].append(bt)
        self.ds_da = [d for d in du.diem if d.nid in gop]
        bang = self.bang_da
        bang.blockSignals(True)
        bang.setRowCount(len(self.ds_da))
        for hang, d in enumerate(self.ds_da):
            so, bts = gop[d.nid]
            for cot, chu in enumerate((d.ten, " / ".join(bts), f"{so}/{len(cac)}")):
                o = QTableWidgetItem(chu)
                o.setToolTip(chu)
                bang.setItem(hang, cot, o)
        bang.clearSelection()
        bang.blockSignals(False)
        self.nhan_da.setText(f"<b>Đã liên kết</b> với {len(cac)} câu đang chọn:" if cac
                             else "<b>Đã liên kết</b>: chọn câu bên trái để xem.")
        self.nhan_cau.setText(f"{len(self.ds_cau)} câu, đang chọn {len(cac)}. Nháy đúp: xem trong Browser.")
        if self.gm_chon is not None:  # các câu đang chọn cùng một biến thể với điểm này: điền sẵn
            bts = {du.lien[i][self.gm_chon] for i in cac if self.gm_chon in du.lien.get(i, {})}
            if len(bts) == 1:
                self.o_bt.setCurrentText(next(iter(bts)))
        self._doi_nut()

    def _doi_diem(self):
        """Đổi điểm ngữ pháp đang chọn: gợi ý biến thể, nút."""
        hang = self.bang_diem.selectionModel().selectedRows()
        d = self.ds_diem[hang[0].row()] if hang else None
        moi = d.nid if d else None
        if moi != self.gm_chon or not self.o_bt.count():
            self.gm_chon = moi
            self.o_bt.clear()
            self.o_bt.addItem("")
            for b in d.bt if d else []:
                self.o_bt.addItem(b)
            du, cac = self.du, self._cau_dang_chon()
            bts = {du.lien[i][moi] for i in cac if moi in du.lien.get(i, {})} if du and moi else set()
            self.o_bt.setCurrentText(next(iter(bts)) if len(bts) == 1 else "")
        self._doi_nut()

    def _doi_nut(self):
        so = len(self.bang_cau.selectionModel().selectedRows())
        self.nut_lk.setText(f"Liên kết {so} câu" if so else "Liên kết")
        self.nut_lk.setEnabled(bool(so) and self.gm_chon is not None)
        self.nut_bo.setEnabled(bool(so) and bool(self.bang_da.selectionModel().selectedRows()))

    def _chon_tu_da(self, hang, _cot):
        """Bấm một điểm trong bảng đã liên kết: chọn điểm đó ở bảng dưới (để đổi biến thể)."""
        self.nho_gm = nid = self.ds_da[hang].nid
        if not any(d.nid == nid for d in self.ds_diem):
            self.o_tim.blockSignals(True)
            self.o_tim.clear()
            self.o_tim.blockSignals(False)
        self._ve_diem(nid)

    # ---------- ghi ----------

    def _lien_ket(self):
        cac, gm = self._cau_dang_chon(), self.gm_chon
        if cac and gm is not None:
            self._ghi([(gm, [self.du.cau[i].nids for i in cac], [], self.o_bt.currentText().strip())])

    def _bo(self):
        cac = self._cau_dang_chon()
        hang = sorted(i.row() for i in self.bang_da.selectionModel().selectedRows())
        if cac and hang:
            bo = [self.du.cau[i].nids for i in cac]
            self._ghi([(self.ds_da[h].nid, [], bo, "") for h in hang])

    def _ghi(self, viec):
        c = self.c
        CollectionOp(parent=self, op=lambda col: ngu_phap.sua(col, c, viec)).success(self._xong).run_in_background(
            initiator=self)

    def _xong(self, kq):
        phan = [f"{chu} {so} câu" for chu, so in (("liên kết", kq.them), ("đổi biến thể", kq.doi), ("bỏ liên kết", kq.bo))
                if so]
        chu = ("Đã " + ", ".join(phan) if phan else "Không đổi gì") + "."
        if kq.so_diem:
            chu += " Hoàn tác: Edit > Undo."
        if sip.isdeleted(self):
            tooltip(chu)
            return
        self.nhan_kq.setText(chu)
        self._doc()

    def _them_diem(self):
        """Cửa sổ Add với kiểu note ngữ pháp, tên (trường từ) lấy từ ô tìm. Cửa sổ Add đang có chữ thì không điền đè."""
        col = mw.col
        kieu = ngu_phap.kieu_gm(col, self.c) if col else None
        if kieu is None:
            return
        note = col.new_note(kieu)
        truong = self.c.get("truong_tu") or "Japan"
        if self.o_tim.text().strip() and truong in note:
            note[truong] = self.o_tim.text().strip()
        add = aqt.dialogs.open("AddCards", mw)
        dang = getattr(getattr(add, "editor", None), "note", None)
        if dang is not None and any(f.strip() for f in dang.fields):
            tooltip(f"Cửa sổ Add đang có chữ: chọn kiểu note {kieu['name']} rồi nhập.", parent=add)
            return
        add.set_note(note)

    def done(self, r):
        for bang, khoa in ((self.bang_cau, "lien_ket_cau"), (self.bang_da, "lien_ket_da"),
                           (self.bang_diem, "lien_ket_diem")):
            luu_cot(bang, khoa)
        saveGeom(self, _TEN)
        saveSplitter(self.chia, _TEN)
        super().done(r)
