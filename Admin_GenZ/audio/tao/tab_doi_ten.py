"""Tab "Đổi tên audio" của cửa sổ Tạo audio: các audio có tên lạ (vd 1600421700000.mp3) ở những note đã chọn, tên cũ và
tên mới theo quy tắc của Tạo audio (doi_ten.py), một nút đổi hết. Mở tab chỉ đọc; bấm nút mới đổi.

Edit > Undo / Redo chỉ đổi chữ trong trường: _theo_undo thấy trường của lượt nào đổi chiều thì đưa file theo.
"""

import collections
import html

from aqt import gui_hooks, mw
from aqt.operations import CollectionOp, QueryOp
from aqt.qt import (
    QAbstractItemView,
    QAbstractTableModel,
    QCheckBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QModelIndex,
    QPushButton,
    QTableView,
    QTimer,
    QVBoxLayout,
    QWidget,
    Qt,
    qconnect,
)
from aqt.sound import av_player
from aqt.utils import showWarning, tooltip

from . import doi_ten, hop_thoai

_MAU_LOI = "#e53935"
_MAU_PHU = "#757575"
_TOI_DA_DONG_LOI = 10

_luot = []  # [_Luot] các lượt đổi tên từ lúc mở hồ sơ (lịch sử Undo của Anki cũng chỉ sống tới lúc đó)


def _so(n):
    return f"{n:,}".replace(",", ".")


def _vai_dong(loi):
    return loi[:_TOI_DA_DONG_LOI] + ["…"] * (len(loi) > _TOI_DA_DONG_LOI)


# ---------- file theo Undo / Redo ----------


class _Luot:
    def __init__(self, cac_muc, giu):
        self.cac_muc = cac_muc  # [doi_ten.Muc] có đổi tên file
        self.giu = giu
        self.ten_moi = True  # các trường đang ghi tên mới; False: đã Undo


def _theo_undo(changes, _handler):
    if not changes.note_text or mw.col is None:
        return
    for luot in _luot:
        ten_moi = doi_ten.dang_ten_moi(mw.col, luot.cac_muc[0])
        if ten_moi is not None and ten_moi != luot.ten_moi:
            luot.ten_moi = ten_moi
            _dua_file_theo(luot, ten_moi)


def _dua_file_theo(luot, ten_moi):
    ve = "mới" if ten_moi else "cũ"

    def xong(kq):
        so, loi = kq
        tooltip(f"Đã đưa {_so(so)} file audio về tên {ve}.", parent=mw)
        if loi:
            showWarning(f"Đổi tên audio: {_so(len(loi))} file chưa về được tên {ve}:\n" + "\n".join(_vai_dong(loi)),
                        parent=mw)
        hop_thoai.nap_lai()

    QueryOp(parent=mw, op=lambda col: doi_ten.theo_truong(col, luot.cac_muc, ten_moi, luot.giu),
            success=xong).run_in_background()


gui_hooks.operation_did_execute.append(_theo_undo)


def dong():
    """Đóng profile."""
    _luot.clear()


# ---------- tab ----------


class _Bang(QAbstractTableModel):
    COT = ("Note", "Trường", "Tên đang có", "Tên mới", "Ghi chú")

    def __init__(self, cha):
        super().__init__(cha)
        self.dong = []  # [(chữ của từng cột)]

    def dat(self, dong):
        self.beginResetModel()
        self.dong = dong
        self.endResetModel()

    def rowCount(self, cha=QModelIndex()):
        return 0 if cha.isValid() else len(self.dong)

    def columnCount(self, cha=QModelIndex()):
        return 0 if cha.isValid() else len(self.COT)

    def data(self, o, vai=Qt.ItemDataRole.DisplayRole):
        if vai in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.ToolTipRole):
            return self.dong[o.row()][o.column()]
        return None

    def headerData(self, muc, huong, vai=Qt.ItemDataRole.DisplayRole):
        if vai == Qt.ItemDataRole.DisplayRole and huong == Qt.Orientation.Horizontal:
            return self.COT[muc]
        return None


