"""Tab "Thẻ Mới": chọn số thẻ lấy theo nhóm (tag N2..N5, hoặc thẻ không tag cấp độ trong deck
N2-N3 / N4-N5; xem config moi_dong) × loại (JP_VN / VN_JP), rồi gom vào MỘT bộ thẻ lọc mới.

Hai bảng riêng:
- Thẻ thường (không suspend/bury) theo điều kiện chọn ở trên.
- Thẻ suspend (ưu tiên đặc biệt): bỏ suspend các thẻ được chọn rồi gom vào bộ thẻ lọc RIÊNG.

Thẻ đang bị bộ thẻ lọc khác giữ được đưa về deck gốc trước (mo_tao_bo_loc), nên không sót."""

import html
import random
import time

import aqt
from anki.errors import SearchError
from anki.utils import ids2str
from aqt import mw
from aqt.operations import CollectionOp
from aqt.qt import (
    QAbstractItemView,
    QComboBox,
    QGroupBox,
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


def _browser(tim):
    aqt.dialogs.open("Browser", mw).search_for(tim)


def _nut(chu, ham):
    nut = QPushButton(chu)
    nut.setAutoDefault(False)
    qconnect(nut.clicked, ham)
    return nut


class BangChon(QGroupBox):
    """Bảng tag × loại với ô số lượng, dòng tổng và nút tạo bộ thẻ lọc.

    tim(tag, loai) -> câu tìm kiếm; xep(cids) -> cids đã xếp; luu() lưu config; ten_bo: tiền tố tên bộ lọc;
    bo_suspend: bỏ suspend các thẻ được chọn trước khi tạo bộ lọc."""

    def __init__(self, tieu_de, so_luong, dong, loai, tim, xep, luu, ten_bo, bo_suspend=False):
        super().__init__(tieu_de)
        self.luu = luu
        self.tags = [khoa for khoa, _ in dong]  # khoá dòng (vd N2), cũng là khoá config
        self.tim_dong = dict(dong)  # khoá -> câu tìm của dòng
        self.loai = loai
        self.tim, self.xep, self.ten_bo, self.bo_suspend = tim, xep, ten_bo, bo_suspend
        self.cids = {}  # (tag, loại) -> [cid], đã xếp theo thứ tự chọn
        self.o_so = {}  # (tag, loại) -> QSpinBox

        self.bang = QTableWidget(len(dong), 1 + 2 * len(loai))
        self.bang.setHorizontalHeaderLabels(["Nhóm"] + [f"{l}: {x}" for l in loai for x in ("có sẵn", "lấy")])
        self.bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bang.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.bang.verticalHeader().hide()
        dau = self.bang.horizontalHeader()
        dau.setSectionResizeMode(_COT_TAG, QHeaderView.ResizeMode.Stretch)
        for cot in range(1, self.bang.columnCount()):
            dau.setSectionResizeMode(cot, QHeaderView.ResizeMode.Interactive)
            self.bang.setColumnWidth(cot, 115)
        qconnect(self.bang.cellDoubleClicked, self._mo_o)
        for hang, tag in enumerate(self.tags):
            o_ten = QTableWidgetItem(tag)
            o_ten.setToolTip(self.tim_dong[tag])
            self.bang.setItem(hang, _COT_TAG, o_ten)
            theo_loai = so_luong.get(tag) if isinstance(so_luong.get(tag), dict) else {}
            for j, l in enumerate(loai):
                co = QTableWidgetItem("…")
                co.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                self.bang.setItem(hang, _cot_co(j), co)
                o = QSpinBox()
                o.setRange(0, 99999)
                o.setValue(int(theo_loai.get(l) or 0))
                o.setAlignment(Qt.AlignmentFlag.AlignRight)
                qconnect(o.valueChanged, self._cap_nhat_tong)
                self.bang.setCellWidget(hang, _cot_co(j) + 1, o)
                self.o_so[(tag, l)] = o
        # đủ cao cho mọi dòng, khỏi cuộn
        self.bang.setMinimumHeight(self.bang.horizontalHeader().height() + 32 * len(dong) + 4)

        self.tong = QLabel()
        self.tong.setWordWrap(True)
        self.nut_tao = _nut("Tạo bộ thẻ lọc…", self._tao)
        hang_nut = QHBoxLayout()
        hang_nut.addWidget(self.nut_tao)
        hang_nut.addWidget(_nut("Xem trong Browser", self._xem))
        hang_nut.addWidget(_nut("Đặt tất cả về 0", lambda: [o.setValue(0) for o in self.o_so.values()]))
        hang_nut.addStretch()

        bo_cuc = QVBoxLayout(self)
        bo_cuc.addWidget(self.bang, 1)
        bo_cuc.addWidget(self.tong)
        bo_cuc.addLayout(hang_nut)
        self._cap_nhat_tong()

    def dem(self):
        """False nếu điều kiện lỗi."""
        self.cids = {}
        for hang, tag in enumerate(self.tags):
            for j, l in enumerate(self.loai):
                try:
                    cids = mw.col.find_cards(self.tim(self.tim_dong[tag], l))
                except SearchError as e:
                    showWarning(f"Điều kiện không hợp lệ:\n{e}", parent=self)
                    self.cids = {}
                    self._cap_nhat_tong()
                    return False
                self.cids[(tag, l)] = self.xep(cids) if cids else []
                self.bang.item(hang, _cot_co(j)).setText(str(len(cids)))
        self._cap_nhat_tong()
        return True

    def so_luong(self):
        return {tag: {l: self.o_so[(tag, l)].value() for l in self.loai} for tag in self.tags}

    def _chon(self):
        """[((tag, loại), [cid đã chọn])], thẻ đã thuộc dòng trước thì không lấy lại."""
        da_lay, kq = set(), []
        for khoa, o in self.o_so.items():
            ds = [cid for cid in self.cids.get(khoa, []) if cid not in da_lay][: o.value()]
            da_lay.update(ds)
            kq.append((khoa, ds))
        return kq

    def _cids_chon(self):
        return [cid for _, ds in self._chon() for cid in ds]

    def _cap_nhat_tong(self, *_):
        if not self.cids:
            self.tong.setText("Bấm <b>Đếm lại</b> để đếm thẻ.")
            self.nut_tao.setEnabled(False)
            return
        chon = self._chon()
        tong = sum(len(ds) for _, ds in chon)
        phan = []
        for (tag, l), ds in chon:
            muon = self.o_so[(tag, l)].value()
            if not muon:
                continue
            chu = f"{html.escape(tag)} {html.escape(l)}: {len(ds)}"
            if muon > len(ds):
                chu += f" <span style='color:red'>(thiếu {muon - len(ds)})</span>"
            phan.append(chu)
        self.tong.setText(f"Sẽ lấy <b>{tong} thẻ</b> — {', '.join(phan) or 'chưa chọn số lượng'}")
        self.nut_tao.setEnabled(tong > 0)

    def _tao(self):
        cids = self._cids_chon()
        if not cids:
            return
        self.luu()
        ten = self.ten_bo + " " + " ".join(f"{tag}·{l}-{len(ds)}" for (tag, l), ds in self._chon() if ds)
        ten = f"{ten} {time.strftime('%d-%m %H:%M')}"
        tim = f"cid:{','.join(map(str, cids))}"
        parent = self.window()
        if not self.bo_suspend:
            mo_tao_bo_loc(tim, ten, parent=parent)
            return

        def bo(col):
            return col.sched.unsuspend_cards(cids)

        def xong(_):
            self.dem()
            mo_tao_bo_loc(tim, ten, parent=parent)

        # thẻ suspend không vào được bộ thẻ lọc: bỏ suspend trước (Edit > Undo được)
        CollectionOp(parent, bo).success(xong).run_in_background()

    def _xem(self):
        cids = self._cids_chon()
        if cids:
            _browser(f"cid:{','.join(map(str, cids))}")

    def _mo_o(self, hang, cot):
        l = None if cot == _COT_TAG else self.loai[(cot - 1) // 2]
        _browser(self.tim(self.tim_dong[self.tags[hang]], l))


class TabTheMoi(QWidget):
    def __init__(self, cau_hinh, luu_cau_hinh, parent=None):
        super().__init__(parent)
        self.c = cau_hinh
        self.luu_cau_hinh = luu_cau_hinh
        self.loai = [cau_hinh["tag_jp_vn"], cau_hinh["tag_vn_jp"]]
        self.dong = [(khoa, tim) for khoa, tim in cau_hinh["moi_dong"]]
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

        hang_dk = QHBoxLayout()
        hang_dk.addWidget(QLabel("Điều kiện:"))
        hang_dk.addWidget(self.chon_dk)
        hang_dk.addWidget(self.o_dk, 1)
        hang_dk.addWidget(_nut("Đếm lại", self.dem))

        hang_thu_tu = QHBoxLayout()
        hang_thu_tu.addWidget(QLabel("Chọn thẻ nào trước:"))
        hang_thu_tu.addWidget(self.chon_thu_tu)
        hang_thu_tu.addStretch()

        gioi_thieu = QLabel(
            f"Lấy thẻ theo nhóm và loại {html.escape(self.loai[0])} / {html.escape(self.loai[1])}, "
            "(dòng tag N2..N5 <b>không quan tâm nằm ở deck nào</b>; dòng <i>không tag cấp</i> = thẻ trong deck đó "
            "không có tag N2..N5). Thẻ đang bị bộ thẻ lọc khác giữ sẽ được đưa về "
            "deck gốc rồi mới vào bộ thẻ lọc mới. Nháy đúp ô <i>có sẵn</i> để xem thẻ trong Browser."
        )
        gioi_thieu.setWordWrap(True)

        self.bang_suspend = BangChon(
            "⭐ Thẻ suspend — ưu tiên, bộ thẻ lọc riêng (tự bỏ suspend các thẻ được chọn; không theo điều kiện trên)",
            c["moi_so_luong_suspend"], self.dong, self.loai,
            self._tim_suspend, self._xep, self.luu, "Suspend", bo_suspend=True,
        )
        self.bang_thuong = BangChon(
            "Thẻ thường (không suspend/bury, theo điều kiện trên)",
            c["moi_so_luong"], self.dong, self.loai,
            self._tim_thuong, self._xep, self.luu, "Thẻ mới",
        )

        bo_cuc = QVBoxLayout(self)
        bo_cuc.addLayout(hang_dk)
        bo_cuc.addLayout(hang_thu_tu)
        bo_cuc.addWidget(gioi_thieu)
        bo_cuc.addWidget(self.bang_suspend)
        bo_cuc.addWidget(self.bang_thuong)
        bo_cuc.addStretch()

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

    def _loc_loai(self, loai):
        """loai=None: cả hai loại."""
        return f'"tag:{loai}"' if loai else "(" + " or ".join(f'"tag:{l}"' for l in self.loai) + ")"

    def _tim_thuong(self, tim_dong, loai=None):
        dk = self.o_dk.text().strip()
        return f"({tim_dong}) {self._loc_loai(loai)} -is:suspended -is:buried" + (f" ({dk})" if dk else "")

    def _tim_suspend(self, tim_dong, loai=None):
        return f"({tim_dong}) {self._loc_loai(loai)} is:suspended"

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
        if self.bang_suspend.dem() and self.bang_thuong.dem():
            self.luu()

    def luu(self):
        self.c["moi_dieu_kien"] = self.o_dk.text().strip()
        self.c["moi_thu_tu"] = THU_TU[self.chon_thu_tu.currentIndex()][1]
        self.c["moi_so_luong"] = self.bang_thuong.so_luong()
        self.c["moi_so_luong_suspend"] = self.bang_suspend.so_luong()
        self.luu_cau_hinh(self.c)
