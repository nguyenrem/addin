"""Tab "Theo điểm": thẻ đã ôn trong N ngày qua có điểm (hop_thoai_chung.Diem, tính riêng từng thẻ)
trong một khoảng; chọn số thẻ theo nhóm × loại như tab Thẻ Mới, rồi gom vào MỘT bộ thẻ lọc mới.
Thẻ suspend/bury không tính. Thẻ đang bị bộ thẻ lọc khác giữ được đưa về deck gốc trước."""

from aqt import mw
from aqt.qt import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QRegularExpression,
    QRegularExpressionValidator,
    QSpinBox,
    QVBoxLayout,
    QWidget,
    qconnect,
)

from .hop_thoai_chung import CONG_THUC, Diem, ten_khoang, tinh_diem
from .tab_on_hom_nay import _chu_so, _gon, _so
from .tab_the_moi import THU_TU, BangChon, _nut, loc_loai, xep_the

# (chữ hiện, khoá config)
THU_TU_DIEM = [("Điểm cao trước", "diem"), *THU_TU]
_CHUA_BAM = Diem()


def _trong(diem, tu, den):
    return diem >= tu and (den is None or diem <= den)


class TabTheoDiem(QWidget):
    def __init__(self, cau_hinh, luu_cau_hinh, parent=None):
        super().__init__(parent)
        self.c = cau_hinh
        self.luu_cau_hinh = luu_cau_hinh
        self.loai = [cau_hinh["tag_jp_vn"], cau_hinh["tag_vn_jp"]]
        self.dong = [(khoa, tim) for khoa, tim in cau_hinh["moi_dong"]]
        self.tho = None  # {(nhóm, loại): [cid đã xếp]} trước khi lọc điểm; None = chưa đếm
        self.diem = {}  # cid -> Diem
        self._dung_giao_dien()

    # ---------- giao diện ----------

    def _dung_giao_dien(self):
        c = self.c
        self.o_ngay = QSpinBox()
        self.o_ngay.setRange(1, 365)
        self.o_ngay.setValue(int(c.get("diem_ngay") or 1))
        self.o_ngay.setSuffix(" ngày")
        self.o_ngay.setToolTip("1 = hôm nay (giống rated:1). Điểm cũng tính trong chừng ấy ngày.")
        self.o_ngay.setKeyboardTracking(False)  # gõ xong (Enter / rời ô) mới đếm lại
        qconnect(self.o_ngay.valueChanged, lambda _n: self.dem())

        self.o_dk = QLineEdit(c.get("diem_dieu_kien") or "")
        self.o_dk.setPlaceholderText("Điều kiện thêm, cú pháp tìm kiếm của Anki (không bắt buộc)")
        qconnect(self.o_dk.returnPressed, self.dem)

        hang_dk = QHBoxLayout()
        hang_dk.addWidget(QLabel("Đã ôn trong"))
        hang_dk.addWidget(self.o_ngay)
        hang_dk.addWidget(QLabel("qua"))
        hang_dk.addSpacing(20)
        hang_dk.addWidget(self.o_dk, 1)
        hang_dk.addWidget(_nut("Đếm lại", self.dem))

        so_le = QRegularExpression(r"\d{0,4}([.,]\d{0,2})?")
        self.o_tu = QLineEdit(_chu_so(c.get("diem_tu")))
        self.o_tu.setPlaceholderText("0")
        self.o_den = QLineEdit(_chu_so(c.get("diem_den")))
        self.o_den.setPlaceholderText("∞")
        for o in (self.o_tu, self.o_den):
            o.setValidator(QRegularExpressionValidator(so_le, o))
            o.setMaximumWidth(60)
            qconnect(o.textChanged, self._loc)
            qconnect(o.editingFinished, self.luu)
        nhan = QLabel("Điểm từ")
        nhan.setToolTip(
            f"Điểm của thẻ = {CONG_THUC}, tính trong số ngày ở trên. "
            "Khoảng tính cả hai đầu; để trống ô đến = không giới hạn."
        )
        hang_diem = QHBoxLayout()
        hang_diem.addWidget(nhan)
        hang_diem.addWidget(self.o_tu)
        hang_diem.addWidget(QLabel("đến"))
        hang_diem.addWidget(self.o_den)
        hang_diem.addSpacing(20)
        self.nut_nhanh = []  # [(nút, từ, đến, chữ)]
        for tu, den, chu, goi_y in self._khoang_nhanh():
            nut = _nut(chu, lambda _c=False, a=tu, b=den: self._chon_khoang(a, b))
            nut.setToolTip(goi_y)
            hang_diem.addWidget(nut)
            self.nut_nhanh.append((nut, tu, den, chu))
        hang_diem.addStretch()

        self.chon_loai = QComboBox()
        self.chon_loai.addItems([" + ".join(self.loai), *self.loai])
        loai = c.get("diem_loai") or ""
        self.chon_loai.setCurrentIndex(1 + self.loai.index(loai) if loai in self.loai else 0)
        qconnect(self.chon_loai.activated, self._doi_loai)

        self.chon_thu_tu = QComboBox()
        self.chon_thu_tu.addItems([ten for ten, _ in THU_TU_DIEM])
        khoa = [k for _, k in THU_TU_DIEM]
        thu_tu = c.get("diem_thu_tu") or "diem"
        self.chon_thu_tu.setCurrentIndex(khoa.index(thu_tu) if thu_tu in khoa else 0)
        qconnect(self.chon_thu_tu.activated, self._doi_thu_tu)

        hang_thu_tu = QHBoxLayout()
        hang_thu_tu.addWidget(QLabel("Loại:"))
        hang_thu_tu.addWidget(self.chon_loai)
        hang_thu_tu.addSpacing(20)
        hang_thu_tu.addWidget(QLabel("Chọn thẻ nào trước:"))
        hang_thu_tu.addWidget(self.chon_thu_tu)
        hang_thu_tu.addStretch()

        self.bang = BangChon(
            c.get("diem_so_luong") or {}, self.dong, self.loai, self._tim, self._xep, self.luu, self._ten_bo,
            lay_het=c.get("diem_lay_het"), khoa_cot="chon_diem", mo_theo_cid=True,
        )
        self.bang.dat_loai(self._loai_hien())

        bo_cuc = QVBoxLayout(self)
        bo_cuc.addLayout(hang_dk)
        bo_cuc.addLayout(hang_diem)
        bo_cuc.addLayout(hang_thu_tu)
        bo_cuc.addWidget(self.bang, 1)

    def _khoang_nhanh(self):
        """[(từ, đến, chữ trên nút, gợi ý)]: các khoảng chia file của tab Nghe, thêm "Tất cả"."""
        kq = []
        for dong in self.c.get("nhom_xuat") or []:
            tu, den = dong[0], dong[1]
            goi_y = (dong[3] if len(dong) > 3 else "") or dong[2]
            kq.append((tu, den, f"{_chu_so(tu) or 0}–{_chu_so(den) or '∞'}", goi_y))
        kq.append((None, None, "Tất cả", "Mọi điểm"))
        return kq

    def _chon_khoang(self, tu, den):
        for o, so in ((self.o_tu, tu), (self.o_den, den)):
            o.blockSignals(True)
            o.setText(_chu_so(so))
            o.blockSignals(False)
        self._loc()
        self.luu()

    def _khoang(self):
        return _so(self.o_tu.text()) or 0, _so(self.o_den.text())

    def _loai_hien(self):
        i = self.chon_loai.currentIndex()
        return list(self.loai) if i == 0 else [self.loai[i - 1]]

    def _doi_loai(self, _i):
        self.bang.dat_loai(self._loai_hien())
        self._cap_nhat_nut_nhanh()
        self.luu()

    def _doi_thu_tu(self, _i):
        if self.tho is not None:
            self.tho = {khoa: self._xep(ds) if ds else [] for khoa, ds in self.tho.items()}
            self._loc()
        self.luu()

    # ---------- xử lý ----------

    def _tim(self, tim_dong, loai=None):
        dk = self.o_dk.text().strip()
        return (
            f"({tim_dong}) {loc_loai(loai, self.loai)} rated:{self.o_ngay.value()} -is:suspended -is:buried"
            + (f" ({dk})" if dk else "")
        )

    def _diem(self, cid):
        return self.diem.get(cid, _CHUA_BAM).diem

    def _xep(self, cids):
        thu_tu = THU_TU_DIEM[self.chon_thu_tu.currentIndex()][1]
        if thu_tu == "diem":  # cùng điểm thì theo thứ tự trong deck
            return sorted(xep_the(cids, "due"), key=lambda cid: -self._diem(cid))
        return xep_the(cids, thu_tu)

    def dem(self):
        if mw.col is None:
            return
        tho = self.bang.tim_tho()
        if tho is None:
            self.tho = None
            self._cap_nhat_nut_nhanh()
            return
        tat_ca = {cid for ds in tho.values() for cid in ds}
        tu_luc = (mw.col.sched.day_cutoff - 86400 * self.o_ngay.value()) * 1000
        self.diem = tinh_diem(tu_luc, cids=tat_ca, theo_the=True) if tat_ca else {}
        self.tho = {khoa: self._xep(ds) if ds else [] for khoa, ds in tho.items()}
        self._loc()
        self._cap_nhat_nut_nhanh()
        self.luu()

    def _loc(self, *_):
        """Lọc lại theo khoảng điểm, không tìm lại."""
        if self.tho is None:
            return
        tu, den = self._khoang()
        self.bang.dat(
            {khoa: [cid for cid in ds if _trong(self._diem(cid), tu, den)] for khoa, ds in self.tho.items()}
        )

    def _cap_nhat_nut_nhanh(self):
        """Ghi lên từng nút chọn nhanh số thẻ có điểm trong khoảng đó (loại đang hiện, không đếm trùng)."""
        cids = {cid for (_, l), ds in (self.tho or {}).items() if l in self.bang.hien for cid in ds}
        diem = [self._diem(cid) for cid in cids]
        for nut, tu, den, chu in self.nut_nhanh:
            nut.setText(chu if self.tho is None else f"{chu} ({sum(_trong(d, tu or 0, den) for d in diem)})")

    def _ten_bo(self):
        """Đầu tên bộ lọc, vd "Điểm 2.txt 2.5-4" (khoảng trùng nút chọn nhanh), "Điểm ≥3", "Điểm 0-1 7 ngày"."""
        n = self.o_ngay.value()
        khoang = ten_khoang(*self._khoang(), self.c.get("nhom_xuat"))
        return " ".join(p for p in ("Điểm", khoang, f"{n} ngày" if n > 1 else "") if p)

    def luu_cot(self):
        self.bang.luu_cot()

    def luu(self):
        c = self.c
        c["diem_ngay"] = self.o_ngay.value()
        c["diem_dieu_kien"] = self.o_dk.text().strip()
        c["diem_tu"] = _gon(_so(self.o_tu.text()))
        c["diem_den"] = _gon(_so(self.o_den.text()))
        c["diem_thu_tu"] = THU_TU_DIEM[self.chon_thu_tu.currentIndex()][1]
        i = self.chon_loai.currentIndex()
        c["diem_loai"] = "" if i == 0 else self.loai[i - 1]
        c["diem_so_luong"] = self.bang.so_luong()
        c["diem_lay_het"] = self.bang.lay_het_luu()
        self.luu_cau_hinh(c)
