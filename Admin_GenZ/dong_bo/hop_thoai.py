"""Hộp thoại "Đồng bộ thẻ tương ứng": các chỗ nội dung đang lệch giữa các note cùng nhóm (lệch từ trước khi có
add-on, sửa lúc tắt tự đồng bộ...). Mỗi dòng: một trường của một nhóm. Bấm ô để lấy bản đó, hoặc chọn quy tắc ở
ô "Lấy bản" rồi áp cho các dòng; Ghi: chép bản đã chọn sang các note còn lại của nhóm (một bước hoàn tác).
Nhấp đúp ô bất kỳ của một dòng: mở Browser tìm đúng các note tương ứng của nhóm đó (mọi loại)."""

import html
import re
import time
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
    QFont,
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
from aqt.utils import restoreGeom, saveGeom, tooltip

from . import dong_bo

_HOP = None
_VAI_TRO = Qt.ItemDataRole.UserRole
_MAU_CHON = QColor(60, 170, 90, 90)
QUY_TAC = [
    ("khong_rong", "Không rỗng", "Chỉ một bản có nội dung, các bản kia trống: lấy bản có nội dung. Dòng khác: bỏ qua"),
    ("moi_nhat", "Sửa sau cùng", "Lấy bản của note sửa gần nhất (giờ sửa tính cho cả note, không riêng từng trường)"),
    ("da_so", "Đa số", "Lấy bản có nhiều note giống nhau nhất; hoà: bỏ qua"),
    ("bo_qua", "Bỏ qua", "Không sửa dòng này"),
]
_RE_ANH = re.compile(r"<img\b[^>]*?\bsrc\s*=\s*[\"']?([^\"'\s>]+)[^>]*>", re.IGNORECASE)
_RE_XUONG_DONG = re.compile(r"<br\s*/?>|</div>|</p>|</li>", re.IGNORECASE)
_RE_THE = re.compile(r"<[^>]*>")


def mo(bo, cau_hinh, bat_tat):
    global _HOP
    if _HOP is not None:
        _HOP.show()
        _HOP.raise_()
        _HOP.activateWindow()
        _HOP.lam_moi()
        return
    _HOP = HopThoai(bo, cau_hinh, bat_tat)
    _HOP.show()


def xem_truoc(x):
    """Chữ hiện trong bảng: ảnh thành [tên file], xuống dòng thành ⏎, bỏ thẻ HTML."""
    if x is None:
        return "∅ không có trường"
    t = _RE_ANH.sub(lambda m: f"[{m.group(1)}]", x)
    t = _RE_XUONG_DONG.sub(" ⏎ ", t)
    t = html.unescape(_RE_THE.sub("", t))
    t = re.sub(r"\s+", " ", t).strip()
    return t or "(trống)"


def vi_tri_du_lieu(o, du_lieu):
    """Vị trí mục có dữ liệu `du_lieu` trong QComboBox `o`, -1 nếu không có. findData của Qt không so được tuple
    Python (vd tags của nhóm, ("tag", j)): luôn ra -1."""
    return next((i for i in range(o.count()) if o.itemData(i) == du_lieu), -1)


def chon_theo(lech, quy_tac):
    """Vị trí note được lấy theo quy tắc (("tag", j) hoặc khoá trong QUY_TAC); None = bỏ qua."""
    nd = lech.noi_dung
    co = [j for j, x in enumerate(nd) if x is not None]
    if isinstance(quy_tac, tuple):
        j = quy_tac[1]
        return j if j < len(nd) and nd[j] is not None else None
    if quy_tac == "khong_rong":
        day = {nd[j] for j in co if nd[j].strip()}
        if len(day) == 1:
            x = day.pop()
            return next(j for j in co if nd[j] == x)
        return None
    if quy_tac == "moi_nhat":
        return max(co, key=lambda j: (lech.mod[j], -j)) if co else None
    if quy_tac == "da_so":
        dem = Counter(nd[j] for j in co).most_common()
        if len(dem) > 1 and dem[0][1] > dem[1][1]:
            return next(j for j in co if nd[j] == dem[0][0])
        return None
    return None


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


