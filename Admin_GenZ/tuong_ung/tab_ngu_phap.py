"""Tab "Ngữ pháp" của cửa sổ Tạo bộ thẻ lọc: các điểm ngữ pháp (note gm_kieu_note, mặc định Japanese_GM) thành một
bộ thẻ lọc, câu ví dụ của chính các điểm đó thành một bộ riêng; cả hai trong deck chứa gm_deck (mặc định 4. 文法, số:
thứ tự trong deck_bo_loc, xem nhom_cau) của deck_bo_loc, vd …::Filter::4. 文法::GM_08:30 và …::Filter::4. 文法::EX_08:30.

- Bảng (tab_the_moi.BangChon, một cột GM): mỗi dòng một cấp (gm_dong, mặc định N5…N1: tag GM::N5…), ô số Lấy, ô tích
  lấy hết; ô Điều kiện (gm_dieu_kien, mặc định thẻ mới), "Chọn điểm nào trước" (gm_thu_tu) như tab Tạo thẻ mới.
- Ví dụ của một điểm: các câu đã liên kết (khối gm-vd trong gm_truong_vd, ngu_phap.doc_lien_ket) theo thứ tự dòng, mỗi
  câu là thẻ JP_VN của nó (loại thẻ tên tag_jp_vn; câu EX_GM chỉ có thẻ này; kiểu note không có loại đó: thẻ đầu),
  cũng phải thoả ô Điều kiện lúc đếm như điểm, trừ suspend / bury. Ô "Ví dụ" (gm_so_vd): tổng số câu, lấy vòng tròn (mỗi điểm một câu theo thứ tự điểm, rồi vòng sau)
  để điểm nào cũng có ví dụ; 0 = mọi câu. Câu chung của nhiều điểm chỉ lấy một lần.
- Tên bộ: GM_08:30 (điểm), EX_08:30 (ví dụ); tab ghi nhớ VIEC_GM (hop_thoai_chung.ghi_tab): hộp Xoá bộ thẻ lọc tích
  sẵn các bộ của tab này; Cập nhật nhóm câu để yên (câu ví dụ là thẻ từ nhưng không chia nhóm câu).
- Build xong: thẻ trong bộ xếp đúng thứ tự (đổi chỗ due như so_net): điểm theo thứ tự đã chọn; ví dụ theo thứ tự
  điểm, câu của điểm đầu trước. Rebuild của Anki xếp lại theo ô Order của nó."""

import html

from anki.utils import ids2str
from aqt import mw
from aqt.operations import CollectionOp
from aqt.qt import QComboBox, QHBoxLayout, QLabel, QLineEdit, QSpinBox, QVBoxLayout, QWidget, qconnect

from .hop_thoai_chung import VIEC_GM, ChonDieuKien, tao_nhieu_bo_loc, ten_bo_loc
from .loai import thoat
from .ngu_phap import KIEU_NOTE, TRUONG_VD, doc_lien_ket, doc_truong
from .so_net import co_vi_tri, ghi_vi_tri
from .tab_the_moi import DIEU_KIEN_SAN, THU_TU, BangChon, _browser, _nut, xep_the

LOAI_GM = "GM"  # cột của bảng, loại trong tên bộ điểm: GM_08:30
LOAI_VD = "EX"  # loại trong tên bộ ví dụ: EX_08:30
DECK_MAC_DINH = "4. 文法"  # gm_deck mặc định
TEN_HOAN_TAC = "Xếp thẻ ngữ pháp theo thứ tự chọn"


def deck_chua(c):
    """Deck chứa hai bộ của tab, trong deck_bo_loc (gm_deck); "" = thẳng trong deck_bo_loc."""
    return str(c.get("gm_deck", DECK_MAC_DINH) or "").strip().strip(":").strip()


def tim_diem(c, tim_dong, dk=""):
    """Câu tìm thẻ điểm ngữ pháp của một dòng (câu tìm của dòng, vd "tag:GM::N5"), thoả `dk`, trừ suspend / bury."""
    kieu = c.get("gm_kieu_note") or KIEU_NOTE
    return (
        (f"({tim_dong}) " if tim_dong.strip() else "") + f'"note:{thoat(kieu)}" -is:suspended -is:buried'
        + (f" ({dk})" if dk else "")
    )


