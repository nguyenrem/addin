"""Hộp "Tạo bộ thẻ lọc theo điểm": chọn khoảng điểm và các loại thẻ lấy,
xem số note khớp, rồi mở hộp tạo bộ thẻ lọc."""

import html

from aqt.qt import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRegularExpression,
    QRegularExpressionValidator,
    QVBoxLayout,
    qconnect,
)

from .hop_thoai_chung import CONG_THUC, ten_khoang
from .tab_on_hom_nay import _chu_so, _so


class HopThoaiLocTheoDiem(QDialog):
    """diem: {nid gốc: điểm}; cap: {loại đích: {nid gốc: [nid tương ứng]}}; ten_goc: cách gọi thẻ gốc,
    vd "JP_VN gốc"; dich: [loại đã tìm, theo thứ tự config]; khoang: [[từ, đến, tên file, ý nghĩa]];
    pham_vi: khoảng thời gian tính điểm, vd "trong 1 ngày qua"; dat_ten(các loại tương ứng lấy, kem_goc,
    kj=()): phần tên bộ lọc theo các loại lấy (kj: các loại thẻ kanji có thẻ trong bộ); xem_kanji(nids): (chữ HTML thêm
    sau số note: thẻ kanji kèm, ✎ KJ sẽ đổi; chú thích) như dòng tổng tab Tạo thẻ mới, None = không hiện."""

    def __init__(self, parent, diem, cap, ten_goc, dich, khoang, pham_vi, dat_ten, xem_kanji=None):
        super().__init__(parent)
        self.diem, self.cap, self.ten_goc, self.dich, self.khoang = diem, cap, ten_goc, dich, khoang
        self.dat_ten, self.xem_kanji = dat_ten, xem_kanji
        # khi bấm Tạo: (nids lấy, ten(kj) = phần tên bộ lọc sau "Tìm"; kj: các loại thẻ kanji có thẻ trong bộ)
        self.ket_qua = None
        self.setWindowTitle("Tạo bộ thẻ lọc theo điểm")

        gioi_thieu = QLabel(
            f"Điểm của thẻ {html.escape(ten_goc)} {html.escape(pham_vi)} = {html.escape(CONG_THUC)}. "
            "Khoảng tính cả hai đầu; để trống ô <i>đến</i> = không giới hạn."
        )
        gioi_thieu.setWordWrap(True)

        so_le = QRegularExpression(r"\d{0,4}([.,]\d{0,2})?")
        self.o_tu = QLineEdit()
        self.o_tu.setPlaceholderText("0")
        self.o_den = QLineEdit()
        self.o_den.setPlaceholderText("∞")
        for o in (self.o_tu, self.o_den):
            o.setValidator(QRegularExpressionValidator(so_le, o))
            o.setMaximumWidth(80)
            qconnect(o.textChanged, self._dem)
        hang_khoang = QHBoxLayout()
        hang_khoang.addWidget(QLabel("Điểm từ"))
        hang_khoang.addWidget(self.o_tu)
        hang_khoang.addWidget(QLabel("đến"))
        hang_khoang.addWidget(self.o_den)
        hang_khoang.addStretch()

        # nút chọn nhanh theo các khoảng của tab "Tìm + Tạo (Nghe)"
        luoi = QGridLayout()
        for i, dong in enumerate(khoang):
            tu, den = dong[0], dong[1]
            y_nghia = dong[3] if len(dong) > 3 and dong[3] else dong[2]
            chu = f"{_chu_so(tu)}–{_chu_so(den) or '∞'}: {y_nghia}"
            nut = QPushButton(chu)
            nut.setAutoDefault(False)
            nut.setStyleSheet("text-align: left; padding: 3px 8px;")
            qconnect(nut.clicked, lambda _c=False, a=tu, b=den: self._chon_khoang(a, b))
            luoi.addWidget(nut, i // 2, i % 2)

        # mỗi loại tương ứng một ô tích, thêm ô thẻ gốc: tích tổ hợp nào lấy tổ hợp đó;
        # mặc định các loại tương ứng
        self.o_lay = {}
        hang_loai = QHBoxLayout()
        hang_loai.addWidget(QLabel("Lấy:"))
        for l in dich:
            self.o_lay[l] = QCheckBox(f"Thẻ {l} tương ứng")
            self.o_lay[l].setChecked(True)
        self.o_goc = QCheckBox(f"Thẻ {ten_goc}")
        for o in [*self.o_lay.values(), self.o_goc]:
            qconnect(o.toggled, self._dem)
            hang_loai.addWidget(o)
        hang_loai.addStretch()

        self.dem_nhan = QLabel()
        self.nut = QDialogButtonBox()
        self.nut_tao = self.nut.addButton("Tạo bộ thẻ lọc…", QDialogButtonBox.ButtonRole.AcceptRole)
        self.nut.addButton("Huỷ", QDialogButtonBox.ButtonRole.RejectRole)
        qconnect(self.nut.accepted, self._tao)
        qconnect(self.nut.rejected, self.reject)

        bo_cuc = QVBoxLayout(self)
        bo_cuc.addWidget(gioi_thieu)
        bo_cuc.addLayout(hang_khoang)
        if khoang:
            bo_cuc.addWidget(QLabel("Chọn nhanh:"))
            bo_cuc.addLayout(luoi)
        bo_cuc.addLayout(hang_loai)
        bo_cuc.addWidget(self.dem_nhan)
        bo_cuc.addWidget(self.nut)
        if khoang:
            self._chon_khoang(khoang[-1][0], khoang[-1][1])  # mặc định: khoảng khó nhất
        self._dem()

    def _chon_khoang(self, tu, den):
        self.o_tu.setText(_chu_so(tu))
        self.o_den.setText(_chu_so(den))

    def _khoang(self):
        return _so(self.o_tu.text()) or 0, _so(self.o_den.text())

    def _loai_lay(self):
        """Các loại tương ứng đang tích."""
        return [l for l, o in self.o_lay.items() if o.isChecked()]

    def _chon(self):
        """(nids gốc khớp, nids sẽ đưa vào bộ lọc: thẻ gốc nếu tích, rồi thẻ tương ứng các loại đã tích)."""
        tu, den = self._khoang()
        goc = [n for n, d in self.diem.items() if d >= tu and (den is None or d <= den)]
        lay = list(goc) if self.o_goc.isChecked() else []
        for l in self._loai_lay():
            lay += [m for n in goc for m in self.cap[l].get(n, [])]
        return goc, list(dict.fromkeys(lay))

    def _dem(self, *_):
        goc, lay = self._chon()
        kj, chu_thich = self.xem_kanji(lay) if self.xem_kanji and lay else ("", "")
        if not (self._loai_lay() or self.o_goc.isChecked()):
            chu = "chưa tích loại thẻ nào để lấy."
        else:
            chu = f"lấy <b>{len(lay)}</b> note{kj}."
        self.dem_nhan.setText(f"<b>{len(goc)}</b> thẻ {html.escape(self.ten_goc)} khớp → {chu}")
        self.dem_nhan.setToolTip(chu_thich)
        self.nut_tao.setEnabled(bool(lay))

    def _tao(self):
        lay = self._chon()[1]
        if not lay:
            return
        # phần tên bộ lọc sau "Tìm", vd "VN 3.txt ≥4.5" (khoảng trùng nút chọn nhanh), "JP gốc 0-2",
        # "JP+LS 0-1", "chéo JP+VN+LS 2.txt 2.5-4"; kèm thẻ kanji: "JP+KJ gốc 0-2"
        loai_lay, kem_goc, dat_ten = self._loai_lay(), self.o_goc.isChecked(), self.dat_ten
        khoang = ten_khoang(*self._khoang(), self.khoang)

        def ten(kj=()):
            return " ".join(p for p in (dat_ten(loai_lay, kem_goc, kj=kj), khoang) if p)

        self.ket_qua = (lay, ten)
        self.accept()
