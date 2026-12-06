"""Hộp "Tạo bộ thẻ lọc theo điểm": chọn khoảng điểm và loại thẻ,
xem số note khớp, rồi mở hộp tạo bộ thẻ lọc."""

import html

from aqt.qt import (
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QRadioButton,
    QRegularExpression,
    QRegularExpressionValidator,
    QVBoxLayout,
    qconnect,
)

from .hop_thoai_chung import CONG_THUC, ten_khoang, ten_loai
from .tab_on_hom_nay import _chu_so, _so


class HopThoaiLocTheoDiem(QDialog):
    """diem: {nid gốc: điểm}; cap: {nid gốc: [nid tương ứng]}; goc: loại gốc; dich: [loại đã tìm];
    cac_loai: mọi loại theo thứ tự config (đặt tên bộ lọc); khoang: [[từ, đến, tên file, ý nghĩa]];
    pham_vi: khoảng thời gian tính điểm, vd "trong 1 ngày qua"."""

    def __init__(self, parent, diem, cap, goc, dich, cac_loai, khoang, pham_vi):
        super().__init__(parent)
        self.diem, self.cap, self.goc, self.dich, self.khoang = diem, cap, goc, dich, khoang
        self.cac_loai = cac_loai
        self.ket_qua = None  # (nids, ten gợi ý) khi bấm Tạo
        self.setWindowTitle("Tạo bộ thẻ lọc theo điểm")

        gioi_thieu = QLabel(
            f"Điểm của thẻ {html.escape(goc)} {html.escape(pham_vi)} = {html.escape(CONG_THUC)}. "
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

        # nút chọn nhanh theo các khoảng của tab "Nghe"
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

        self.chon_dich = QRadioButton(f"Thẻ {' + '.join(dich)} tương ứng")
        self.chon_goc = QRadioButton(f"Thẻ {goc} gốc")
        self.chon_ca_hai = QRadioButton("Cả hai")
        self.chon_dich.setChecked(True)
        hang_loai = QHBoxLayout()
        hang_loai.addWidget(QLabel("Lấy:"))
        for o in (self.chon_dich, self.chon_goc, self.chon_ca_hai):
            hang_loai.addWidget(o)
            qconnect(o.toggled, self._dem)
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

    def _chon(self):
        """(nids gốc khớp, nids sẽ đưa vào bộ lọc)."""
        tu, den = self._khoang()
        goc = [n for n, d in self.diem.items() if d >= tu and (den is None or d <= den)]
        dich = list(dict.fromkeys(m for n in goc for m in self.cap.get(n, [])))
        if self.chon_goc.isChecked():
            return goc, goc
        if self.chon_ca_hai.isChecked():
            return goc, list(dict.fromkeys([*goc, *dich]))
        return goc, dich

    def _dem(self, *_):
        goc, lay = self._chon()
        self.dem_nhan.setText(f"<b>{len(goc)}</b> thẻ {html.escape(self.goc)} khớp → lấy <b>{len(lay)}</b> note.")
        self.nut_tao.setEnabled(bool(lay))

    def _tao(self):
        _goc, lay = self._chon()
        if not lay:
            return
        # phần tên bộ lọc sau "Tìm", vd "VN 3.txt ≥4.5" (khoảng trùng nút chọn nhanh), "JP gốc 0-2"
        cac = self.cac_loai
        if self.chon_dich.isChecked():
            loai = ten_loai(self.dich, cac)
        elif self.chon_goc.isChecked():
            loai = f"{ten_loai([self.goc], cac)} gốc"
        else:
            loai = ten_loai([self.goc, *self.dich], cac)
        self.ket_qua = (lay, " ".join(p for p in (loai, ten_khoang(*self._khoang(), self.khoang)) if p))
        self.accept()