def the_cau(col, c, nids):
    """{nid: cid} thẻ đại diện của mỗi note câu: thẻ loại tên tag_jp_vn (JP_VN); kiểu note không có loại đó: thẻ đầu."""
    if not nids:
        return {}
    loai, ten, tot = c.get("tag_jp_vn") or "JP_VN", {}, {}
    for cid, nid, o, mid in col.db.all(
        f"select c.id, c.nid, c.ord, n.mid from cards c join notes n on n.id = c.nid where c.nid in {ids2str(nids)}"
    ):
        if mid not in ten:
            k = col.models.get(mid)
            ten[mid] = {t["ord"]: t["name"] for t in k["tmpls"]} if k else {}
        khoa = (ten[mid].get(o) != loai, o, cid)
        if nid not in tot or khoa < tot[nid]:
            tot[nid] = khoa
    return {nid: k[2] for nid, k in tot.items()}


def vi_du_cua(col, c, cids, dk=""):
    """{cid thẻ điểm: [cid thẻ ví dụ]} của các thẻ điểm `cids`: thẻ đại diện (the_cau) của các câu đã liên kết, theo
    thứ tự dòng, thoả `dk` (câu tìm của Anki, "" = mọi thẻ), trừ suspend / bury. Dòng nhiều nid (liên kết ghi trước
    khi gộp kiểu note): thẻ của nid đầu tiên còn thẻ thoả."""
    if not cids:
        return {}
    nid_cua = dict(col.db.all(f"select id, nid from cards where id in {ids2str(cids)}"))
    noi_dung = doc_truong(col, set(nid_cua.values()), c.get("gm_truong_vd") or TRUONG_VD)
    dong = {nid: [nids for nids, _ in doc_lien_ket(nd)] for nid, nd in noi_dung.items()}
    cac_nid = {n for ds in dong.values() for nids in ds for n in nids}
    the_cua = the_cau(col, c, cac_nid)  # nid câu -> cid thẻ đại diện
    if the_cua:
        tim = f"cid:{ids2str(the_cua.values())[1:-1]} -is:suspended -is:buried" + (f" ({dk})" if dk else "")
        thoa = set(col.find_cards(tim))
        the_cua = {nid: cid for nid, cid in the_cua.items() if cid in thoa}
    kq = {}
    for cid in cids:
        ds = []
        for nids in dong.get(nid_cua.get(cid), []):
            the = next((the_cua[n] for n in nids if n in the_cua), None)
            if the is not None and the not in ds:
                ds.append(the)
        kq[cid] = ds
    return kq


def chon_vd(ds, n=0):
    """ds: [[cid ví dụ]] của từng điểm theo thứ tự điểm -> [[cid]] lấy của từng điểm: vòng tròn, mỗi vòng mỗi điểm một
    câu chưa lấy, đủ n câu thì dừng (n = 0: mọi câu). Câu chung của nhiều điểm thuộc điểm lấy nó trước."""
    hang, kq, da = [iter(d) for d in ds], [[] for _ in ds], set()
    con = list(range(len(ds)))  # các điểm còn câu
    while con and (not n or len(da) < n):
        sau = []
        for i in con:
            if n and len(da) >= n:
                break
            cid = next((x for x in hang[i] if x not in da), None)
            if cid is not None:
                da.add(cid)
                kq[i].append(cid)
                sau.append(i)
        con = sau
    return kq


def vi_tri_moi(col, cids):
    """[(cid, due mới)] để các thẻ `cids` đang trong bộ thẻ lọc ra đúng thứ tự cids: chia lại các vị trí (due) đang có
    giữa các thẻ có vị trí (so_net.co_vi_tri), chỉ thẻ đổi chỗ."""
    thu = {cid: i for i, cid in enumerate(cids)}
    the = col.db.all(f"select id, type, queue, due from cards where odid != 0 and id in {ids2str(cids)}")
    co = [t for t in the if co_vi_tri(t[1], t[2])]
    vi_tri = sorted(t[3] for t in co)
    return [(t[0], vt) for t, vt in zip(sorted(co, key=lambda t: thu[t[0]]), vi_tri) if t[3] != vt]


def ham_xep(cids):
    """Hàm gọi khi bộ thẻ lọc có các thẻ `cids` vừa Build (khi_tao của tao_nhieu_bo_loc): thẻ trong bộ xếp đúng thứ tự
    cids (vi_tri_moi), một bước hoàn tác TEN_HOAN_TAC."""

    def chay():
        if mw.col is None:
            return
        doi = vi_tri_moi(mw.col, cids)
        if doi:
            CollectionOp(mw, lambda col: ghi_vi_tri(col, doi, TEN_HOAN_TAC)).run_in_background()

    return chay


