"""Cửa sổ "Điền thẻ bằng Claude": chọn trường cần điền, chạy Claude cho các thẻ đã chọn,
xem trước kết quả rồi mới ghi vào thẻ."""

import functools
import html
import os
import queue
import re
import threading
import time

from anki.errors import NotFoundError
from anki.utils import ids2str, is_win
from aqt import mw
from aqt.operations.note import update_notes
from aqt.qt import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QEvent,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QSpinBox,
    QSplitter,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QTextBrowser,
    QTimer,
    QVBoxLayout,
    QWidget,
    Qt,
    qconnect,
)
from aqt.utils import (
    askUser,
    restoreGeom,
    restoreSplitter,
    saveGeom,
    saveSplitter,
    showWarning,
    tooltip,
)

_THU_MUC = os.path.dirname(os.path.abspath(__file__))
_PROMPT = os.path.join(_THU_MUC, "prompt.md")
_TEN_KICH_THUOC = "claude_dien_the"
MODEL_GOI_Y = ["claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5"]
EFFORT = ["low", "medium", "high", "xhigh", "max"]
HUONG_DAN_KEY = (
    "Bấm «Đăng nhập» ở đầu cửa sổ để đăng nhập bằng trình duyệt, hoặc «Dùng API key…»."
)
_RE_THE_TRU_ANH = re.compile(r"<(?!img\b)[^>]*>", re.IGNORECASE)
_RE_KHOANG_TRANG = re.compile(r"\s+")
_COT_CHON, _COT_THE, _COT_TRANG_THAI = 0, 1, 2
_KHOA_COT = "claude_dien_the_cot"  # {tên cột: độ rộng} trong profile, nhớ độ rộng đã kéo
_RONG_MAC_DINH = {"": 28, "Thẻ": 200, "Trạng thái": 150}  # cột trường: 180
_MAU_LOI = "#e53935"
_MAU_MOI = "#43a047"
_MAU_CHO = "#fb8c00"

_dang_mo = None


def mo(browser, nids, cau_hinh, luu_cau_hinh):
    """Mở cửa sổ cho các thẻ đã chọn; chỉ giữ một cửa sổ mỗi lúc."""
    global _dang_mo
    if _dang_mo is not None:
        if _dang_mo.dang_chay():
            _dang_mo.raise_()
            _dang_mo.activateWindow()
            tooltip("Cửa sổ Claude đang chạy: chờ xong hoặc bấm Dừng.", parent=_dang_mo)
            return
        if not _dang_mo.close():  # người dùng không muốn bỏ kết quả chưa áp dụng
            _dang_mo.raise_()
            return
    hop_thoai = HopThoaiClaude(browser, nids, cau_hinh, luu_cau_hinh)
    qconnect(hop_thoai.destroyed, functools.partial(_da_huy, hop_thoai))
    _dang_mo = hop_thoai
    hop_thoai.show()


def dong():
    """Đóng ngay, không hỏi (khi đóng profile)."""
    if _dang_mo is not None:
        _dang_mo.done(0)


def _da_huy(hop_thoai, *_):
    global _dang_mo
    if _dang_mo is hop_thoai:
        _dang_mo = None


def doc_prompt():
    """Prompt add-on đang dùng (prompt.md)."""
    if not os.path.exists(_PROMPT):
        return ""
    with open(_PROMPT, encoding="utf-8") as f:
        return f.read()


def _luu_prompt(noi_dung):
    with open(_PROMPT, "w", encoding="utf-8") as f:
        f.write(noi_dung)


def la_trong(noi_dung):
    """Trường chỉ có khoảng trắng, &nbsp; hoặc thẻ HTML rỗng (ảnh vẫn tính là có nội dung)."""
    return not _RE_THE_TRU_ANH.sub("", noi_dung).replace("&nbsp;", "").strip()


def _chu_thuan(noi_dung):
    """Một dòng chữ để hiện trong bảng."""
    text = _RE_THE_TRU_ANH.sub(" ", noi_dung).replace("&nbsp;", " ")
    return _RE_KHOANG_TRANG.sub(" ", html.unescape(text)).strip()


_CHUOT = (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease, QEvent.Type.MouseButtonDblClick)


class _CanGiua(QStyledItemDelegate):
    """Căn giữa nội dung mọi ô của bảng. Qt luôn vẽ ô vuông tích sát trái, nên ô chỉ có ô tích
    (cột chọn) được vẽ và bấm ở giữa ô."""

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        option.displayAlignment = Qt.AlignmentFlag.AlignCenter

    def _o_tich(self, option, index):
        """(option đã nạp, khung ô tích giữa ô); khung None nếu ô có chữ hoặc không có ô tích."""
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
        # nền, màu chọn, khung focus như thường, chỉ bỏ ô tích sát trái
        opt.features &= ~QStyleOptionViewItem.ViewItemFeature.HasCheckIndicator
        kieu.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, opt.widget)
        # rồi vẽ ô tích giữa ô, như Qt vẽ trong CE_ItemViewItem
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
    """Trạng thái chung giữa cửa sổ và các luồng phụ (không phải đối tượng Qt)."""

    def __init__(self):
        self.da_dong = False
        self.chay = None  # _LanChay đang chạy hoặc vừa chạy

    def dong(self, *_):
        self.da_dong = True
        if self.chay is not None:
            self.chay.dung.set()


