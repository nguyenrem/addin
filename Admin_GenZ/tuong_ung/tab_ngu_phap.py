"""Tab "Ngữ pháp" của cửa sổ Tạo bộ thẻ lọc: các điểm ngữ pháp (note gm_kieu_note, mặc định Japanese_GM) thành một
bộ thẻ lọc, câu ví dụ của chính các điểm đó thành các bộ riêng; tất cả trong deck chứa gm_deck (mặc định 4. 文法, số:
thứ tự trong deck_bo_loc, xem nhom_cau) của deck_bo_loc, vd …::Filter::4. 文法::GM_08:30.

- Bảng (tab_the_moi.BangChon, một cột GM): mỗi dòng một cấp (gm_dong, mặc định N5…N1: tag GM::N5…), ô số Lấy, ô tích
  lấy hết; ô Điều kiện (gm_dieu_kien, mặc định thẻ mới), "Chọn điểm nào trước" (gm_thu_tu) như tab Tạo thẻ mới.
- Ví dụ của một điểm: các câu đã liên kết (khối gm-vd trong gm_truong_vd, ngu_phap.doc_lien_ket) theo thứ tự dòng, mỗi
  câu là thẻ JP_VN của nó (loại thẻ tên tag_jp_vn; câu EX_GM chỉ có thẻ này; kiểu note không có loại đó: thẻ đầu),
  cũng phải thoả ô Điều kiện lúc đếm như điểm, trừ suspend / bury. Ô "Ví dụ" (gm_so_vd): tổng số câu, lấy vòng tròn
  (mỗi điểm một câu theo thứ tự điểm, rồi vòng sau) để điểm nào cũng có ví dụ; 0 = mọi câu. Câu chung của nhiều điểm
  chỉ lấy một lần.
- Tên bộ: điểm GM_08:30, câu ví dụ EX_08:30; đã có loại thẻ đôi thì vào cặp như bộ JP (hop_thoai_chung.CAP, đánh số
  để điểm đứng trước): 1. GM_1+GM_2::GM_1_08:30 (thẻ JP-GM_1), Build xong tự thêm bộ đôi 1. GM_1+GM_2::GM_2_08:30
  (thẻ JP-GM_2: chiều ngược, mặt trước là nghĩa); 2. EX_1+EX_2::EX_1_08:30, bộ đôi 2. EX_1+EX_2::EX_2_08:30 (thẻ
  JP-VN_2 của cùng các câu); thẻ tương ứng của câu (loai_kem: VN_JP, JP_LS cùng note, mới hay đã học, trừ suspend /
  bury) mỗi loại một bộ, trong deck gom như tab Tạo thẻ mới (ten_kem): VN+LS::VN_08:30, VN+LS::LS_08:30. Tab ghi nhớ
  VIEC_GM (hop_thoai_chung.ghi_tab): hộp Xoá bộ thẻ lọc tích sẵn các bộ của tab này; Cập nhật nhóm câu để yên (câu ví
  dụ là thẻ từ nhưng không chia nhóm câu).
- Build xong: thẻ trong bộ xếp đúng thứ tự (đổi chỗ due như so_net): điểm theo thứ tự đã chọn; ví dụ (cả bộ đôi, bộ
  tương ứng) theo thứ tự điểm, câu của điểm đầu trước. Rebuild của Anki xếp lại theo ô Order của nó."""

import html

from anki.utils import ids2str
from aqt import mw
from aqt.operations import CollectionOp
from aqt.qt import QComboBox, QHBoxLayout, QLabel, QLineEdit, QSpinBox, QVBoxLayout, QWidget, qconnect

from .hop_thoai_chung import GM_2, THE_DOI, VIEC_GM, ChonDieuKien, cac_loai, deck_gom, kieu_cap, nhan_bo, so_the_doi
from .hop_thoai_chung import tao_nhieu_bo_loc, ten_bo_doi, ten_bo_loc, ten_cap, ten_gom, ten_loai, the_doi
from .loai import thoat
from .ngu_phap import KIEU_NOTE, TRUONG_VD, doc_lien_ket, doc_truong
from .so_net import co_vi_tri, ghi_vi_tri
from .tab_the_moi import DIEU_KIEN_SAN, THU_TU, BangChon, _browser, _nut, xep_the

