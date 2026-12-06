"""Tab "Thẻ Mới": chọn số thẻ lấy theo từng tag (N2, N3, N4, N5...), không quan tâm deck,
rồi gom tất cả vào MỘT bộ thẻ lọc mới. Thẻ đang bị bộ thẻ lọc khác giữ được đưa về deck
gốc trước (mo_tao_bo_loc), nên không thẻ nào bị bỏ sót."""

import html
import random
import time

import aqt
from anki.errors import SearchError
from anki.utils import ids2str
from aqt import mw
from aqt.qt import (
    QAbstractItemView,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    Qt,
    qconnect,
)
from aqt.utils import showWarning

from .hop_thoai_chung import mo_tao_bo_loc

# (chữ hiện, điều kiện)
DIEU_KIEN_SAN = [
    ("Thẻ mới (is:new)", "is:new"),
    ("Đến hạn hôm nay (is:due)", "is:due"),
    ("Mới hoặc đến hạn", "(is:new or is:due)"),
    ("Tất cả thẻ", ""),
]
_TU_GO = "Tự gõ…"

# (chữ hiện, khoá config)
THU_TU = [
    ("Theo thứ tự trong deck", "due"),
    ("Thẻ thêm vào trước lấy trước", "cu"),
    ("Ngẫu nhiên", "ngau_nhien"),
]

_COT_TAG = 0


def _cot_co(j):
    """Cột "có sẵn" của loại thứ j (0 = JP_VN, 1 = VN_JP); cột "lấy" ngay sau nó."""
    return 1 + 2 * j