class _Viec:
    """Một thẻ trong lượt chạy."""

    def __init__(self, nid, hang, ten, noi_dung, can_dien):
        self.nid = nid
        self.hang = hang  # dòng trong bảng
        self.ten = ten  # chữ hiển thị của thẻ
        self.noi_dung = noi_dung  # {trường: nội dung lúc bấm Chạy}
        self.can_dien = can_dien  # các trường nhờ Claude điền
        self.trang_thai = "Chờ" if can_dien else "Bỏ qua: không có trường cần điền"
        self.ket_qua = None  # {trường: nội dung mới}
        self.loi = None
        self.da_ghi = False
        self.bat_dau_luc = None  # time.monotonic() lúc bắt đầu gọi
        self.giai_doan = ""
        self.nghi = 0  # số ký tự suy nghĩ đã nhận
        self.viet = 0  # số ký tự trả lời đã nhận
        self.suy_nghi = ""  # bản tóm tắt suy nghĩ của Claude cho thẻ này

    def co_ket_qua(self):
        return bool(self.ket_qua) and any(self.ket_qua.values())


class _LanChay:
    def __init__(self, goi, bat_dau, nhan):
        self.goi = goi  # gọi Claude cho một việc (chạy ở luồng phụ)
        self.bat_dau = bat_dau  # báo việc bắt đầu (chạy ở luồng chính)
        self.nhan = nhan  # nhận kết quả (chạy ở luồng chính)
        self.dung = threading.Event()
        self.hang_doi = queue.Queue()
        self.con_lai = 0
        self.tong = 0
        self.xong = False
        self.bat_dau_luc = time.monotonic()


def _tho(chay):
    """Luồng phụ: lấy việc trong hàng đợi, gọi Claude, gửi kết quả về luồng chính."""
    while not chay.dung.is_set():
        try:
            viec = chay.hang_doi.get_nowait()
        except queue.Empty:
            return
        mw.taskman.run_on_main(functools.partial(chay.bat_dau, chay, viec))
        try:
            kq, loi = chay.goi(viec, chay.dung), None
        except Exception as e:  # mọi lỗi đều được báo lên giao diện
            kq, loi = None, e
        mw.taskman.run_on_main(functools.partial(chay.nhan, chay, viec, kq, loi))


def _chay_nen(viec, bao):
    """Chạy viec() ở luồng phụ rồi gọi bao(kết quả hoặc lỗi) ở luồng chính."""

    def chay():
        try:
            kq = viec()
        except Exception as e:  # báo lên giao diện thay vì mất trong luồng phụ
            kq = e
        mw.taskman.run_on_main(functools.partial(bao, kq))

    threading.Thread(target=chay, daemon=True).start()


def _kiem_tra_tai_khoan(api_key):
    """(nguồn đăng nhập, tên tài khoản, dùng được không, lý do). Có gọi models.list miễn phí."""
    from . import claude, dang_nhap

    nguon = claude.nguon_dang_nhap(api_key)
    if nguon is None:
        return None, "", False, ""
    ai = dang_nhap.ten_tai_khoan() if nguon == "profile" else ""
    ok, ly_do = claude.kiem_tra_tai_khoan(api_key)
    return nguon, ai, ok, ly_do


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


