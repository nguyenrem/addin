"""Cửa sổ "Tạo audio": chọn trường audio cần tạo cho các note đã chọn, giọng đọc, ngày + số bắt đầu, khoảng lặng,
tốc độ; gọi Google TTS ở luồng phụ, ghi file vào media và [sound:] vào trường (Edit > Undo để hoàn tác).
Cách tạo thứ hai: bản sao file mẫu (ReName.mp3 trong media) đặt tên theo quy tắc của trường, không gọi Google.
Nút "Xoá audio…": bỏ [sound:] ở các trường đang tích, file không còn note nào dùng vào thùng rác media; ô "Xoá xong
tạo lại": tạo lại ngay đúng các trường vừa xoá, theo cách tạo đang chọn. Nút thùng rác cuối mỗi dòng trường: một lần
bấm là xoá xong tạo lại luôn đúng trường đó (tích hay không, ô kia bật hay tắt), không hỏi trừ lượt Google lớn.
Tên file khi tạo lại suy từ các trường audio còn lại của note; note bị xoá hết thì dùng lại cặp số trước lúc xoá
(neo_xoa, giữ tới khi đóng cửa sổ).
Hai tab: Tạo audio (file này) và Đổi tên audio (tab_doi_ten.py: audio có sẵn, tên lạ, đổi theo cùng quy tắc tên).

Lượt chạy (_LanChay) sống độc lập với cửa sổ: đóng cửa sổ khi đang chạy = dừng, file đã tạo vẫn được ghi vào note.
"""

import collections
import functools
import html
import json
import os
import queue
import threading
import time

from anki.utils import is_win, namedtmp
from aqt import mw
from aqt.operations import CollectionOp, QueryOp
from aqt.qt import (
    QCheckBox,
    QComboBox,
    QDate,
    QDateEdit,
    QDialog,
    QDoubleSpinBox,
    QFileDialog,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QIcon,
    QLabel,
    QPlainTextEdit,
    QLineEdit,
    QProgressBar,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QTabWidget,
    QTimer,
    QToolButton,
    QVBoxLayout,
    QWidget,
    Qt,
    qconnect,
)
from aqt.sound import av_player
from aqt.theme import theme_manager
from aqt.utils import askUser, restoreGeom, saveGeom, showWarning, tooltip

from ... import chung
from . import core
from . import google_tts as tts

_USER_FILES = chung.thu_muc_rieng("audio")  # Admin_GenZ/user_files/audio
_FILE_GIONG = os.path.join(_USER_FILES, "giong.json")  # danh sách giọng đã tải: {mã: [[tên, giới]]}
_TEN_KICH_THUOC = "tao_audio"
_ICON_RAC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons", "thung_rac-{}.svg")  # light / dark
_GHI_MOI = 300  # đủ chừng này note có file thì ghi vào note luôn (đỡ mất nếu Anki tắt giữa chừng)
_TOI_DA_DONG_LOI = 300
_HOI_KHI_TU = 200  # tạo từ chừng này file mới trở lên thì hỏi lại trước
_LOI_LIEN_TIEP = 10  # chừng này file lỗi liền nhau (mất mạng, hết hạn mức…) thì dừng cả lượt
_MAU_LOI = "#e53935"
_MAU_PHU = "#757575"
_CHU_THU = {
    "english": "Hello, this is a test.",
    "japanese": "こんにちは、テストです。",
    "vietnamese": "Xin chào, đây là giọng đọc thử.",
    "chinese": "你好，这是测试。",
}

_dang_mo = None  # cửa sổ đang mở
_dang_chay = None  # _LanChay chưa xong (cả khi cửa sổ đã đóng)


def mo(browser, nids, cau_hinh, luu_cau_hinh):
    """Mở cửa sổ cho các note đã chọn; chỉ giữ một cửa sổ mỗi lúc."""
    global _dang_mo
    if _dang_mo is not None:
        doi_ten = _dang_mo.tab_ten.dang_doi
        if _dang_mo.dang_chay() or doi_ten:
            _dang_mo.raise_()
            _dang_mo.activateWindow()
            tooltip("Đang đổi tên audio, chờ xong đã." if doi_ten else "Đang tạo audio: chờ xong hoặc bấm Dừng.",
                    parent=_dang_mo)
            return
        _dang_mo.close()
    if _dang_chay is not None:
        tooltip("Lượt tạo audio trước đang ghi nốt vào note, thử lại sau ít giây.", parent=browser)
        return
    hop = HopThoaiAudio(nids, cau_hinh, luu_cau_hinh)
    qconnect(hop.destroyed, functools.partial(_da_huy, hop))
    _dang_mo = hop
    hop.show()


def dong():
    """Đóng profile: dừng lượt chạy, ghi ngay phần đã có vào note (collection sắp đóng), đóng cửa sổ."""
    global _dang_chay
    chay = _dang_chay
    if chay is not None:
        chay.dung.set()
        chay.huy = True
        if chay.cho_ghi and mw.col is not None:
            core.ghi_truong(mw.col, chay.cho_ghi)
            chay.cho_ghi = {}
        _luu_su_dung(chay)
        _dang_chay = None
    if _dang_mo is not None:
        _dang_mo.done(0)


def ten_dang_giu():
    """Tên file mới trong kế hoạch của cửa sổ đang mở (chưa tạo hoặc đang tạo): nút trên trình sửa tránh các số này."""
    if _dang_mo is None or _dang_mo.ke_hoach is None:
        return []
    return list(_dang_mo.ke_hoach.moi)


def nap_lai():
    """Đọc lại note cho cửa sổ đang mở (note vừa đổi ở chỗ khác), trừ khi đang tạo / xoá / đổi tên."""
    if _dang_mo is not None and not _dang_mo.dang_ban() and not _dang_mo.tab_ten.dang_doi:
        _dang_mo.nap_lai()


def cong_su_dung(su_dung):
    """Cộng {hạng giọng: [kí tự, request]} vào bộ đếm tháng (user_files/su_dung.json)."""
    core.cong_su_dung(_USER_FILES, su_dung)


def _da_huy(hop, *_):
    global _dang_mo
    if _dang_mo is hop:
        _dang_mo = None


def _so(n):
    return f"{n:,}".replace(",", ".")


def _chay_nen(viec, bao):
    """Chạy viec() ở luồng phụ rồi gọi bao(kết quả hoặc lỗi) ở luồng chính."""

    def chay():
        try:
            kq = viec()
        except Exception as e:  # báo lên giao diện thay vì mất trong luồng phụ
            kq = e
        mw.taskman.run_on_main(functools.partial(bao, kq))

    threading.Thread(target=chay, daemon=True).start()


def _doc_giong_tai():
    try:
        with open(_FILE_GIONG, encoding="utf-8") as f:
            d = json.load(f)
        return {str(k): [tuple(x) for x in v] for k, v in d.items()} if isinstance(d, dict) else {}
    except (OSError, ValueError, TypeError):
        return {}


