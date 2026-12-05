"""Tab "Đã ôn hôm nay": lọc thẻ đã ôn hôm nay, tạo bộ thẻ lọc, xuất ra nhiều file
.txt theo điểm = (số lần bấm Again + số lần bấm Hard hôm nay) / 2, mỗi khoảng điểm một file."""

import html
import os
import time
from typing import NamedTuple

import aqt
from anki.collection import NoteIdsLimit
from anki.decks import DeckId
from anki.errors import SearchError
from anki.utils import ids2str
from aqt import mw
from aqt.operations import QueryOp
from aqt.operations.scheduling import add_or_update_filtered_deck
from aqt.qt import (
    QAbstractItemView,
    QCheckBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QRegularExpression,
    QRegularExpressionValidator,
    QLabel,
    QLineEdit,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    Qt,
    qconnect,
)
from aqt.utils import showWarning, tooltip

from .hop_thoai_chung import chu_thuan, mo_browser

# (khoá config, chữ hiện, mặc định) — giống hộp Export của Anki
TUY_CHON_XUAT = [
    ("html", "Include HTML and media references", True),
    ("tags", "Include tags", True),
    ("deck", "Include deck name", False),
    ("notetype", "Include note type name", False),
    ("guid", "Include unique identifier", False),
]
_DO = Qt.GlobalColor.red
_COT_DIEM, _COT_FILE = 4, 5
# Khoảng gợi ý: điểm càng cao = hôm nay vấp càng nhiều = chưa thuộc = cần lặp nhiều hơn.
# Tên file = mức lặp (0 ít nhất, 3 nhiều nhất).
# [từ, đến, tên file, ý nghĩa]
KHOANG_GOI_Y = [
    [0, 0.5, "0.txt", "Không vấp hoặc vấp 1 lần: gần thuộc"],
    [1, 1.5, "1.txt", "Vấp 2–3 lần"],
    [2, 3.5, "2.txt", "Vấp 4–7 lần"],
    [4, None, "3.txt", "Vấp từ 8 lần: chưa thuộc"],
]


def _so(chu):
    """'1,5' / '1.5' / '' -> 1.5 / None."""
    chu = chu.strip().replace(",", ".")
    if not chu or chu == ".":
        return None
    return float(chu)


def _gon(so):
    """1.0 -> 1 cho config dễ đọc."""
    return int(so) if so is not None and float(so).is_integer() else so


def _chu_so(so):
    if so is None:
        return ""
    so = float(so)
    return str(int(so)) if so.is_integer() else str(so)

_VAI_TRO_NID = Qt.ItemDataRole.UserRole


class Dong(NamedTuple):
    nid: int
    ten: str
    deck: str
    again: int  # số lần bấm Again hôm nay (rated:1:1)
    hard: int  # số lần bấm Hard hôm nay (rated:1:2)

    @property
    def diem(self):
        return (self.again + self.hard) / 2


def _thu_muc_mac_dinh():
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    return desktop if os.path.isdir(desktop) else os.path.expanduser("~")


def _ten_file(ten):
    ten = ten.strip()
    if ten and not os.path.splitext(ten)[1]:
        ten += ".txt"
    return ten