class BangNguPhap(BangChon):
    """Bảng điểm ngữ pháp (BangChon một cột GM) kèm câu ví dụ: dòng tổng, nút tạo, Xem trong Browser tính cả bộ ví
    dụ. so_vd() -> tổng số câu ví dụ (0 = mọi câu); dk() -> điều kiện lúc đếm (thẻ ví dụ cũng phải thoả)."""

    def __init__(self, c, so_vd, dk, **kw):
        self.c, self.so_vd, self.dk = c, so_vd, dk
        self.vd_cua = {}  # cid thẻ điểm -> [cid thẻ ví dụ] (vi_du_cua), đọc mỗi lần đếm
        super().__init__(**kw)
        self.bang.horizontalHeaderItem(0).setText("Cấp")

    def dat(self, cids):
        tat_ca = list(dict.fromkeys(cid for ds in cids.values() for cid in ds))
        self.vd_cua = vi_du_cua(mw.col, self.c, tat_ca, self.dk()) if tat_ca else {}
        super().dat(cids)

    def _lay(self):
        """(chon [(nhóm, [cid điểm])] như _chon, [cid điểm] theo thứ tự, [[cid ví dụ]] lấy của từng điểm)."""
        chon = self._chon()
        diem = [cid for _, ds in chon for cid in ds]
        return chon, diem, chon_vd([self.vd_cua.get(cid, []) for cid in diem], self.so_vd())

    def _cap_nhat_tong(self, *_):
        if not self.cids:
            return super()._cap_nhat_tong()
        self._hien_dau_cot()
        chon, diem, vd = self._lay()
        phan = []
        for tag, ds in chon:
            o, het = self.o_so[tag], self.o_het[tag].isChecked()
            if het:  # ô số của nhóm tích lấy hết hiện số sẽ lấy
                o.blockSignals(True)
                o.setValue(len(ds))
                o.blockSignals(False)
            muon = len(ds) if het else o.value()
            if muon:
                thieu = f" <span style='color:red'>(thiếu {muon - len(ds)})</span>" if muon > len(ds) else ""
                phan.append(f"{html.escape(tag)}: {len(ds)}{thieu}")
        so_vd, n = sum(map(len, vd)), self.so_vd()
        co = len({x for cid in diem for x in self.vd_cua.get(cid, [])})  # câu có sẵn của các điểm đã chọn
        ghi = []
        if n > co and diem:
            ghi.append(f"<span style='color:red'>thiếu {n - co}</span>")
        elif n and n < co:
            ghi.append(f"có {co}")
        thieu_vd = sum(1 for ds in vd if not ds)
        if thieu_vd and diem:
            ghi.append(f"điểm có ví dụ: {len(diem) - thieu_vd}/{len(diem)}")
        ghi = f" ({', '.join(ghi)})" if ghi else ""
        bo = f"<b>GM {len(diem)}</b>" + (f", <b>{LOAI_VD} {so_vd}</b>" if so_vd else "")
        self.tong.setText(
            f"Sẽ lấy <b>{len(diem)} điểm ngữ pháp</b> + <b>{so_vd} câu ví dụ</b>{ghi} vào {1 + bool(so_vd)} bộ: {bo}"
            f" — {'; '.join(phan) or 'chưa chọn số lượng'}"
        )
        self.tong.setToolTip(
            "Câu ví dụ: thẻ JP_VN của các câu đã liên kết với điểm (Note_ của điểm ngữ pháp), thoả ô Điều kiện lúc "
            "đếm, trừ suspend/bury; lấy vòng tròn, mỗi điểm một câu, cho đủ số ở ô Ví dụ (0 = mọi câu).\n"
            "Điểm có ví dụ: số điểm lấy được ít nhất một câu."
        )
        self.nut_tao.setText("Tạo 2 bộ thẻ lọc…" if so_vd else "Tạo bộ thẻ lọc…")
        self.nut_tao.setEnabled(bool(diem))

    def _tao(self):
        _, diem, vd = self._lay()
        if not diem:
            return
        self.luu()
        cha = deck_chua(self.c)

        def ten(loai):
            return f"{cha}::{ten_bo_loc(loai)}" if cha else ten_bo_loc(loai)

        cac_vd = [cid for ds in vd for cid in ds]
        cac_bo = [(f"cid:{','.join(map(str, diem))}", ten(LOAI_GM), ham_xep(diem))]
        if cac_vd:
            cac_bo.append((f"cid:{','.join(map(str, cac_vd))}", ten(LOAI_VD), ham_xep(cac_vd)))
        tao_nhieu_bo_loc(self._kem_kj(cac_bo), parent=self.window(), viec=VIEC_GM)

    def _xem(self):
        """Mở trong Browser mọi thẻ sẽ vào hai bộ: điểm, rồi câu ví dụ."""
        _, diem, vd = self._lay()
        cids = diem + [cid for ds in vd for cid in ds]
        if cids:
            _browser(f"cid:{','.join(map(str, cids))}")


