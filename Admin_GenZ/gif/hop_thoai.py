"""Cửa sổ tạo GIF nét chữ cho nhiều note, một cửa sổ cho mỗi kiểu (Nhật / Trung / Đài Loan; tên gọi, trường, nguồn
nét lấy từ Kieu của kieu.py).

Trái: bảng các note (ô tích, câu nguồn, chữ, trạng thái). Phải: GIF động của từng chữ trong note
đang chọn, nội dung trường đích hiện tại và sau khi chạy.
Bấm Chạy: tạo GIF / SVG còn thiếu cho từng chữ của các note đã tích. Bảng tự nhảy theo chữ đang
làm, GIF hiện ra ngay khi tạo xong. Cuối lượt, trường đích của các note đã tích được điền trong một
lần (hoàn tác được bằng Edit > Undo).
"""

import functools
import html
import os
import threading

from anki.errors import NotFoundError
from anki.utils import is_win
from aqt import mw
from aqt.operations import QueryOp
from aqt.operations.note import update_notes
from aqt.qt import (
    QAbstractItemView,
    QApplication,
    QBuffer,
    QCheckBox,
    QColor,
    QDialog,
    QEvent,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QIODevice,
    QLabel,
    QMovie,
    QProgressBar,
    QPushButton,
    QScrollArea,
    QSize,
    QSplitter,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    Qt,
    qconnect,
)
from aqt.utils import askUser, restoreGeom, restoreSplitter, saveGeom, saveSplitter, tooltip


_MAU_LOI = "#e53935"
_MAU_MOI = "#43a047"
_MAU_CHO = "#fb8c00"
_MAU_NHAT = "#9e9e9e"
_COT_CHON, _COT_CAU, _COT_CHU, _COT_TT = range(4)
_O = 112  # cạnh ô xem GIF (pixel)
_CHUOT = (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease, QEvent.Type.MouseButtonDblClick)

_dang_mo = {}  # khoá kiểu -> cửa sổ đang mở
_nen = None  # _LanChay gần nhất: luồng phụ của nó có thể còn chạy sau khi cửa sổ đã đóng


def mo(parent, xl, nids=None, note=None, editor=None):
    """Mở cửa sổ kiểu `xl` (kieu.Kieu) cho các note `nids` (đọc từ collection), hoặc cho `note` chưa lưu của cửa sổ
    Add. Mỗi kiểu giữ một cửa sổ mỗi lúc."""
    cu = _dang_mo.get(xl.khoa)
    if cu is not None:
        if cu.dang_chay():
            cu.raise_()
            cu.activateWindow()
            tooltip(f"Cửa sổ {xl.TIEU_DE} đang chạy: chờ xong hoặc bấm Dừng.", parent=cu)
            return
        cu.done(0)
    hop_thoai = HopThoaiGif(parent, xl, nids, note, editor)
    qconnect(hop_thoai.destroyed, functools.partial(_da_huy, xl.khoa, hop_thoai))
    _dang_mo[xl.khoa] = hop_thoai
    hop_thoai.show()


def dong():
    """Đóng ngay, không hỏi (khi đóng profile)."""
    for hop in list(_dang_mo.values()):
        hop.done(0)


def _da_huy(khoa, hop_thoai, *_):
    if _dang_mo.get(khoa) is hop_thoai:
        del _dang_mo[khoa]


class _CanGiua(QStyledItemDelegate):
    """Vẽ và bấm ô tích ở giữa ô (Qt mặc định vẽ sát trái)."""

    def _o_tich(self, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        if opt.text or not opt.features & QStyleOptionViewItem.ViewItemFeature.HasCheckIndicator:
            return opt, None
        kieu = opt.widget.style() if opt.widget else QApplication.style()
        khung = kieu.subElementRect(QStyle.SubElement.SE_ItemViewItemCheckIndicator, opt, opt.widget)
        khung.moveCenter(opt.rect.center())
        return opt, khung

    def paint(self, painter, option, index):
        opt, khung = self._o_tich(option, index)
        if khung is None:
            super().paint(painter, option, index)
            return
        kieu = opt.widget.style() if opt.widget else QApplication.style()
        opt.features &= ~QStyleOptionViewItem.ViewItemFeature.HasCheckIndicator
        kieu.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, opt.widget)
        opt.rect = khung
        opt.state &= ~QStyle.StateFlag.State_HasFocus
        opt.state |= {
            Qt.CheckState.Checked: QStyle.StateFlag.State_On,
            Qt.CheckState.PartiallyChecked: QStyle.StateFlag.State_NoChange,
        }.get(opt.checkState, QStyle.StateFlag.State_Off)
        kieu.drawPrimitive(QStyle.PrimitiveElement.PE_IndicatorItemViewItemCheck, opt, painter, opt.widget)

    def editorEvent(self, event, model, option, index):
        opt, khung = self._o_tich(option, index)
        if khung is None or event.type() not in _CHUOT:
            return super().editorEvent(event, model, option, index)  # cả phím Space
        co = model.flags(index)
        if not (co & Qt.ItemFlag.ItemIsUserCheckable and co & Qt.ItemFlag.ItemIsEnabled):
            return False
        if event.button() != Qt.MouseButton.LeftButton or not khung.contains(event.position().toPoint()):
            return False
        if event.type() != QEvent.Type.MouseButtonRelease:
            return True
        moi = Qt.CheckState.Unchecked if opt.checkState == Qt.CheckState.Checked else Qt.CheckState.Checked
        return model.setData(index, moi.value, Qt.ItemDataRole.CheckStateRole)


