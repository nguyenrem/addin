"""Tab "Thẻ Mới": chọn số thẻ lấy theo nhóm (tag N2..N5, hoặc thẻ không tag cấp độ trong deck
N2-N3 / N4-N5; xem config moi_dong) × loại (JP_VN / VN_JP), rồi gom vào MỘT bộ thẻ lọc mới.
Thẻ suspend/bury không tính.

Thẻ đang bị bộ thẻ lọc khác giữ được đưa về deck gốc trước (mo_tao_bo_loc), nên không sót."""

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
from aqt.utils import showWarning, tooltip

from .hop_thoai_chung import cot_keo_duoc, luu_cot, mo_tao_bo_loc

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


def loc_loai(loai, cac_loai):
    """Điều kiện tag của một loại; loai=None: một trong các loại."""
    return f'"tag:{loai}"' if loai else "(" + " or ".join(f'"tag:{l}"' for l in cac_loai) + ")"


def xep_the(cids, thu_tu):
    """Xếp cids theo khoá của THU_TU."""
    if thu_tu == "ngau_nhien":
        cids = list(cids)
        random.shuffle(cids)
        return cids
    if thu_tu == "cu":
        return sorted(cids)
    # thứ tự trong deck: thẻ mới theo vị trí, thẻ ôn theo hạn
    return mw.col.db.list(f"select id from cards where id in {ids2str(cids)} order by type, due, ord, id")