def _luu_giong_tai(d):
    os.makedirs(_USER_FILES, exist_ok=True)
    with open(_FILE_GIONG, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)


def _luu_su_dung(chay):
    su_dung, chay.su_dung = chay.su_dung, {}
    cong_su_dung(su_dung)


# ---------- lượt chạy ----------


class _SaoChep:
    """Thay GoogleTTS khi tạo bằng bản sao: file mới nào cũng là nội dung file mẫu."""

    def __init__(self, du_lieu):
        self.du_lieu = du_lieu

    def tong_hop(self, ssml, giong, dung=None):
        return self.du_lieu


class _LanChay:
    """Trạng thái một lượt tạo audio, dùng chung giữa cửa sổ, các luồng phụ và bước ghi vào note."""

    def __init__(self, ke_hoach, khach, so_tho):
        self.dung = threading.Event()
        self.hang_doi = queue.Queue()
        for v in ke_hoach.tao:
            self.hang_doi.put(v)
        self.tong = len(ke_hoach.tao)
        self.so_co_san = len(ke_hoach.co_san)
        self.khach = khach  # GoogleTTS / _SaoChep (None khi chỉ ghi file có sẵn)
        self.thu_muc_media = mw.col.media.dir()
        self.so_tho = so_tho  # số luồng phụ còn chạy
        self.cho_ghi = {}  # {nid: {trường: tên file}} chưa ghi vào note
        self.xong_viec = 0  # số file mới đã có kết quả (được hoặc lỗi)
        self.da_tao = 0
        self.loi = []  # [(Viec, câu lỗi)]
        self.loi_lien_tiep = 0
        self.ly_do_dung = ""  # lỗi làm dừng cả lượt (khoá / quyền)
        self.loi_ghi = ""
        self.bao_xoa = ""  # câu báo của lần Xoá ngay trước (Xoá xong tạo lại): đứng đầu câu Xong
        self.su_dung = {}  # {hạng giọng: [kí tự, request]} chưa cộng vào su_dung.json
        self.so_note_ghi = 0
        self.bo_qua_ghi = 0
        self.dang_ghi = False
        self.cuoi = False  # các luồng đã dừng: lần ghi tiếp theo là lần cuối
        self.xong = False
        self.huy = False  # profile đóng: bỏ mọi kết quả về sau
        self.hop_thoai = None
        self.bat_dau_luc = time.monotonic()
        for v in ke_hoach.co_san:
            self.them(v, v.ten)

    def them(self, viec, ten):
        for nid, truong in viec.dich:
            self.cho_ghi.setdefault(nid, {})[truong] = ten


def _tho(chay):
    """Luồng phụ: lấy file trong hàng đợi, gọi Google, gửi kết quả về luồng chính."""
    while not chay.dung.is_set():
        try:
            viec = chay.hang_doi.get_nowait()
        except queue.Empty:
            break
        try:
            du_lieu, loi = chay.khach.tong_hop(viec.ssml, viec.giong, chay.dung), None
        except tts.DaDung:
            break
        except tts.LoiTTS as e:
            du_lieu, loi = None, str(e)
            if e.dung_het:
                chay.ly_do_dung = chay.ly_do_dung or str(e)
                chay.dung.set()
        except Exception as e:  # lỗi lạ cũng báo lên cửa sổ
            du_lieu, loi = None, f"{type(e).__name__}: {e}"
        mw.taskman.run_on_main(functools.partial(_nhan, chay, viec, du_lieu, loi))
    mw.taskman.run_on_main(functools.partial(_tho_xong, chay))


def _nhan(chay, viec, du_lieu, loi):
    if chay.huy or mw.col is None:
        return
    chay.xong_viec += 1
    if loi:
        chay.loi.append((viec, loi))
        chay.loi_lien_tiep += 1
        if chay.loi_lien_tiep >= _LOI_LIEN_TIEP and not chay.dung.is_set():
            chay.ly_do_dung = chay.ly_do_dung or f"{_LOI_LIEN_TIEP} file lỗi liền nhau (lỗi cuối: {loi})"
            chay.dung.set()
    else:
        chay.loi_lien_tiep = 0
        if viec.ssml:  # bản sao file mẫu: không gửi Google
            dem = chay.su_dung.setdefault(tts.hang_giong(viec.giong), [0, 0])
            dem[0] += len(viec.ssml)
            dem[1] += 1
        try:
            da_ghi = core.ghi_file(chay.thu_muc_media, viec.ten, du_lieu)
        except OSError as e:
            da_ghi, loi = False, f"Không ghi được file: {e.strerror or e}"
        if da_ghi:
            chay.them(viec, viec.ten)
            chay.da_tao += 1
        else:  # trùng tên: không gắn vào note file của lượt khác
            loi = loi or core.LOI_TRUNG_TEN
            chay.loi.append((viec, loi))
    if chay.hop_thoai is not None:
        chay.hop_thoai.tien_do(chay, viec if loi else None, loi)
    if len(chay.cho_ghi) >= _GHI_MOI:
        _ghi(chay)


def _tho_xong(chay):
    chay.so_tho -= 1
    if chay.so_tho <= 0 and not chay.huy:
        _ghi(chay, cuoi=True)


def _ghi(chay, cuoi=False):
    """Ghi các file đã có vào note (CollectionOp, một bước Undo). Mỗi lúc chỉ một lần ghi."""
    if cuoi:
        chay.cuoi = True
    if chay.dang_ghi or chay.huy:
        return
    if not chay.cho_ghi:
        if chay.cuoi:
            _ket_thuc(chay)
        return
    ket_qua, chay.cho_ghi = chay.cho_ghi, {}
    chay.dang_ghi = True
    _luu_su_dung(chay)

    def xong(kq):
        chay.dang_ghi = False
        chay.so_note_ghi += kq.so_note
        chay.bo_qua_ghi += kq.bo_qua
        if chay.hop_thoai is not None:
            chay.hop_thoai.tien_do(chay)
        if chay.cho_ghi and (chay.cuoi or len(chay.cho_ghi) >= _GHI_MOI):
            _ghi(chay)
        elif chay.cuoi:
            _ket_thuc(chay)

    def that_bai(e):
        chay.dang_ghi = False
        chay.loi_ghi = str(e)
        if chay.cuoi:
            _ket_thuc(chay)

    CollectionOp(parent=mw, op=lambda col: core.ghi_truong(col, ket_qua)).success(xong).failure(
        that_bai).run_in_background()