class TabNguPhap(QWidget):
    def __init__(self, cau_hinh, luu_cau_hinh, parent=None):
        super().__init__(parent)
        c = self.c = cau_hinh
        self.luu_cau_hinh = luu_cau_hinh
        dk = str(c.get("gm_dieu_kien", "is:new") or "")
        self._dk_dem = dk.strip()  # điều kiện của lần đếm gần nhất (thẻ ví dụ cũng phải thoả)
        self.o_dk = QLineEdit(dk)
        self.o_dk.setPlaceholderText("Cú pháp tìm kiếm của Anki (để trống = mọi thẻ của cấp)")
        self.chon_dk = ChonDieuKien(self.o_dk, self.dem, DIEU_KIEN_SAN)  # chọn mẫu: điền rồi đếm luôn
        qconnect(self.o_dk.returnPressed, self.dem)

        self.chon_thu_tu = QComboBox()
        self.chon_thu_tu.addItems([ten for ten, _ in THU_TU])
        khoa = [k for _, k in THU_TU]
        self.chon_thu_tu.setCurrentIndex(khoa.index(c.get("gm_thu_tu")) if c.get("gm_thu_tu") in khoa else 0)
        qconnect(self.chon_thu_tu.activated, lambda _i: self.dem())

        self.o_vd = QSpinBox()
        self.o_vd.setRange(0, 99999)
        self.o_vd.setSpecialValueText("mọi câu")  # 0
        so_vd = c.get("gm_so_vd", 0)
        self.o_vd.setValue(max(0, int(so_vd)) if isinstance(so_vd, (int, float)) else 0)
        self.o_vd.setToolTip("Tổng số câu ví dụ: lấy vòng tròn, mỗi điểm một câu cho đủ; 0 = mọi câu của các điểm")

        hang_dk = QHBoxLayout()
        hang_dk.addWidget(QLabel("Điều kiện:"))
        hang_dk.addWidget(self.chon_dk)
        hang_dk.addWidget(self.o_dk, 1)
        hang_dk.addWidget(_nut("Đếm lại", self.dem))

        hang_chon = QHBoxLayout()
        hang_chon.addWidget(QLabel("Chọn điểm nào trước:"))
        hang_chon.addWidget(self.chon_thu_tu)
        hang_chon.addSpacing(20)
        hang_chon.addWidget(QLabel("Câu ví dụ:"))
        hang_chon.addWidget(self.o_vd)
        hang_chon.addStretch()

        dong = [(str(k), str(t)) for k, t in c.get("gm_dong") or []]
        self.bang = BangNguPhap(
            c, self.o_vd.value, lambda: self._dk_dem, so_luong=c.get("gm_so_luong"), dong=dong, loai=[LOAI_GM],
            tim=self._tim, xep=self._xep, luu=self.luu, ten_bo=VIEC_GM, lay_het=c.get("gm_lay_het"),
            khoa_cot="chon_gm", dk_kanji=lambda: self._dk_dem, kanji_chung=c,
        )
        self.bang.dat_loai([LOAI_GM])  # một loại: ẩn cột Tổng
        qconnect(self.o_vd.valueChanged, self.bang._cap_nhat_tong)

        bo_cuc = QVBoxLayout(self)
        bo_cuc.addLayout(hang_dk)
        bo_cuc.addLayout(hang_chon)
        bo_cuc.addWidget(self.bang, 1)

    def _tim(self, tim_dong, _loai):
        return tim_diem(self.c, tim_dong, self.o_dk.text().strip())

    def _xep(self, cids):
        return xep_the(cids, THU_TU[self.chon_thu_tu.currentIndex()][1])

    def luu_cot(self):
        self.bang.luu_cot()

    def dem(self):
        if mw.col is None:
            return
        self._dk_dem = self.o_dk.text().strip()
        if self.bang.dem():
            self.luu()

    def luu(self):
        self.c["gm_dieu_kien"] = self.o_dk.text().strip()
        self.c["gm_thu_tu"] = THU_TU[self.chon_thu_tu.currentIndex()][1]
        self.c["gm_so_luong"] = self.bang.so_luong()
        self.c["gm_lay_het"] = self.bang.lay_het_luu()
        self.c["gm_so_vd"] = self.o_vd.value()
        self.luu_cau_hinh(self.c)