class TabTheMoi(QWidget):
    def __init__(self, cau_hinh, luu_cau_hinh, parent=None):
        super().__init__(parent)
        self.c = cau_hinh
        self.luu_cau_hinh = luu_cau_hinh
        self.loai = [cau_hinh["tag_jp_vn"], cau_hinh["tag_vn_jp"]]
        self.tags = list(cau_hinh["moi_so_luong"])
        self.cids = {}  # (tag, loại) -> [cid] khớp điều kiện, đã xếp theo thứ tự chọn
        self.o_so = {}  # (tag, loại) -> QSpinBox
        self._dung_giao_dien()

    # ---------- giao diện ----------

    def _dung_giao_dien(self):
        c = self.c
        dk = c["moi_dieu_kien"]
        self.chon_dk = QComboBox()
        self.chon_dk.addItems([ten for ten, _ in DIEU_KIEN_SAN] + [_TU_GO])
        san = [d for _, d in DIEU_KIEN_SAN]
        self.chon_dk.setCurrentIndex(san.index(dk) if dk in san else len(san))
        self.o_dk = QLineEdit(dk)
        self.o_dk.setPlaceholderText("Cú pháp tìm kiếm của Anki (để trống = mọi thẻ của tag)")
        qconnect(self.chon_dk.activated, self._doi_dieu_kien)
        qconnect(self.o_dk.textEdited, self._go_dieu_kien)
        qconnect(self.o_dk.returnPressed, self.dem)

        self.chon_thu_tu = QComboBox()
        self.chon_thu_tu.addItems([ten for ten, _ in THU_TU])
        khoa = [k for _, k in THU_TU]
        self.chon_thu_tu.setCurrentIndex(khoa.index(c["moi_thu_tu"]) if c["moi_thu_tu"] in khoa else 0)
        qconnect(self.chon_thu_tu.activated, lambda _i: self.dem())

        nut_dem = QPushButton("Đếm lại")
        nut_dem.setAutoDefault(False)
        qconnect(nut_dem.clicked, self.dem)

        hang_dk = QHBoxLayout()
        hang_dk.addWidget(QLabel("Điều kiện:"))
        hang_dk.addWidget(self.chon_dk)
        hang_dk.addWidget(self.o_dk, 1)
        hang_dk.addWidget(nut_dem)

        hang_thu_tu = QHBoxLayout()
        hang_thu_tu.addWidget(QLabel("Chọn thẻ nào trước:"))
        hang_thu_tu.addWidget(self.chon_thu_tu)
        hang_thu_tu.addStretch()

        gioi_thieu = QLabel(
            f"Lấy thẻ theo tag cấp độ và loại {html.escape(self.loai[0])} / {html.escape(self.loai[1])}, "
            "<b>không quan tâm nằm ở deck nào</b>. Thẻ đang bị bộ thẻ lọc khác giữ "
            "sẽ được đưa về deck gốc rồi mới vào bộ thẻ lọc mới. Thẻ suspend/bury không tính."
        )
        gioi_thieu.setWordWrap(True)

        self.bang = QTableWidget(0, 1 + 2 * len(self.loai))
        self.bang.setHorizontalHeaderLabels(["Tag"] + [f"{l}: {x}" for l in self.loai for x in ("có sẵn", "lấy")])
        self.bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bang.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.bang.verticalHeader().hide()
        dau = self.bang.horizontalHeader()
        dau.setSectionResizeMode(_COT_TAG, QHeaderView.ResizeMode.Stretch)
        for cot in range(1, self.bang.columnCount()):
            dau.setSectionResizeMode(cot, QHeaderView.ResizeMode.Interactive)
            self.bang.setColumnWidth(cot, 115)
        qconnect(self.bang.cellDoubleClicked, self._mo_tag)
        self._dung_bang()

        self.tong = QLabel()
        self.nut_tao = QPushButton("Tạo bộ thẻ lọc…")
        self.nut_tao.setAutoDefault(False)
        qconnect(self.nut_tao.clicked, self._tao)
        nut_xem = QPushButton("Xem trong Browser")
        nut_xem.setAutoDefault(False)
        qconnect(nut_xem.clicked, self._xem)
        nut_0 = QPushButton("Đặt tất cả về 0")
        nut_0.setAutoDefault(False)
        qconnect(nut_0.clicked, lambda: [o.setValue(0) for o in self.o_so.values()])
        hang_nut = QHBoxLayout()
        hang_nut.addWidget(self.nut_tao)
        hang_nut.addWidget(nut_xem)
        hang_nut.addWidget(nut_0)
        hang_nut.addStretch()

        bo_cuc = QVBoxLayout(self)
        bo_cuc.addLayout(hang_dk)
        bo_cuc.addLayout(hang_thu_tu)
        bo_cuc.addWidget(gioi_thieu)
        bo_cuc.addWidget(self.bang, 1)
        bo_cuc.addWidget(QLabel("<small>Nháy đúp một ô để xem các thẻ đó trong Browser (cột Tag = cả hai loại).</small>"))
        bo_cuc.addWidget(self.tong)
        bo_cuc.addLayout(hang_nut)
        self._cap_nhat_tong()

    def _dung_bang(self):
        so_luong = self.c["moi_so_luong"]
        self.bang.setRowCount(len(self.tags))
        for hang, tag in enumerate(self.tags):
            self.bang.setItem(hang, _COT_TAG, QTableWidgetItem(f"tag:{tag}"))
            theo_loai = so_luong[tag] if isinstance(so_luong[tag], dict) else {}
            for j, loai in enumerate(self.loai):
                co = QTableWidgetItem("…")
                co.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.bang.setItem(hang, _cot_co(j), co)
                o = QSpinBox()
                o.setRange(0, 99999)
                o.setValue(int(theo_loai.get(loai) or 0))
                o.setAlignment(Qt.AlignmentFlag.AlignRight)
                qconnect(o.valueChanged, self._cap_nhat_tong)
                self.bang.setCellWidget(hang, _cot_co(j) + 1, o)
                self.o_so[(tag, loai)] = o

    def _doi_dieu_kien(self, i):
        if i < len(DIEU_KIEN_SAN):
            self.o_dk.setText(DIEU_KIEN_SAN[i][1])
            self.dem()
        else:
            self.o_dk.setFocus()

    def _go_dieu_kien(self, chu):
        san = [d for _, d in DIEU_KIEN_SAN]
        self.chon_dk.setCurrentIndex(san.index(chu) if chu in san else len(san))

    # ---------- xử lý ----------

    def _tim(self, tag, loai=None):
        """loai=None: cả hai loại."""
        dk = self.o_dk.text().strip()
        loc_loai = f'"tag:{loai}"' if loai else "(" + " or ".join(f'"tag:{l}"' for l in self.loai) + ")"
        return f'"tag:{tag}" {loc_loai} -is:suspended -is:buried' + (f" ({dk})" if dk else "")

    def _xep(self, cids):
        thu_tu = THU_TU[self.chon_thu_tu.currentIndex()][1]
        if thu_tu == "ngau_nhien":
            cids = list(cids)
            random.shuffle(cids)
            return cids
        if thu_tu == "cu":
            return sorted(cids)
        # thứ tự trong deck: thẻ mới theo vị trí, thẻ ôn theo hạn
        return mw.col.db.list(f"select id from cards where id in {ids2str(cids)} order by type, due, ord, id")

    def dem(self):
        if mw.col is None:
            return
        self.cids = {}
        for hang, tag in enumerate(self.tags):
            for j, loai in enumerate(self.loai):
                try:
                    cids = mw.col.find_cards(self._tim(tag, loai))
                except SearchError as e:
                    showWarning(f"Điều kiện không hợp lệ:\n{e}", parent=self)
                    return
                self.cids[(tag, loai)] = self._xep(cids) if cids else []
                self.bang.item(hang, _cot_co(j)).setText(str(len(cids)))
        self._luu()
        self._cap_nhat_tong()

    def _chon(self):
        """[((tag, loại), [cid đã chọn])], thẻ đã thuộc dòng trước thì không lấy lại."""
        da_lay, kq = set(), []
        for khoa, o in self.o_so.items():
            ds = [cid for cid in self.cids.get(khoa, []) if cid not in da_lay][: o.value()]
            da_lay.update(ds)
            kq.append((khoa, ds))
        return kq

    def _cap_nhat_tong(self, *_):
        if not self.cids:
            self.tong.setText("Bấm <b>Đếm lại</b> để đếm thẻ.")
            self.nut_tao.setEnabled(False)
            return
        chon = self._chon()
        tong = sum(len(ds) for _, ds in chon)
        phan = []
        for (tag, loai), ds in chon:
            if not ds and not self.o_so[(tag, loai)].value():
                continue
            chu = f"{html.escape(tag)} {html.escape(loai)}: {len(ds)}"
            thieu = self.o_so[(tag, loai)].value() - len(ds)
            if thieu > 0:
                chu += f" <span style='color:red'>(thiếu {thieu})</span>"
            phan.append(chu)
        chi_tiet = ", ".join(phan) or "chưa chọn số lượng"
        self.tong.setText(f"Sẽ lấy <b>{tong} thẻ</b> — {chi_tiet}")
        self.nut_tao.setEnabled(tong > 0)

    def _luu(self):
        self.c["moi_dieu_kien"] = self.o_dk.text().strip()
        self.c["moi_thu_tu"] = THU_TU[self.chon_thu_tu.currentIndex()][1]
        self.c["moi_so_luong"] = {
            tag: {loai: self.o_so[(tag, loai)].value() for loai in self.loai} for tag in self.tags
        }
        self.luu_cau_hinh(self.c)

    def _cids_chon(self):
        return [cid for _, ds in self._chon() for cid in ds]

    def _tao(self):
        cids = self._cids_chon()
        if not cids:
            return
        self._luu()
        ten = "Thẻ mới " + " ".join(f"{tag}·{loai}-{len(ds)}" for (tag, loai), ds in self._chon() if ds)
        mo_tao_bo_loc(f"cid:{','.join(map(str, cids))}", f"{ten} {time.strftime('%d-%m %H:%M')}", parent=self.window())

    def _xem(self):
        cids = self._cids_chon()
        if cids:
            _browser(f"cid:{','.join(map(str, cids))}")

    def _mo_tag(self, hang, cot):
        loai = None if cot == _COT_TAG else self.loai[(cot - 1) // 2]
        _browser(self._tim(self.tags[hang], loai))


def _browser(tim):
    aqt.dialogs.open("Browser", mw).search_for(tim)