def _ket_thuc(chay):
    global _dang_chay
    if chay.xong:
        return
    chay.xong = True
    _luu_su_dung(chay)
    if _dang_chay is chay:
        _dang_chay = None
    if chay.hop_thoai is not None:
        chay.hop_thoai.ket_thuc(chay)
        return
    bao = f"Tạo audio: {chay.da_tao} file mới, ghi {chay.so_note_ghi} note"
    if chay.loi:
        bao += f", {len(chay.loi)} lỗi"
    if chay.loi_ghi:
        bao += f". Lỗi ghi vào note: {chay.loi_ghi}"
    tooltip(bao + ".", parent=mw, period=6000)


# ---------- cửa sổ ----------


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


def o_ngay_so(khi_doi):
    """(ô ngày, ô số bắt đầu) của cặp số mới, cho cả hai tab. khi_doi: gọi khi đổi giá trị."""
    ngay = QDateEdit(QDate.currentDate())
    ngay.setDisplayFormat("dd-MM-yyyy")
    ngay.setCalendarPopup(True)
    ngay.setToolTip("Ngày trong tên file mới (note chưa có số)")
    qconnect(ngay.dateChanged, khi_doi)
    bat_dau = QSpinBox()
    bat_dau.setRange(0, 99999)
    bat_dau.setSpecialValueText("Tự động")
    bat_dau.setToolTip("Số lẻ đầu tiên cho note chưa có số. Tự động = ngay sau số lớn nhất đã dùng của ngày đó")
    qconnect(bat_dau.valueChanged, khi_doi)
    return ngay, bat_dau


def khoang_so(cac_ten):
    """Tên file đầu → cuối của mỗi (tiền tố, ngày) trong `cac_ten` (theo thứ tự số)."""
    nhom = {}
    for ten in cac_ten:
        m = core.RE_TEN.match(ten)
        nhom.setdefault((m["p"], m["d"]) if m else ("", ""), []).append(ten)
    return "; ".join(ds[0] if len(ds) == 1 else f"{ds[0]} → {ds[-1]}" for ds in nhom.values())