class _TrangThai:
    """Trạng thái chung giữa cửa sổ và luồng phụ (không phải đối tượng Qt)."""

    def __init__(self):
        self.da_dong = False
        self.lan = None  # _LanChay đang chạy hoặc vừa chạy

    def dong(self, *_):
        self.da_dong = True
        if self.lan is not None:
            self.lan.dung.set()


class _LanChay:
    def __init__(self, dong, ds_chu):
        self.dong = dong  # [_Dong] đã tích
        self.ds_chu = ds_chu  # chữ cần tạo GIF / SVG, theo thứ tự
        self.dung = threading.Event()
        self.da_lam = 0
        self.het_op = False  # luồng phụ đã xong
        self.xong = False  # cả lượt đã xong (kể cả ghi note)


class _Dong:
    """Một note trong bảng."""

    def __init__(self, hang, note, cfg, xl):
        self.hang = hang
        self.note = note
        self.dich = xl.truong_dich(note, cfg)  # trường đích của note này
        self.co_truong = self.dich is not None
        self.cu = note[self.dich] if self.co_truong else ""
        self.cac_nguon = xl.cac_nguon(note, cfg)  # trường nguồn (kiểu note không có trường nào: trường sắp xếp)
        self.nguon, self.cau = xl.lay_nguon(note, cfg)
        self.ds_chu = xl.tach(self.cau, cfg) if self.nguon else []
        self.ket_qua = None  # (chữ, màu) của lượt chạy gần nhất; None = hiện đánh giá
        self.moi = None  # nội dung đã điền ở lượt gần nhất
        self.trong_luot = False
        self.con_lai = set()  # chữ của lượt chưa làm xong
        self.loi = []  # chữ tải lỗi trong lượt
        self.loi_ghi = False  # ghi note lỗi trong lượt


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


