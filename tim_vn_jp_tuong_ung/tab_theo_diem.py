"""Tab "Tìm theo điểm": thẻ đã ôn hôm nay / hôm qua / trong N ngày qua / mọi lúc (mọi thẻ đã từng ôn), đã bấm nút
bất kỳ / có Again hoặc Hard / có Again trong khoảng đó (như các mẫu điều kiện của tab Tìm tương ứng), có điểm
(hop_thoai_chung.Diem, tính riêng từng thẻ, chỉ từ các lần bấm trong khoảng đó) trong một khoảng; chọn số thẻ theo
nhóm, lấy chung trong các loại đang tích như tab Tạo thẻ mới, rồi gom vào MỘT bộ thẻ lọc mới, hoặc tách theo loại
thành nhiều bộ (config diem_tach, như moi_tach; có cả lựa chọn kèm thẻ kanji JP_KJ như tab Tạo thẻ mới). Thẻ từ chia
theo nhóm câu trước (nhom_cau) như tab Tạo thẻ mới.
Chỉ ôn thẻ kanji cũng tìm được, như tab Tìm + Tạo (Nghe): thẻ kanji (tag_jp_kj) đã ôn trong khoảng đó, bấm đúng nút,
thoả điều kiện thêm, thay bằng thẻ các từ nhóm "Đang ôn" trong Note_ của nó (kanji.tu_cua_kanji; từ loại khác lấy note
ghép cặp) thuộc dòng / loại; điểm = điểm thẻ kanji (cao nhất) nếu cao hơn điểm của chính thẻ từ.
Thẻ suspend/bury không tính. Thẻ đang bị bộ thẻ lọc khác giữ được đưa về deck gốc trước."""

from anki.utils import ids2str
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

from .hop_thoai_chung import CONG_THUC, Diem, cac_loai, tinh_diem
from .kanji import cac_kanji, kanji_cua_tu, tu_cua_kanji
from .nhom_cau import NhomCau
from .tab_on_hom_nay import _chu_so, _gon, _so
from .tab_the_moi import THU_TU, BangChon, ChonDienKJ, ChonLoai, ChonTach, NhomTheoCap, SoHocNhieu, _nut, loc_loai
from .tab_the_moi import xep_the

# (chữ hiện, khoá config)
THU_TU_DIEM = [("Điểm cao trước", "diem"), *THU_TU]
# đã ôn lúc nào (chữ hiện, khoá config diem_thoi_gian); "n_ngay" = trong diem_ngay ngày qua, tính cả hôm nay;
# "moi_luc" = mọi thẻ đã từng ôn (không phải thẻ mới), điểm tính mọi lần bấm
THOI_GIAN = [("Hôm nay", "hom_nay"), ("Hôm qua", "hom_qua"), ("Trong N ngày qua", "n_ngay"), ("Mọi lúc", "moi_luc")]
# đã bấm nút nào trong khoảng đó (chữ hiện, khoá config diem_bam)
BAM = [("Bất kỳ nút nào", ""), ("Có Again hoặc Hard", "again_hard"), ("Có Again", "again")]
_CHUA_BAM = Diem()


def _trong(diem, tu, den):
    return diem >= tu and (den is None or diem <= den)