def _ghi_chu(muc):
    if not muc.file:
        return "không có file tên cũ, file tên mới có sẵn: chỉ sửa trường"
    return "thay file cùng tên không ai dùng (vào thùng rác)" if muc.thay else ""


class TabDoiTen(QWidget):
    def __init__(self, hop):
        super().__init__()
        self.hop = hop  # hop_thoai.HopThoaiAudio
        self.dl = None  # doi_ten.DuLieu; None: chưa đọc xong
        self.dang_doi = False
        self.o_chon = {}  # khoá trường -> QCheckBox
        self.hen_gio = QTimer(self)  # gom các lần đổi cài đặt rồi mới tính lại
        self.hen_gio.setSingleShot(True)
        self.hen_gio.setInterval(150)
        qconnect(self.hen_gio.timeout, self._lap)

        v = QVBoxLayout(self)
        self.hop_truong = QGroupBox("Trường có audio tên chưa đúng quy tắc")
        self.cot_truong = QVBoxLayout(self.hop_truong)
        v.addWidget(self.hop_truong)
        self.hop_so = QGroupBox("Note chưa có số: lấy cặp số mới như Tạo audio")
        h = QHBoxLayout(self.hop_so)
        self.ngay, self.bat_dau = hop_thoai.o_ngay_so(self._hen)
        for chu, w in (("Ngày", self.ngay), ("Số bắt đầu", self.bat_dau)):
            h.addWidget(QLabel(chu))
            h.addWidget(w)
            h.addSpacing(10)
        h.addStretch()
        v.addWidget(self.hop_so)

        self.bang = QTableView()
        self.mau = _Bang(self.bang)
        self.bang.setModel(self.mau)
        self.bang.verticalHeader().hide()
        self.bang.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.bang.horizontalHeader().setStretchLastSection(True)
        v.addWidget(self.bang, 1)
        self.tom_tat = QLabel()
        self.trang_thai = QLabel()
        for nhan in (self.tom_tat, self.trang_thai):
            nhan.setTextFormat(Qt.TextFormat.RichText)
            nhan.setWordWrap(True)
            v.addWidget(nhan)

        dong = QHBoxLayout()
        dong.addStretch()
        self.nut_doi = QPushButton()
        nut_dong = QPushButton("Đóng")
        for nut, ham in ((self.nut_doi, self._doi), (nut_dong, hop.close)):
            nut.setAutoDefault(False)
            qconnect(nut.clicked, ham)
            dong.addWidget(nut)
        v.addLayout(dong)

    def nap(self):
        """Đọc lại các note đã chọn (mở tab, sau mỗi lượt đổi)."""
        nids, cau_hinh = self.hop.nids, self.hop.cau_hinh_truong
        self.dl = None
        self.nut_doi.setText("Đổi tên")
        self.nut_doi.setEnabled(False)
        self.tom_tat.setText("Đang đọc note…")

        def xong(dl):
            if not self.hop.da_dong:
                self.dl = dl
                self._hien_truong()
                self._lap()

        def loi(e):
            if not self.hop.da_dong:
                self.tom_tat.setText(f"<span style='color:{_MAU_LOI}'>Lỗi đọc note: {html.escape(str(e))}</span>")

        QueryOp(parent=self.hop, op=lambda col: doi_ten.doc(col, nids, cau_hinh), success=xong).failure(
            loi).run_in_background()

    def _hien_truong(self):
        """Mỗi trường có tên đổi được: một ô tích (tích sẵn; đọc lại thì giữ ô đã bỏ tích)."""
        dem = collections.Counter(x.truong.khoa for ds in self.dl.chua_dung.values() for x in ds if not x.de_yen)
        for khoa in dem:
            if khoa not in self.o_chon:
                o = self.o_chon[khoa] = QCheckBox()
                o.setChecked(True)
                qconnect(o.toggled, self._hen)
                self.cot_truong.addWidget(o)
        for khoa, o in self.o_chon.items():
            kieu, truong = khoa.split("::", 1)
            o.setText(f"{truong} · {kieu}: {_so(dem[khoa])}")
            o.setVisible(dem[khoa] > 0)
        self.hop_truong.setVisible(bool(dem))

    def _chon(self):
        return {khoa for khoa, o in self.o_chon.items() if o.isChecked()}

    def _ngay(self):
        return self.ngay.date().toString("dd-MM-yyyy")

    def _hen(self, *_):
        self.hen_gio.start()

    def _lap(self):
        """Tính lại danh sách đổi tên theo các ô tích, ngày, số bắt đầu."""
        self.hen_gio.stop()
        if self.dl is None:
            return
        kh = doi_ten.lap(self.dl, self._chon(), self._ngay(), self.bat_dau.value())
        self.mau.dat([(self.dl.nhan.get(x.nid, ""), x.truong, x.cu, x.moi, _ghi_chu(x)) for x in kh.doi])
        self.bang.resizeColumnsToContents()
        self.hop_so.setVisible(any(not x.moi for ds in self.dl.chua_dung.values() for x in ds if not x.de_yen))
        self.nut_doi.setText(f"Đổi tên {_so(len(kh.doi))} audio" if kh.doi else "Đổi tên")
        self.nut_doi.setEnabled(bool(kh.doi))
        if kh.doi:
            chu = f"Sẽ đổi tên <b>{_so(len(kh.doi))}</b> audio ở <b>{_so(len({x.nid for x in kh.doi}))}</b> note."
        else:
            chu = "Không có audio nào cần đổi tên."
        if kh.so_moi:
            chu += f"<br>Số mới: {html.escape(hop_thoai.khoang_so(kh.so_moi))}"
        phu = [f"{ly_do} ({_so(n)})" for ly_do, n in kh.de_yen.most_common()]
        if self.dl.ngoai:
            phu.append("kiểu note chưa cấu hình: " + ", ".join(f"{k} ({_so(n)})" for k, n in self.dl.ngoai.items()))
        if phu:
            chu += f"<br><span style='color:{_MAU_PHU}'>Để yên: {html.escape('; '.join(phu))}.</span>"
        self.tom_tat.setText(chu)

    def _doi(self):
        if self.hop.dang_ban():
            tooltip("Đang tạo / xoá audio, chờ xong đã.", parent=self.hop)
            return
        nids, cau_hinh, chon = self.hop.nids, self.hop.cau_hinh_truong, self._chon()
        ngay, bat_dau, giu = self._ngay(), self.bat_dau.value(), [self.hop._file_mau()]
        self.dang_doi = True
        self.hop.tab.setEnabled(False)
        self.trang_thai.setText("Đang đổi tên…")
        av_player.stop_and_clear_queue()  # file đang phát thì Windows không cho bỏ tên cũ

        def het(chu):
            self.dang_doi = False
            if self.hop.da_dong:
                tooltip(chu, parent=mw, period=6000)
                return
            self.trang_thai.setText(chu)
            self.hop.tab.setEnabled(True)
            self.hop.nap_lai()

        def xong(kq):
            co_file = [x for x in kq.da_doi if x.file]
            if co_file:
                _luot.append(_Luot(co_file, giu))
            chu = f"Đã đổi tên {_so(len(kq.da_doi))} audio ở {_so(len({x.nid for x in kq.da_doi}))} note"
            if kq.con_dung:
                chu += f"; {_so(kq.con_dung)} file tên cũ còn chỗ khác dùng nên giữ thêm"
            chu += ". Hoàn tác (cả tên file): Edit > Undo."
            if kq.loi:
                chu += (f"<br><span style='color:{_MAU_LOI}'>{_so(len(kq.loi))} lỗi:<br>"
                        + "<br>".join(map(html.escape, _vai_dong(kq.loi))) + "</span>")
            het(chu)

        def that_bai(e):
            het(f"<span style='color:{_MAU_LOI}'>Lỗi đổi tên: {html.escape(str(e))}</span>")

        CollectionOp(parent=self.hop, op=lambda col: doi_ten.doi(col, nids, cau_hinh, chon, ngay, bat_dau, giu)
                     ).success(xong).failure(that_bai).run_in_background()