class HopThoaiGif(QDialog):
    def __init__(self, parent, xl, nids, note, editor):
        super().__init__(parent)
        du_ba_nut(self)
        self.xl = xl
        self.c = xl.cau_hinh()
        self.editor = editor
        self.tt = _TrangThai()
        self.dong = []
        self.co = {}  # chữ -> (có svg, có gif)
        self.kq = {}  # chữ -> kết quả self.xl.lam của lượt gần nhất
        self.chua = {}  # chữ -> [hàng có chữ đó]
        self.dang_lam = None
        self.so_cot_da_ve = 0
        self.thu_muc = mw.col.media.dir()
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(f"{self.xl.TIEU_DE} — {len(nids) if nids else 1} note")
        self._dung_giao_dien()
        self.resize(1080, 680)
        self.chia.setSizes([600, 480])
        restoreGeom(self, self.xl.khoa)
        restoreSplitter(self.chia, self.xl.khoa)
        qconnect(self.destroyed, self.tt.dong)
        if note is not None:
            self._nap([note])
        else:
            self._doc(list(nids or []))

    # ---------- giao diện ----------

    def _dung_giao_dien(self):
        c = self.c
        self.thong_tin = QLabel()
        self.thong_tin.setWordWrap(True)
        self.ghi_de = QCheckBox("Tạo lại GIF đã có (ghi đè)")
        self.ghi_de.setChecked(bool(c["ghi_de_gif"]))
        self.chi_trong = QCheckBox(f"Chỉ điền khi {self.xl.ten_dich(c)} đang trống")
        self.chi_trong.setChecked(bool(c["chi_dien_trong"]))
        hang_tuy_chon = QHBoxLayout()
        for o in (self.ghi_de, self.chi_trong):
            qconnect(o.toggled, self._doi_tuy_chon)
            hang_tuy_chon.addWidget(o)
        hang_tuy_chon.addStretch()

        self.bang = QTableWidget(0, 4)
        self.bang.setHorizontalHeaderLabels(["", "Câu nguồn", self.xl.TU[:1].upper() + self.xl.TU[1:], "Trạng thái"])
        self.bang.setItemDelegateForColumn(_COT_CHON, _CanGiua(self.bang))
        self.bang.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.bang.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bang.verticalHeader().hide()
        self.bang.horizontalHeader().setStretchLastSection(True)
        for cot, rong in enumerate((30, 260, 100)):
            self.bang.setColumnWidth(cot, rong)
        qconnect(self.bang.itemSelectionChanged, self._hien_xem_truoc)

        self.xt_tieu_de = QLabel()
        self.xt_tieu_de.setWordWrap(True)
        self.xt_luoi = QGridLayout()
        self.xt_luoi.setSpacing(6)
        luoi = QWidget()
        luoi.setLayout(self.xt_luoi)
        self.xt_cu = QLabel()
        self.xt_moi = QLabel()
        for nhan in (self.xt_cu, self.xt_moi):
            nhan.setWordWrap(True)
            nhan.setTextFormat(Qt.TextFormat.PlainText)
            nhan.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        khung = QWidget()
        bo_cuc_xt = QVBoxLayout(khung)
        bo_cuc_xt.addWidget(self.xt_tieu_de)
        bo_cuc_xt.addWidget(luoi, 0, Qt.AlignmentFlag.AlignLeft)
        self.xt_nhan_cu = QLabel()
        bo_cuc_xt.addWidget(self.xt_nhan_cu)
        bo_cuc_xt.addWidget(self.xt_cu)
        bo_cuc_xt.addWidget(QLabel("<b>Sau khi chạy</b>"))
        bo_cuc_xt.addWidget(self.xt_moi)
        bo_cuc_xt.addStretch()
        self.xt_vung = QScrollArea()
        self.xt_vung.setWidgetResizable(True)
        self.xt_vung.setWidget(khung)
        self.xt_vung.viewport().installEventFilter(self)  # chia lại cột ô GIF khi đổi cỡ
        self.chia = QSplitter(Qt.Orientation.Horizontal)
        self.chia.addWidget(self.bang)
        self.chia.addWidget(self.xt_vung)
        self.chia.setStretchFactor(0, 3)
        self.chia.setStretchFactor(1, 2)

        self.tien_do = QProgressBar()
        self.tien_do.setVisible(False)
        self.trang_thai = QLabel()
        self.trang_thai.setWordWrap(True)
        self.theo_doi = QCheckBox(f"Theo dõi {self.xl.TU} đang tạo")
        self.theo_doi.setChecked(True)
        self.nut_chay = QPushButton("Chạy")
        self.nut_dung = QPushButton("Dừng")
        nut_dong = QPushButton("Đóng")
        for nut, ham in ((self.nut_chay, self._chay), (self.nut_dung, self._bam_dung), (nut_dong, self.close)):
            nut.setAutoDefault(False)
            qconnect(nut.clicked, ham)
        self.nut_chay.setDefault(True)
        self.nut_dung.setEnabled(False)
        hang_duoi = QHBoxLayout()
        hang_duoi.addWidget(self.tien_do)
        hang_duoi.addWidget(self.trang_thai, 1)
        for o in (self.theo_doi, self.nut_chay, self.nut_dung, nut_dong):
            hang_duoi.addWidget(o)

        bo_cuc = QVBoxLayout(self)
        bo_cuc.addWidget(self.thong_tin)
        bo_cuc.addLayout(hang_tuy_chon)
        bo_cuc.addWidget(self.chia, 1)
        bo_cuc.addLayout(hang_duoi)

    # ---------- nạp note ----------

    def _doc(self, nids):
        self.trang_thai.setText(f"Đang đọc {len(nids)} note…")
        self.nut_chay.setEnabled(False)

        def doc(col):
            ra = []
            for nid in nids:
                try:
                    ra.append(col.get_note(nid))
                except NotFoundError:
                    pass
            return ra

        QueryOp(parent=mw, op=doc, success=self._nap_neu_con_mo).failure(self._loi_doc).run_in_background()

    def _nap_neu_con_mo(self, notes):
        if not self.tt.da_dong:
            self._nap(notes)

    def _loi_doc(self, loi):
        if not self.tt.da_dong:
            self.trang_thai.setText(f"Lỗi đọc note: {loi}")

    def _nap(self, notes):
        self.dong = [_Dong(i, n, self.c, self.xl) for i, n in enumerate(notes)]
        self.chua = {}
        for d in self.dong:
            for k in d.ds_chu:
                self.chua.setdefault(k, []).append(d.hang)
        self.co = {k: self.xl.co_file(self.thu_muc, k) for k in self.chua}
        self.bang.setUpdatesEnabled(False)
        self.bang.setRowCount(len(self.dong))
        for d in self.dong:
            self._ve_hang(d, dat_tich=True)
        self.bang.setUpdatesEnabled(True)
        self.nut_chay.setEnabled(True)
        self._cap_nhat_thong_tin()
        so_tich = sum(1 for d in self.dong if self._dang_tich(d))
        self.trang_thai.setText(
            f"Đã tích {so_tich} note cần làm. Bấm Chạy (Enter) để tạo GIF và điền {self.xl.ten_dich(self.c)}."
        )
        if self.dong:
            self.bang.setCurrentCell(0, _COT_CAU)

    def _cap_nhat_thong_tin(self):
        ghi_de = self.ghi_de.isChecked()
        can = sum(1 for k in self.chua if self._can_lam(k, ghi_de))
        # nguồn của từng kiểu note, vd "Japan → Expression; V-辞" (Japanese_VB: trường sắp xếp)
        nguon = "; ".join(dict.fromkeys(" → ".join(d.cac_nguon) for d in self.dong if d.cac_nguon))
        self.thong_tin.setText(
            f"Nguồn: <b>{html.escape(nguon or ' → '.join(self.c['truong_nguon']))}</b> · "
            f"Đích: <b>{html.escape(self.xl.ten_dich(self.c))}</b> · "
            f"{len(self.dong)} note, {len(self.chua)} {self.xl.TU} khác nhau, "
            f"{can} {self.xl.TU} cần tạo GIF / {self.xl.DONG_TU_SVG} SVG"
        )

    # ---------- bảng ----------

    def _can_lam(self, k, ghi_de):
        """Chữ cần tạo GIF / SVG (bỏ chữ nguồn nét đã báo không có mà máy cũng không có file)."""
        return self.xl.can_lam(self.co[k], ghi_de) and not (self.xl.biet_khong_co(k) and not any(self.co[k]))

    def _du_kien(self, d):
        """Nội dung trường đích dự kiến nếu mọi chữ đều có ảnh (trừ chữ nguồn nét không có)."""
        return "".join(self.xl.the_img(k) for k in d.ds_chu if any(self.co[k]) or not self.xl.biet_khong_co(k))

    def _danh_gia(self, d):
        """(chữ trạng thái, màu, tích được không, tích sẵn không) khi chưa chạy."""
        if not d.co_truong:
            return f"Không có trường {self.xl.ten_dich(self.c)}", _MAU_NHAT, False, False
        if not d.nguon:
            return f"{' / '.join(d.cac_nguon) or 'Trường nguồn'} trống", _MAU_NHAT, False, False
        if not d.ds_chu:
            return f"Không có {self.xl.TU}", _MAU_NHAT, False, False
        ghi_de = self.ghi_de.isChecked()
        thieu = [k for k in d.ds_chu if self._can_lam(k, ghi_de)]
        them = f" · cần làm {len(thieu)} {self.xl.TU}: {''.join(thieu)}" if thieu else ""
        if d.cu == self._du_kien(d):
            return "Đã đúng" + them, (_MAU_CHO if thieu else _MAU_NHAT), True, bool(thieu)
        if self.xl.la_trong(d.cu):
            return "Sẽ điền" + them, None, True, True
        if self.chi_trong.isChecked():
            return "Giữ nguyên: đã có nội dung" + them, _MAU_NHAT, True, False
        return "Sẽ ghi đè" + them, _MAU_CHO, True, True

    def _ve_hang(self, d, dat_tich=False):
        chu, mau, tich_duoc, tich_san = self._danh_gia(d)
        if d.ket_qua:
            chu, mau = d.ket_qua
        o = self.bang.item(d.hang, _COT_CHON)
        if o is None or dat_tich:
            o = QTableWidgetItem()
            co = Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable
            if tich_duoc:
                co |= Qt.ItemFlag.ItemIsUserCheckable
            o.setFlags(co)
            if tich_duoc:
                o.setCheckState(Qt.CheckState.Checked if tich_san else Qt.CheckState.Unchecked)
            self.bang.setItem(d.hang, _COT_CHON, o)
        cau = QTableWidgetItem(d.cau or "(trống)")
        cau.setToolTip(d.cau)
        self.bang.setItem(d.hang, _COT_CAU, cau)
        self.bang.setItem(d.hang, _COT_CHU, QTableWidgetItem("".join(d.ds_chu)))
        tt = QTableWidgetItem(chu)
        tt.setToolTip(chu)
        if mau:
            tt.setForeground(QColor(mau))
        self.bang.setItem(d.hang, _COT_TT, tt)

    def _dang_tich(self, d):
        o = self.bang.item(d.hang, _COT_CHON)
        return (
            o is not None
            and bool(o.flags() & Qt.ItemFlag.ItemIsUserCheckable)
            and o.checkState() == Qt.CheckState.Checked
        )

    def _doi_tuy_chon(self):
        self.c["ghi_de_gif"] = self.ghi_de.isChecked()
        self.c["chi_dien_trong"] = self.chi_trong.isChecked()
        self.xl.luu_tuy_chon(ghi_de_gif=self.c["ghi_de_gif"], chi_dien_trong=self.c["chi_dien_trong"])
        for d in self.dong:
            d.ket_qua = None
            self._ve_hang(d, dat_tich=True)
        self._cap_nhat_thong_tin()
        self._hien_xem_truoc()

    # ---------- xem trước ----------

    def _tt_chu(self, k):
        if k == self.dang_lam:
            return "đang tạo…", _MAU_CHO
        kq = self.kq.get(k)
        if kq:
            if kq["loi"]:
                return "lỗi tải", _MAU_LOI
            if kq["khong_co"]:
                return f"{self.xl.NGUON_NET} không có", _MAU_LOI
            if kq["gif"]:
                return "mới tạo" + (" + SVG" if kq["svg"] else ""), _MAU_MOI
            if kq["svg"]:
                return f"đã {self.xl.DONG_TU_SVG} SVG", _MAU_MOI
        co_svg, co_gif = self.co.get(k, (False, False))
        if self.xl.biet_khong_co(k) and not (co_svg or co_gif):
            return f"{self.xl.NGUON_NET} không có", _MAU_LOI
        if self.xl.can_lam((co_svg, co_gif), self.ghi_de.isChecked()):
            if co_gif and not self.ghi_de.isChecked():
                return f"sẽ {self.xl.DONG_TU_SVG} SVG", _MAU_CHO
            return ("sẽ tạo lại" if co_gif else "sẽ tạo GIF"), _MAU_CHO
        return "có sẵn", _MAU_NHAT

    def _phim(self, k, cha):
        try:
            with open(os.path.join(self.thu_muc, self.xl.ten_file(k, "gif")), "rb") as f:
                du_lieu = f.read()
        except OSError:
            return None
        bo_dem = QBuffer(cha)  # đọc vào bộ nhớ: không giữ file, ghi đè được trong lúc đang xem
        bo_dem.setData(du_lieu)
        bo_dem.open(QIODevice.OpenModeFlag.ReadOnly)
        phim = QMovie(bo_dem, b"gif", cha)
        if not phim.isValid():
            return None
        phim.setScaledSize(QSize(_O, _O))
        return phim

    def _o_chu(self, k):
        khung = QFrame()
        khung.setFrameShape(QFrame.Shape.StyledPanel)
        bo_cuc = QVBoxLayout(khung)
        bo_cuc.setContentsMargins(4, 4, 4, 4)
        bo_cuc.setSpacing(2)
        anh = QLabel()
        anh.setFixedSize(_O, _O)
        anh.setAlignment(Qt.AlignmentFlag.AlignCenter)
        anh.setStyleSheet("background: white; color: #bbb;")
        phim = self._phim(k, anh) if self.co.get(k, (False, False))[1] and k != self.dang_lam else None
        if phim is not None:
            anh.setMovie(phim)
            phim.start()
        else:
            anh.setText(f"<span style='font-size:56px'>{html.escape(k)}</span>")
        chu, mau = self._tt_chu(k)
        nhan = QLabel(f"<b>{html.escape(k)}</b> · <span style='color:{mau}'>{html.escape(chu)}</span>")
        nhan.setAlignment(Qt.AlignmentFlag.AlignCenter)
        nhan.setWordWrap(True)
        nhan.setFixedWidth(_O)
        loi = (self.kq.get(k) or {}).get("loi")
        if loi:
            nhan.setToolTip(loi)
        bo_cuc.addWidget(anh)
        bo_cuc.addWidget(nhan)
        return khung

    def _hien_xem_truoc(self):
        while self.xt_luoi.count():
            w = self.xt_luoi.takeAt(0).widget()
            if w is not None:
                w.setParent(None)  # ẩn ngay, không chờ deleteLater
                w.deleteLater()
        i = self.bang.currentRow()
        if not 0 <= i < len(self.dong):
            self.xt_tieu_de.setText("")
            self.xt_cu.setText("")
            self.xt_moi.setText("")
            return
        d = self.dong[i]
        tieu_de = f"<b style='font-size:16px'>{html.escape(d.cau or '(trống)')}</b>"
        if d.nguon:
            tieu_de += f"<br><span style='color:{_MAU_NHAT}'>từ trường {html.escape(d.nguon)}</span>"
        self.xt_tieu_de.setText(tieu_de)
        so_cot = self.so_cot_da_ve = self._so_cot()
        for j, k in enumerate(d.ds_chu):
            self.xt_luoi.addWidget(self._o_chu(k), j // so_cot, j % so_cot)
        self.xt_nhan_cu.setText(f"<b>{html.escape(d.dich or self.xl.ten_dich(self.c))} hiện tại</b>")
        self.xt_cu.setText(d.cu or "(trống)")
        if d.moi is not None:
            self.xt_moi.setText(d.moi)
        elif d.ds_chu and d.co_truong:
            self.xt_moi.setText(self._du_kien(d))
        else:
            self.xt_moi.setText("(không đổi)")

    def _so_cot(self):
        return max(1, (self.xt_vung.viewport().width() - 24) // (_O + 14))

    def eventFilter(self, doi_tuong, su_kien):
        if (
            su_kien.type() == QEvent.Type.Resize
            and not self.tt.da_dong
            and self.dong
            and self._so_cot() != self.so_cot_da_ve
        ):
            self._hien_xem_truoc()
        return super().eventFilter(doi_tuong, su_kien)

    def _theo(self, hang):
        if self.bang.currentRow() == hang:
            self._hien_xem_truoc()
        else:
            self.bang.setCurrentCell(hang, _COT_CAU)
        self.bang.scrollToItem(self.bang.item(hang, _COT_CAU), QAbstractItemView.ScrollHint.EnsureVisible)

    # ---------- chạy ----------

    def dang_chay(self):
        return self.tt.lan is not None and not self.tt.lan.xong

    def _dat_dang_chay(self, dang_chay):
        self.nut_chay.setEnabled(not dang_chay)
        self.nut_dung.setEnabled(dang_chay)
        self.tien_do.setVisible(dang_chay)
        self.ghi_de.setEnabled(not dang_chay)
        self.chi_trong.setEnabled(not dang_chay)

    def _chay(self):
        global _nen
        if self.dang_chay() or mw.col is None:
            return
        if _nen is not None and not _nen.het_op:
            tooltip(f"Lượt trước đang dừng (chờ xong {self.xl.TU} đang làm). Thử lại sau vài giây.", parent=self)
            return
        dong = [d for d in self.dong if self._dang_tich(d)]
        if not dong:
            tooltip("Chưa tích note nào.", parent=self)
            return
        ghi_de = self.ghi_de.isChecked()
        ds = []
        for d in dong:
            for k in d.ds_chu:
                if k not in ds and self._can_lam(k, ghi_de):
                    ds.append(k)
        lan = _LanChay(dong, ds)
        self.tt.lan = _nen = lan
        for k in ds:
            self.kq.pop(k, None)
        for d in self.dong:
            d.trong_luot = False
        for d in dong:
            d.trong_luot = True
            d.con_lai = {k for k in d.ds_chu if k in ds}
            d.loi = []
            d.loi_ghi = False
            d.moi = None
            d.ket_qua = ("Chờ", None)
            self._ve_hang(d)
        self._dat_dang_chay(True)
        self.tien_do.setRange(0, max(1, len(ds)))
        self.tien_do.setValue(0)
        self.trang_thai.setText(
            f"Bắt đầu: {len(ds)} {self.xl.TU} cần tạo GIF / {self.xl.DONG_TU_SVG} SVG cho {len(dong)} note…"
        )
        cfg = dict(self.c, ghi_de_gif=ghi_de)

        def op(col):  # luồng phụ: không đụng tới giao diện
            for k in ds:
                if lan.dung.is_set():
                    break
                mw.taskman.run_on_main(functools.partial(self._bat_dau_chu, lan, k))
                try:
                    kq = self.xl.lam(col, k, cfg)
                except Exception as e:
                    kq = {"gif": False, "svg": False, "khong_co": False, "loi": f"{type(e).__name__}: {e}", "so_net": 0}
                mw.taskman.run_on_main(functools.partial(self._xong_chu, lan, k, kq))

        def thanh_cong(_):
            lan.het_op = True
            self._xong_media(lan)

        def that_bai(loi):
            lan.het_op = True
            self._hong(lan, loi)

        # Không giữ hàng đợi collection: lượt dài (tải mạng) không chặn lưu note / ôn thẻ trong Anki.
        # Ghi media là lệnh backend, an toàn từ luồng phụ.
        QueryOp(parent=mw, op=op, success=thanh_cong).failure(that_bai).without_collection().run_in_background()

    def _bat_dau_chu(self, lan, k):
        if self.tt.da_dong or lan is not self.tt.lan:
            return
        self.dang_lam = k
        self.trang_thai.setText(f"Đang tạo {k} ({lan.da_lam + 1}/{len(lan.ds_chu)})…")
        hang = [h for h in self.chua.get(k, []) if self.dong[h].trong_luot]
        for h in hang:
            self.dong[h].ket_qua = (f"Đang tạo {k}…", _MAU_CHO)
            self._ve_hang(self.dong[h])
        if self.theo_doi.isChecked() and hang:
            self._theo(hang[0])
        elif self.bang.currentRow() in self.chua.get(k, []):
            self._hien_xem_truoc()

    def _xong_chu(self, lan, k, kq):
        if self.tt.da_dong or lan is not self.tt.lan:
            return
        self.kq[k] = kq
        self.co[k] = self.xl.co_file(self.thu_muc, k)
        self.dang_lam = None
        lan.da_lam += 1
        self.tien_do.setValue(lan.da_lam)
        for h in self.chua.get(k, []):
            d = self.dong[h]
            if d.trong_luot:
                d.con_lai.discard(k)
                if kq["loi"]:
                    d.loi.append(k)
                if d.con_lai:
                    d.ket_qua = (f"Chờ (còn {len(d.con_lai)} {self.xl.TU})", None)
                elif d.loi:
                    d.ket_qua = (f"Lỗi tải {''.join(d.loi)}: chưa điền", _MAU_LOI)
                else:
                    d.ket_qua = ("Đủ ảnh, chờ điền", _MAU_CHO)
            self._ve_hang(d)
        if self.bang.currentRow() in self.chua.get(k, []):
            self._hien_xem_truoc()

    def _hong(self, lan, loi):
        lan.xong = True
        if self.tt.da_dong or lan is not self.tt.lan:
            return
        self.dang_lam = None
        self._dat_dang_chay(False)
        for d in lan.dong:
            d.ket_qua = ("Lỗi: chưa điền", _MAU_LOI)
            self._ve_hang(d)
        self.trang_thai.setText(f"Lỗi: {loi}")

    def _bam_dung(self):
        if self.dang_chay():
            self.tt.lan.dung.set()
            self.nut_dung.setEnabled(False)
            self.trang_thai.setText(f"Đang dừng: chờ xong {self.xl.TU} đang làm…")

    def _xong_media(self, lan):
        if self.tt.da_dong or lan is not self.tt.lan:
            lan.xong = True
            return
        self.dang_lam = None
        chi_trong = self.chi_trong.isChecked()
        notes, cho_ghi = [], []
        so_dien_add = 0
        for d in lan.dong:
            if d.con_lai:
                d.ket_qua = ("Đã dừng: chưa điền", _MAU_NHAT)
                continue
            if d.loi:
                continue
            moi_tao = "".join(k for k in d.ds_chu if (self.kq.get(k) or {}).get("gif"))
            them = f" · mới tạo GIF {moi_tao}" if moi_tao else ""
            khong_co = "".join(k for k in d.ds_chu if not any(self.co[k]))
            if khong_co:
                them += f" · thiếu {khong_co} ({self.xl.NGUON_NET} không có)"
            gia_tri = self.xl.gia_tri(d.ds_chu, self.co)
            if not gia_tri:
                d.ket_qua = (f"{self.xl.NGUON_NET} không có nét: chưa điền", _MAU_LOI)
                continue
            note = d.note
            if note.id:  # note trong collection (kể cả note của cửa sổ Add vừa được thêm)
                try:
                    note = mw.col.get_note(note.id)
                except NotFoundError:
                    d.ket_qua = ("Note đã bị xoá", _MAU_LOI)
                    continue
            elif self.editor is None or self.editor.note is not note:
                d.ket_qua = ("Cửa sổ Add đã sang note khác: chưa điền", _MAU_LOI)
                continue
            dich = d.dich
            if dich not in note:
                d.ket_qua = (f"Không có trường {dich}", _MAU_LOI)
                continue
            if note[dich] == gia_tri:
                d.cu = gia_tri
                d.ket_qua = ("Đã đúng sẵn" + them, _MAU_MOI)
                continue
            if chi_trong and not self.xl.la_trong(note[dich]):
                d.ket_qua = ("Giữ nguyên: đã có nội dung" + them, _MAU_NHAT)
                continue
            note[dich] = gia_tri
            d.moi = gia_tri
            if note.id:
                notes.append(note)
                cho_ghi.append((d, gia_tri, them))
                d.ket_qua = ("Đang ghi…", _MAU_CHO)
            else:  # note chưa lưu của cửa sổ Add: sửa thẳng note của trình sửa thẻ rồi nạp lại
                d.cu = gia_tri
                d.ket_qua = ("Đã điền" + them, _MAU_MOI)
                so_dien_add += 1
                ed = self.editor
                nap_lai = getattr(ed, "loadNoteKeepingFocus", None) or getattr(ed, "reload_note", None)
                if nap_lai and getattr(ed, "web", None) is not None:
                    nap_lai()
        for d in lan.dong:
            self._ve_hang(d)
        if not notes:
            self._ket_thuc(lan, so_dien_add)
            return

        def xong(_):
            for d, gia_tri, them in cho_ghi:
                d.cu = gia_tri
                d.ket_qua = ("Đã điền" + them, _MAU_MOI)
            lan.xong = True
            if not self.tt.da_dong:
                self._ket_thuc(lan, so_dien_add + len(cho_ghi), hoan_tac=True)

        def loi_ghi(loi):
            for d, _gia_tri, _them in cho_ghi:
                d.moi = None
                d.loi_ghi = True
                d.ket_qua = (f"Lỗi ghi note: {loi}", _MAU_LOI)
            lan.xong = True
            if not self.tt.da_dong:
                self._ket_thuc(lan, so_dien_add, f"lỗi ghi note: {loi}")

        update_notes(parent=self, notes=notes).success(xong).failure(loi_ghi).run_in_background()

    def _ket_thuc(self, lan, so_dien, loi_ghi=None, hoan_tac=False):
        lan.xong = True
        self.dang_lam = None
        self._dat_dang_chay(False)
        for d in lan.dong:  # note xong thì bỏ tích; note dừng giữa chừng / lỗi giữ tích để chạy lại
            self._ve_hang(d, dat_tich=True)
            o = self.bang.item(d.hang, _COT_CHON)
            if o.flags() & Qt.ItemFlag.ItemIsUserCheckable:
                chay_lai = bool(d.con_lai or d.loi or d.loi_ghi)
                o.setCheckState(Qt.CheckState.Checked if chay_lai else Qt.CheckState.Unchecked)
        kq = [self.kq.get(k) or {} for k in lan.ds_chu]
        phan = [
            f"Tạo {sum(1 for r in kq if r.get('gif'))} GIF",
            f"{self.xl.DONG_TU_SVG} {sum(1 for r in kq if r.get('svg'))} SVG",
            f"điền {so_dien} note",
        ]
        loi = "".join(k for k in lan.ds_chu if (self.kq.get(k) or {}).get("loi"))
        if loi:
            phan.append(f"lỗi tải: {loi}")
        khong_co = "".join(k for k in lan.ds_chu if (self.kq.get(k) or {}).get("khong_co"))
        if khong_co:
            phan.append(f"{self.xl.NGUON_NET} không có: {khong_co}")
        if loi_ghi:
            phan.append(loi_ghi)
        chu = ("Đã dừng. " if lan.dung.is_set() else "Xong. ") + ", ".join(phan) + "."
        if hoan_tac:
            chu += " Hoàn tác: Edit > Undo."
        self.trang_thai.setText(chu)
        self._cap_nhat_thong_tin()
        self._hien_xem_truoc()

    # ---------- đóng ----------

    def reject(self):
        if self.dang_chay() and not askUser(
            "Đang tạo GIF. Dừng và đóng cửa sổ? Các note chưa điền sẽ giữ nguyên.", parent=self
        ):
            return
        super().reject()

    def done(self, r):
        self.tt.dong()
        saveGeom(self, self.xl.khoa)
        saveSplitter(self.chia, self.xl.khoa)
        super().done(r)