class HopThoai(QDialog):
    def __init__(self, bo, cau_hinh, bat_tat):
        super().__init__(mw)
        du_ba_nut(self)
        self.bo, self.cau_hinh, self.bat_tat = bo, cau_hinh, bat_tat
        self.setWindowTitle("Đồng bộ thẻ tương ứng")
        self.lech, self.thong_ke = {}, []  # {tags: [Lech]}, [(tags, đủ, thiếu)]
        self.chon = {}  # (nhom, truong) -> vị trí note được lấy
        self.dong = []  # các Lech đang hiện, theo hàng
        self._bam_truoc = None  # (khoá dòng, bản lấy trước đó) của lần bấm ô gần nhất: nhấp đúp trả lại như cũ
        self.dang_doc = False

        self.o_loai = QComboBox()
        self.o_truong = QComboBox()
        for o in (self.o_loai, self.o_truong):
            o.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.o_loai.setToolTip("Nhóm thẻ tương ứng (config nhom); số trong ngoặc: số nhóm đang lệch")
        self.o_truong.setToolTip("Chỉ hiện dòng của một trường; số trong ngoặc: số dòng")
        self.o_tu_dong = QComboBox()
        self.o_tu_dong.addItem("Tự đồng bộ: Bật", True)
        self.o_tu_dong.addItem("Tự đồng bộ: Tắt", False)
        self.o_tu_dong.setItemData(
            0, "Sửa một note (editor, Find and Replace, import CSV...) thì trường vừa sửa và tag được chép sang các "
            "note cùng nhóm, cùng một bước hoàn tác", Qt.ItemDataRole.ToolTipRole)
        self.o_tu_dong.setItemData(
            1, "Không chép. Bật lại: sửa lúc tắt không lan, hiện ở bảng này", Qt.ItemDataRole.ToolTipRole)
        self.o_tu_dong.setToolTip("Cũng bật tắt được ở menu Admin_GenZ > Kiểm tra > Tự đồng bộ khi sửa")
        self.nut_quet = QPushButton("Quét lại")
        self.nut_quet.setToolTip("Đọc lại collection, tìm lại các chỗ lệch")
        tren = QHBoxLayout()
        tren.addWidget(QLabel("Nhóm:"))
        tren.addWidget(self.o_loai)
        tren.addWidget(QLabel("Trường:"))
        tren.addWidget(self.o_truong)
        tren.addStretch(1)
        tren.addWidget(self.o_tu_dong)
        tren.addWidget(self.nut_quet)

        self.tom_tat = QLabel()
        self.tom_tat.setWordWrap(True)
        self.tom_tat.setTextFormat(Qt.TextFormat.RichText)

        self.bang = QTableWidget()
        self.bang.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.bang.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bang.setWordWrap(True)
        self.bang.verticalHeader().setVisible(False)
        self.bang.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)

        self.o_lay = QComboBox()
        self.o_lay.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.o_lay.setToolTip("Bản lấy cho các dòng; bấm Áp để chọn. Bấm thẳng vào ô trong bảng cũng được")
        self.nut_ap = QPushButton()
        self.nut_ap.setToolTip(
            "Chọn bản theo ô Lấy bản cho các dòng đang chọn (không chọn dòng nào: mọi dòng đang hiện)")
        self.nut_browser = QPushButton("Mở trong Browser")
        self.nut_browser.setToolTip("Mở các note của các dòng đang chọn trong Browser (nhấp đúp một dòng cũng được)")
        self.nut_ghi = QPushButton()
        self.nut_ghi.setToolTip(
            "Chép bản đã chọn (ô xanh) sang các note còn lại của nhóm, mọi nhóm / trường đã chọn. Một bước hoàn tác")
        self.nut_dong = QPushButton("Đóng")
        duoi = QHBoxLayout()
        duoi.addWidget(QLabel("Lấy bản:"))
        duoi.addWidget(self.o_lay)
        duoi.addWidget(self.nut_ap)
        duoi.addWidget(self.nut_browser)
        duoi.addStretch(1)
        duoi.addWidget(self.nut_ghi)
        duoi.addWidget(self.nut_dong)

        lop = QVBoxLayout(self)
        lop.addLayout(tren)
        lop.addWidget(self.tom_tat)
        lop.addWidget(self.bang, 1)
        lop.addLayout(duoi)

        qconnect(self.o_loai.currentIndexChanged, lambda _i: self._doi_loai())
        qconnect(self.o_truong.currentIndexChanged, lambda _i: self._ve_bang())
        qconnect(self.o_tu_dong.currentIndexChanged, self._doi_tu_dong)
        qconnect(self.nut_quet.clicked, self.lam_moi)
        qconnect(self.nut_ap.clicked, self._ap)
        qconnect(self.nut_browser.clicked, self._mo_browser)
        qconnect(self.nut_ghi.clicked, self._ghi)
        qconnect(self.nut_dong.clicked, self.reject)
        qconnect(self.bang.cellClicked, self._bam_o)
        qconnect(self.bang.cellDoubleClicked, self._nhap_dup)
        qconnect(self.bang.itemSelectionChanged, self._cap_nhat_nut)

        self.resize(1150, 720)
        restoreGeom(self, "dong_bo_tuong_ung")
        self._dat_tu_dong()
        self.lam_moi()

    # ---------- đọc ----------

    def _dat_tu_dong(self):
        self.o_tu_dong.blockSignals(True)
        self.o_tu_dong.setCurrentIndex(0 if self.cau_hinh().get("tu_dong", True) else 1)
        self.o_tu_dong.blockSignals(False)

    def _doi_tu_dong(self, i):
        self.bat_tat(bool(self.o_tu_dong.itemData(i)))
        b = getattr(mw, "_dong_bo_tu_dong", None)
        if b is not None:
            b.blockSignals(True)
            b.setChecked(bool(self.o_tu_dong.itemData(i)))
            b.blockSignals(False)

    def lam_moi(self):
        if self.dang_doc:
            return
        tt = self.bo.tt
        if tt is None or mw.col is None:
            self.tom_tat.setText("Chưa mở hồ sơ.")
            return
        self.dang_doc = True
        self.nut_quet.setEnabled(False)
        self.tom_tat.setText("Đang đọc…")
        cfg = self.cau_hinh()

        def xong(kq):
            self.dang_doc = False
            self.nut_quet.setEnabled(True)
            self.lech, self.thong_ke = kq
            con = {(l.nhom, l.truong) for ds in self.lech.values() for l in ds}
            self.chon = {k: v for k, v in self.chon.items() if k in con}
            for ds in self.lech.values():
                for l in ds:
                    k = (l.nhom, l.truong)
                    if k not in self.chon:
                        j = chon_theo(l, "khong_rong")
                        if j is not None:
                            self.chon[k] = j
            self._dien_loai()

        def loi(e):
            self.dang_doc = False
            self.nut_quet.setEnabled(True)
            self.tom_tat.setText(f"Lỗi khi đọc: {html.escape(repr(e))}")

        op = QueryOp(parent=self, op=lambda col: dong_bo.tim_lech(col, cfg, tt), success=xong)
        op.failure(loi).run_in_background()

    def _dien_loai(self):
        cu = self.o_loai.currentData()
        self.o_loai.blockSignals(True)
        self.o_loai.clear()
        for tags, ds in self.lech.items():
            so_nhom = len({l.nhom for l in ds})
            self.o_loai.addItem(f"{' + '.join(tags)} ({so_nhom})", tags)
            self.o_loai.setItemData(
                self.o_loai.count() - 1,
                f"{so_nhom} nhóm có ít nhất một trường khác nhau giữa các note {', '.join(tags)}; {len(ds)} dòng",
                Qt.ItemDataRole.ToolTipRole,
            )
        i = vi_tri_du_lieu(self.o_loai, cu) if cu is not None else -1
        self.o_loai.setCurrentIndex(i if i >= 0 else 0)
        self.o_loai.blockSignals(False)
        self._doi_loai()

    def _tags(self):
        return self.o_loai.currentData() or ()

    def _doi_loai(self):
        tags = self._tags()
        ds = self.lech.get(tags, [])
        cu = self.o_truong.currentData()
        self.o_truong.blockSignals(True)
        self.o_truong.clear()
        self.o_truong.addItem(f"Mọi trường ({len(ds)})", None)
        for truong, so in Counter(l.truong for l in ds).most_common():
            self.o_truong.addItem(f"{truong} ({so})", truong)
        i = vi_tri_du_lieu(self.o_truong, cu) if cu is not None else 0
        self.o_truong.setCurrentIndex(i if i >= 0 else 0)
        self.o_truong.blockSignals(False)
        cu_lay = self.o_lay.currentData()
        self.o_lay.blockSignals(True)
        self.o_lay.clear()
        for j, t in enumerate(tags):
            self.o_lay.addItem(t, ("tag", j))
            self.o_lay.setItemData(j, f"Lấy bản của note {t}", Qt.ItemDataRole.ToolTipRole)
        self.o_lay.insertSeparator(self.o_lay.count())
        for khoa, chu, giai_thich in QUY_TAC:
            self.o_lay.addItem(chu, khoa)
            self.o_lay.setItemData(self.o_lay.count() - 1, giai_thich, Qt.ItemDataRole.ToolTipRole)
        i = vi_tri_du_lieu(self.o_lay, cu_lay) if cu_lay is not None else -1
        self.o_lay.setCurrentIndex(i if i >= 0 else 0)
        self.o_lay.blockSignals(False)
        self._ve_bang()

    # ---------- bảng ----------

    def _ve_bang(self):
        tags = self._tags()
        truong = self.o_truong.currentData()
        self.dong = [l for l in self.lech.get(tags, []) if truong is None or l.truong == truong]
        b = self.bang
        b.setUpdatesEnabled(False)
        b.clearContents()
        b.setColumnCount(3 + len(tags))
        b.setHorizontalHeaderLabels(["Nhóm", "Trường", *tags, "Lấy"])
        b.setRowCount(len(self.dong))
        dam = QFont(b.font())
        dam.setBold(True)
        for r, l in enumerate(self.dong):
            o = QTableWidgetItem(l.nhan)
            o.setToolTip(f"{html.escape(l.nhan)}<br>note: {', '.join(map(str, l.nhom))}<br>Nhấp đúp: mở Browser")
            b.setItem(r, 0, o)
            b.setItem(r, 1, QTableWidgetItem(l.truong))
            for c in range(2, 2 + len(tags)):  # loại nhóm không có note (nhóm thiếu): ô trống
                b.setItem(r, c, QTableWidgetItem())
            for j, x in enumerate(l.noi_dung):  # mỗi bản vào đúng cột loại của note đó
                o = QTableWidgetItem(xem_truoc(x))
                gio = time.strftime("%d/%m/%Y %H:%M", time.localtime(l.mod[j]))
                tho = "(không có trường)" if x is None else html.escape(x) or "(trống)"
                o.setToolTip(
                    f"<b>{l.tags[j]}</b>, note sửa lúc {gio}<br>Bấm: lấy bản này · nhấp đúp: mở Browser<hr>{tho}")
                b.setItem(r, self._cot(l.tags[j]), o)
            b.setItem(r, 2 + len(tags), QTableWidgetItem())
            self._to_dong(r, dam)
        dau = b.horizontalHeader()
        dau.setSectionResizeMode(0, QHeaderView.ResizeMode.Interactive)
        dau.setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)
        for j in range(len(tags)):
            dau.setSectionResizeMode(2 + j, QHeaderView.ResizeMode.Stretch)
        dau.setSectionResizeMode(2 + len(tags), QHeaderView.ResizeMode.ResizeToContents)
        b.setColumnWidth(0, 170)
        b.setUpdatesEnabled(True)
        self._tom_tat()
        self._cap_nhat_nut()

    def _cot(self, tag):
        """Cột của loại `tag` trong bảng (cột 2 trở đi, theo thứ tự loại của nhóm đang xem)."""
        return 2 + self._tags().index(tag)

    def _to_dong(self, r, dam=None):
        """Tô ô của bản được lấy, cột Lấy ghi tag của nó."""
        l = self.dong[r]
        j_chon = self.chon.get((l.nhom, l.truong))
        if dam is None:
            dam = QFont(self.bang.font())
            dam.setBold(True)
        for j, t in enumerate(l.tags):
            o = self.bang.item(r, self._cot(t))
            if o is None:
                continue
            chon = j == j_chon
            o.setBackground(QBrush(_MAU_CHON) if chon else QBrush())
            o.setFont(dam if chon else self.bang.font())
        lay = self.bang.item(r, 2 + len(self._tags()))
        if lay is not None:
            lay.setText(l.tags[j_chon] if j_chon is not None else "—")
            lay.setToolTip(
                f"Ghi: chép bản {l.tags[j_chon]} sang các note còn lại" if j_chon is not None else "Bỏ qua dòng này")

    def _tom_tat(self):
        phan = []
        for tags, du, thieu in self.thong_ke:
            ds = self.lech.get(tuple(tags), [])
            phan.append(
                f"<b>{' + '.join(tags)}</b>: {du} nhóm đủ" + (f", {thieu} nhóm thiếu note" if thieu else "")
                + f", {len({l.nhom for l in ds})} nhóm lệch"
            )
        so_chon = len(self.chon)
        self.tom_tat.setText(
            " · ".join(phan) + "<br><small>Mỗi dòng: một trường khác nhau giữa các note cùng nhóm. Bấm ô để lấy bản đó "
            f"(xanh), hoặc chọn ở ô Lấy bản rồi Áp. Ghi: chép sang các note còn lại. Đã chọn: {so_chon} dòng.</small>"
        )

    def _hang_chon(self):
        return sorted({i.row() for i in self.bang.selectionModel().selectedRows()})

    def _cap_nhat_nut(self):
        hang = self._hang_chon()
        self.nut_ap.setText(f"Áp cho {len(hang)} dòng chọn" if hang else f"Áp cho mọi {len(self.dong)} dòng")
        self.nut_ap.setEnabled(bool(self.dong))
        self.nut_browser.setEnabled(bool(hang))
        self.nut_ghi.setText(f"Ghi {len(self.chon)} dòng")
        self.nut_ghi.setEnabled(bool(self.chon) and not self.dang_doc)

    def _bam_o(self, r, c):
        self._bam_truoc = None
        if r >= len(self.dong):
            return
        l = self.dong[r]
        tags = self._tags()
        t = tags[c - 2] if 2 <= c < 2 + len(tags) else None
        j = l.tags.index(t) if t in l.tags else -1
        if j < 0 or l.noi_dung[j] is None:
            return
        k = (l.nhom, l.truong)
        self._bam_truoc = (k, self.chon.get(k))
        if self.chon.get(k) == j:
            del self.chon[k]
        else:
            self.chon[k] = j
        self._to_dong(r)
        self._tom_tat()
        self._cap_nhat_nut()

    def _nhap_dup(self, r, _c):
        """Nhấp đúp ô bất kỳ của dòng: mở Browser tìm đúng các note của nhóm (mọi loại tương ứng). Lần bấm đầu của cú
        nhấp đúp vào ô một bản đã đổi bản lấy: trả lại như trước."""
        if r >= len(self.dong):
            return
        l = self.dong[r]
        k = (l.nhom, l.truong)
        if self._bam_truoc is not None and self._bam_truoc[0] == k:
            cu = self._bam_truoc[1]
            if cu is None:
                self.chon.pop(k, None)
            else:
                self.chon[k] = cu
            self._to_dong(r)
            self._tom_tat()
            self._cap_nhat_nut()
        self._bam_truoc = None
        self._browser(l.nhom)

    def _ap(self):
        quy_tac = self.o_lay.currentData()
        tags = self._tags()
        hang = self._hang_chon() or range(len(self.dong))
        for r in hang:
            l = self.dong[r]
            q = quy_tac
            if isinstance(q, tuple):  # bản của một loại: vị trí của loại đó trong nhóm (nhóm thiếu note có thể không có)
                q = ("tag", l.tags.index(tags[q[1]])) if tags[q[1]] in l.tags else "bo_qua"
            j = chon_theo(l, q)
            k = (l.nhom, l.truong)
            if j is None:
                self.chon.pop(k, None)
            else:
                self.chon[k] = j
            self._to_dong(r)
        self._tom_tat()
        self._cap_nhat_nut()

    def _browser(self, nids):
        browser = aqt.dialogs.open("Browser", mw)
        browser.search_for("nid:" + ",".join(str(n) for n in nids))

    def _mo_browser(self):
        nids = [n for r in self._hang_chon() for n in self.dong[r].nhom]
        if nids:
            self._browser(list(dict.fromkeys(nids)))

    # ---------- ghi ----------

    def _ghi(self):
        theo = {(l.nhom, l.truong): l for ds in self.lech.values() for l in ds}
        chon = [(theo[k], j) for k, j in self.chon.items() if k in theo]
        if not chon:
            return
        cfg = self.cau_hinh()
        kq = {}

        def op(col):
            changes, kq["so"] = dong_bo.sua_lech(col, cfg, chon)
            return changes

        def xong(_changes):
            tooltip(f"Đã sửa {len(chon)} dòng: ghi {kq['so']} note (Ctrl+Z: hoàn tác)", parent=self)
            self.chon = {}
            self.lam_moi()

        self.nut_ghi.setEnabled(False)
        CollectionOp(parent=self, op=op).success(xong).run_in_background(initiator=self)

    def reject(self):
        global _HOP
        saveGeom(self, "dong_bo_tuong_ung")
        _HOP = None
        super().reject()