class HopThoaiAudio(QDialog):
    def __init__(self, nids, cau_hinh, luu_cau_hinh):
        super().__init__(None)  # cửa sổ riêng: đóng Browser không làm dừng lượt chạy
        du_ba_nut(self)
        self.nids = list(nids)
        self.c = cau_hinh
        self.luu_cau_hinh = luu_cau_hinh
        self.cau_hinh_truong, self.cau_hinh_sai = core.doc_cau_hinh(cau_hinh)
        self.du_lieu = None
        self.ke_hoach = None
        self.chay = None
        self.da_dong = False
        self.dang_xoa = False
        self.chi_tao = None  # {(nid, trường)} vừa xoá: lần tạo kế tiếp chỉ tạo các trường này
        self.tao_sau_doc = False  # đọc lại note xong thì tạo luôn (Xoá xong tạo lại)
        self.bao_xoa = ""  # câu báo xoá chờ ghép vào câu Xong của lượt tạo lại
        self.neo_xoa = {}  # {nid: (tiền tố, ngày, số lẻ)} trước lúc Xoá audio: tạo lại dùng lại (core.lap_ke_hoach)
        self.da_hoi_tao = False  # đã hỏi số file Google trước lúc xoá (_kiem_tao_lai): lượt tạo lại không hỏi nữa
        self.khoa = None  # tts.KhoaGoogle
        self.giong_tai = _doc_giong_tai()
        self.o_chon = {}  # khoá trường -> QCheckBox
        self.nhan_dem = {}  # khoá trường -> QLabel "trống x/y"
        self.nut_rac = {}  # khoá trường -> QToolButton thùng rác: Xoá audio đúng trường đó
        self.dong_giong = {}  # ngôn ngữ -> (QLabel, QComboBox, QLineEdit, QPushButton)
        self.hen_gio = QTimer(self)  # gom các lần đổi cài đặt rồi mới tính lại
        self.hen_gio.setSingleShot(True)
        self.hen_gio.setInterval(150)
        qconnect(self.hen_gio.timeout, self._lap_ke_hoach)
        self.dong_ho = QTimer(self)
        self.dong_ho.setInterval(1000)
        qconnect(self.dong_ho.timeout, lambda: self.chay is not None and self.tien_do(self.chay))
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(f"Tạo audio — {len(self.nids)} note")
        self._dung_giao_dien()
        self._nap_khoa()
        self._nap_giong()
        self._hien_su_dung()
        self.resize(780, 620)
        restoreGeom(self, _TEN_KICH_THUOC)
        self._doc()

    # ---------- dựng giao diện ----------

    def _dung_giao_dien(self):
        from .tab_doi_ten import TabDoiTen  # tab dùng lại module này

        self.tab = QTabWidget()
        QVBoxLayout(self).addWidget(self.tab)
        trang_tao = QWidget()
        self.tab.addTab(trang_tao, "Tạo audio")
        self.tab_ten = TabDoiTen(self)
        self.tab.addTab(self.tab_ten, "Đổi tên audio")
        qconnect(self.tab.currentChanged, lambda _i: self.tab.currentWidget() is self.tab_ten and self.tab_ten.nap())
        v = QVBoxLayout(trang_tao)

        self.hop_cach = QGroupBox("Cách tạo")
        hc = QHBoxLayout(self.hop_cach)
        self.cach_google = QRadioButton("Đọc bằng Google TTS")
        self.cach_sao = QRadioButton(f"Bản sao {self._file_mau()}, đặt tên theo quy tắc của trường")
        self.cach_sao.setToolTip(f"Mỗi file mới là bản sao của {self._file_mau()} trong thư mục media (config audio: "
                                 "file_mau), tên như cách Google; không gọi Google, không cần khoá")
        (self.cach_sao if self.c.get("cach_tao") == core.CACH_SAO else self.cach_google).setChecked(True)
        qconnect(self.cach_sao.toggled, self._doi_cach)
        self.nhan_mau = QLabel()
        self.nhan_mau.setTextFormat(Qt.TextFormat.RichText)
        for w in (self.cach_google, self.cach_sao):
            hc.addWidget(w)
        hc.addWidget(self.nhan_mau, 1)
        v.addWidget(self.hop_cach)

        dong = QHBoxLayout()
        self.nhan_khoa = QLabel()
        self.nhan_khoa.setTextFormat(Qt.TextFormat.RichText)
        self.nhan_khoa.setWordWrap(True)
        self.nut_khoa = QPushButton("Chọn file khoá…")
        self.nut_khoa.setToolTip("File JSON service account của Google Cloud (có quyền Text-to-Speech)")
        qconnect(self.nut_khoa.clicked, self._chon_khoa)
        dong.addWidget(self.nhan_khoa, 1)
        dong.addWidget(self.nut_khoa)
        v.addLayout(dong)

        self.hop_truong = QGroupBox("Trường audio (Tạo: chỉ ghi vào trường đang trống · Xoá: trường có audio)")
        self.luoi_truong = QGridLayout(self.hop_truong)
        self.luoi_truong.setColumnStretch(1, 1)
        self.nhan_cho = QLabel("Đang đọc note…")
        self.luoi_truong.addWidget(self.nhan_cho, 0, 0, 1, 4)
        v.addWidget(self.hop_truong)

        self.hop_giong = QGroupBox("Giọng đọc · Google Cloud TTS")
        g = QGridLayout(self.hop_giong)
        g.setColumnStretch(2, 1)
        for i, nn in enumerate(tts.MA_NGON_NGU):
            nhan = QLabel(tts.TEN_NGON_NGU[nn])
            hop = QComboBox()
            hop.setMinimumWidth(240)
            qconnect(hop.currentIndexChanged, self._doi)
            chu = QLineEdit()
            chu.setPlaceholderText("Chữ để thử (trống = chữ của note đầu tiên)")
            thu = QPushButton("▶ Thử")
            thu.setToolTip("Đọc thử bằng giọng này (Google tính kí tự như file thật)")
            qconnect(thu.clicked, functools.partial(self._thu_giong, nn))
            for cot, w in enumerate((nhan, hop, chu, thu)):
                g.addWidget(w, i, cot)
            self.dong_giong[nn] = (nhan, hop, chu, thu)
        self.nut_tai_giong = QPushButton("↻ Tải danh sách giọng")
        self.nut_tai_giong.setToolTip("Lấy đủ giọng của Google cho các ngôn ngữ (không tính tiền)")
        qconnect(self.nut_tai_giong.clicked, self._tai_giong)
        g.addWidget(self.nut_tai_giong, len(tts.MA_NGON_NGU), 3)
        v.addWidget(self.hop_giong)

        self.hop_ten = QGroupBox("Tên file và âm thanh")
        h = QHBoxLayout(self.hop_ten)
        self.ngay, self.bat_dau = o_ngay_so(self._doi)
        self.khoang_lang = QDoubleSpinBox()
        self.khoang_lang.setRange(0, 5)
        self.khoang_lang.setSingleStep(0.5)
        self.khoang_lang.setDecimals(1)
        self.khoang_lang.setSuffix(" s")
        self.khoang_lang.setValue(float(self.c.get("khoang_lang") or 0))
        self.khoang_lang.setToolTip("Im lặng cuối mỗi file")
        qconnect(self.khoang_lang.valueChanged, self._doi)
        self.toc_do = QDoubleSpinBox()
        self.toc_do.setRange(0.5, 2.0)
        self.toc_do.setSingleStep(0.1)
        self.toc_do.setDecimals(2)
        self.toc_do.setSuffix("x")
        self.toc_do.setValue(float(self.c.get("toc_do") or 1.0))
        qconnect(self.toc_do.valueChanged, self._doi)
        self.o_am = []  # nhãn + ô khoảng lặng, tốc độ: chỉ cách Google
        for chu, w in (("Ngày", self.ngay), ("Số bắt đầu", self.bat_dau), ("Khoảng lặng", self.khoang_lang),
                       ("Tốc độ", self.toc_do)):
            nhan = QLabel(chu)
            h.addWidget(nhan)
            h.addWidget(w)
            h.addSpacing(10)
            if w in (self.khoang_lang, self.toc_do):
                self.o_am += [nhan, w]
        h.addStretch()
        v.addWidget(self.hop_ten)

        self.tom_tat = QLabel()
        self.tom_tat.setTextFormat(Qt.TextFormat.RichText)
        self.tom_tat.setWordWrap(True)
        v.addWidget(self.tom_tat)
        self.nhan_su_dung = QLabel()
        self.nhan_su_dung.setWordWrap(True)
        self.nhan_su_dung.setStyleSheet(f"color: {_MAU_PHU}")
        v.addWidget(self.nhan_su_dung)

        self.thanh = QProgressBar()
        self.thanh.hide()
        v.addWidget(self.thanh)
        self.trang_thai = QLabel()
        self.trang_thai.setWordWrap(True)
        self.trang_thai.setTextFormat(Qt.TextFormat.RichText)
        v.addWidget(self.trang_thai)
        self.o_loi = QPlainTextEdit()
        self.o_loi.setReadOnly(True)
        self.o_loi.setMaximumHeight(130)
        self.o_loi.hide()
        v.addWidget(self.o_loi)
        v.addStretch()

        dong = QHBoxLayout()
        self.nut_xoa = QPushButton("Xoá audio…")
        self.nut_xoa.setAutoDefault(False)
        self.nut_xoa.setToolTip("Bỏ [sound:] ở các trường audio đang tích của các note đã chọn; file không còn note nào "
                                "dùng vào thùng rác media của Anki (Tools > Check Media > Restore Deleted)")
        qconnect(self.nut_xoa.clicked, lambda: self._xoa())
        self.o_tao_lai = QCheckBox("Xoá xong tạo lại")
        self.o_tao_lai.setChecked(bool(self.c.get("tao_lai_sau_xoa", True)))
        self.o_tao_lai.setToolTip("Xoá xong thì tạo lại ngay đúng các trường vừa xoá, theo cách tạo đang chọn")
        dong.addWidget(self.nut_xoa)
        dong.addWidget(self.o_tao_lai)
        dong.addStretch()
        self.nut_tao = QPushButton("Tạo audio")
        self.nut_tao.setDefault(True)
        qconnect(self.nut_tao.clicked, self._tao)
        self.nut_dung = QPushButton("Dừng")
        self.nut_dung.hide()
        qconnect(self.nut_dung.clicked, self._bam_dung)
        nut_dong = QPushButton("Đóng")
        nut_dong.setAutoDefault(False)
        qconnect(nut_dong.clicked, self.close)
        for w in (self.nut_tao, self.nut_dung, nut_dong):
            dong.addWidget(w)
        v.addLayout(dong)
        self._doi_cach()

    def _file_mau(self):
        return os.path.basename(str(self.c.get("file_mau") or core.FILE_MAU).strip()) or core.FILE_MAU

    def _sao(self):
        """Đang chọn cách tạo bản sao file mẫu."""
        return self.cach_sao.isChecked()

    def _cach(self):
        return core.CACH_SAO if self._sao() else core.CACH_GOOGLE

    def _doi_cach(self, *_):
        """Cách sao chép: ẩn khoá, giọng, khoảng lặng, tốc độ (không gọi Google); báo file mẫu có trong media không."""
        sao = self._sao()
        for w in (self.nhan_khoa, self.nut_khoa, self.hop_giong, self.nhan_su_dung, *self.o_am):
            w.setVisible(not sao)
        self.hop_ten.setTitle("Tên file" if sao else "Tên file và âm thanh")
        mau = self._file_mau()
        if not sao:
            self.nhan_mau.setText("")
        elif mw.col is not None and os.path.isfile(os.path.join(mw.col.media.dir(), mau)):
            self.nhan_mau.setText(f"<span style='color:{_MAU_PHU}'>{html.escape(mau)} có trong media</span>")
        else:
            self.nhan_mau.setText(f"<span style='color:{_MAU_LOI}'>Không thấy {html.escape(mau)} trong thư mục media"
                                  "</span>")
        if self.o_chon:
            self._hien_giong()
        self.hen_gio.start()

    def _nap_khoa(self):
        duong, nguon = tts.tim_file_khoa(str(self.c.get("khoa_google") or "").strip())
        self.khoa, loi = None, ""
        if duong:
            try:
                self.khoa = tts.KhoaGoogle(duong)
            except tts.LoiTTS as e:
                loi = str(e)
        if self.khoa is not None:
            ten = os.path.basename(duong)
            chu = f"Khoá Google: <b>{html.escape(nguon if nguon != 'config' else ten)}</b>"
            if nguon != "config":
                chu += f" · {html.escape(ten)}"
            if self.khoa.du_an:
                chu += f" · dự án {html.escape(self.khoa.du_an)}"
            self.nhan_khoa.setText(chu)
        else:
            ly_do = loi or "bấm «Chọn file khoá…» (file JSON service account của Google Cloud)"
            self.nhan_khoa.setText(f"<span style='color:{_MAU_LOI}'>Chưa có khoá Google: {html.escape(ly_do)}</span>")

    def _chon_khoa(self):
        thu_muc = os.path.dirname(self.khoa.duong_dan) if self.khoa is not None else ""
        duong, _ = QFileDialog.getOpenFileName(self, "Chọn file khoá service account (JSON)", thu_muc,
                                               "JSON (*.json)")
        if not duong:
            return
        try:
            tts.KhoaGoogle(duong)
        except tts.LoiTTS as e:
            showWarning(str(e), parent=self)
            return
        self.c["khoa_google"] = duong
        self.luu_cau_hinh(self.c)
        self._nap_khoa()

    def _nap_giong(self):
        """Điền ô chọn giọng: giọng đang dùng + danh sách đã tải (nếu có)."""
        for nn, (_, hop, _, _) in self.dong_giong.items():
            ma = tts.MA_NGON_NGU[nn]
            dang = hop.currentData() or self.c["giong"].get(nn) or tts.GIONG_MAC_DINH[nn]
            ds = list(self.giong_tai.get(ma) or [])
            if dang not in [t for t, _ in ds]:
                ds.insert(0, (dang, ""))
            hop.blockSignals(True)
            hop.clear()
            for ten, gioi in ds:
                ngan = ten[len(ma) + 1:] if ten.lower().startswith(ma.lower() + "-") else ten
                hop.addItem(f"{ngan} · {gioi}" if gioi else ten, ten)
            hop.setCurrentIndex(max(0, hop.findData(dang)))
            hop.blockSignals(False)

    def _hien_su_dung(self):
        thang = time.strftime("%Y-%m")
        d = core.doc_su_dung(_USER_FILES).get(thang) or {}
        if not d:
            chu = f"Tháng {thang[5:]}/{thang[:4]}: add-on chưa gửi kí tự nào."
        else:
            phan = [f"{_so(v[0])} kí tự {h.capitalize()} (miễn phí {_so(tts.MIEN_PHI_THANG.get(h, 0))})"
                    for h, v in sorted(d.items())]
            chu = f"Tháng {thang[5:]}/{thang[:4]} add-on đã gửi: " + ", ".join(phan) + "."
        self.nhan_su_dung.setText(chu + " Web app đếm riêng.")

    # ---------- đọc note, lập kế hoạch ----------

    def _doc(self):
        """Đọc lại note và media (lúc mở và sau mỗi lượt chạy); chưa đọc xong thì chưa cho bấm Tạo."""
        cau_hinh, nids = self.cau_hinh_truong, self.nids
        self.du_lieu = self.ke_hoach = None
        self.nut_tao.setEnabled(False)
        self.tom_tat.setText("Đang đọc note…")

        def xong(du_lieu):
            if self.da_dong:
                return
            self.du_lieu = du_lieu
            self._hien_truong()
            self._lap_ke_hoach()
            self.nut_tao.setEnabled(True)
            if self.tao_sau_doc:
                self.tao_sau_doc = False
                self._tao()

        def loi(e):
            if not self.da_dong:
                self.nhan_cho.setText(f"Lỗi đọc note: {e}")

        QueryOp(parent=self, op=lambda col: core.doc(col, nids, cau_hinh), success=xong).failure(
            loi).run_in_background()

    def _hien_truong(self):
        """Các dòng tích chọn trường (lần đầu) hoặc chỉ cập nhật số trường trống (sau mỗi lượt chạy)."""
        dem = core.thong_ke(self.du_lieu, self.cau_hinh_truong)
        if self.o_chon:
            for k, nhan in self.nhan_dem.items():
                nhan.setText(self._chu_dem(*dem.get(k, (0, 0, 0))))
                self.nut_rac[k].setEnabled(dem.get(k, (0, 0, 0))[2] > 0)
            return
        self.nhan_cho.hide()
        bo_chon = set(self.c.get("bo_chon") or [])
        dong = 0
        kieu_thay = []
        for na in self.du_lieu.notes:
            if na.kieu not in kieu_thay:
                kieu_thay.append(na.kieu)
        chua = collections.Counter(na.kieu for na in self.du_lieu.notes if na.kieu not in self.cau_hinh_truong)
        for kieu in kieu_thay:
            for t in self.cau_hinh_truong.get(kieu) or []:
                o = QCheckBox(f"{t.audio}  ←  {t.nguon}")
                o.setChecked(t.khoa not in bo_chon)
                o.setToolTip(f"Tên file: phần số «{t.so}»; giọng {tts.TEN_NGON_NGU[t.ngon_ngu]}")
                qconnect(o.toggled, self._doi)
                nhan_kieu = QLabel(f"{kieu} · {tts.TEN_NGON_NGU[t.ngon_ngu]}")
                nhan_kieu.setStyleSheet(f"color: {_MAU_PHU}")
                nhan = QLabel(self._chu_dem(*dem.get(t.khoa, (0, 0, 0))))
                nhan.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.luoi_truong.addWidget(o, dong, 0)
                self.luoi_truong.addWidget(nhan_kieu, dong, 1)
                rac = QToolButton()
                rac.setIcon(QIcon(_ICON_RAC.format("dark" if theme_manager.night_mode else "light")))
                rac.setAutoRaise(True)
                rac.setToolTip(f"Xoá rồi tạo lại ngay audio của {t.audio} ({kieu}) ở các note đã chọn, giữ tên file "
                               "cũ, theo cách tạo đang chọn (chỉ trường này, tích hay không)")
                rac.setEnabled(dem.get(t.khoa, (0, 0, 0))[2] > 0)
                qconnect(rac.clicked, lambda _=False, k=t.khoa: self._xoa(k))
                self.luoi_truong.addWidget(nhan, dong, 2)
                self.luoi_truong.addWidget(rac, dong, 3)
                self.o_chon[t.khoa] = o
                self.nhan_dem[t.khoa] = nhan
                self.nut_rac[t.khoa] = rac
                dong += 1
        ghi_chu = []
        if chua:
            ghi_chu.append("Kiểu note chưa cấu hình (bỏ qua): " + ", ".join(f"{k} ({_so(n)})" for k, n in chua.items()))
        if self.du_lieu.thieu:
            ghi_chu.append("Kiểu note thiếu trường đã cấu hình: "
                           + ", ".join(f"{k} › {f}" for k, f in self.du_lieu.thieu))
        if self.cau_hinh_sai:
            ghi_chu.append("Dòng cấu hình sai (bỏ qua): " + "; ".join(self.cau_hinh_sai))
        if not self.o_chon and not ghi_chu:
            ghi_chu.append("Không note nào thuộc kiểu note đã cấu hình (Config: kieu_note).")
        if ghi_chu:
            nhan = QLabel("<br>".join(html.escape(x) for x in ghi_chu))
            nhan.setWordWrap(True)
            nhan.setStyleSheet(f"color: {_MAU_PHU}")
            self.luoi_truong.addWidget(nhan, dong, 0, 1, 4)
        self._hien_giong()

    @staticmethod
    def _chu_dem(tong, trong, co):
        return f"trống {_so(trong)}/{_so(tong)} · có audio {_so(co)}"

    def _chon(self):
        return {k for k, o in self.o_chon.items() if o.isChecked()}

    def _ngon_ngu_dung(self):
        chon = self._chon()
        return {t.ngon_ngu for ds in self.cau_hinh_truong.values() for t in ds if t.khoa in chon}

    def _hien_giong(self):
        dung = set() if self._sao() else self._ngon_ngu_dung()
        for nn, cac_o in self.dong_giong.items():
            for w in cac_o:
                w.setVisible(nn in dung)

    def _giong(self):
        return {nn: hop.currentData() or tts.GIONG_MAC_DINH[nn] for nn, (_, hop, _, _) in self.dong_giong.items()}

    def _ngay(self):
        return self.ngay.date().toString("dd-MM-yyyy")

    def _doi(self, *_):
        if self.o_chon:
            self._hien_giong()
        self.hen_gio.start()

    def _lap_ke_hoach(self, chi=None):
        """chi: {(nid, trường)} chỉ tạo các trường này (vừa xoá, kể cả trường không tích: nút thùng rác); None = mọi
        trường đang tích."""
        if self.du_lieu is None or self.dang_chay():
            return
        chon = self._chon() if chi is None else {t.khoa for ds in self.cau_hinh_truong.values() for t in ds}
        self.ke_hoach = core.lap_ke_hoach(
            self.du_lieu, self.cau_hinh_truong, chon, self._ngay(), self.bat_dau.value(), self._giong(),
            self.khoang_lang.value(), self.toc_do.value(), self._cach(), chi, self.neo_xoa)
        self._hien_tom_tat()

    def _hien_tom_tat(self):
        kh = self.ke_hoach
        if not kh.tao and not kh.co_san:
            chu = "Không có trường trống nào cần tạo."
        else:
            nguon = f"bản sao {html.escape(self._file_mau())}" if self._sao() else f"~{_so(kh.ky_tu)} kí tự gửi Google"
            chu = f"Sẽ tạo <b>{_so(len(kh.tao))}</b> file mới ({nguon}), ghi vào <b>{_so(kh.so_note)}</b> note."
            if kh.co_san:
                chu += f" <b>{_so(len(kh.co_san))}</b> file đã có sẵn trong media: chỉ ghi vào trường."
        if kh.moi:
            chu += "<br>Số mới: " + html.escape(khoang_so(kh.moi))
        if kh.cu:
            dau = ", ".join(kh.cu[:3]) + (f" … (+{_so(len(kh.cu) - 3)})" if len(kh.cu) > 3 else "")
            nguon = "suy từ trường audio còn lại của note"
            if kh.cu_xoa:
                nguon += f"; {_so(kh.cu_xoa)} file của note bị xoá hết audio: cặp số trước lúc xoá"
            chu += f"<br>Giữ tên cũ ({_so(len(kh.cu))} file, {nguon}): {html.escape(dau)}"
        if kh.bo_qua:
            chu += "<br><span style='color:%s'>Bỏ qua: %s</span>" % (
                _MAU_PHU, html.escape(", ".join(f"{ly_do} ({_so(n)})" for ly_do, n in kh.bo_qua.most_common())))
        kx = core.ke_hoach_xoa(self.du_lieu, self.cau_hinh_truong, self._chon())
        if kx.truong:
            chu += (f"<br><span style='color:{_MAU_PHU}'>Xoá audio…: {_so(sum(kx.dem.values()))} trường có audio ở "
                    f"{_so(len(kx.truong))} note (trường đang tích).</span>")
        self.tom_tat.setText(chu)

    # ---------- chạy ----------

    def dang_chay(self):
        return self.chay is not None and not self.chay.xong

    def dang_ban(self):
        """Đang tạo (cả lượt của cửa sổ trước), đang xoá hay xoá xong chờ tạo lại: tab Đổi tên audio chưa được đổi."""
        return _dang_chay is not None or self.dang_xoa or self.tao_sau_doc

    def nap_lai(self):
        """Note vừa đổi ngoài tab Tạo audio (đổi tên, Undo): đọc lại."""
        self._doc()
        if self.tab.currentWidget() is self.tab_ten:
            self.tab_ten.nap()

    def _luu(self):
        """Lưu giọng, khoảng lặng, tốc độ, trường bỏ tích vào config."""
        self.c["giong"] = self._giong()
        self.c["khoang_lang"] = round(self.khoang_lang.value(), 1)
        self.c["toc_do"] = round(self.toc_do.value(), 2)
        self.c["cach_tao"] = self._cach()
        self.c["tao_lai_sau_xoa"] = self.o_tao_lai.isChecked()
        if self.o_chon:
            cu = [k for k in self.c.get("bo_chon") or [] if k not in self.o_chon]
            self.c["bo_chon"] = cu + [k for k, o in self.o_chon.items() if not o.isChecked()]
        self.luu_cau_hinh(self.c)

    def _tao(self):
        global _dang_chay
        self.hen_gio.stop()
        chi, self.chi_tao = self.chi_tao, None
        bao_xoa, self.bao_xoa = self.bao_xoa, ""
        da_hoi, self.da_hoi_tao = self.da_hoi_tao, False
        self._lap_ke_hoach(chi)
        kh = self.ke_hoach
        if kh is None:
            return
        if not kh.tao and not kh.co_san:
            tooltip("Không có trường trống nào cần tạo.", parent=self)
            return
        sao = self._sao()
        if kh.tao and self.khoa is None and not sao:
            showWarning("Chưa có khoá Google: bấm «Chọn file khoá…».", parent=self)
            return
        mau = None
        if kh.tao and sao:
            try:
                mau = core.doc_file_mau(mw.col.media.dir(), self._file_mau())
            except core.LoiMau as e:
                showWarning(f"Chưa tạo được bằng bản sao: {e}.", parent=self)
                return
        elif len(kh.tao) >= _HOI_KHI_TU and not da_hoi and not askUser(
                f"Tạo {_so(len(kh.tao))} file mới (~{_so(kh.ky_tu)} kí tự gửi Google)?", parent=self):
            return
        if _dang_chay is not None:
            tooltip("Lượt trước đang ghi nốt vào note, thử lại sau ít giây.", parent=self)
            return
        self._luu()
        so_tho = min(1 if sao else max(1, int(self.c.get("song_song") or 8)), 32, len(kh.tao))
        if not kh.tao:
            khach = None
        elif sao:
            khach = _SaoChep(mau)
        else:
            khach = tts.GoogleTTS(self.khoa, int(self.c.get("request_moi_phut") or 0))
        chay = _LanChay(kh, khach, so_tho)
        chay.hop_thoai = self
        chay.bao_xoa = bao_xoa
        self.chay = _dang_chay = chay
        self.o_loi.clear()
        self.o_loi.hide()
        self.thanh.setRange(0, max(1, chay.tong))
        self.thanh.setValue(0)
        self._dat_dang_chay(True)
        for _ in range(so_tho):
            threading.Thread(target=_tho, args=(chay,), daemon=True).start()
        self.tien_do(chay)
        if so_tho == 0:
            _ghi(chay, cuoi=True)

    def _dat_dang_chay(self, dang):
        for w in (self.hop_cach, self.hop_truong, self.hop_giong, self.hop_ten, self.nut_khoa, self.nut_xoa,
                  self.o_tao_lai):
            w.setEnabled(not dang)
        self.tab.setTabEnabled(self.tab.indexOf(self.tab_ten), not dang)
        self.nut_tao.setVisible(not dang)
        self.nut_dung.setVisible(dang)
        self.nut_dung.setEnabled(True)
        self.thanh.setVisible(dang)
        if dang:
            self.dong_ho.start()
        else:
            self.dong_ho.stop()

    def _kiem_tao_lai(self, so):
        """Trước lúc xoá để tạo lại `so` file: lượt trước đang ghi, thiếu khoá Google / file mẫu thì báo, không xoá
        (False); lượt Google từ _HOI_KHI_TU file thì hỏi luôn ở đây."""
        if _dang_chay is not None:
            tooltip("Lượt trước đang ghi nốt vào note, thử lại sau ít giây.", parent=self)
            return False
        if self._sao():
            try:
                core.doc_file_mau(mw.col.media.dir(), self._file_mau())
            except core.LoiMau as e:
                showWarning(f"Chưa tạo lại được bằng bản sao: {e}. Chưa xoá gì.", parent=self)
                return False
            return True
        if self.khoa is None:
            showWarning("Chưa có khoá Google: bấm «Chọn file khoá…». Chưa xoá gì.", parent=self)
            return False
        return so < _HOI_KHI_TU or askUser(f"Xoá rồi tạo lại {_so(so)} file bằng Google TTS?", parent=self)

    def _xoa(self, khoa=None):
        """Nút Xoá audio…: hỏi rồi xoá audio ở các trường đang tích (core.xoa_audio); ô Xoá xong tạo lại: tạo lại đúng
        các trường đó. Nút thùng rác của dòng `khoa`: không hỏi, xoá xong tạo lại luôn chỉ trường đó. Có tạo lại thì
        kiểm trước (_kiem_tao_lai): không tạo lại được thì không xoá."""
        if self.du_lieu is None or self.dang_chay() or self.dang_xoa:
            return
        self.hen_gio.stop()
        kx = core.ke_hoach_xoa(self.du_lieu, self.cau_hinh_truong, {khoa} if khoa else self._chon())
        if not kx.truong:
            tooltip("Trường này không có audio nào để xoá." if khoa else
                    "Các trường audio đang tích không có audio nào để xoá.", parent=self)
            return
        tao_lai = bool(khoa) or self.o_tao_lai.isChecked()
        if not khoa:
            dong = "<br>".join(f"• {html.escape(k.split('::', 1)[-1])} ({html.escape(k.split('::', 1)[0])}): "
                               f"{_so(n)} trường" for k, n in kx.dem.items())
            chu = (f"Xoá audio ở <b>{_so(sum(kx.dem.values()))}</b> trường của <b>{_so(len(kx.truong))}</b> note:<br>"
                   f"{dong}<br><br>Bỏ [sound:] khỏi trường (Edit > Undo được); {_so(len(kx.file))} file, file nào "
                   "không còn note nào dùng thì vào thùng rác media của Anki (khôi phục: Tools > Check Media > Restore "
                   "Deleted).")
            if tao_lai:
                cach = f"bản sao {html.escape(self._file_mau())}" if self._sao() else "Google TTS"
                chu += (f"<br><br>Xoá xong tạo lại ngay đúng các trường này ({cach}), giữ tên file cũ: suy từ trường "
                        "audio còn lại của note; note bị xoá hết audio thì dùng cặp số trước lúc xoá.")
            if not askUser(chu + "<br><br>Xoá?", parent=self, defaultno=True):
                return
        if tao_lai and not self._kiem_tao_lai(sum(kx.dem.values())):
            return
        self._luu()
        chi = {(nid, f) for nid, ds in kx.truong.items() for f in ds}
        neo = {na.nid: na.neo for na in self.du_lieu.notes if na.neo and na.nid in kx.truong}  # trước lúc xoá
        giu = [self._file_mau()]
        self.dang_xoa = True
        for w in (self.hop_cach, self.hop_truong, self.nut_tao, self.nut_xoa, self.o_tao_lai):
            w.setEnabled(False)
        self.trang_thai.setText("Đang xoá audio…")

        def het(chu):
            self.dang_xoa = False
            if self.da_dong:
                return False
            for w in (self.hop_cach, self.hop_truong, self.nut_xoa, self.o_tao_lai):
                w.setEnabled(True)
            self.trang_thai.setText(chu)
            return True

        def xong(kq):
            chu = f"Đã xoá audio ở {_so(kq.so_truong)} trường ({_so(kq.so_note)} note), {_so(len(kq.rac))} file vào " \
                  "thùng rác media"
            if kq.con_dung:
                chu += f", {_so(kq.con_dung)} file note khác còn dùng: giữ"
            self.neo_xoa.update(neo)
            if not het(chu + ". Hoàn tác phần trường: Edit > Undo."):
                return
            if tao_lai:
                self.chi_tao, self.tao_sau_doc, self.bao_xoa, self.da_hoi_tao = chi, True, chu + ".", True
            self._doc()

        def that_bai(e):
            if het(f"<span style='color:{_MAU_LOI}'>Lỗi xoá audio: {html.escape(str(e))}</span>"):
                self._doc()

        CollectionOp(parent=self, op=lambda col: core.xoa_audio(col, kx, giu)).success(xong).failure(
            that_bai).run_in_background()

    def _bam_dung(self):
        if self.dang_chay():
            self.chay.dung.set()
            self.nut_dung.setEnabled(False)
            self.trang_thai.setText("Đang dừng: chờ các file đang tạo dở…")

    def _thoi_gian(self, chay):
        giay = int(time.monotonic() - chay.bat_dau_luc)
        return f"{giay // 60}:{giay % 60:02d}"

    def tien_do(self, chay, viec=None, loi=None):
        if self.da_dong or chay is not self.chay:
            return
        if viec is not None and loi:
            if len(chay.loi) <= _TOI_DA_DONG_LOI:
                self.o_loi.appendPlainText(f"{viec.ten} ({viec.mo_ta}): {loi}")
            self.o_loi.show()
        if chay.xong:
            return
        self.thanh.setValue(chay.xong_viec)
        chu = f"Đã tạo {_so(chay.da_tao)}/{_so(chay.tong)} file"
        if chay.so_co_san:
            chu += f" (+{_so(chay.so_co_san)} có sẵn)"
        if chay.loi:
            chu += f" · <span style='color:{_MAU_LOI}'>{_so(len(chay.loi))} lỗi</span>"
        chu += f" · đã ghi {_so(chay.so_note_ghi)} note · {self._thoi_gian(chay)}"
        if chay.dung.is_set():
            chu = "Đang dừng… " + chu
        self.trang_thai.setText(chu)

    def ket_thuc(self, chay):
        if self.da_dong:
            return
        self._dat_dang_chay(False)
        dau = "Đã dừng" if chay.dung.is_set() else "Xong"
        chu = f"{dau} ({self._thoi_gian(chay)}): tạo {_so(chay.da_tao)} file mới, ghi {_so(chay.so_note_ghi)} note."
        if chay.bao_xoa:
            chu = f"{chay.bao_xoa} {chu}"
        if chay.so_note_ghi:
            chu += " Hoàn tác: Edit > Undo."
        if chay.loi:
            chu += f" <span style='color:{_MAU_LOI}'>{_so(len(chay.loi))} file lỗi (xem bên dưới).</span>"
        if chay.ly_do_dung:
            chu += f"<br><span style='color:{_MAU_LOI}'>Dừng cả lượt: {html.escape(chay.ly_do_dung)}</span>"
        if chay.bo_qua_ghi:
            chu += f"<br>{_so(chay.bo_qua_ghi)} trường đã có nội dung lúc ghi: giữ nguyên."
        if chay.loi_ghi:
            chu += f"<br><span style='color:{_MAU_LOI}'>Lỗi ghi vào note: {html.escape(chay.loi_ghi)}</span>"
        self.trang_thai.setText(chu)
        self._hien_su_dung()
        self._doc()

    # ---------- thử giọng, tải danh sách giọng ----------

    def _chu_mau(self, nn):
        for na in self.du_lieu.notes if self.du_lieu else []:
            for t in self.cau_hinh_truong.get(na.kieu) or []:
                chu = tts.lam_sach(na.truong.get(t.nguon, ""), t.kana) if t.ngon_ngu == nn else ""
                if chu:
                    return chu if t.kana else na.truong[t.nguon]
        return _CHU_THU[nn]

    def _thu_giong(self, nn):
        if self.khoa is None:
            showWarning("Chưa có khoá Google: bấm «Chọn file khoá…».", parent=self)
            return
        _, hop, o_chu, nut = self.dong_giong[nn]
        giong = hop.currentData() or tts.GIONG_MAC_DINH[nn]
        ssml = tts.tao_ssml(o_chu.text().strip() or self._chu_mau(nn), giong, self.khoang_lang.value(),
                            self.toc_do.value())
        if not ssml:
            tooltip("Không có chữ để đọc.", parent=self)
            return
        khach = tts.GoogleTTS(self.khoa, 0)
        nut.setEnabled(False)

        def xong(kq):
            if isinstance(kq, bytes):
                core.cong_su_dung(_USER_FILES, {tts.hang_giong(giong): [len(ssml), 1]})
            if self.da_dong:
                return
            nut.setEnabled(True)
            if not isinstance(kq, bytes):
                showWarning(f"Không đọc thử được bằng giọng {giong}:\n{kq}", parent=self)
                return
            duong = namedtmp(f"tao_audio_thu_{int(time.time() * 1000)}.mp3")
            with open(duong, "wb") as f:
                f.write(kq)
            av_player.play_file(duong)
            self._hien_su_dung()

        _chay_nen(lambda: khach.tong_hop(ssml, giong), xong)

    def _tai_giong(self):
        if self.khoa is None:
            showWarning("Chưa có khoá Google: bấm «Chọn file khoá…».", parent=self)
            return
        khach = tts.GoogleTTS(self.khoa, 0)
        self.nut_tai_giong.setEnabled(False)
        self.nut_tai_giong.setText("Đang tải…")

        def xong(kq):
            if self.da_dong:
                return
            self.nut_tai_giong.setEnabled(True)
            self.nut_tai_giong.setText("↻ Tải danh sách giọng")
            if not isinstance(kq, dict):
                showWarning(f"Không tải được danh sách giọng:\n{kq}", parent=self)
                return
            self.giong_tai.update(kq)
            _luu_giong_tai(self.giong_tai)
            self._nap_giong()
            tooltip(f"Đã tải {sum(len(v) for v in kq.values())} giọng.", parent=self)

        _chay_nen(lambda: {ma: khach.danh_sach_giong(ma) for ma in tts.MA_NGON_NGU.values()}, xong)

    # ---------- đóng ----------

    def reject(self):
        if self.tab_ten.dang_doi:  # vài giây là xong
            return
        if self.dang_chay() and not askUser(
                "Đang tạo audio. Dừng lại? File đã tạo xong vẫn được ghi vào note.", parent=self):
            return
        super().reject()

    def done(self, r):
        if not self.da_dong:
            self.da_dong = True
            if self.chay is not None:
                self.chay.hop_thoai = None
                self.chay.dung.set()
            if self.o_chon:
                self._luu()
            saveGeom(self, _TEN_KICH_THUOC)
        super().done(r)