class BangChon(QWidget):
    """Bảng nhóm × loại với ô số lượng, dòng tổng và nút tạo bộ thẻ lọc.

    tim(câu tìm của dòng, loại) -> câu tìm của ô; xep(cids) -> cids đã xếp; luu() lưu config;
    ten_bo: tiền tố tên bộ lọc (chuỗi hoặc hàm trả chuỗi); khoa_cot: khoá lưu độ rộng cột;
    lay_het: thêm nút "Lấy hết"; mo_theo_cid: nháy đúp mở đúng các thẻ đã đếm (khi số đếm
    đã qua lọc mà câu tìm không có, vd lọc theo điểm) thay vì câu tìm của ô."""

    def __init__(self, so_luong, dong, loai, tim, xep, luu, ten_bo,
                 khoa_cot="the_moi", lay_het=False, mo_theo_cid=False):
        super().__init__()
        self.luu = luu
        self.tags = [khoa for khoa, _ in dong]  # khoá dòng (vd N2), cũng là khoá config
        self.tim_dong = dict(dong)  # khoá -> câu tìm của dòng
        self.loai = loai
        self.hien = list(loai)  # loại đang hiện; chỉ lấy thẻ của các loại này
        self.tim, self.xep, self.ten_bo = tim, xep, ten_bo
        self.khoa_cot, self.mo_theo_cid = khoa_cot, mo_theo_cid
        self.cids = {}  # (tag, loại) -> [cid], đã xếp theo thứ tự chọn
        self.o_so = {}  # (tag, loại) -> QSpinBox

        self.bang = QTableWidget(len(dong), 1 + 2 * len(loai))
        self.bang.setHorizontalHeaderLabels(["Nhóm"] + [x for l in loai for x in (l, "Lấy")])
        self.bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bang.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.bang.verticalHeader().hide()
        # mọi cột kéo giãn được; cột Nhóm vừa đủ chữ, cột số hẹp
        chu = max(
            [self.bang.horizontalHeader().fontMetrics().horizontalAdvance("Nhóm")]
            + [self.bang.fontMetrics().horizontalAdvance(t) for t in self.tags]
        )
        cot_keo_duoc(self.bang, khoa_cot, [chu + 24] + [75, 90] * len(loai))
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

        self.tong = QLabel()
        self.tong.setWordWrap(True)
        self.nut_tao = _nut("Tạo bộ thẻ lọc…", self._tao)
        hang_nut = QHBoxLayout()
        hang_nut.addWidget(self.nut_tao)
        hang_nut.addWidget(_nut("Xem trong Browser", self._xem))
        if lay_het:
            hang_nut.addWidget(_nut("Lấy hết", self._lay_het))
        hang_nut.addWidget(_nut("Đặt tất cả về 0", lambda: [o.setValue(0) for o in self.o_so.values()]))
        hang_nut.addStretch()

        bo_cuc = QVBoxLayout(self)
        bo_cuc.addWidget(self.bang, 1)
        bo_cuc.addWidget(self.tong)
        bo_cuc.addLayout(hang_nut)
        self._cap_nhat_tong()

    def tim_tho(self):
        """{(tag, loại): [cid]} theo câu tìm từng ô, chưa xếp; None nếu điều kiện lỗi (đã báo)."""
        tho = {}
        for tag in self.tags:
            for l in self.loai:
                try:
                    tho[(tag, l)] = list(mw.col.find_cards(self.tim(self.tim_dong[tag], l)))
                except SearchError as e:
                    showWarning(f"Điều kiện không hợp lệ:\n{e}", parent=self)
                    self.dat({})
                    return None
        return tho

    def dat(self, cids):
        """cids: {(tag, loại): [cid đã xếp]}, {} = chưa đếm. Hiện số thẻ có sẵn và dòng tổng."""
        self.cids = cids
        for hang, tag in enumerate(self.tags):
            for j, l in enumerate(self.loai):
                ds = cids.get((tag, l))
                self.bang.item(hang, _cot_co(j)).setText("…" if ds is None else str(len(ds)))
        self._cap_nhat_tong()

    def dem(self):
        """Tìm rồi xếp từng ô. False nếu điều kiện lỗi."""
        tho = self.tim_tho()
        if tho is None:
            return False
        self.dat({khoa: self.xep(ds) if ds else [] for khoa, ds in tho.items()})
        return True

    def luu_cot(self):
        luu_cot(self.bang, self.khoa_cot)

    def _lay_het(self):
        """Ô "Lấy" = mọi thẻ có sẵn (trừ thẻ dòng trên đã lấy), chỉ các loại đang hiện."""
        da_lay = set()
        for khoa, o in self.o_so.items():
            if khoa[1] not in self.hien:
                continue
            ds = [cid for cid in self.cids.get(khoa, []) if cid not in da_lay]
            da_lay.update(ds)
            o.setValue(len(ds))

    def dat_loai(self, hien):
        """Chỉ hiện (và chỉ lấy thẻ) các loại trong `hien`; cột loại khác bị ẩn."""
        self.hien = [l for l in self.loai if l in hien]
        for j, l in enumerate(self.loai):
            an = l not in self.hien
            self.bang.setColumnHidden(_cot_co(j), an)
            self.bang.setColumnHidden(_cot_co(j) + 1, an)
        self._cap_nhat_tong()

    def _ten(self, tag, l):
        """Tên ngắn của một ô: bỏ loại khi chỉ hiện một loại."""
        return tag if len(self.hien) == 1 else f"{tag} {l}"

    def so_luong(self):
        return {tag: {l: self.o_so[(tag, l)].value() for l in self.loai} for tag in self.tags}

    def _chon(self):
        """[((tag, loại), [cid đã chọn])], thẻ đã thuộc dòng trước thì không lấy lại."""
        da_lay, kq = set(), []
        for khoa, o in self.o_so.items():
            if khoa[1] not in self.hien:
                continue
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
            chu = f"{html.escape(self._ten(tag, l))}: {len(ds)}"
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
        ten_bo = self.ten_bo() if callable(self.ten_bo) else self.ten_bo
        dau = ten_bo + (f" {self.hien[0]}" if len(self.hien) == 1 else "")
        ten = dau + " " + " ".join(
            f"{tag if len(self.hien) == 1 else f'{tag}·{l}'}-{len(ds)}" for (tag, l), ds in self._chon() if ds
        )
        ten = f"{ten} {time.strftime('%d-%m %H:%M')}"
        tim = f"cid:{','.join(map(str, cids))}"
        mo_tao_bo_loc(tim, ten, parent=self.window())

    def _xem(self):
        cids = self._cids_chon()
        if cids:
            _browser(f"cid:{','.join(map(str, cids))}")

    def _mo_o(self, hang, cot):
        tag = self.tags[hang]
        if cot == _COT_TAG:  # cột Nhóm: mọi loại đang hiện
            l = self.hien[0] if len(self.hien) == 1 else None
        else:
            l = self.loai[(cot - 1) // 2]
        if not (self.mo_theo_cid and self.cids):
            _browser(self.tim(self.tim_dong[tag], l))
            return
        cids = list(dict.fromkeys(cid for x in ([l] if l else self.hien) for cid in self.cids.get((tag, x), [])))
        if cids:
            _browser(f"cid:{','.join(map(str, cids))}")
        else:
            tooltip("Không có thẻ nào.", parent=self)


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

        self.chon_loai = QComboBox()
        self.chon_loai.addItems([" + ".join(self.loai), *self.loai])
        loai = c.get("moi_loai") or ""
        self.chon_loai.setCurrentIndex(1 + self.loai.index(loai) if loai in self.loai else 0)
        qconnect(self.chon_loai.activated, self._doi_loai)

        hang_dk = QHBoxLayout()
        hang_dk.addWidget(QLabel("Điều kiện:"))
        hang_dk.addWidget(self.chon_dk)
        hang_dk.addWidget(self.o_dk, 1)
        hang_dk.addWidget(_nut("Đếm lại", self.dem))

        hang_thu_tu = QHBoxLayout()
        hang_thu_tu.addWidget(QLabel("Loại:"))
        hang_thu_tu.addWidget(self.chon_loai)
        hang_thu_tu.addSpacing(20)
        hang_thu_tu.addWidget(QLabel("Chọn thẻ nào trước:"))
        hang_thu_tu.addWidget(self.chon_thu_tu)
        hang_thu_tu.addStretch()

        self.bang_thuong = BangChon(
            c["moi_so_luong"], self.dong, self.loai, self._tim_thuong, self._xep, self.luu, "Thẻ mới"
        )
        self.bang_thuong.dat_loai(self._loai_hien())

        bo_cuc = QVBoxLayout(self)
        bo_cuc.addLayout(hang_dk)
        bo_cuc.addLayout(hang_thu_tu)
        bo_cuc.addWidget(self.bang_thuong, 1)

    def _doi_dieu_kien(self, i):
        if i < len(DIEU_KIEN_SAN):
            self.o_dk.setText(DIEU_KIEN_SAN[i][1])
            self.dem()
        else:
            self.o_dk.setFocus()

    def _loai_hien(self):
        i = self.chon_loai.currentIndex()
        return list(self.loai) if i == 0 else [self.loai[i - 1]]

    def _doi_loai(self, _i):
        self.bang_thuong.dat_loai(self._loai_hien())
        self.luu()

    def _go_dieu_kien(self, chu):
        san = [d for _, d in DIEU_KIEN_SAN]
        self.chon_dk.setCurrentIndex(san.index(chu) if chu in san else len(san))

    # ---------- xử lý ----------

    def _tim_thuong(self, tim_dong, loai=None):
        dk = self.o_dk.text().strip()
        return f"({tim_dong}) {loc_loai(loai, self.loai)} -is:suspended -is:buried" + (f" ({dk})" if dk else "")

    def _xep(self, cids):
        return xep_the(cids, THU_TU[self.chon_thu_tu.currentIndex()][1])

    def luu_cot(self):
        self.bang_thuong.luu_cot()

    def dem(self):
        if mw.col is None:
            return
        if self.bang_thuong.dem():
            self.luu()

    def luu(self):
        self.c["moi_dieu_kien"] = self.o_dk.text().strip()
        self.c["moi_thu_tu"] = THU_TU[self.chon_thu_tu.currentIndex()][1]
        i = self.chon_loai.currentIndex()
        self.c["moi_loai"] = "" if i == 0 else self.loai[i - 1]
        self.c["moi_so_luong"] = self.bang_thuong.so_luong()
        self.luu_cau_hinh(self.c)