class HopThoaiClaude(QDialog):
    def __init__(self, browser, nids, cau_hinh, luu_cau_hinh):
        super().__init__(browser)
        du_ba_nut(self)
        self.nids = list(nids)
        self.c = cau_hinh
        self.luu_cau_hinh = luu_cau_hinh
        self.tt = _TrangThai()
        self.viec = []  # [_Viec] của lượt chạy gần nhất, theo thứ tự dòng
        self.cot_truong = []  # các trường đang hiện thành cột
        self.chi_trong_luc_chay = True
        self.token = {"vao": 0, "cache": 0, "ra": 0}
        self.tk_lan = 0  # lần kiểm tra tài khoản mới nhất
        self.dong_ho = QTimer(self)  # cập nhật thời gian chạy mỗi giây
        qconnect(self.dong_ho.timeout, self._cap_nhat_dong_ho)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(f"Điền thẻ bằng Claude — {len(self.nids)} thẻ")
        self._dung_giao_dien()
        self._hien_the_da_chon()
        self.resize(1000, 720)
        restoreGeom(self, _TEN_KICH_THUOC)
        restoreSplitter(self.chia, _TEN_KICH_THUOC)
        qconnect(self.destroyed, self.tt.dong)
        self._cap_nhat_tai_khoan()

    # ---------- dựng giao diện ----------

    def _dung_giao_dien(self):
        c = self.c
        self.tk_nhan = QLabel()
        self.tk_nhan.setWordWrap(True)
        qconnect(self.tk_nhan.linkActivated, lambda _url: self._dang_nhap())
        self.nut_dang_nhap = QPushButton("Đăng nhập")
        self.nut_dang_xuat = QPushButton("Đăng xuất")
        self.nut_key = QPushButton("Dùng API key…")
        self.nut_bo_key = QPushButton("Bỏ API key")
        hang_tk = QHBoxLayout()
        hang_tk.addWidget(self.tk_nhan, 1)
        for nut, ham in (
            (self.nut_dang_nhap, self._bam_dang_nhap),
            (self.nut_dang_xuat, self._dang_xuat),
            (self.nut_key, self._nhap_key),
            (self.nut_bo_key, self._bo_key),
        ):
            nut.setAutoDefault(False)
            nut.setVisible(False)
            qconnect(nut.clicked, ham)
            hang_tk.addWidget(nut)
        nhom = QGroupBox("Trường cần điền")
        luoi = QGridLayout(nhom)
        da_chon = set(c.get("truong_chon") or [ten for ten, _ in c["truong"]])
        self.o_chon = {}
        for i, (ten, mo_ta) in enumerate(c["truong"]):
            o = QCheckBox(f"{ten}  ·  {mo_ta}")
            o.setChecked(ten in da_chon)
            luoi.addWidget(o, i // 2, i % 2)
            self.o_chon[ten] = o

        self.chi_trong = QCheckBox("Chỉ điền trường đang trống")
        self.chi_trong.setChecked(bool(c.get("chi_dien_truong_trong", True)))
        self.model = QComboBox()
        self.model.setEditable(True)
        self.model.addItems(MODEL_GOI_Y)
        self.model.setCurrentText(c["model"])
        self.effort = QComboBox()
        self.effort.addItems(EFFORT)
        self.effort.setCurrentText(c["effort"])
        self.so_luong = QSpinBox()
        self.so_luong.setRange(1, 20)
        self.so_luong.setValue(int(c["so_luong_song_song"]))
        tuy_chon = QHBoxLayout()
        tuy_chon.addWidget(self.chi_trong)
        tuy_chon.addStretch()
        for nhan, o in (("Model", self.model), ("Effort", self.effort), ("Song song", self.so_luong)):
            tuy_chon.addWidget(QLabel(nhan))
            tuy_chon.addWidget(o)

        self.yeu_cau = QLineEdit()
        self.yeu_cau.setPlaceholderText(
            "Yêu cầu thêm cho lần chạy này (tuỳ chọn), vd: dịch tiếng Việt giọng thân mật"
        )

        self.bang = QTableWidget()
        self.bang.setItemDelegate(_CanGiua(self.bang))
        self.bang.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.bang.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bang.verticalHeader().hide()
        qconnect(self.bang.itemSelectionChanged, self._hien_chi_tiet)
        self.chi_tiet = QTextBrowser()
        self.nghi_nhan = QLabel("<b>Claude đang nghĩ</b>")
        self.o_nghi = QPlainTextEdit()
        self.o_nghi.setReadOnly(True)
        self.o_nghi.setPlaceholderText(
            "Suy nghĩ của Claude (bản tóm tắt) hiện ở đây khi chạy. Bấm vào một thẻ để xem của thẻ đó."
        )
        khung_nghi = QWidget()
        bo_cuc_nghi = QVBoxLayout(khung_nghi)
        bo_cuc_nghi.setContentsMargins(0, 0, 0, 0)
        bo_cuc_nghi.addWidget(self.nghi_nhan)
        bo_cuc_nghi.addWidget(self.o_nghi)
        self.viec_nghi = None  # thẻ đang hiện trong khung suy nghĩ
        self.chia = QSplitter(Qt.Orientation.Vertical)
        self.chia.addWidget(self.bang)
        self.chia.addWidget(khung_nghi)
        self.chia.addWidget(self.chi_tiet)

        self.o_prompt = QPlainTextEdit()
        self.o_prompt.setPlainText(doc_prompt())
        nut_luu_prompt = QPushButton("Lưu prompt")
        qconnect(nut_luu_prompt.clicked, self._luu_prompt)
        trang_prompt = QWidget()
        bo_cuc_prompt = QVBoxLayout(trang_prompt)
        bo_cuc_prompt.addWidget(
            QLabel(
                "Prompt gửi kèm mọi thẻ. Danh sách trường và cách trả lời JSON do add-on tự thêm vào cuối."
            )
        )
        bo_cuc_prompt.addWidget(self.o_prompt)
        hang_nut_prompt = QHBoxLayout()
        hang_nut_prompt.addStretch()
        hang_nut_prompt.addWidget(nut_luu_prompt)
        bo_cuc_prompt.addLayout(hang_nut_prompt)

        self.tab = QTabWidget()
        self.tab.addTab(self.chia, "Kết quả")
        self.tab.addTab(trang_prompt, "Prompt")

        self.tien_do = QProgressBar()
        self.tien_do.setVisible(False)
        self.trang_thai = QLabel()
        self.nut_chay = QPushButton("Chạy")
        self.nut_dung = QPushButton("Dừng")
        self.nut_ap_dung = QPushButton("Áp dụng vào thẻ")
        nut_dong = QPushButton("Đóng")
        for nut, ham in (
            (self.nut_chay, self._chay),
            (self.nut_dung, self._bam_dung),
            (self.nut_ap_dung, self._ap_dung),
            (nut_dong, self.close),
        ):
            nut.setAutoDefault(False)
            qconnect(nut.clicked, ham)
        self.nut_dung.setEnabled(False)
        self.nut_ap_dung.setEnabled(False)
        hang_duoi = QHBoxLayout()
        hang_duoi.addWidget(self.tien_do)
        hang_duoi.addWidget(self.trang_thai, 1)
        for nut in (self.nut_chay, self.nut_dung, self.nut_ap_dung, nut_dong):
            hang_duoi.addWidget(nut)

        bo_cuc = QVBoxLayout(self)
        bo_cuc.addLayout(hang_tk)
        bo_cuc.addWidget(nhom)
        bo_cuc.addLayout(tuy_chon)
        bo_cuc.addWidget(self.yeu_cau)
        bo_cuc.addWidget(self.tab, 1)
        bo_cuc.addLayout(hang_duoi)

    def _hien_the_da_chon(self):
        ten_the = self._ten_the()
        self.viec = []
        self.cot_truong = []
        self._dat_cot()
        self.bang.setRowCount(len(self.nids))
        for hang, nid in enumerate(self.nids):
            self.bang.setItem(hang, _COT_THE, QTableWidgetItem(ten_the.get(nid, str(nid))))
        self.chi_tiet.setHtml(
            "Chọn trường cần điền rồi bấm <b>Chạy</b>. Kết quả hiện ở đây để xem trước;"
            " chỉ khi bấm <b>Áp dụng vào thẻ</b> thì thẻ mới bị sửa (hoàn tác được bằng Edit > Undo)."
        )

    def _ten_the(self):
        """{nid: chữ hiển thị}, lấy từ trường sắp xếp của thẻ."""
        return {
            nid: _chu_thuan(str(sfld))[:80]
            for nid, sfld in mw.col.db.all(
                f"select id, sfld from notes where id in {ids2str(self.nids)}"
            )
        }

    def _nho_cot(self):
        """Ghi độ rộng các cột đang có (theo tên cột) vào profile."""
        rong = dict(mw.pm.profile.get(_KHOA_COT) or {})
        for cot in range(self.bang.columnCount()):
            o = self.bang.horizontalHeaderItem(cot)
            if o is not None:
                rong[o.text()] = self.bang.columnWidth(cot)
        mw.pm.profile[_KHOA_COT] = rong

    def _dat_cot(self):
        self._nho_cot()  # giữ độ rộng vừa kéo trước khi dựng lại cột
        ten_cot = ["", "Thẻ", "Trạng thái", *self.cot_truong]
        self.bang.setColumnCount(len(ten_cot))
        self.bang.setHorizontalHeaderLabels(ten_cot)
        rong = mw.pm.profile.get(_KHOA_COT) or {}
        for cot, ten in enumerate(ten_cot):  # mọi cột kéo giãn được (Interactive mặc định)
            self.bang.setColumnWidth(cot, rong.get(ten, _RONG_MAC_DINH.get(ten, 180)))

    # ---------- chạy ----------

    def dang_chay(self):
        return self.tt.chay is not None and not self.tt.chay.xong

    def _con_ket_qua_chua_ghi(self):
        return any(v.co_ket_qua() and not v.da_ghi for v in self.viec)

    def _chay(self):
        if mw.col is None:
            return
        chon = [ten for ten, _ in self.c["truong"] if self.o_chon[ten].isChecked()]
        if not chon:
            tooltip("Chọn ít nhất một trường cần điền.", parent=self)
            return
        if self._con_ket_qua_chua_ghi() and not askUser(
            "Kết quả lần trước chưa áp dụng vào thẻ sẽ bị thay. Chạy lại?", parent=self
        ):
            return
        try:
            from . import claude
        except Exception as e:
            showWarning(f"Không tải được thư viện Claude: {e}", parent=self)
            return
        api_key = self._api_key()
        if claude.nguon_dang_nhap(api_key) is None and not self._dang_nhap(
            "Cần đăng nhập Claude trước khi chạy"
        ):
            return

        model = self.model.currentText().strip() or MODEL_GOI_Y[0]
        effort = self.effort.currentText()
        chi_trong = self.chi_trong.isChecked()
        self.c.update(
            model=model,
            effort=effort,
            so_luong_song_song=self.so_luong.value(),
            truong_chon=chon,
            chi_dien_truong_trong=chi_trong,
        )
        self.luu_cau_hinh(self.c)
        prompt = self.o_prompt.toPlainText()
        if prompt != doc_prompt():
            _luu_prompt(prompt)

        try:
            client = claude.tao_client(api_key)
        except Exception as e:
            showWarning(f"Không khởi tạo được Claude: {e}\n\n{HUONG_DAN_KEY}", parent=self)
            return

        truong = [tuple(t) for t in self.c["truong"]]
        ten_the = self._ten_the()
        self.viec = []
        for hang, nid in enumerate(self.nids):
            try:
                note = mw.col.get_note(nid)
            except NotFoundError:
                viec = _Viec(nid, hang, ten_the.get(nid, str(nid)), {}, [])
                viec.trang_thai = "Bỏ qua: thẻ đã bị xoá"
                self.viec.append(viec)
                continue
            noi_dung = {ten: note[ten] for ten, _ in truong if ten in note}
            can_dien = [
                ten
                for ten in chon
                if ten in noi_dung and (not chi_trong or la_trong(noi_dung[ten]))
            ]
            self.viec.append(_Viec(nid, hang, ten_the.get(nid, ""), noi_dung, can_dien))

        self.cot_truong = chon
        self.chi_trong_luc_chay = chi_trong
        self.bang.clearSelection()
        self.bang.setCurrentCell(-1, -1)
        self._hien_suy_nghi(None)
        self.token = {"vao": 0, "cache": 0, "ra": 0}
        self._dat_cot()
        for viec in self.viec:
            self._ve_hang(viec)
        self._hien_chi_tiet()

        system = claude.tao_system(prompt, truong)
        schema = claude.tao_schema([(t, m) for t, m in truong if t in chon])
        yeu_cau = self.yeu_cau.text()

        def goi(viec, dung):  # chạy ở luồng phụ: không đụng tới Qt hay collection
            tin_nhan = claude.tao_tin_nhan(viec.noi_dung, truong, viec.can_dien, yeu_cau)

            def tien_do(*thong_tin):
                mw.taskman.run_on_main(functools.partial(self._tien_do, chay, viec, *thong_tin))

            return claude.dien_mot_the(
                client, model, effort, system, schema, tin_nhan, viec.can_dien, dung, tien_do
            )

        chay = _LanChay(goi, self._bat_dau_viec, self._nhan_ket_qua)
        for viec in self.viec:
            if viec.can_dien:
                chay.hang_doi.put(viec)
        chay.con_lai = chay.tong = chay.hang_doi.qsize()
        if chay.con_lai == 0:
            self.trang_thai.setText("Không có trường nào cần điền.")
            return
        self.tt.chay = chay
        self.tien_do.setRange(0, chay.con_lai)
        self.tien_do.setValue(0)
        self._dat_dang_chay(True)
        self.tab.setCurrentIndex(0)
        for _ in range(min(self.so_luong.value(), chay.con_lai)):
            threading.Thread(target=_tho, args=(chay,), daemon=True).start()

    def _bat_dau_viec(self, chay, viec):
        if self.tt.da_dong or chay is not self.tt.chay:
            return
        viec.trang_thai = "Đang chạy…"
        viec.bat_dau_luc = time.monotonic()
        viec.giai_doan = "đang kết nối"
        self._ve_trang_thai(viec)

    def _tien_do(self, chay, viec, giai_doan, nghi, viet, moi=""):
        if self.tt.da_dong or chay is not self.tt.chay or viec.trang_thai != "Đang chạy…":
            return
        viec.giai_doan, viec.nghi, viec.viet = giai_doan, nghi, viet
        self._ve_trang_thai(viec)
        if moi:
            viec.suy_nghi += moi
            if self.viec_nghi is None and not 0 <= self.bang.currentRow() < len(self.viec):
                self._hien_suy_nghi(viec)  # chưa chọn thẻ nào: theo thẻ đang chạy
            elif self.viec_nghi is viec:
                thanh = self.o_nghi.verticalScrollBar()
                o_cuoi = thanh.value() >= thanh.maximum() - 4
                con_tro = self.o_nghi.textCursor()
                con_tro.movePosition(con_tro.MoveOperation.End)
                con_tro.insertText(moi)
                if o_cuoi:
                    thanh.setValue(thanh.maximum())

    def _hien_suy_nghi(self, viec):
        self.viec_nghi = viec
        if viec is None:
            self.nghi_nhan.setText("<b>Claude đang nghĩ</b>")
            self.o_nghi.clear()
            return
        dang = viec.trang_thai == "Đang chạy…"
        ten = html.escape(viec.ten or str(viec.nid))
        self.nghi_nhan.setText(f"<b>{'Claude đang nghĩ' if dang else 'Suy nghĩ của Claude'}</b> · {ten}")
        self.o_nghi.setPlainText(viec.suy_nghi or ("" if dang else "(không có)"))
        thanh = self.o_nghi.verticalScrollBar()
        thanh.setValue(thanh.maximum())

    def _chu_dang_chay(self, viec):
        giay = int(time.monotonic() - (viec.bat_dau_luc or time.monotonic()))
        phan = [viec.giai_doan or "đang chạy", f"{giay}s"]
        if viec.nghi:
            phan.append(f"nghĩ {viec.nghi:,} ký tự")
        if viec.viet:
            phan.append(f"viết {viec.viet:,} ký tự")
        return " · ".join(phan)

    def _cap_nhat_dong_ho(self):
        chay = self.tt.chay
        if self.tt.da_dong or chay is None or chay.xong:
            self.dong_ho.stop()
            return
        dang = [v for v in self.viec if v.trang_thai == "Đang chạy…"]
        for v in dang:
            self._ve_trang_thai(v)
        xong = chay.tong - chay.con_lai
        giay = int(time.monotonic() - chay.bat_dau_luc)
        self.trang_thai.setText(
            f"Đang chạy {giay // 60}:{giay % 60:02d} · xong {xong}/{chay.tong} thẻ"
            f" · đang gọi {len(dang)} · {self._chu_token()}"
        )

    def _nhan_ket_qua(self, chay, viec, kq, loi):
        if self.tt.da_dong or chay is not self.tt.chay:
            return
        from . import claude

        chay.con_lai -= 1
        dung_het = False
        if loi is not None:
            if isinstance(loi, claude.LoiClaude):
                viec.loi = str(loi) + ("\n\n" + HUONG_DAN_KEY if loi.can_key else "")
                dung_het = loi.dung_het
                if loi.usage is not None:
                    self._cong_token(loi.usage)  # lỗi vẫn tốn token
            else:
                viec.loi = f"{type(loi).__name__}: {loi}"
                dung_het = True
            viec.trang_thai = "Lỗi"
        elif kq is None:
            viec.trang_thai = "Đã dừng"
        else:
            viec.ket_qua, usage = kq
            viec.trang_thai = "Xong" if viec.co_ket_qua() else "Xong (không có nội dung mới)"
            self._cong_token(usage)
        self._ve_hang(viec)
        if viec is self.viec_nghi:
            self._hien_suy_nghi(viec)  # đổi tiêu đề "đang nghĩ" -> "suy nghĩ của Claude"
        self.tien_do.setValue(self.tien_do.maximum() - chay.con_lai)
        if self.bang.currentRow() == viec.hang:
            self._hien_chi_tiet()
        if dung_het and not chay.dung.is_set():
            self._dung_lai(chay)
            if getattr(loi, "can_key", False):
                QTimer.singleShot(0, functools.partial(self._hoi_dang_nhap_lai, str(loi)))
            else:
                showWarning(f"Đã dừng cả lượt chạy vì lỗi:\n\n{viec.loi}", parent=self)
        if chay.con_lai == 0:
            self._ket_thuc(chay)

    def _bam_dung(self):
        if self.dang_chay():
            self._dung_lai(self.tt.chay)

    def _dung_lai(self, chay):
        """Dừng lượt chạy: việc chưa bắt đầu bị huỷ, việc đang gọi sẽ ngắt ở lần nhận dữ liệu tới."""
        chay.dung.set()
        self.nut_dung.setEnabled(False)
        self.trang_thai.setText("Đang dừng…")
        while True:
            try:
                viec = chay.hang_doi.get_nowait()
            except queue.Empty:
                break
            viec.trang_thai = "Đã dừng"
            chay.con_lai -= 1
            self._ve_hang(viec)
        if chay.con_lai == 0:
            self._ket_thuc(chay)

    def _ket_thuc(self, chay):
        if chay.xong:
            return
        chay.xong = True
        self._dat_dang_chay(False)
        xong = sum(1 for v in self.viec if v.co_ket_qua())
        loi = sum(1 for v in self.viec if v.loi)
        self.trang_thai.setText(
            f"Xong {xong} thẻ" + (f", lỗi {loi}" if loi else "") + " · " + self._chu_token()
        )
        self.nut_ap_dung.setEnabled(self._con_ket_qua_chua_ghi())

    def _dat_dang_chay(self, dang_chay):
        self.nut_chay.setEnabled(not dang_chay)
        self.nut_dung.setEnabled(dang_chay)
        self.nut_ap_dung.setEnabled(False)
        self.tien_do.setVisible(dang_chay)
        for o in (*self.o_chon.values(), self.chi_trong, self.model, self.effort, self.so_luong):
            o.setEnabled(not dang_chay)
        if dang_chay:
            self.trang_thai.setText("Đang gọi Claude…")
            self.dong_ho.start(1000)
        else:
            self.dong_ho.stop()

    def _cong_token(self, usage):
        doc = usage.cache_read_input_tokens or 0
        ghi = usage.cache_creation_input_tokens or 0
        self.token["vao"] += (usage.input_tokens or 0) + doc + ghi
        self.token["cache"] += doc
        self.token["ra"] += usage.output_tokens or 0
        if not self.dang_chay():
            self.trang_thai.setText(self._chu_token())

    def _chu_token(self):
        t = self.token
        return f"Token vào {t['vao']:,} (đọc cache {t['cache']:,}) · ra {t['ra']:,}"

    # ---------- bảng kết quả ----------

    def _ve_trang_thai(self, viec):
        chu = self._chu_dang_chay(viec) if viec.trang_thai == "Đang chạy…" else viec.trang_thai
        o = QTableWidgetItem(chu)
        if viec.loi:
            o.setForeground(Qt.GlobalColor.red)
            o.setToolTip(viec.loi)
        self.bang.setItem(viec.hang, _COT_TRANG_THAI, o)

    def _ve_hang(self, viec):
        o_chon = QTableWidgetItem()
        if viec.co_ket_qua() and not viec.da_ghi:
            o_chon.setFlags(
                Qt.ItemFlag.ItemIsUserCheckable
                | Qt.ItemFlag.ItemIsEnabled
                | Qt.ItemFlag.ItemIsSelectable
            )
            o_chon.setCheckState(Qt.CheckState.Checked)
        else:
            o_chon.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
        self.bang.setItem(viec.hang, _COT_CHON, o_chon)
        self.bang.setItem(viec.hang, _COT_THE, QTableWidgetItem(viec.ten))
        self._ve_trang_thai(viec)
        for j, ten in enumerate(self.cot_truong):
            moi = (viec.ket_qua or {}).get(ten, "")
            o = QTableWidgetItem(_chu_thuan(moi))
            o.setToolTip(moi)
            self.bang.setItem(viec.hang, 3 + j, o)

    def _hien_chi_tiet(self):
        hang = self.bang.currentRow()
        if not 0 <= hang < len(self.viec):
            return
        viec = self.viec[hang]
        if viec is not self.viec_nghi:
            self._hien_suy_nghi(viec)
        phan = [f"<h3>{html.escape(viec.ten or str(viec.nid))}</h3>"]
        if viec.loi:
            loi = html.escape(viec.loi).replace("\n", "<br>")
            phan.append(f"<p style='color:{_MAU_LOI}'>{loi}</p>")
        for ten in self.cot_truong:
            dong = [f"<b>{html.escape(ten)}</b>"]
            if ten not in viec.noi_dung:
                dong.append("<i>(kiểu thẻ này không có trường này)</i>")
            else:
                cu = viec.noi_dung[ten]
                dong.append("Cũ: " + ("<i>(trống)</i>" if la_trong(cu) else cu))
                moi = (viec.ket_qua or {}).get(ten, "")
                if moi:
                    dong.append(f"Mới: <span style='color:{_MAU_MOI}'>{moi}</span>")
                elif ten not in viec.can_dien:
                    dong.append("<i>(không điền: đã có nội dung)</i>")
            phan.append("<p>" + "<br>".join(dong) + "</p>")
        self.chi_tiet.setHtml("".join(phan))

    # ---------- áp dụng ----------

    def _ap_dung(self):
        if mw.col is None:
            return
        notes, da_doi, giu_nguyen = [], [], 0
        for viec in self.viec:
            o = self.bang.item(viec.hang, _COT_CHON)
            if (
                not viec.co_ket_qua()
                or viec.da_ghi
                or o is None
                or o.checkState() != Qt.CheckState.Checked
            ):
                continue
            try:
                note = mw.col.get_note(viec.nid)
            except NotFoundError:
                continue
            doi = False
            for ten, gia_tri in viec.ket_qua.items():
                if not gia_tri or ten not in note:
                    continue
                if self.chi_trong_luc_chay and not la_trong(note[ten]):
                    giu_nguyen += 1  # đã có người điền trong lúc chờ: không ghi đè
                    continue
                if note[ten] != gia_tri:
                    note[ten] = gia_tri
                    doi = True
            if doi:
                notes.append(note)
                da_doi.append(viec)
        if not notes:
            them = f" ({giu_nguyen} trường đã có nội dung nên giữ nguyên)" if giu_nguyen else ""
            tooltip(f"Không có thẻ nào cần ghi{them}.", parent=self)
            return

        def xong(_):
            for viec in da_doi:
                viec.da_ghi = True
                viec.trang_thai = "Đã ghi vào thẻ"
                if not self.tt.da_dong:
                    self._ve_hang(viec)
            if self.tt.da_dong:
                return
            self.nut_ap_dung.setEnabled(self._con_ket_qua_chua_ghi())
            them = f" ({giu_nguyen} trường đã có nội dung nên giữ nguyên)" if giu_nguyen else ""
            tooltip(
                f"Đã ghi {len(notes)} thẻ{them}. Hoàn tác: Edit > Undo.", parent=self
            )

        update_notes(parent=self, notes=notes).success(xong).run_in_background()

    # ---------- tài khoản ----------

    def _api_key(self):
        return str(self.c.get("api_key") or "").strip()

    def _cap_nhat_tai_khoan(self):
        """Kiểm tra tài khoản ở luồng phụ rồi hiện lên dòng đầu cửa sổ."""
        self.tk_lan += 1
        self._hien_tai_khoan("dang_kiem_tra")
        _chay_nen(
            functools.partial(_kiem_tra_tai_khoan, self._api_key()),
            functools.partial(self._nhan_tai_khoan, self.tk_lan),
        )

    def _nhan_tai_khoan(self, lan, kq):
        if self.tt.da_dong or lan != self.tk_lan:
            return
        if isinstance(kq, Exception):
            self._hien_tai_khoan(None, ly_do=f"{type(kq).__name__}: {kq}")
        else:
            self._hien_tai_khoan(*kq)

    def _hien_tai_khoan(self, nguon, ai="", ok=False, ly_do=""):
        hien = set()
        if nguon == "dang_kiem_tra":
            chu = "Tài khoản Claude: đang kiểm tra…"
        elif nguon is None:
            chu = (
                f"<span style='color:{_MAU_CHO}'>Tài khoản Claude: chưa đăng nhập.</span>"
                " Bấm <a href='dang-nhap'>Đăng nhập</a>: mở trình duyệt, không cần key."
            )
            if ly_do:
                chu += f"<br><small>{html.escape(ly_do)}</small>"
            hien = {self.nut_dang_nhap, self.nut_key}
        else:
            ten = {
                "key": "API key trong Config",
                "env": "biến môi trường ANTHROPIC_API_KEY",
            }.get(nguon) or ai or "đã đăng nhập"
            ten = html.escape(ten)
            if ok:
                chu = f"<span style='color:{_MAU_MOI}'>✓</span> Tài khoản Claude: {ten}"
            elif "kết nối" in ly_do:
                chu = (
                    f"Tài khoản Claude: {ten}"
                    f" <span style='color:{_MAU_CHO}'>(chưa kiểm tra được: {html.escape(ly_do)})</span>"
                )
            else:
                chu = f"<span style='color:{_MAU_LOI}'>✗ Tài khoản Claude: {ten}: {html.escape(ly_do)}</span>"
            if nguon == "profile":
                hien = {self.nut_dang_nhap, self.nut_dang_xuat}
            elif nguon == "key":
                hien = {self.nut_key, self.nut_bo_key}
        self.nut_dang_nhap.setText("Đăng nhập lại" if nguon == "profile" else "Đăng nhập")
        self.nut_key.setText("Đổi API key…" if nguon == "key" else "Dùng API key…")
        for nut in (self.nut_dang_nhap, self.nut_dang_xuat, self.nut_key, self.nut_bo_key):
            nut.setVisible(nut in hien)
        self.tk_nhan.setText(chu)

    def _bam_dang_nhap(self):
        self._dang_nhap()

    def _dang_nhap(self, ly_do=""):
        """Hộp thoại đăng nhập bằng trình duyệt. True nếu đăng nhập xong."""
        from . import dang_nhap

        xong, ai = dang_nhap.dang_nhap(self, ly_do)
        if self.tt.da_dong:
            return xong
        if xong:
            tooltip("Đã đăng nhập Claude" + (f": {ai}" if ai else "") + ".", parent=self)
        self._cap_nhat_tai_khoan()
        return xong

    def _hoi_dang_nhap_lai(self, thong_bao):
        if self.tt.da_dong:
            return
        if self._api_key():
            if askUser(f"Đã dừng cả lượt chạy:\n\n{thong_bao}\n\nĐổi API key ngay?", parent=self):
                self._nhap_key()
            else:
                self._cap_nhat_tai_khoan()
        elif askUser(
            f"Đã dừng cả lượt chạy:\n\n{thong_bao}\n\nĐăng nhập lại Claude ngay (mở trình duyệt)?",
            parent=self,
        ):
            self._dang_nhap()
        else:
            self._cap_nhat_tai_khoan()

    def _dang_xuat(self):
        if not askUser(
            "Đăng xuất tài khoản Claude trên máy này?\n\n"
            "Phiên đăng nhập này dùng chung với CLI `ant` và công cụ khác dùng nó.",
            parent=self,
        ):
            return
        from . import dang_nhap

        self._hien_tai_khoan("dang_kiem_tra")
        _chay_nen(dang_nhap.dang_xuat, self._xong_dang_xuat)

    def _xong_dang_xuat(self, kq):
        if self.tt.da_dong:
            return
        if isinstance(kq, Exception) or not kq[0]:
            ly_do = kq if isinstance(kq, Exception) else kq[1]
            showWarning(f"Đăng xuất không thành công: {ly_do}", parent=self)
        else:
            tooltip("Đã đăng xuất Claude.", parent=self)
        self._cap_nhat_tai_khoan()

    def _nhap_key(self):
        key, ok = QInputDialog.getText(
            self,
            "API key Claude",
            "Dán API key (tạo ở https://platform.claude.com/settings/keys).\n"
            "Key được lưu trong meta.json của add-on: đừng chia sẻ file đó.",
            QLineEdit.EchoMode.Password,
        )
        key = (key or "").strip()
        if not ok or not key:
            return
        self.c["api_key"] = key
        self.luu_cau_hinh(self.c)
        self._cap_nhat_tai_khoan()

    def _bo_key(self):
        if not askUser("Bỏ API key đã lưu trong Config?", parent=self):
            return
        self.c["api_key"] = ""
        self.luu_cau_hinh(self.c)
        self._cap_nhat_tai_khoan()

    # ---------- prompt ----------

    def _luu_prompt(self):
        _luu_prompt(self.o_prompt.toPlainText())
        tooltip("Đã lưu prompt.", parent=self)


    # ---------- đóng ----------

    def reject(self):
        if self.dang_chay() and not askUser(
            "Claude đang chạy. Dừng và đóng cửa sổ?", parent=self
        ):
            return
        if not self.dang_chay() and self._con_ket_qua_chua_ghi() and not askUser(
            "Có kết quả chưa áp dụng vào thẻ. Vẫn đóng?", parent=self
        ):
            return
        super().reject()

    def done(self, r):
        self.tt.dong()
        self._nho_cot()
        saveGeom(self, _TEN_KICH_THUOC)
        saveSplitter(self.chia, _TEN_KICH_THUOC)
        super().done(r)
