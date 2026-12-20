"""Cửa sổ "Xoá audio không dùng": các file audio trong thư mục media mà không note / mẫu thẻ nào dùng; tích chọn rồi
chuyển vào thùng rác media của Anki (khôi phục: Tools > Check Media > Restore Deleted).

Mở cửa sổ chỉ quét (đọc). Mọi file tích sẵn, bỏ tích file muốn giữ. Bấm tiêu đề cột để sắp xếp (bấm lại: đảo chiều).
Chọn một dòng rồi "Nghe thử" (hoặc bấm đúp) để nghe trước. Xoá phải bấm nút và xác nhận.
"""

import os
import time

from anki.utils import is_win
from aqt import mw
from aqt.operations import QueryOp
from aqt.qt import (
    QAbstractItemView,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    Qt,
    qconnect,
)
from aqt.sound import av_player
from aqt.utils import askUser, openFolder, restoreGeom, saveGeom, tooltip

from ... import chung
from . import core

_KHOA = Qt.ItemDataRole.UserRole  # khoá sắp xếp của ô
_COT = ["Xoá", "File", "Dung lượng", "Sửa lúc"]
_TEN_KICH_THUOC = "xoa_audio_thua"

_dang_mo = None


def mo(cau_hinh):
    """Mở cửa sổ; nếu đang mở thì quét lại và đưa lên trước."""
    global _dang_mo
    if mw.col is None:
        return
    if _dang_mo is not None:
        _dang_mo.lam_moi()
        _dang_mo.raise_()
        _dang_mo.activateWindow()
        return
    _dang_mo = HopThoaiAudio(cau_hinh)
    qconnect(_dang_mo.finished, _da_dong)
    _dang_mo.show()


def dong():
    if _dang_mo is not None:
        _dang_mo.close()


def _da_dong():
    global _dang_mo
    _dang_mo = None


def chu_co(so_byte):
    """12 KB / 3.4 MB."""
    return f"{so_byte / 1048576:.1f} MB" if so_byte >= 1048576 else f"{max(1, round(so_byte / 1024))} KB"


class _O(QTableWidgetItem):
    """Ô sắp xếp theo khoá _KHOA (dung lượng, lúc sửa so như số; tên không phân biệt hoa thường)."""

    def __lt__(self, khac):
        a, b = self.data(_KHOA), khac.data(_KHOA)
        return super().__lt__(khac) if a is None or b is None else a < b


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


