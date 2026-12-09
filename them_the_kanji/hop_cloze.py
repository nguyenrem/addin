"""Cửa sổ "Thẻ Cloze âm Kun": mỗi chữ kanji một dòng. Xem các thẻ con (mỗi âm Kun có "." / "-" một thẻ: 与[...]える ⇒
与[あた]える) rồi bấm Ghi: thêm note kiểu Japanese_KJ-Kun (Cloze) cho chữ chưa có, cập nhật note đã có. Chỉ ghi khi bấm
Ghi. Lõi: kun_cloze.py.

Trái: bảng ✓ | Chữ | Thẻ con | Số thẻ | Trạng thái.
Phải: chữ đang chọn: từng thẻ con (mặt trước ⇒ mặt sau, âm gốc), âm On / Kun, việc Ghi sẽ làm.
Phím trong bảng: Space tích / bỏ tích các dòng đang chọn.
"""

import html

import aqt
from aqt import gui_hooks, mw
from aqt.operations import CollectionOp, QueryOp
from aqt.qt import (
    QAbstractItemView,
    QColor,
    QComboBox,
    QDialog,
    QEvent,
    QFont,
    QFontMetrics,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    Qt,
    qconnect,
)
from aqt.utils import restoreGeom, restoreSplitter, saveGeom, saveSplitter, tooltip

from . import kun_cloze, them
from .hop_thoai import _MAU_CHO, _MAU_LOI, _MAU_MOI, _MAU_NHAT, _PHIM_PHU, _CanGiua, am_html

_TEN = "them_the_kanji_kun"  # khoá lưu cỡ cửa sổ, vị trí thanh chia
_COT_CHON, _COT_CHU, _COT_THE, _COT_SO, _COT_TT = range(5)
_CAN_LAM = ("them", "sua")  # trạng thái được tích sẵn

# ô "Hiện": (khoá, nhãn, chú thích); None = vạch ngăn
_LOC = (
    ("can", "Cần làm", "Chữ chưa có note Cloze âm Kun, hoặc note đã có cần cập nhật"),
    ("tat_ca", "Mọi chữ", "Mọi chữ kanji có note JP_KJ / VN_KJ hoặc note Cloze âm Kun"),
    None,
    ("them", "＋ Thêm note", "Chưa có note Cloze âm Kun: Ghi thêm note, mỗi thẻ con một âm Kun"),
    ("sua", "Sẽ cập nhật",
     "Note đã có khác nội dung mới (âm Kun / On, nghĩa đổi, thêm thẻ con): Ghi cập nhật, giữ trường Note_ và lịch ôn "
     "của thẻ con đã có"),
    ("dung", "✓ Đã đúng", "Note đã có đúng nội dung mới"),
    ("khong", "Không có thẻ con", "Chữ không có âm Kun nào hợp ô Lấy: không tạo note"),
    None,
    ("tich", "Đang tích", "Các dòng sẽ ghi khi bấm Ghi"),
)
# ô "Lấy" (kun_cloze.LAY)
_LAY = (
    ("dau", "Thẻ con: âm Kun có . / -",
     "Mỗi âm Kun có okurigana (あた.える) hoặc tiền / hậu tố (-が.き, なま-) một thẻ con: 与[...]える ⇒ 与[あた]える"),
    ("tat_ca", "Thẻ con: mọi âm Kun", "Thêm cả âm Kun không có . / - (ひと ⇒ 人[...])"),
)

_HOP = None


def mo(cau_hinh, luu_cau_hinh):
    """Mở cửa sổ (chỉ một cửa sổ mỗi lúc). cau_hinh(): config hiện tại; luu_cau_hinh(**khoá): ghi config."""
    global _HOP
    if _HOP is not None:
        _HOP.show()
        _HOP.raise_()
        _HOP.activateWindow()
        return
    _HOP = HopThoaiKun(mw, cau_hinh, luu_cau_hinh)
    _HOP.show()


def dong():
    """Đóng ngay (khi đóng hồ sơ)."""
    if _HOP is not None:
        _HOP.reject()