class TabOnHomNay(QWidget):
    def __init__(self, cau_hinh, luu_cau_hinh, parent=None):
        super().__init__(parent)
        self.c = cau_hinh
        self.luu_cau_hinh = luu_cau_hinh
        self.ds = []  # [Dong], đã lọc
        self.theo_nid = {}
        self._dung_giao_dien()

    # ---------- giao diện ----------

    def _dung_giao_dien(self):
        c = self.c
        self.o_dk = QLineEdit(c["on_dieu_kien"])
        self.o_dk.setPlaceholderText("Cú pháp tìm kiếm của Anki, mặc định rated:1 (đã ôn hôm nay)")
        qconnect(self.o_dk.returnPressed, self.loc)
        nut_loc = QPushButton("Lọc")
        nut_loc.setAutoDefault(False)
        qconnect(nut_loc.clicked, self.loc)
        hang_dk = QHBoxLayout()
        hang_dk.addWidget(QLabel("Điều kiện:"))
        hang_dk.addWidget(self.o_dk, 1)
        hang_dk.addWidget(nut_loc)

        self.tom_tat = QLabel("Bấm <b>Lọc</b> để lấy các thẻ đã ôn hôm nay.")
        self.tom_tat.setWordWrap(True)

        self.bang = QTableWidget(0, 6)
        self.bang.setHorizontalHeaderLabels(["Thẻ", "Deck", "rated:1:1", "rated:1:2", "Điểm", "File"])
        self.bang.horizontalHeaderItem(_COT_DIEM).setToolTip("(rated:1:1 + rated:1:2) / 2, dùng để chia file")
        self.bang.setSortingEnabled(True)  # bấm tiêu đề cột để sắp xếp
        self.bang.sortByColumn(_COT_DIEM, Qt.SortOrder.DescendingOrder)
        self.bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bang.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.bang.verticalHeader().hide()
        dau = self.bang.horizontalHeader()
        dau.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for cot in range(1, 6):  # không dùng ResizeToContents: đo lại cả bảng mỗi lần đổi chữ, rất giật
            dau.setSectionResizeMode(cot, QHeaderView.ResizeMode.Interactive)
        self.bang.setColumnWidth(_COT_FILE, 110)
        qconnect(self.bang.cellDoubleClicked, self._mo_dong)

        self.nut_browser = QPushButton("Mở trong Browser")
        self.nut_bo_loc = QPushButton("Tạo bộ thẻ lọc")
        for nut, ham in ((self.nut_browser, self._mo_browser), (self.nut_bo_loc, self._tao_bo_loc)):
            nut.setAutoDefault(False)
            qconnect(nut.clicked, ham)
        hang_nut = QHBoxLayout()
        hang_nut.addWidget(self.nut_browser)
        hang_nut.addWidget(self.nut_bo_loc)
        hang_nut.addStretch()

        bo_cuc = QVBoxLayout(self)
        bo_cuc.addLayout(hang_dk)
        bo_cuc.addWidget(self.tom_tat)
        bo_cuc.addWidget(self.bang, 1)
        bo_cuc.addLayout(hang_nut)
        bo_cuc.addWidget(self._khung_xuat())
        self._bat_nut()

    def _khung_xuat(self):
        c = self.c
        khung = QGroupBox("Xuất file")

        hang_tc = QLabel(
            "Chia file theo <b>điểm = (rated:1:1 + rated:1:2) / 2</b>: điểm càng cao = hôm nay vấp càng "
            "nhiều = càng chưa thuộc. Khoảng tính cả hai đầu, gõ được số lẻ (vd 0.5)."
        )
        hang_tc.setWordWrap(True)

        self.o_thu_muc = QLineEdit(c["thu_muc_xuat"] or _thu_muc_mac_dinh())
        nut_chon = QPushButton("Chọn…")
        nut_chon.setAutoDefault(False)
        qconnect(nut_chon.clicked, self._chon_thu_muc)
        hang_tm = QHBoxLayout()
        hang_tm.addWidget(QLabel("Thư mục:"))
        hang_tm.addWidget(self.o_thu_muc, 1)
        hang_tm.addWidget(nut_chon)

        self.bang_nhom = QTableWidget(0, 4)
        self.bang_nhom.setHorizontalHeaderLabels(["Từ", "đến (để trống = ∞)", "Tên file", "Ý nghĩa"])
        self.bang_nhom.verticalHeader().hide()
        dau = self.bang_nhom.horizontalHeader()
        dau.setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        dau.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        dau.setSectionResizeMode(2, QHeaderView.ResizeMode.Interactive)
        self.bang_nhom.setColumnWidth(2, 160)
        dau.setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.bang_nhom.setMinimumHeight(140)
        for dong in c["nhom_xuat"]:
            self._them_nhom(*dong)
        nut_them = QPushButton("Thêm khoảng")
        nut_xoa = QPushButton("Xoá khoảng đang chọn")
        nut_goi_y = QPushButton("Khoảng gợi ý")
        nut_goi_y.setToolTip("0–0.5 → 0.txt, 1–1.5 → 1.txt, 2–3.5 → 2.txt, từ 4 → 3.txt")
        nut_ap_dung = QPushButton("Áp dụng")
        nut_ap_dung.setToolTip("Chia lại cột File theo các khoảng vừa sửa. Bấm Xuất cũng tự áp dụng.")
        for nut, ham in (
            (nut_them, lambda: self._them_nhom(None, None, "", "")),
            (nut_xoa, self._xoa_nhom),
            (nut_goi_y, self._khoang_goi_y),
            (nut_ap_dung, self._ap_dung),
        ):
            nut.setAutoDefault(False)
            qconnect(nut.clicked, ham)
        hang_nhom = QHBoxLayout()
        hang_nhom.addWidget(nut_them)
        hang_nhom.addWidget(nut_xoa)
        hang_nhom.addWidget(nut_goi_y)
        hang_nhom.addStretch()
        hang_nhom.addWidget(nut_ap_dung)

        self.tuy_chon = {}
        luoi = QGridLayout()
        chon = c["tuy_chon_xuat"]
        for i, (khoa, chu, mac_dinh) in enumerate(TUY_CHON_XUAT):
            o = QCheckBox(chu)
            o.setChecked(bool(chon.get(khoa, mac_dinh)))
            self.tuy_chon[khoa] = o
            luoi.addWidget(o, i // 3, i % 3)

        self.nut_xuat = QPushButton("Xuất tất cả")
        self.nut_xuat.setAutoDefault(False)
        qconnect(self.nut_xuat.clicked, self._xuat)
        hang_xuat = QHBoxLayout()
        hang_xuat.addWidget(QLabel("<small>Định dạng: Notes in Plain Text (.txt). "
                                   "File trùng tên sẽ bị ghi đè.</small>"))
        hang_xuat.addStretch()
        hang_xuat.addWidget(self.nut_xuat)

        bo_cuc = QVBoxLayout(khung)
        bo_cuc.addLayout(hang_tm)
        bo_cuc.addWidget(hang_tc)
        bo_cuc.addWidget(self.bang_nhom)
        bo_cuc.addLayout(hang_nhom)
        bo_cuc.addLayout(luoi)
        bo_cuc.addLayout(hang_xuat)
        return khung

    def _them_nhom(self, tu, den, ten, y_nghia=""):
        hang = self.bang_nhom.rowCount()
        self.bang_nhom.insertRow(hang)
        o_tu = QLineEdit(_chu_so(tu))
        o_tu.setPlaceholderText("0")
        o_den = QLineEdit(_chu_so(den))
        o_den.setPlaceholderText("∞")  # trống = không giới hạn
        for cot, o in enumerate((o_tu, o_den)):
            o.setValidator(QRegularExpressionValidator(QRegularExpression(r"\d{0,4}([.,]\d{0,2})?"), o))
            o.setFrame(False)
            self.bang_nhom.setCellWidget(hang, cot, o)
        self.bang_nhom.setItem(hang, 2, QTableWidgetItem(ten))
        self.bang_nhom.setItem(hang, 3, QTableWidgetItem(y_nghia or ""))

    def _khoang_goi_y(self):
        self.bang_nhom.setRowCount(0)
        for dong in KHOANG_GOI_Y:
            self._them_nhom(*dong)
        self._cap_nhat_file()

    def _xoa_nhom(self):
        hang = self.bang_nhom.currentRow()
        if hang >= 0:
            self.bang_nhom.removeRow(hang)

    def _chon_thu_muc(self):
        tm = QFileDialog.getExistingDirectory(self, "Chọn thư mục xuất", self.o_thu_muc.text())
        if tm:
            self.o_thu_muc.setText(tm)

    def _nhom_luu(self):
        """Các dòng bảng khoảng để lưu config: [từ, đến, tên file, ý nghĩa]."""
        kq = []
        for hang in range(self.bang_nhom.rowCount()):
            ten = _ten_file((self.bang_nhom.item(hang, 2) or QTableWidgetItem()).text())
            if not ten:
                continue
            tu = _so(self.bang_nhom.cellWidget(hang, 0).text()) or 0
            den = _so(self.bang_nhom.cellWidget(hang, 1).text())
            y_nghia = (self.bang_nhom.item(hang, 3) or QTableWidgetItem()).text().strip()
            kq.append([_gon(tu), _gon(den), ten, y_nghia])
        return kq

    def nhom(self):
        """[(tu, den hoặc None, ten_file)] theo bảng; bỏ dòng không có tên file."""
        kq = []
        for hang in range(self.bang_nhom.rowCount()):
            o = self.bang_nhom.item(hang, 2)
            ten = _ten_file(o.text() if o else "")
            if not ten:
                continue
            tu = self.bang_nhom.cellWidget(hang, 0).text().strip()
            den = self.bang_nhom.cellWidget(hang, 1).text().strip()
            kq.append((_so(tu) or 0, _so(den), ten))
        return kq

    def _file_cua(self, dong, nhom):
        diem = dong.diem
        for tu, den, ten in nhom:
            if diem >= tu and (den is None or diem <= den):
                return ten
        return None

    def _luu(self):
        c = self.c
        c["on_dieu_kien"] = self.o_dk.text().strip()
        c["thu_muc_xuat"] = self.o_thu_muc.text().strip()
        c["nhom_xuat"] = self._nhom_luu()
        c["tuy_chon_xuat"] = {k: o.isChecked() for k, o in self.tuy_chon.items()}
        self.luu_cau_hinh(c)

    def _bat_nut(self):
        co = bool(self.ds)
        for nut in (self.nut_browser, self.nut_bo_loc, self.nut_xuat):
            nut.setEnabled(co)

    # ---------- lọc ----------

    def loc(self):
        if mw.col is None:
            return
        dk = self.o_dk.text().strip() or "rated:1"
        try:
            cids = mw.col.find_cards(dk)
        except SearchError as err:
            self.ds = []
            self._hien_bang()
            self.tom_tat.setText(f"<span style='color:#e53935'>Điều kiện bị lỗi: {html.escape(str(err))}</span>")
            return
        self.dk_da_loc = dk
        did_cua = {}  # nid -> deck (thẻ đầu tiên)
        if cids:
            for nid, did in mw.col.db.all(
                f"select nid, case when odid then odid else did end from cards where id in {ids2str(cids)}"
            ):
                did_cua.setdefault(nid, did)
        ten = {}
        if did_cua:
            ten = {nid: chu_thuan(s) for nid, s in mw.col.db.all(
                f"select id, sfld from notes where id in {ids2str(did_cua)}")}
        # số lần bấm Again / Hard hôm nay, cộng các thẻ của cùng note (giống rated:1:1 / rated:1:2)
        dem = {}
        if cids:
            bat_dau_hom_nay = (mw.col.sched.day_cutoff - 86400) * 1000
            for nid, again, hard in mw.col.db.all(
                f"select c.nid, sum(r.ease = 1), sum(r.ease = 2) from revlog r join cards c on c.id = r.cid "
                f"where r.id >= ? and r.ease in (1, 2) and r.cid in {ids2str(cids)} group by c.nid",
                bat_dau_hom_nay,
            ):
                dem[nid] = (again or 0, hard or 0)
        ten_deck = {}
        for did in set(did_cua.values()):
            ten_deck[did] = mw.col.decks.name_if_exists(DeckId(did)) or "?"
        self.so_the = len(cids)
        self.ds = [
            Dong(nid, ten.get(nid, str(nid)), ten_deck[did], *dem.get(nid, (0, 0)))
            for nid, did in did_cua.items()
        ]
        self.theo_nid = {d.nid: d for d in self.ds}
        self._luu()
        self._hien_bang()

    def _ap_dung(self):
        self._cap_nhat_file()

    def _hien_bang(self):
        """Dựng lại cả bảng; chỉ gọi sau khi lọc."""
        self.bang.setUpdatesEnabled(False)
        self.bang.setSortingEnabled(False)  # tắt khi đổ dữ liệu, không thì hàng nhảy lung tung
        self.bang.setRowCount(len(self.ds))
        for hang, d in enumerate(self.ds):
            o_ten = QTableWidgetItem(d.ten)
            o_ten.setData(_VAI_TRO_NID, d.nid)
            so = []
            for gia_tri in (d.again, d.hard, d.diem):
                o = QTableWidgetItem()
                o.setData(Qt.ItemDataRole.DisplayRole, gia_tri)
                o.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                so.append(o)
            for cot, o in enumerate((o_ten, QTableWidgetItem(d.deck), *so, QTableWidgetItem())):
                self.bang.setItem(hang, cot, o)
        for cot in range(1, 5):
            self.bang.resizeColumnToContents(cot)
            if cot > 1:  # chừa chỗ cho mũi tên sắp xếp
                self.bang.setColumnWidth(cot, max(self.bang.columnWidth(cot), 75))
        self.bang.setUpdatesEnabled(True)
        self._cap_nhat_file()  # bật lại sắp xếp trong đó

    def _cap_nhat_file(self):
        """Chỉ tính lại cột File và dòng tóm tắt theo các khoảng hiện tại."""
        nhom = self.nhom()
        dem = {}
        khong_file = 0
        self.bang.setUpdatesEnabled(False)
        self.bang.setSortingEnabled(False)
        for hang in range(self.bang.rowCount()):
            d = self.theo_nid[self.bang.item(hang, 0).data(_VAI_TRO_NID)]
            file = self._file_cua(d, nhom)
            if file:
                dem[file] = dem.get(file, 0) + 1
            else:
                khong_file += 1
            o_file = self.bang.item(hang, _COT_FILE)
            o_file.setText(file or "(không xuất)")
            o_file.setForeground(_DO if not file else self.bang.palette().text())
        self.bang.setSortingEnabled(True)
        self.bang.setUpdatesEnabled(True)
        if not self.ds:
            if hasattr(self, "dk_da_loc"):
                self.tom_tat.setText("Không có thẻ nào thoả điều kiện.")
        else:
            msg = f"<b>{len(self.ds)}</b> note ({self.so_the} thẻ) đã ôn."
            if dem:
                msg += " Xuất: " + ", ".join(f"<b>{html.escape(f)}</b> {dem[f]}" for f in dict.fromkeys(t for *_, t in nhom) if f in dem) + "."
            if khong_file:
                msg += f" <span style='color:#e53935'>{khong_file} note không thuộc khoảng nào, sẽ không xuất.</span>"
            self.tom_tat.setText(msg)
        self._bat_nut()

    # ---------- Browser / bộ thẻ lọc ----------

    def _mo_browser(self):
        if self.ds:
            mo_browser([x[0] for x in self.ds])

    def _mo_dong(self, hang, _cot):
        o = self.bang.item(hang, 0)
        if o is not None:
            mo_browser([o.data(_VAI_TRO_NID)])

    def _tao_bo_loc(self):
        if not self.ds:
            return
        deck = mw.col.sched.get_or_create_filtered_deck(DeckId(0))
        deck.name = "Ôn lại " + time.strftime("%d-%m-%Y %H:%M")
        tim = deck.config.search_terms[0]
        tim.search = self.dk_da_loc
        tim.limit = 99999
        del deck.config.search_terms[1:]
        tong = self.so_the

        def xong(kq):
            so = len(mw.col.find_cards(f"did:{kq.id}"))
            msg = f"Đã tạo bộ thẻ lọc “{deck.name}” với {so} thẻ."
            if so < tong:
                msg += (f"<br>{tong - so} thẻ không vào được vì đang nằm trong bộ thẻ lọc khác "
                        "hoặc bị suspend/bury (quy định của Anki).")
            tooltip(msg, period=6000, parent=self.window())

        add_or_update_filtered_deck(parent=self.window(), deck=deck).success(xong).run_in_background()

    # ---------- xuất ----------

    def _xuat(self):
        if not self.ds:
            return
        self._luu()
        thu_muc = self.o_thu_muc.text().strip()
        if not thu_muc:
            showWarning("Chọn thư mục xuất trước.", parent=self.window())
            return
        nhom = self.nhom()
        if not nhom:
            showWarning("Chưa có khoảng nào có tên file.", parent=self.window())
            return
        self._ap_dung()  # bảng khớp với các khoảng đang dùng để xuất
        theo_file = {}
        for d in self.ds:
            file = self._file_cua(d, nhom)
            if file:
                theo_file.setdefault(file, []).append(d.nid)
        chon = {k: o.isChecked() for k, o in self.tuy_chon.items()}

        def chay(col):
            os.makedirs(thu_muc, exist_ok=True)
            kq = []
            for file, nids in theo_file.items():
                duong = os.path.join(thu_muc, file)
                so = col.export_note_csv(
                    out_path=duong,
                    limit=NoteIdsLimit(note_ids=nids),
                    with_html=chon["html"],
                    with_tags=chon["tags"],
                    with_deck=chon["deck"],
                    with_notetype=chon["notetype"],
                    with_guid=chon["guid"],
                )
                kq.append((file, so))
            return kq

        def xong(kq):
            bo_trong = [ten for _, _, ten in nhom if ten not in theo_file]
            msg = "Đã xuất: " + ", ".join(f"{f} ({n} note)" for f, n in kq)
            if bo_trong:
                msg += "<br>Không có note, không ghi: " + ", ".join(bo_trong)
            tooltip(msg, period=6000, parent=self.window())
            self.tom_tat.setText(msg + f"<br><small>Thư mục: {html.escape(thu_muc)}</small>")

        QueryOp(parent=self.window(), op=chay, success=xong).with_progress("Đang xuất…").run_in_background()