LOAI_GM = "GM"  # cột của bảng, loại trong tên bộ điểm: GM_08:30 (cặp: 1. GM_1+GM_2::GM_1_08:30)
LOAI_VD = "EX"  # loại trong tên bộ ví dụ: EX_08:30 (cặp: 2. EX_1+EX_2::EX_1_08:30)
DECK_MAC_DINH = "4. 文法"  # gm_deck mặc định
TEN_HOAN_TAC = "Xếp thẻ ngữ pháp theo thứ tự chọn"


def deck_chua(c):
    """Deck chứa hai bộ của tab, trong deck_bo_loc (gm_deck); "" = thẳng trong deck_bo_loc."""
    return str(c.get("gm_deck", DECK_MAC_DINH) or "").strip().strip(":").strip()


def tim_diem(c, tim_dong, dk=""):
    """Câu tìm thẻ điểm ngữ pháp của một dòng (câu tìm của dòng, vd "tag:GM::N5"), thoả `dk`, trừ suspend / bury
    và thẻ JP-GM_2 (thẻ đôi: điểm chỉ tính theo thẻ JP-GM_1)."""
    kieu = c.get("gm_kieu_note") or KIEU_NOTE
    return (
        (f"({tim_dong}) " if tim_dong.strip() else "")
        + f'"note:{thoat(kieu)}" -"card:{thoat(GM_2)}" -is:suspended -is:buried' + (f" ({dk})" if dk else "")
    )


def _the_note(col, nids, them=""):
    """[(cid, nid, ord, tên loại thẻ)] mọi thẻ của các note `nids` (them: điều kiện SQL thêm trên c, vd c.queue >= 0)."""
    ten = {}
    for mid in {m for (m,) in col.db.all(f"select distinct mid from notes where id in {ids2str(nids)}")}:
        k = col.models.get(mid)
        ten[mid] = {t["ord"]: t["name"] for t in k["tmpls"]} if k else {}
    return [(cid, nid, o, ten[mid].get(o)) for cid, nid, o, mid in col.db.all(
        "select c.id, c.nid, c.ord, n.mid from cards c join notes n on n.id = c.nid"
        f" where c.nid in {ids2str(nids)}" + (f" and {them}" if them else ""))]


def the_cau(col, c, nids):
    """{nid: cid} thẻ đại diện của mỗi note câu: thẻ loại tên tag_jp_vn (JP_VN); kiểu note không có loại đó: thẻ đầu."""
    if not nids:
        return {}
    loai, tot = c.get("tag_jp_vn") or "JP_VN", {}
    for cid, nid, o, ten in _the_note(col, nids):
        khoa = (ten != loai, o, cid)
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
    """[(cid, due mới)] để các thẻ `cids` đang trong bộ thẻ lọc ra đúng thứ tự cids trong từng bộ (cids có thể gồm thẻ
    của nhiều bộ, vd GM_1 + bộ đôi GM_2): mỗi bộ chia lại các vị trí (due) đang có giữa các thẻ có vị trí của nó
    (so_net.co_vi_tri), chỉ thẻ đổi chỗ."""
    thu, bo = {cid: i for i, cid in enumerate(cids)}, {}
    for t in col.db.all(f"select id, type, queue, due, did from cards where odid != 0 and id in {ids2str(cids)}"):
        if co_vi_tri(t[1], t[2]):
            bo.setdefault(t[4], []).append(t)
    kq = []
    for co in bo.values():
        vi_tri = sorted(t[3] for t in co)
        kq += [(t[0], vt) for t, vt in zip(sorted(co, key=lambda t: thu[t[0]]), vi_tri) if t[3] != vt]
    return kq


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


def loai_kem(c):
    """Các loại kèm câu ví dụ, mỗi loại một bộ: VN_JP, JP_LS (tag_vn_jp, tag_jp_ls)."""
    return list(dict.fromkeys(l for l in (c.get("tag_vn_jp") or "VN_JP", c.get("tag_jp_ls") or "JP_LS") if l))