class HopThoaiAudio(QDialog):
    def __init__(self, cau_hinh):
        super().__init__(mw)
        du_ba_nut(self)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle("Xoá audio không dùng")
        self.duoi = [d for d in (cau_hinh.get("duoi_audio") or core.DUOI_AUDIO) if d]
        self.so_audio = 0  # số file audio trong thư mục media (lần quét gần nhất)
        self.ds = []  # [FileAudio] không dùng
        self._dang_dien = False

        self.tong_ket = QLabel()
        self.bang = QTableWidget(0, len(_COT))
        self.bang.setHorizontalHeaderLabels(_COT)
        self.bang.verticalHeader().hide()
        self.bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bang.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        dau = self.bang.horizontalHeader()
        dau.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        dau.setSortIndicator(-1, Qt.SortOrder.AscendingOrder)  # mở ra theo tên; bấm tiêu đề cột để sắp xếp
        dau.setToolTip("Bấm tiêu đề cột để sắp xếp (bấm lại: đảo chiều)")
        qconnect(self.bang.itemChanged, self._doi_tich)
        qconnect(self.bang.cellDoubleClicked, lambda hang, _cot: self._nghe(hang))

        self.nut_xoa = QPushButton()
        hang_nut = QHBoxLayout()
        for nut, ham in (
            (QPushButton("Nghe thử"), lambda: self._nghe(self.bang.currentRow())),
            (QPushButton("Mở thư mục media"), lambda: openFolder(mw.col.media.dir())),
            (QPushButton("Tích hết"), lambda: self._tich_het(True)),
            (QPushButton("Bỏ tích hết"), lambda: self._tich_het(False)),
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
        bo_cuc.addWidget(self.tong_ket)
        giai_thich = QLabel(
            "Không dùng = không trường nào của note nào, không mẫu thẻ / CSS nào nhắc tới tên file ([sound:…], "
            "src=…, hay tên trơn; bắt rộng hơn Tools › Check Media: thà sót còn hơn xoá nhầm); file tên bắt đầu bằng _ "
            "luôn giữ. Đuôi: "
            + ", ".join(self.duoi) + ". Xoá = chuyển vào thùng rác media của Anki.")
        giai_thich.setWordWrap(True)
        bo_cuc.addWidget(giai_thich)
        bo_cuc.addWidget(self.bang, 1)
        bo_cuc.addLayout(hang_nut)
        self.resize(820, 560)
        restoreGeom(self, _TEN_KICH_THUOC)
        self.lam_moi()

    def done(self, r):
        av_player.stop_and_clear_queue()
        saveGeom(self, _TEN_KICH_THUOC)
        super().done(r)

    # ---- quét

    def lam_moi(self):
        if mw.col is None:
            return
        self.nut_xoa.setEnabled(False)
        self.tong_ket.setText("Đang quét thư mục media…")
        QueryOp(parent=self, op=lambda col: core.quet(col, self.duoi),
                success=lambda kq: chung.con_song(self) and self._da_quet(kq)).run_in_background()

    def _da_quet(self, kq):
        self.so_audio, self.ds = kq
        self._dang_dien = True
        self.bang.setSortingEnabled(False)  # đổ hết rồi mới sắp một lần (theo cột đang chọn, nếu có)
        self.bang.setRowCount(len(self.ds))
        for hang, f in enumerate(self.ds):
            o_tich = _O()
            o_tich.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsUserCheckable)
            o_tich.setCheckState(Qt.CheckState.Checked)
            o_tich.setData(_KHOA, 1)
            o_ten = _O(f.ten)
            o_ten.setData(_KHOA, f.ten.casefold())
            o_co = _O(chu_co(f.co))
            o_co.setData(_KHOA, f.co)
            o_co.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            o_sua = _O(time.strftime("%d/%m/%Y %H:%M", time.localtime(f.sua)))
            o_sua.setData(_KHOA, f.sua)
            for cot, o in enumerate((o_tich, o_ten, o_co, o_sua)):
                self.bang.setItem(hang, cot, o)
        self.bang.setSortingEnabled(True)
        self.bang.resizeColumnToContents(0)
        self.bang.resizeColumnToContents(2)
        self.bang.resizeColumnToContents(3)
        self._dang_dien = False
        self._tom_tat()

    # ---- bảng

    def _tich(self):
        """[(tên, dung lượng)] các file đang tích."""
        kq = []
        for hang in range(self.bang.rowCount()):
            if self.bang.item(hang, 0).checkState() == Qt.CheckState.Checked:
                kq.append((self.bang.item(hang, 1).text(), self.bang.item(hang, 2).data(_KHOA)))
        return kq

    def _doi_tich(self, o):
        if self._dang_dien or o.column() != 0:
            return
        self._dang_dien = True
        o.setData(_KHOA, int(o.checkState() == Qt.CheckState.Checked))
        self._dang_dien = False
        self._tom_tat()

    def _tich_het(self, bat):
        self._dang_dien = True
        for hang in range(self.bang.rowCount()):
            o = self.bang.item(hang, 0)
            o.setCheckState(Qt.CheckState.Checked if bat else Qt.CheckState.Unchecked)
            o.setData(_KHOA, int(bat))
        self._dang_dien = False
        self._tom_tat()

    def _tom_tat(self):
        tich = self._tich()
        co = sum(c for _, c in tich)
        if not self.ds:
            self.tong_ket.setText(f"{self.so_audio} file audio trong thư mục media · "
                                  "<span style='color:#43a047'><b>không có file nào thừa.</b></span>")
        else:
            self.tong_ket.setText(
                f"{self.so_audio} file audio trong thư mục media · <b>{len(self.ds)}</b> file không dùng "
                f"({chu_co(sum(f.co for f in self.ds))}) · đã tích <b>{len(tich)}</b> ({chu_co(co) if tich else '0 KB'})")
        self.nut_xoa.setText(f"Xoá {len(tich)} file vào thùng rác…")
        self.nut_xoa.setEnabled(bool(tich))

    def _nghe(self, hang):
        if hang < 0 or self.bang.item(hang, 1) is None:
            tooltip("Chọn một dòng trước.", parent=self)
            return
        av_player.stop_and_clear_queue()
        av_player.play_file(os.path.basename(self.bang.item(hang, 1).text()))

    # ---- xoá

    def _xoa(self):
        tich = self._tich()
        if not tich or not askUser(
            f"Chuyển {len(tich)} file audio ({chu_co(sum(c for _, c in tich))}) vào thùng rác media của Anki?\n\n"
            "• Chỉ các file không note / mẫu thẻ nào dùng; ngay trước khi xoá còn quét lại lần nữa.\n"
            "• Nên đồng bộ mọi máy trước: note mới tạo trên điện thoại mà chưa đồng bộ thì máy tính chưa thấy, "
            "file của nó sẽ bị coi là không dùng.\n"
            "• Khôi phục: Tools › Check Media › Restore Deleted (Empty Trash mới xoá hẳn).\n"
            "• Lần đồng bộ sau sẽ xoá các file này cả trên AnkiWeb và điện thoại.",
            parent=self, defaultno=True, title="Xoá audio không dùng"):
            return
        av_player.stop_and_clear_queue()
        ten = [t for t, _ in tich]

        def xong(kq):
            da, bo = kq
            chu = f"Đã chuyển {da} file vào thùng rác media"
            if bo:
                chu += f" · bỏ qua {bo} file (vừa được dùng / không còn)"
            tooltip(chu + ". Khôi phục: Tools › Check Media › Restore Deleted.", period=6000, parent=chung.song(self))
            if chung.con_song(self):
                self.lam_moi()

        self.nut_xoa.setEnabled(False)
        QueryOp(parent=self, op=lambda col: core.xoa(col, ten, self.duoi), success=xong).run_in_background()