class HopThoaiKun(QDialog):
    def __init__(self, parent, cau_hinh, luu_cau_hinh):
        super().__init__(parent)
        self.cau_hinh, self.luu_cau_hinh = cau_hinh, luu_cau_hinh
        self.cfg = cau_hinh()
        self.lay = self.cfg.get("kun_lay") if self.cfg.get("kun_lay") in kun_cloze.LAY else "dau"
        self.kieu, self.dong, self.so_trung = None, [], 0
        self.dang_doc = self.dang_ghi = self.da_dong = False
        self.so_hien = 0
        self.setWindowTitle("Thẻ Cloze âm Kun — Japanese_KJ-Kun")
        self._dung_giao_dien()
        self.resize(1100, 680)
        self.chia.setSizes([700, 400])
        restoreGeom(self, _TEN)
        restoreSplitter(self.chia, _TEN)
        gui_hooks.operation_did_execute.append(self._khi_op)
        self._doc()

    # ---------- giao diện ----------

    def _dung_giao_dien(self):
        self.o_loc = QComboBox()
        for x in _LOC:
            if x is None:
                self.o_loc.insertSeparator(self.o_loc.count())
                continue
            self.o_loc.addItem(x[1], x[0])
            self.o_loc.setItemData(self.o_loc.count() - 1, x[2], Qt.ItemDataRole.ToolTipRole)
        self.o_loc.setToolTip("Lọc các dòng của bảng; số trong ngoặc: số chữ")
        self.o_loc.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.o_tim = QLineEdit()
        self.o_tim.setPlaceholderText("Tìm chữ / âm")
        self.o_tim.setClearButtonEnabled(True)
        self.o_tim.setToolTip("Chỉ hiện dòng có chữ hoặc âm Kun chứa chuỗi này")
        self.o_lay = QComboBox()
        for khoa, nhan, goi_y in _LAY:
            self.o_lay.addItem(nhan, khoa)
            self.o_lay.setItemData(self.o_lay.count() - 1, goi_y, Qt.ItemDataRole.ToolTipRole)
        self.o_lay.setCurrentIndex([x[0] for x in _LAY].index(self.lay))
        self.o_lay.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.o_lay.setToolTip("Âm Kun nào thành thẻ con (tự lưu)")
        self.o_bo = QComboBox()
        self.o_bo.setEditable(True)
        self.o_bo.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.o_bo.setMinimumContentsLength(16)
        self.o_bo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        self.o_bo.setToolTip("Bộ cho note mới (chưa có thì Ghi tạo; note đã có giữ bộ cũ). Gõ tên mới hoặc chọn")
        self.nut_quet = QPushButton("↻ Quét lại")
        self.nut_quet.setToolTip("Đọc lại note JP_KJ / VN_KJ và note Cloze âm Kun")
        tren = QHBoxLayout()
        tren.addWidget(QLabel("Hiện"))
        tren.addWidget(self.o_loc)
        tren.addWidget(self.o_tim, 1)
        tren.addWidget(self.o_lay)
        tren.addWidget(QLabel("Bộ"))
        tren.addWidget(self.o_bo)
        tren.addWidget(self.nut_quet)

        self.thong_tin = QLabel()
        self.thong_tin.setWordWrap(True)

        self.bang = QTableWidget(0, 5)
        tieu_de = (
            ("✓", "Bấm: tích / bỏ tích mọi dòng đang hiện. Space: tích / bỏ tích các dòng đang chọn"),
            ("Chữ", "Chữ kanji: từ trường Japan của note JP_KJ / VN_KJ và trường Kanji của note Cloze đã có"),
            ("Thẻ con", "Mặt sau từng thẻ con: chữ[âm]okurigana; 〜 = tiền / hậu tố. Mặt trước: phần [ ] thành [...]"),
            ("Số thẻ", "Số thẻ con; ＋n: thẻ con mới của note đã có; −n: thẻ con cũ thành thẻ rỗng"),
            ("Trạng thái", "Việc Ghi sẽ làm với chữ này"),
        )
        for cot, (chu, goi_y) in enumerate(tieu_de):
            o = QTableWidgetItem(chu)
            o.setToolTip(goi_y)
            self.bang.setHorizontalHeaderItem(cot, o)
        self.bang.setItemDelegateForColumn(_COT_CHON, _CanGiua(self.bang))
        self.bang.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.bang.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bang.setWordWrap(False)
        self.bang.verticalHeader().hide()
        self.bang.horizontalHeader().setStretchLastSection(True)
        self.bang.horizontalHeader().setSectionsClickable(True)
        for cot, rong in enumerate((34, 52, 330, 70)):
            self.bang.setColumnWidth(cot, rong)
        self.font_chu = QFont(self.bang.font())
        self.font_chu.setPointSize(max(14, self.font_chu.pointSize() + 5))
        self.bang.verticalHeader().setDefaultSectionSize(QFontMetrics(self.font_chu).height() + 8)
        self.bang.installEventFilter(self)

        # khung phải: chữ đang chọn
        self.p_chu = QLabel()
        self.p_chu.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.p_chu.setTextFormat(Qt.TextFormat.RichText)
        self.p_the = QLabel()
        self.p_the.setWordWrap(True)
        self.p_the.setTextFormat(Qt.TextFormat.RichText)
        self.p_the.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.p_the.setToolTip("Từng thẻ con: số cN · mặt trước ⇒ mặt sau · âm gốc (KANJIDIC2 / note)")
        self.p_am = QLabel()
        self.p_am.setWordWrap(True)
        self.p_am.setTextFormat(Qt.TextFormat.RichText)
        self.p_am.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.p_am.setToolTip("Âm On / Kun mặt sau sẽ hiện; okurigana (sau \".\") chữ nhạt")
        self.p_thong_tin = QLabel()
        self.p_thong_tin.setWordWrap(True)
        self.p_thong_tin.setTextFormat(Qt.TextFormat.RichText)
        self.p_thong_tin.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        khung = QWidget()
        p = QVBoxLayout(khung)
        p.addWidget(self.p_chu)
        p.addWidget(self.p_the)
        p.addWidget(self.p_am)
        p.addWidget(self.p_thong_tin)
        p.addStretch()
        self.p_vung = QScrollArea()
        self.p_vung.setWidgetResizable(True)
        self.p_vung.setWidget(khung)
        self.chia = QSplitter(Qt.Orientation.Horizontal)
        self.chia.addWidget(self.bang)
        self.chia.addWidget(self.p_vung)
        self.chia.setStretchFactor(0, 2)
        self.chia.setStretchFactor(1, 1)

        self.trang_thai = QLabel()
        self.trang_thai.setWordWrap(True)
        self.nut_browser = QPushButton("Mở trong Browser")
        self.nut_browser.setToolTip("Mở note Cloze âm Kun của các dòng đang chọn trong Browser")
        self.nut_ghi = QPushButton("Ghi")
        self.nut_ghi.setToolTip(
            "Ghi các dòng đã tích: thêm note Cloze âm Kun (chưa có kiểu note thì tạo), cập nhật note đã có (giữ Note_, "
            "giữ lịch ôn thẻ con đã có). Một bước hoàn tác: Edit > Undo"
        )
        nut_dong = QPushButton("Đóng")
        duoi = QHBoxLayout()
        duoi.addWidget(self.trang_thai, 1)
        for nut in (self.nut_browser, self.nut_ghi, nut_dong):
            nut.setAutoDefault(False)
            duoi.addWidget(nut)

        bo_cuc = QVBoxLayout(self)
        bo_cuc.addLayout(tren)
        bo_cuc.addWidget(self.thong_tin)
        bo_cuc.addWidget(self.chia, 1)
        bo_cuc.addLayout(duoi)

        qconnect(self.o_loc.currentIndexChanged, lambda _i: self._loc())
        qconnect(self.o_tim.textChanged, lambda _t: self._loc())
        qconnect(self.o_lay.currentIndexChanged, self._doi_lay)
        qconnect(self.nut_quet.clicked, lambda: self._doc())
        qconnect(self.bang.currentCellChanged, lambda *_a: self._hien_chi_tiet())
        qconnect(self.bang.itemChanged, self._doi_o)
        qconnect(self.bang.horizontalHeader().sectionClicked, self._bam_tieu_de)
        qconnect(self.nut_browser.clicked, self._mo_browser)
        qconnect(self.nut_ghi.clicked, self._ghi)
        qconnect(nut_dong.clicked, self.reject)

    def _nap_bo(self):
        """Ô Bộ: các bộ thường (không phải bộ lọc), chọn sẵn bộ trong config."""
        ten = (self.cfg.get("kun_bo") or kun_cloze.BO_MAC_DINH).strip()
        cac = sorted(d.name for d in mw.col.decks.all_names_and_ids(include_filtered=False))
        self.o_bo.blockSignals(True)
        self.o_bo.clear()
        self.o_bo.addItems(cac)
        self.o_bo.setCurrentText(ten)
        self.o_bo.blockSignals(False)

    # ---------- đọc ----------

    def _ban(self, ban):
        for o in (self.nut_ghi, self.nut_quet, self.o_lay, self.o_bo):
            o.setEnabled(not ban)
        if not ban:
            self._cap_nhat_nut()

    def _doc(self, bao=None):
        if self.dang_doc or self.dang_ghi or mw.col is None:
            return
        self.dang_doc = True
        self._ban(True)
        self.trang_thai.setText("Đang đọc note")
        self.cfg = self.cau_hinh()
        self._nap_bo()
        cfg, lay = dict(self.cfg), self.lay

        def xong(kq):
            self.dang_doc = False
            if self.da_dong:
                self.deleteLater()
                return
            self._nap(kq)
            self._ban(False)
            self.trang_thai.setText(bao or "Xem thẻ con ở khung bên phải, tích dòng cần ghi rồi bấm Ghi.")

        def loi(e):
            self.dang_doc = False
            if self.da_dong:
                self.deleteLater()
                return
            self._ban(False)
            self.trang_thai.setText(f"Lỗi đọc: {e}")

        QueryOp(parent=self, op=lambda col: kun_cloze.doc(col, cfg, lay), success=xong).failure(loi) \
            .run_in_background()

    def _nap(self, kq):
        i = self.bang.currentRow()
        dang_xem = self.dong[i].k if 0 <= i < len(self.dong) else None
        self.kieu, self.dong, self.so_trung = kq
        b = self.bang
        b.blockSignals(True)
        b.setUpdatesEnabled(False)
        b.clearContents()
        b.setRowCount(len(self.dong))
        for i in range(len(self.dong)):
            self._ve_hang(i)
        b.setUpdatesEnabled(True)
        b.blockSignals(False)
        self._cap_nhat_dem()
        self._loc(chon=dang_xem)

    # ---------- bảng ----------

    def _o(self, i, cot, chu, goi_y="", mau=None, font=None):
        o = self.bang.item(i, cot)
        if o is None:
            o = QTableWidgetItem()
            o.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self.bang.setItem(i, cot, o)
        o.setText(chu)
        o.setToolTip(goi_y)
        o.setData(Qt.ItemDataRole.ForegroundRole, None if mau is None else QColor(mau))
        o.setData(Qt.ItemDataRole.FontRole, font)

    def _chu_tt(self, d):
        if d.tt == "them":
            return f"＋ Thêm note · {len(d.muc)} thẻ", _MAU_MOI
        if d.tt == "sua":
            phan = ["Sẽ cập nhật " + ", ".join(d.doi)]
            if d.moi:
                phan.append(f"＋{len(d.moi)} thẻ")
            if d.rong:
                phan.append(f"−{len(d.rong)} thẻ rỗng")
            return " · ".join(phan), _MAU_CHO
        if d.tt == "dung":
            return "✓ Đã đúng", _MAU_NHAT
        if d.nid:
            return "Không có thẻ con: giữ note đã có", _MAU_NHAT
        return ("Không có âm Kun" if not d.kun else "Không có âm Kun có . / -"), _MAU_NHAT

    def _ve_hang(self, i):
        d = self.dong[i]
        o = QTableWidgetItem()
        o.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsUserCheckable)
        o.setCheckState(Qt.CheckState.Checked if d.tt in _CAN_LAM else Qt.CheckState.Unchecked)
        if d.tt not in _CAN_LAM:
            o.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        self.bang.setItem(i, _COT_CHON, o)
        self._o(i, _COT_CHU, d.k, f"{d.k} U+{ord(d.k):04X} · {d.so_kj} note JP_KJ / VN_KJ", font=self.font_chu)
        the = "  ".join(kun_cloze.mat_sau(d.k, m) for m in d.muc)
        goi_y = "\n".join(f"c{so}  {kun_cloze.mat_truoc(d.k, m)}  ⇒  {kun_cloze.mat_sau(d.k, m)}   ({'、'.join(m.am)})"
                          for m, so in zip(d.muc, d.so))
        self._o(i, _COT_THE, the or "–", goi_y or f"Kun: {d.kun or '–'}", None if the else _MAU_NHAT)
        so = str(len(d.muc)) if d.muc else "–"
        if d.tt == "sua" and d.moi:
            so += f" ＋{len(d.moi)}"
        if d.tt == "sua" and d.rong:
            so += f" −{len(d.rong)}"
        self._o(i, _COT_SO, so, self.bang.horizontalHeaderItem(_COT_SO).toolTip())
        chu, mau = self._chu_tt(d)
        self._o(i, _COT_TT, chu, chu, mau)

    def _tich(self, i):
        o = self.bang.item(i, _COT_CHON)
        return o is not None and o.checkState() == Qt.CheckState.Checked

    def _dat_loc(self, i, khoa, tim):
        d = self.dong[i]
        if khoa == "can":
            ok = d.tt in _CAN_LAM
        elif khoa == "tat_ca":
            ok = True
        elif khoa == "tich":
            ok = self._tich(i)
        else:
            ok = d.tt == khoa
        if ok and tim:
            ok = tim in d.k or tim in d.kun or any(tim in kun_cloze.mat_sau(d.k, m) for m in d.muc)
        return ok

    def _loc(self, chon=None):
        """Ẩn / hiện dòng theo ô Hiện và ô Tìm. chon: chữ muốn chọn sau khi lọc (mặc định giữ dòng đang chọn)."""
        khoa, tim = self.o_loc.currentData(), self.o_tim.text().strip()
        b = self.bang
        dang = b.currentRow()
        b.setUpdatesEnabled(False)
        self.so_hien = 0
        for i in range(len(self.dong)):
            ok = self._dat_loc(i, khoa, tim)
            b.setRowHidden(i, not ok)
            self.so_hien += ok
        b.setUpdatesEnabled(True)
        if chon is not None:
            dang = next((i for i, d in enumerate(self.dong) if d.k == chon), dang)
        if not (0 <= dang < len(self.dong)) or b.isRowHidden(dang):
            dang = next((i for i in range(len(self.dong)) if not b.isRowHidden(i)), -1)
        if dang >= 0:
            b.setCurrentCell(dang, _COT_CHU)
            b.scrollToItem(b.item(dang, _COT_CHU), QAbstractItemView.ScrollHint.EnsureVisible)
        else:
            b.clearSelection()
        self._hien_chi_tiet()
        self._cap_nhat_thong_tin()

    def _cap_nhat_dem(self):
        dem = dict.fromkeys([x[0] for x in _LOC if x], 0)
        dem["tat_ca"] = len(self.dong)
        for i, d in enumerate(self.dong):
            dem["can"] += d.tt in _CAN_LAM
            dem[d.tt] += 1
            dem["tich"] += self._tich(i)
        nhan = {x[0]: x[1] for x in _LOC if x}
        for idx in range(self.o_loc.count()):
            khoa = self.o_loc.itemData(idx)
            if khoa:
                self.o_loc.setItemText(idx, f"{nhan[khoa]} ({dem[khoa]})")
        self._cap_nhat_nut()

    def _cap_nhat_thong_tin(self):
        co_the = [d for d in self.dong if d.muc]
        phan = [f"{len(self.dong)} chữ kanji",
                f"{len(co_the)} chữ có thẻ con ({sum(len(d.muc) for d in co_the)} thẻ)"]
        k = self.kieu
        if k is not None:
            if k.loi:
                phan.append(f"<span style='color:{_MAU_LOI}'>{html.escape(k.ten)}: {html.escape(k.loi)}: không ghi "
                            "được</span>")
            elif k.mid:
                phan.append(f"{html.escape(k.ten)}: {k.so_note} note")
            else:
                phan.append(f"<span style='color:{_MAU_CHO}'>chưa có kiểu note {html.escape(k.ten)}: Ghi sẽ tạo</span>")
            if self.so_trung:
                phan.append(f"<span style='color:{_MAU_CHO}'>{self.so_trung} note trùng chữ: bỏ qua</span>")
        phan.append(f"đang hiện {self.so_hien}")
        self.thong_tin.setText(" · ".join(phan))

    def _cap_nhat_nut(self):
        chon = [d for i, d in enumerate(self.dong) if self._tich(i)]
        the = sum(len(d.muc) if d.tt == "them" else len(d.moi) for d in chon)
        self.nut_ghi.setText(f"Ghi {len(chon)} chữ" + (f" → ＋{the} thẻ" if the else ""))
        self.nut_ghi.setEnabled(bool(chon) and not (self.dang_doc or self.dang_ghi)
                                and not (self.kieu is not None and self.kieu.loi))

    def _doi_o(self, o):
        if o.column() == _COT_CHON:
            self._cap_nhat_dem()

    def _dat_tich_nhieu(self, hang, tich):
        self.bang.blockSignals(True)
        for i in hang:
            o = self.bang.item(i, _COT_CHON)
            if o.flags() & Qt.ItemFlag.ItemIsUserCheckable:
                o.setCheckState(Qt.CheckState.Checked if tich else Qt.CheckState.Unchecked)
        self.bang.blockSignals(False)
        self.bang.viewport().update()
        self._cap_nhat_dem()

    def _co_the_tich(self, hang):
        return [i for i in hang if self.bang.item(i, _COT_CHON).flags() & Qt.ItemFlag.ItemIsUserCheckable]

    def _bam_tieu_de(self, cot):
        if cot != _COT_CHON:
            return
        hang = self._co_the_tich([i for i in range(len(self.dong)) if not self.bang.isRowHidden(i)])
        self._dat_tich_nhieu(hang, not all(self._tich(i) for i in hang))

    def _hang_chon(self):
        b = self.bang
        return sorted({ix.row() for ix in b.selectionModel().selectedRows() if not b.isRowHidden(ix.row())})

    def eventFilter(self, doi_tuong, su_kien):
        if (doi_tuong is self.bang and su_kien.type() == QEvent.Type.KeyPress and not su_kien.modifiers() & _PHIM_PHU
                and su_kien.key() == Qt.Key.Key_Space.value):
            hang = self._co_the_tich(self._hang_chon())
            self._dat_tich_nhieu(hang, not all(self._tich(i) for i in hang))
            return True
        return super().eventFilter(doi_tuong, su_kien)

    def _doi_lay(self, idx):
        self.lay = self.o_lay.itemData(idx)
        self.cfg["kun_lay"] = self.lay
        self.luu_cau_hinh(kun_lay=self.lay)
        self._doc()

    # ---------- khung phải ----------

    def _hien_chi_tiet(self):
        i = self.bang.currentRow()
        if not 0 <= i < len(self.dong) or self.bang.isRowHidden(i):
            for o in (self.p_chu, self.p_the, self.p_am, self.p_thong_tin):
                o.setText("")
            return
        d = self.dong[i]
        self.p_chu.setText(f"<span style='font-size:56px'>{html.escape(d.k)}</span>")
        if d.muc:
            dong = []
            for m, so in zip(d.muc, d.so):
                moi = f" <span style='color:{_MAU_MOI}'>＋ mới</span>" if d.nid and so in d.moi else ""
                truoc = html.escape(kun_cloze.mat_truoc(d.k, m)).replace(
                    "[…]", f"<span style='color:{_MAU_MOI}'>[…]</span>")
                sau = html.escape(kun_cloze.mat_sau(d.k, m)).replace(
                    f"[{html.escape(kun_cloze.dap_an(m))}]",
                    f"<b style='color:{_MAU_MOI}'>[{html.escape(kun_cloze.dap_an(m))}]</b>")
                dong.append(
                    f"<tr><td style='color:{_MAU_NHAT}'>c{so}&nbsp;</td>"
                    f"<td style='font-size:20px'>{truoc}</td><td>&nbsp;⇒&nbsp;</td>"
                    f"<td style='font-size:20px'>{sau}</td>"
                    f"<td style='color:{_MAU_NHAT}'>&nbsp;{html.escape('、'.join(m.am))}{moi}</td></tr>")
            self.p_the.setText(f"<b>Thẻ con</b> ({len(d.muc)})<table cellspacing='0' cellpadding='2'>"
                               + "".join(dong) + "</table>")
        else:
            self.p_the.setText(f"<b>Thẻ con</b>: <span style='color:{_MAU_NHAT}'>không có</span>")
        nguon = {"note": "theo note JP_KJ / VN_KJ", "KANJIDIC2": "KANJIDIC2 (note chưa có âm Kun)"}.get(d.nguon, "")
        self.p_am.setText(f"<b>On</b>&nbsp; {am_html(d.on) or '–'}<br><b>Kun</b>&nbsp; {am_html(d.kun) or '–'}"
                          + f"<br><b>Bộ</b>&nbsp; {html.escape(them.chu_thuan(d.bo)) or '–'}"
                          + (f"<br><span style='color:{_MAU_NHAT}'>{nguon}</span>" if nguon else "")
                          + (f"<br><b>Nghĩa</b>&nbsp; {html.escape(them.chu_thuan(d.nghia))}" if d.nghia else ""))
        chu, mau = self._chu_tt(d)
        dong = [f"<span style='color:{mau}'>{html.escape(chu)}</span>"]
        if d.tt == "sua" and d.rong:
            dong.append(f"<span style='color:{_MAU_CHO}'>thẻ c{', c'.join(map(str, d.rong))} không còn âm: thành thẻ "
                        "rỗng (Tools > Empty Cards để xoá)</span>")
        if d.nid:
            dong.append(f"<span style='color:{_MAU_NHAT}'>note {d.nid}</span>")
        self.p_thong_tin.setText("<br>".join(dong))

    # ---------- ghi ----------

    def _mo_browser(self):
        nids = [self.dong[i].nid for i in self._hang_chon() if self.dong[i].nid]
        if not nids:
            tooltip("Dòng đang chọn chưa có note Cloze âm Kun.", parent=self)
            return
        browser = aqt.dialogs.open("Browser", mw)
        browser.search_for("nid:" + ",".join(str(n) for n in nids))

    def _ghi(self):
        if self.dang_ghi or self.dang_doc or mw.col is None:
            return
        cac_chu = [d.k for i, d in enumerate(self.dong) if self._tich(i)]
        if not cac_chu:
            tooltip("Chưa tích dòng nào.", parent=self)
            return
        ten_bo = self.o_bo.currentText().strip() or kun_cloze.BO_MAC_DINH
        if ten_bo != self.cfg.get("kun_bo"):
            self.cfg["kun_bo"] = ten_bo
            self.luu_cau_hinh(kun_bo=ten_bo)
        self.dang_ghi = True
        self._ban(True)
        self.trang_thai.setText(f"Đang ghi {len(cac_chu)} chữ")
        cfg, lay = dict(self.cfg), self.lay
        kq = {}

        def op(col):
            kq["r"] = kun_cloze.ghi(col, cfg, cac_chu, lay, ten_bo)
            return kq["r"].changes

        def xong(_changes):
            self.dang_ghi = False
            r = kq["r"]
            phan = []
            if r.tao_kieu:
                phan.append(f"tạo kiểu note {self.kieu.ten if self.kieu else kun_cloze.TEN_KIEU}")
            if r.so_them:
                phan.append(f"thêm {r.so_them} note ({r.the_them} thẻ) vào bộ {ten_bo}")
            if r.so_sua:
                phan.append(f"cập nhật {r.so_sua} note" + (f" (＋{r.the_moi} thẻ)" if r.the_moi else ""))
            bao = "✓ Đã ghi: " + (", ".join(phan) or "không có gì đổi") + "."
            if r.the_rong:
                bao += f" {r.the_rong} thẻ rỗng: Tools > Empty Cards để xoá."
            if r.loi:
                bao += " ⚠ " + "; ".join(r.loi) + "."
            if phan:
                bao += " Hoàn tác: Edit > Undo."
            if self.da_dong:
                tooltip(bao, parent=mw)
                self.deleteLater()
                return
            self._ban(False)
            self._doc(bao)

        def loi(e):
            self.dang_ghi = False
            if self.da_dong:
                self.deleteLater()
                return
            self._ban(False)
            self.trang_thai.setText(f"Lỗi ghi: {e}")

        CollectionOp(parent=self, op=op).success(xong).failure(loi).run_in_background(initiator=self)

    def _khi_op(self, changes, handler):
        """Note đổi từ nơi khác (Browser, sync…) khi cửa sổ đang mở: nhắc quét lại."""
        if self.da_dong or handler is self or self.dang_doc or self.dang_ghi:
            return
        if changes.note_text or changes.notetype:
            self.trang_thai.setText("Collection vừa đổi ở nơi khác: bấm ↻ Quét lại để cập nhật bảng.")

    # ---------- đóng ----------

    def done(self, r):
        global _HOP
        if not self.da_dong:
            self.da_dong = True
            saveGeom(self, _TEN)
            saveSplitter(self.chia, _TEN)
            gui_hooks.operation_did_execute.remove(self._khi_op)
            if _HOP is self:
                _HOP = None
        super().done(r)
        if not (self.dang_doc or self.dang_ghi):
            self.deleteLater()