def kem_vd(c, cids):
    """{loại kèm (loai_kem): [cid]} thẻ tương ứng của các thẻ ví dụ `cids`: thẻ loại thẻ tên đó cùng note (theo tên như
    the_cau: câu EX_GM ngoài hệ thống cũng có), mới hay đã học, trừ suspend / bury, theo thứ tự cids."""
    kem = loai_kem(c)
    nid_cua = dict(mw.col.db.all(f"select id, nid from cards where id in {ids2str(cids)}")) if cids else {}
    theo = {(nid, ten): cid for cid, nid, _, ten in _the_note(mw.col, set(nid_cua.values()), "c.queue >= 0")
            if ten in kem} if nid_cua else {}
    return {l: list(dict.fromkeys(k for k in (theo.get((nid_cua.get(x), l)) for x in cids) if k and k not in nid_cua))
            for l in kem}


def ten_kem(c, l):
    """Loại trong tên bộ của loại kèm `l` (ten_loai), kèm deck gom ở đầu khi gom_deck gom các loại kèm (deck_gom, như
    tab Tạo thẻ mới tách mỗi loại một bộ), vd "VN+LS::VN"."""
    cac = cac_loai(c)
    return ten_gom(deck_gom([[x] for x in loai_kem(c)], cac), [l], ten_loai([l], cac))