class TabTheoDiem(QWidget):
    def __init__(self, cau_hinh, luu_cau_hinh, parent=None):
        super().__init__(parent)
        self.c = cau_hinh
        self.luu_cau_hinh = luu_cau_hinh
        self.loai = cac_loai(cau_hinh)
        self.dong = [(khoa, tim) for khoa, tim in cau_hinh["moi_dong"]]
        self.nhom = NhomTheoCap(cau_hinh)
        self.kanji = cac_kanji(cau_hinh)
        self.nhom_cau = NhomCau(cau_hinh)
        self.tho = None  # {(nhóm, loại): [cid]} đã lọc nút đã bấm, chưa lọc điểm; None = chưa đếm
        self.diem = {}  # cid -> Diem
        self.the_kj = {}  # (nhóm, loại) -> {cid thẻ từ "Đang ôn" của thẻ kanji đã ôn} (_tu_kanji)
        self._dung_giao_dien()

    # ---------- giao diện ----------

    def _dung_giao_dien(self):
        c = self.c
        self.chon_ngay = QComboBox()
        self.chon_ngay.addItems([chu for chu, _ in THOI_GIAN])
        self.chon_ngay.setCurrentIndex([k for _, k in THOI_GIAN].index(self._thoi_gian_da_luu()))
        self.chon_ngay.setToolTip(
            "Lấy thẻ đã ôn trong khoảng này (hôm nay = rated:1, hôm qua = prop:rated=-1; mọi lúc = mọi thẻ đã từng "
            "ôn). Điểm cũng chỉ tính các lần bấm trong khoảng này."
        )
        qconnect(self.chon_ngay.activated, self._doi_ngay)
        self.o_ngay = QSpinBox()
        self.o_ngay.setRange(2, 365)
        n = int(c.get("diem_ngay") or 0)
        self.o_ngay.setValue(n if n >= 2 else 7)
        self.o_ngay.setSuffix(" ngày")
        self.o_ngay.setToolTip("Tính cả hôm nay, vd 2 = hôm nay và hôm qua (giống rated:2).")
        self.o_ngay.setKeyboardTracking(False)  # gõ xong (Enter / rời ô) mới đếm lại
        qconnect(self.o_ngay.valueChanged, lambda _n: self.dem())
        self.o_ngay.setVisible(self._thoi_gian() == "n_ngay")
        self.chon_bam = QComboBox()
        self.chon_bam.addItems([chu for chu, _ in BAM])
        bam = c.get("diem_bam") or ""
        self.chon_bam.setCurrentIndex([k for _, k in BAM].index(bam) if bam in [k for _, k in BAM] else 0)
        self.chon_bam.setToolTip(
            "Nút đã bấm trong khoảng ngày bên trái, như các mẫu của tab Tìm tương ứng: có Again hoặc Hard = "
            "(rated:1:1 or rated:1:2) khi là hôm nay; có Again = rated:1:1."
        )
        qconnect(self.chon_bam.activated, lambda _i: self.dem())

        self.o_dk = QLineEdit(c.get("diem_dieu_kien") or "")
        self.o_dk.setPlaceholderText("Điều kiện thêm, cú pháp tìm kiếm của Anki (không bắt buộc)")
        qconnect(self.o_dk.returnPressed, self.dem)

        hang_dk = QHBoxLayout()
        hang_dk.addWidget(QLabel("Đã ôn:"))
        hang_dk.addWidget(self.chon_ngay)
        hang_dk.addWidget(self.o_ngay)
        hang_dk.addWidget(QLabel("Bấm:"))
        hang_dk.addWidget(self.chon_bam)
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
            f"Điểm của thẻ = {CONG_THUC}, chỉ tính các lần bấm trong khoảng ngày ở trên. "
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

        self.chon_loai = ChonLoai(self.loai, c.get("diem_loai"))
        qconnect(self.chon_loai.doi, self._doi_loai)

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
        self.chu_kj = QLabel()  # số thẻ từ lấy qua thẻ kanji
        self.chu_kj.setToolTip(
            "Chỉ ôn thẻ kanji cũng tìm được (như tab Tìm + Tạo (Nghe)): thẻ kanji đã ôn trong khoảng ngày, bấm đúng nút, "
            "thoả điều kiện thêm, thay bằng thẻ các từ nhóm \"Đang ôn\" trong Note_ của nó; điểm = điểm thẻ kanji nếu "
            "cao hơn."
        )
        hang_thu_tu.addWidget(self.chu_kj)

        # tách thẻ đã chọn thành nhiều bộ thẻ lọc theo loại, kèm thẻ kanji; nằm ngay sau nút tạo
        self.chon_tach = ChonTach(self.loai, c.get("diem_tach"), self.kanji, nhom_cau=self.nhom_cau)
        qconnect(self.chon_tach.activated, self._doi_tach)
        # điền thẻ kanji theo từ khi tạo bộ; ô "★ học nhiều" ngay sau
        self.chon_dien = ChonDienKJ(c.get("diem_dien_kj"), SoHocNhieu(c, self.luu_cau_hinh))
        self.chon_dien.cap_nhat(bool(self.chon_tach.kanji()))
        qconnect(self.chon_dien.activated, self._doi_dien)

        self.bang = BangChon(
            c.get("diem_so_luong") or {}, self.dong, self.loai, self._tim, self._xep, self.luu, "Điểm",
            lay_het=c.get("diem_lay_het"), khoa_cot="chon_diem_gop", mo_theo_cid=True, tach=self.chon_tach.tach,
            kanji=self._kanji, dien_kj=self.chon_dien.kieu, nhom_cau=self.nhom_cau,
        )
        self.bang.hang_nut.insertWidget(1, self.chon_tach)
        self.bang.hang_nut.insertWidget(2, self.chon_dien)
        self.bang.hang_nut.insertWidget(3, self.chon_dien.hoc_nhieu)
        self.chon_dien.hoc_nhieu.khi_doi(self.bang._cap_nhat_tong)
        self.bang.dat_loai(self._loai_hien())

        bo_cuc = QVBoxLayout(self)
        bo_cuc.addLayout(hang_dk)
        bo_cuc.addLayout(hang_diem)
        bo_cuc.addLayout(hang_thu_tu)
        bo_cuc.addWidget(self.bang, 1)

    def _khoang_nhanh(self):
        """[(từ, đến, chữ trên nút, gợi ý)]: các khoảng chia file của tab Tìm + Tạo (Nghe), thêm "Tất cả"."""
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

    def _thoi_gian_da_luu(self):
        """diem_thoi_gian đã lưu; trống (config cũ chỉ có diem_ngay): 1 ngày = hôm nay, hơn = N ngày qua."""
        tg = self.c.get("diem_thoi_gian")
        if tg in [k for _, k in THOI_GIAN]:
            return tg
        return "n_ngay" if int(self.c.get("diem_ngay") or 1) > 1 else "hom_nay"

    def _thoi_gian(self):
        return THOI_GIAN[self.chon_ngay.currentIndex()][1]

    def _bam(self):
        return BAM[self.chon_bam.currentIndex()][1]

    def _ngay(self):
        """(khoảng ngày như hop_thoai_chung.khoang_ngay, None = mọi lúc; điều kiện tìm: rated của khoảng đó + nút đã
        bấm, vd hôm qua + có Again: prop:rated=-1:1). Mọi lúc: -is:new; nút đã bấm lọc sau theo điểm (_bam_hop)."""
        tg = self._thoi_gian()
        if tg == "moi_luc":
            return None, "-is:new"
        if tg == "hom_qua":
            khoang, rated = (2, 1), "prop:rated=-1"
        elif tg == "n_ngay":
            n = self.o_ngay.value()
            khoang, rated = (n, 0), f"rated:{n}"
        else:
            khoang, rated = (1, 0), "rated:1"
        bam = self._bam()
        if bam == "again":
            return khoang, f"{rated}:1"
        if bam == "again_hard":
            return khoang, f"({rated}:1 or {rated}:2)"
        return khoang, rated

    def _bam_hop(self, d):
        """Điểm d (Diem) có bấm đúng nút đã chọn trong khoảng ngày: mọi lúc không có cú pháp tìm cho việc này nên lọc
        ở đây; các khoảng khác câu tìm đã lọc, kết quả như nhau."""
        bam = self._bam()
        return not bam or d.again > 0 or (bam == "again_hard" and d.hard > 0)

    def _doi_ngay(self, _i):
        self.o_ngay.setVisible(self._thoi_gian() == "n_ngay")
        self.dem()

    def _loai_hien(self):
        return self.chon_loai.chon()

    def _doi_loai(self):
        self.bang.dat_loai(self._loai_hien())
        self._cap_nhat_nut_nhanh()
        self.luu()

    def _doi_thu_tu(self, _i):
        self._loc()  # bảng xếp lại thứ tự chọn theo cách mới
        self.luu()

    def _doi_tach(self, _i):
        self.chon_dien.cap_nhat(bool(self.chon_tach.kanji()))
        self.bang._cap_nhat_tong()
        self.luu()

    def _doi_dien(self, _i):
        self.bang._cap_nhat_tong()
        self.luu()

    def _kanji(self):
        """Các loại thẻ kanji đang kèm (theo lựa chọn của ô tách)."""
        kem_ = self.chon_tach.kanji()
        return [k for k in self.kanji if k.co() and k.kj in kem_]

    # ---------- xử lý ----------

    def _tim(self, tim_dong, loai):
        dk = self.o_dk.text().strip()
        return (
            f"{self.nhom.dieu_kien(tim_dong, loai)} {loc_loai(loai)} {self._ngay()[1]}"
            " -is:suspended -is:buried" + (f" ({dk})" if dk else "")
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
        self.nhom.lam_moi()
        for k in self.kanji:
            k.lam_moi()
        tho = self.bang.tim_tho()
        if tho is None:
            self.tho = None
            self._cap_nhat_nut_nhanh()
            return
        khoang = self._ngay()[0]
        diem_kj, self.the_kj = self._tu_kanji(khoang)
        tat_ca = {cid for ds in [*tho.values(), *self.the_kj.values()] for cid in ds}
        self.diem = tinh_diem(khoang, cids=tat_ca, theo_the=True) if tat_ca else {}
        tho = {khoa: [cid for cid in ds if self._bam_hop(self.diem.get(cid, _CHUA_BAM))] for khoa, ds in tho.items()}
        for cid, d in diem_kj.items():  # điểm thẻ kanji cao hơn điểm của chính thẻ từ
            if d.diem > self.diem.get(cid, _CHUA_BAM).diem:
                self.diem[cid] = d
        for khoa, ds in self.the_kj.items():
            tho[khoa] = list(dict.fromkeys([*tho[khoa], *ds]))
        self.tho = tho
        self._loc()
        self._cap_nhat_nut_nhanh()
        self.luu()

    def _tu_kanji(self, khoang):
        """Thẻ từ của thẻ kanji đã ôn (xem đầu file): ({cid thẻ từ: Diem cao nhất của các note kanji có từ đó},
        {(nhóm, loại): {cid}}). Thẻ kanji: tag_jp_kj (không thuộc loại từ) + rated / nút bấm của khoảng ngày + điều kiện
        thêm; thẻ từ: câu tìm của dòng + loại, không suspend / bury. Điều kiện đã kiểm ở lần tìm chính (tim_tho)."""
        kj = (self.c.get("tag_jp_kj") or "").strip()
        if not kj or kj in self.loai:
            return {}, {}
        dk = self.o_dk.text().strip()
        cids_kj = mw.col.find_cards(f'"tag:{kj}" {self._ngay()[1]}' + (f" ({dk})" if dk else ""))
        if not cids_kj:
            return {}, {}
        # điểm từng note kanji (cộng các thẻ), bỏ note không bấm đúng nút (mọi lúc: câu tìm chưa lọc nút)
        diem_note = {k: d for k, d in tinh_diem(khoang, cids=cids_kj).items() if self._bam_hop(d)}
        tu = tu_cua_kanji(self.c, list(diem_note), self.loai)
        diem, the = {}, {}
        for l in self.loai:
            kj_cua = kanji_cua_tu(tu, l)  # nid từ -> [nid note kanji]
            if not kj_cua:
                continue
            nid_cua = dict(mw.col.db.all(
                f"select id, nid from cards where nid in {ids2str(kj_cua)} and queue >= 0"))
            for cid, n in nid_cua.items():
                diem[cid] = max((diem_note[k] for k in kj_cua[n]), key=lambda d: d.diem)
            nids = "nid:" + ",".join(map(str, kj_cua))
            for tag in self.bang.tags:
                tim = f"{self.nhom.dieu_kien(self.bang.tim_dong[tag], l)} {loc_loai(l)} -is:suspended -is:buried {nids}"
                ds = set(mw.col.find_cards(tim))
                if ds:
                    the[(tag, l)] = ds
        return diem, the

    def _loc(self, *_):
        """Lọc lại theo khoảng điểm (bảng xếp thứ tự chọn theo _xep), không tìm lại."""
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
        kj = {cid for (_, l), ds in self.the_kj.items() if l in self.bang.hien for cid in ds} if self.tho else set()
        self.chu_kj.setText(f"Gồm {len(kj)} thẻ từ của thẻ {self.c.get('tag_jp_kj')}" if kj else "")

    def luu_cot(self):
        self.bang.luu_cot()

    def luu(self):
        c = self.c
        c["diem_thoi_gian"] = self._thoi_gian()
        c["diem_bam"] = self._bam()
        c["diem_ngay"] = self.o_ngay.value()
        c["diem_dieu_kien"] = self.o_dk.text().strip()
        c["diem_tu"] = _gon(_so(self.o_tu.text()))
        c["diem_den"] = _gon(_so(self.o_den.text()))
        c["diem_thu_tu"] = THU_TU_DIEM[self.chon_thu_tu.currentIndex()][1]
        c["diem_loai"] = self.chon_loai.luu()
        c["diem_so_luong"] = self.bang.so_luong()
        c["diem_lay_het"] = self.bang.lay_het_luu()
        c["diem_tach"] = self.chon_tach.luu()
        c["diem_dien_kj"] = self.chon_dien.luu()
        self.luu_cau_hinh(c)