class BangNguPhap(BangChon):
    """Bảng điểm ngữ pháp (BangChon một cột GM) kèm câu ví dụ: dòng tổng, nút tạo, Xem trong Browser tính cả bộ ví
    dụ. so_vd() -> tổng số câu ví dụ (0 = mọi câu); dk() -> điều kiện lúc đếm (thẻ ví dụ cũng phải thoả)."""

    def __init__(self, c, so_vd, dk, **kw):
        self.c, self.so_vd, self.dk = c, so_vd, dk
        self.vd_cua = {}  # cid thẻ điểm -> [cid thẻ ví dụ] (vi_du_cua), đọc mỗi lần đếm
        self._kem_nho = {}  # (cid ví dụ…) -> kem_vd của lần chọn gần nhất, đọc lại mỗi lần đếm
        super().__init__(**kw)
        self.bang.horizontalHeaderItem(0).setText("Cấp")

    def dat(self, cids):
        tat_ca = list(dict.fromkeys(cid for ds in cids.values() for cid in ds))
        self.vd_cua = vi_du_cua(mw.col, self.c, tat_ca, self.dk()) if tat_ca else {}
        self._kem_nho = {}
        super().dat(cids)

    def _lay(self):
        """(chon [(nhóm, [cid điểm])] như _chon, [cid điểm] theo thứ tự, [[cid ví dụ]] lấy của từng điểm)."""
        chon = self._chon()
        diem = [cid for _, ds in chon for cid in ds]
        return chon, diem, chon_vd([self.vd_cua.get(cid, []) for cid in diem], self.so_vd())

    def _cac_bo(self):
        """(chon, [cid điểm], [[cid ví dụ]] như _lay, {loại kèm: [cid]} (kem_vd), [(loại trong tên bộ, chưa có giờ;
        [cid] theo thứ tự)] các bộ sẽ tạo): GM (điểm, luôn có; có JP-GM_2: cặp GM_1+GM_2), EX (câu ví dụ; có JP-VN_2:
        cặp EX_1+EX_2; Build xong tự thêm bộ đôi), mỗi loại kèm một bộ (ten_kem, vd VN+LS::VN); bỏ bộ câu không có
        thẻ."""
        chon, diem, vd = self._lay()
        cac_vd = [cid for ds in vd for cid in ds]
        if tuple(cac_vd) not in self._kem_nho:
            self._kem_nho = {tuple(cac_vd): kem_vd(self.c, cac_vd)}
        kem = self._kem_nho[tuple(cac_vd)]
        cau = [(LOAI_VD, cac_vd)] + [(ten_kem(self.c, l), kem.get(l, [])) for l in loai_kem(self.c)]
        return chon, diem, vd, kem, [(LOAI_GM, diem)] + [(t, ds) for t, ds in cau if ds]

    def _cap_nhat_tong(self, *_):
        if not self.cids:
            return super()._cap_nhat_tong()
        self._hien_dau_cot()
        chon, diem, vd, kem, cac_bo = self._cac_bo()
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
        bo = []  # số thẻ từng bộ, bộ có bộ đôi thì bộ đôi ngay sau, vd "GM_1 9, GM_2 9, EX_1 15, EX_2 15, VN 15, LS 14"
        for loai, ds in cac_bo:
            bo.append(f"{nhan_bo(loai)} {len(ds)}")
            k = kieu_cap(loai)
            n2 = so_the_doi(ds, k) if k else 0
            if n2:
                bo.append(f"{ten_bo_doi(loai, k).rsplit('::', 1)[-1]} {n2}")
        so_kem, lk = sum(map(len, kem.values())), loai_kem(self.c)
        chu_kem = (f" + <b>{so_kem} thẻ tương ứng</b> ("
                   + ", ".join(f"{html.escape(l)} {len(kem.get(l, []))}" for l in lk) + ")") if so_kem else ""
        self.tong.setText(
            f"Sẽ lấy <b>{len(diem)} điểm ngữ pháp</b> + <b>{so_vd} câu ví dụ</b>{ghi}{chu_kem} vào {len(bo)} bộ: "
            + ", ".join(f"<b>{html.escape(x)}</b>" for x in bo) + f" — {'; '.join(phan) or 'chưa chọn số lượng'}"
        )
        cap = "".join(  # vd "1. GM_1+GM_2: GM_1 (thẻ JP-GM_1) + GM_2 (thẻ JP-GM_2)"
            f"\n{ten_cap(l).split('::')[0]}: {nhan_bo(l)} (thẻ {THE_DOI[k][0]}) + "
            f"{ten_bo_doi(l, k).rsplit('::', 1)[-1]} (thẻ {THE_DOI[k][1]} của cùng các note, tự tạo khi Build, cùng"
            " thứ tự)"
            for l, k in ((l, kieu_cap(l)) for l in (LOAI_GM, LOAI_VD)) if k
        )
        self.tong.setToolTip(
            "Câu ví dụ: thẻ JP_VN của các câu đã liên kết với điểm (Note_ của điểm ngữ pháp), thoả ô Điều kiện lúc "
            "đếm, trừ suspend/bury; lấy vòng tròn, mỗi điểm một câu, cho đủ số ở ô Ví dụ (0 = mọi câu).\n"
            f"Điểm có ví dụ: số điểm lấy được ít nhất một câu.{cap}\n"
            f"Thẻ tương ứng: thẻ {' / '.join(lk)} cùng note với câu ví dụ, mới hay đã học, trừ suspend/bury; mỗi loại"
            f" một bộ ({', '.join(nhan_bo(ten_kem(self.c, l)) for l in lk)}), cùng thứ tự câu."
        )
        self.nut_tao.setText(f"Tạo {len(bo)} bộ thẻ lọc…" if len(bo) > 1 else "Tạo bộ thẻ lọc…")
        self.nut_tao.setEnabled(bool(diem))

    def _tao(self):
        _, diem, _, _, bo = self._cac_bo()
        if not diem:
            return
        self.luu()
        cha = deck_chua(self.c)

        def ten(loai):
            return f"{cha}::{ten_bo_loc(loai)}" if cha else ten_bo_loc(loai)

        def xep(loai, ds):  # bộ thuộc cặp (GM_1, EX_1): bộ đôi đã tạo xong khi khi_tao chạy, xếp luôn thẻ đôi
            k = kieu_cap(loai)
            return ham_xep(ds + the_doi(ds, k) if k else ds)

        cac_bo = [(f"cid:{','.join(map(str, ds))}", ten(loai), xep(loai, ds)) for loai, ds in bo]
        tao_nhieu_bo_loc(self._kem_kj(cac_bo), parent=self.window(), viec=VIEC_GM)

    def _xem(self):
        """Mở trong Browser mọi thẻ sẽ vào các bộ: điểm, câu ví dụ, thẻ tương ứng của câu."""
        cids = [cid for _, ds in self._cac_bo()[4] for cid in ds]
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
