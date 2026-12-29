"""Tab "Chia thể" của cửa sổ Tạo bộ thẻ lọc: thẻ chia thể động từ (note chia_kieu_note, mặc định Japanese_VB; mỗi
thể một loại thẻ, tên loại = tên trường thể: V-辞, V-ます … V-使役受身) thành bộ thẻ lọc trong deck chứa chia_deck
(mặc định 3. 動詞_活用, số: thứ tự trong deck_bo_loc, xem nhom_cau) của deck_bo_loc, vd
…::Filter::3. 動詞_活用::VB_08:30.

- Ô "Hỏi từ thể" (chia_goc, mặc định 辞書形): mặt trước của thẻ hiện động từ ở thể này, hỏi thể đích (thể của loại thẻ).
  Một thể bất kỳ, hoặc Ngẫu nhiên (*: mỗi ngày một thể có dạng, khác thể đích; chọn Ngẫu nhiên thì tab tự tích mọi thể
  đích, chọn thẻ ngẫu nhiên, gộp một bộ: đảo hết; đổi lại thể khác thì trả lựa chọn cũ). Thể hỏi khác thể từ điển: chỉ
  lấy thẻ có dạng ở thể hỏi (trường V-<thể> không trống). Build xong ghi thể hỏi vào trường Thể gốc (TRUONG_GOC) của
  note, mỗi thể đích một mục "đích:gốc" (vd "て:ます た:*"; thể từ điển: bỏ mục), một bước hoàn tác TEN_HOAN_TAC_GOC; mẫu
  thẻ đọc trường đó. Một note chỉ có một thể hỏi cho mỗi thể đích: bộ tạo sau ghi đè.
- Hàng "Trả lời thể": 13 ô tích (chia_the, mặc định て; ô trùng thể hỏi bị khoá); bảng (tab_the_moi.BangChon, mỗi
  thể một cột) chỉ hiện và chỉ lấy thẻ của các thể đang tích. Nút "Mọi thể" / "Bỏ hết".
- Bảng: mỗi dòng một cấp (chia_dong, mặc định N5…N1: tag VB::N5…), ô số Lấy chung các thể đang tích (chọn theo ô
  "Chọn thẻ nào trước"), ô tích lấy hết (chia_lay_het); ô Điều kiện (chia_dieu_kien, mặc định mới hoặc đến hạn) như
  tab Tạo thẻ mới. Thẻ suspend / bury không tính. Thể Excel ghi "(không dùng)" không có thẻ.
- Ô "Chọn thẻ nào trước" (chia_thu_tu), mặc định Ngẫu nhiên (hỏi từ thể Ngẫu nhiên: khoá ở đó): mỗi động từ một thẻ,
  hết từ mới lấy thẻ thứ hai của từ (rai_tu), thẻ trong bộ trộn mọi cấp. Hai cách kia để các thể của một từ liền nhau:
  13 thể thì 30 thẻ chỉ có 3 từ.
- Ô "Mỗi thể một bộ" (chia_tach): tích thì mỗi thể một bộ (VB_て_08:30, VB_た_08:30), không tích thì gộp một bộ
  (VB_08:30); thể hỏi không có trong tên.
- Tab ghi nhớ VIEC_CHIA (hop_thoai_chung.ghi_tab): hộp Xoá bộ thẻ lọc tích sẵn các bộ của tab này; Cập nhật nhóm câu để
  yên các bộ này (cả bộ loại VB…).
- Build xong: ghi thể hỏi (ghi_goc), rồi thẻ trong bộ xếp đúng thứ tự đã chọn (tab_ngu_phap.ham_xep); Rebuild của
  Anki xếp lại theo ô Order.
bo_mau(): câu tìm + tên một bộ, ghi_goc(): ghi thể hỏi, để add-on khác tạo sẵn bộ mẫu (vd add-on nhập thẻ chia thể).
the_hoi(): thể mặt trước của một thẻ, đúng như mẫu thẻ chọn (tab Nghe xuất âm hai mặt)."""

import html
import re
from collections import Counter

from anki.collection import OpChanges
from anki.utils import ids2str
from aqt import mw
from aqt.operations import CollectionOp
from aqt.qt import QCheckBox, QComboBox, QHBoxLayout, QLabel, QLineEdit, QVBoxLayout, QWidget, qconnect

from .hop_thoai_chung import LOAI_VB, VIEC_CHIA, ChonDieuKien, deck_cha, tao_nhieu_bo_loc, ten_bo_loc
from .loai import thoat
from .tab_ngu_phap import ham_xep
from .tab_the_moi import DIEU_KIEN_SAN, THU_TU, BangChon, _nut, xep_the

KIEU_NOTE = "Japanese_VB"  # chia_kieu_note mặc định
DECK_MAC_DINH = "3. 動詞_活用"  # chia_deck mặc định
TRUONG_GOC = "Thể gốc"  # trường ghi thể hỏi của từng thể đích, vd "て:ます た:*"
TEN_HOAN_TAC_GOC = "Đặt thể hỏi (Chia thể)"
GOC_MAC_DINH = "辞書形"  # thể hỏi khi trường Thể gốc không có mục (mẫu thẻ; thẻ đích thể từ điển: ます)
NGAU_NHIEN = "*"  # thể hỏi ngẫu nhiên: mẫu thẻ chọn mỗi ngày một thể có dạng
TRON = "ngau_nhien"  # khoá THU_TU: chọn thẻ ngẫu nhiên
_KHOA_THU_TU = [k for _, k in THU_TU]
# các thể có thẻ (cột của bảng), theo thứ tự mẫu thẻ; tên loại thẻ = tên trường: V-辞 (thể từ điển), "V-" + thể
CAC_THE = ["辞書形", "ます", "ない", "て", "た", "可能形", "意向形", "ば", "命令形", "禁止形", "受身", "使役", "使役受身"]
TEN_THE = {
    "辞書形": "thể từ điển", "ます": "thể lịch sự", "ない": "thể phủ định", "て": "thể て", "た": "thể quá khứ",
    "可能形": "thể khả năng", "意向形": "thể ý chí", "ば": "thể điều kiện", "命令形": "thể mệnh lệnh",
    "禁止形": "thể cấm chỉ", "受身": "thể bị động", "使役": "thể sai khiến",
    "使役受身": "thể bị bắt làm (sai khiến bị động)",
}
_GOP_TOI_DA = 4  # gộp quá số thể này thì tên bộ ghi số thể: "5thể"
_RE_NGAN = re.compile(r"[\s;,、；，]+")  # ngăn các mục của trường Thể gốc (như mẫu thẻ)
_RE_MUC = re.compile(r"^([^:：]+)[:：](.+)$")  # một mục "đích:gốc"


def loai_the(the):
    """Tên loại thẻ (mẫu thẻ, cũng là tên trường dạng) của một thể, vd て -> V-て, 辞書形 -> V-辞."""
    return "V-辞" if the == "辞書形" else f"V-{the}"


THE_CUA_LOAI = {loai_the(t): t for t in CAC_THE}  # tên loại thẻ -> thể


def truong_am(the):
    """Trường âm của một thể, vd て -> Audio_て, 辞書形 -> Audio_辞."""
    return "Audio_辞" if the == "辞書形" else f"Audio_{the}"


def truong_nghia(the):
    """Trường nghĩa của một thể, vd て -> Nghĩa (て), 辞書形 -> Nghĩa."""
    return "Nghĩa" if the == "辞書形" else f"Nghĩa ({the})"


def deck_chua(c):
    """Deck chứa các bộ của tab, trong deck_bo_loc (chia_deck); "" = thẳng trong deck_bo_loc."""
    return str(c.get("chia_deck", DECK_MAC_DINH) or "").strip().strip(":").strip()


def the_da_chon(c):
    """Các thể đang tích (chia_the), theo thứ tự CAC_THE; config lạ: て."""
    ds = c.get("chia_the")
    return [t for t in CAC_THE if t in ds] if isinstance(ds, list) else ["て"]


def goc_da_chon(c):
    """Thể hỏi đang chọn (chia_goc): một thể của CAC_THE hoặc NGAU_NHIEN; config lạ: thể từ điển."""
    g = c.get("chia_goc")
    return g if g in CAC_THE or g == NGAU_NHIEN else GOC_MAC_DINH


def tim_the(c, tim_dong, the, dk="", goc=GOC_MAC_DINH):
    """Câu tìm thẻ chia thể của một dòng (câu tìm của dòng, vd "tag:VB::N5"), một thể hoặc một trong các thể (list),
    thoả `dk`, trừ suspend / bury. Không thể nào (list rỗng): mọi thể. Thể trùng thể hỏi `goc` bị bỏ; thể hỏi khác
    thể từ điển (không ngẫu nhiên): note phải có dạng ở thể hỏi."""
    kieu = c.get("chia_kieu_note") or KIEU_NOTE
    ds = [t for t in (([the] if isinstance(the, str) else list(the)) or CAC_THE) if t != goc]
    loai = " or ".join(f'"card:{thoat(loai_the(t))}"' for t in ds) or "cid:0"
    nguon = f' "{thoat(loai_the(goc))}:_*"' if goc in CAC_THE and goc != GOC_MAC_DINH else ""
    return (
        (f"({tim_dong}) " if tim_dong.strip() else "")
        + f'"note:{thoat(kieu)}" ({loai}){nguon} -is:suspended -is:buried'
        + (f" ({dk})" if dk else "")
    )


def ten_cac_the(ds):
    """Tên các thể trong tên bộ: "て", "て+た"; quá _GOP_TOI_DA thể: "5thể"."""
    ds = [t for t in CAC_THE if t in ds]
    return "+".join(ds) if len(ds) <= _GOP_TOI_DA else f"{len(ds)}thể"


def ten_day_du(c, ten):
    """Tên đầy đủ của bộ tên `ten` (ten_bo_loc) trong deck chứa chia_deck của deck_bo_loc."""
    return "::".join(p for p in (deck_cha(), deck_chua(c), ten) if p)


def dong_mac_dinh(c):
    """[(khoá, câu tìm)] các dòng (chia_dong); không có: N5…N1 theo tag chia_tag (mặc định VB)."""
    dong = [(str(k), str(t)) for k, t in c.get("chia_dong") or []]
    tag = str(c.get("chia_tag") or "VB")
    return dong or [(cap, f'"tag:{tag}::{cap}"') for cap in ("N5", "N4", "N3", "N2", "N1")]


def bo_mau(c, the, cap, goc=GOC_MAC_DINH, dk=None):
    """(câu tìm, tên đầy đủ) một bộ: các thẻ thể `the` (một thể hoặc list) của cấp `cap` (khoá của chia_dong, vd N5),
    hỏi từ thể `goc`, thoả `dk` (None = chia_dieu_kien). Tên như tab tạo khi gộp, vd
    Daily_JP::復習::Filter::3. 動詞_活用::VB_08:30. Build xong nhớ ghi_goc cho các thẻ của bộ, ghi_tab(col, did,
    VIEC_CHIA) để hộp Xoá bộ thẻ lọc ghi tab Chia thể."""
    dong = dict(dong_mac_dinh(c))
    ds = [t for t in ([the] if isinstance(the, str) else list(the)) if t != goc]
    dk = str(c.get("chia_dieu_kien", "(is:new or is:due)") or "") if dk is None else dk
    ten = ten_bo_loc(LOAI_VB)
    return tim_the(c, dong.get(cap, ""), ds, dk.strip(), goc), ten_day_du(c, ten)


def _chu(s):
    """Chữ của trường (bỏ thẻ HTML, giải mã &…;), như textContent của mẫu thẻ."""
    s = re.sub(r"(?i)<br\s*/?>|</?div[^>]*>", " ", s or "")
    return html.unescape(re.sub(r"<[^>]*>", "", s)).replace("\xa0", " ")


def the_hoi(truong, the, ngay):
    """Thể hiện ở mặt trước (thể hỏi) của thẻ thể đích `the`, như mẫu thẻ (vbChonGoc): mục của `the` trong trường Thể
    gốc, không có mục: thể từ điển (thẻ đích thể từ điển: ます); "*" / "?": ngẫu nhiên theo ngày `ngay` (date, ngày
    xem thẻ) và Tag, trong các thể có dạng; thể hỏi trùng thể đích hoặc không có dạng: thể mặc định, rồi thể có dạng
    đầu tiên. truong: {tên trường: nội dung} của note."""
    cac = {t: _chu(truong.get(loai_the(t))).strip() for t in CAC_THE}
    mac = "ます" if the == GOC_MAC_DINH else GOC_MAC_DINH

    def co(t):
        return t != the and bool(cac.get(t))

    muc = {}
    for x in _RE_NGAN.split(_chu(truong.get(TRUONG_GOC)).strip()):
        m = _RE_MUC.match(x)
        if m:
            muc[m.group(1).strip()] = m.group(2).strip()
    g = muc.get(the) or mac
    if g in (NGAU_NHIEN, "?"):
        ds = [t for t in CAC_THE if co(t)]
        h = 0  # băm như mẫu thẻ: h = h * 31 + mã ký tự, 32 bit không dấu
        for ky_tu in f"{ngay.year}|{ngay.month}|{ngay.day}|{_chu(truong.get('Tag')).strip()}|{the}":
            h = (h * 31 + ord(ky_tu)) & 0xFFFFFFFF
        g = ds[h % len(ds)] if ds else mac
    if not co(g):
        g = mac if co(mac) else next((t for t in CAC_THE if co(t)), mac)
    return g


def dat_muc(chu, doi):
    """Giá trị mới của trường Thể gốc `chu`: mục của các thể đích trong `doi` ({đích: gốc}; gốc None = bỏ mục, tức
    thể từ điển) được thay / thêm, chữ khác giữ nguyên thứ tự."""
    giu, da = [], set()
    for x in _RE_NGAN.split(_chu(chu).strip()):
        if not x:
            continue
        m = _RE_MUC.match(x)
        k = m.group(1).strip() if m else None
        if k not in doi:
            giu.append(x)
        elif k not in da:
            da.add(k)
            if doi[k]:
                giu.append(f"{k}:{doi[k]}")
    giu += [f"{k}:{g}" for k, g in doi.items() if g and k not in da]
    return " ".join(giu)


def ke_hoach_goc(col, cids, goc, truong=TRUONG_GOC):
    """[(note, giá trị mới)] các note cần đổi để thẻ `cids` hỏi từ thể `goc`: mỗi thẻ một mục theo thể đích của loại
    thẻ (THE_CUA_LOAI); note không có trường `truong`, thẻ loại lạ, thể đích trùng thể hỏi: bỏ qua."""
    if not cids:
        return []
    gia_tri = None if goc == GOC_MAC_DINH else goc
    ten_mau, doi_cua = {}, {}
    for nid, mid, ord_ in col.db.execute(
        f"select c.nid, n.mid, c.ord from cards c join notes n on n.id = c.nid where c.id in {ids2str(cids)}"
    ):
        if mid not in ten_mau:
            kieu = col.models.get(mid)
            ten_mau[mid] = (
                [m["name"] for m in kieu["tmpls"]] if kieu and truong in [f["name"] for f in kieu["flds"]] else []
            )
        ds = ten_mau[mid]
        dich = THE_CUA_LOAI.get(ds[ord_]) if ord_ < len(ds) else None
        if dich and dich != goc:
            doi_cua.setdefault(nid, {})[dich] = gia_tri
    kq = []
    for nid, doi in doi_cua.items():
        note = col.get_note(nid)
        moi = dat_muc(note[truong], doi)
        if moi != note[truong]:
            kq.append((note, moi))
    return kq


def ghi_goc(col, cids, goc, truong=TRUONG_GOC, ten=TEN_HOAN_TAC_GOC):
    """Ghi thể hỏi `goc` cho các thẻ `cids` vào trường Thể gốc (ke_hoach_goc), một bước hoàn tác `ten`; chạy trong
    CollectionOp. Không có gì đổi: OpChanges rỗng."""
    kh = ke_hoach_goc(col, cids, goc, truong)
    if not kh:
        return OpChanges()
    pos = col.add_custom_undo_entry(ten)
    for note, moi in kh:
        note[truong] = moi
    col.update_notes([note for note, _ in kh])
    return col.merge_undo_entries(pos)


def ham_goc(cids, goc):
    """khi_tao của tao_nhieu_bo_loc: ghi thể hỏi (ghi_goc) cho thẻ của bộ vừa Build, xong thì xếp thẻ (ham_xep)."""
    xep = ham_xep(cids)

    def chay():
        if mw.col is None:
            return
        CollectionOp(mw, lambda col: ghi_goc(col, cids, goc)).success(lambda _kq: xep()).run_in_background()

    return chay


def rai_tu(cids, nid_cua):
    """Xếp lại cids: mỗi động từ (note, nid_cua {cid: nid}) một thẻ, hết từ mới tới thẻ thứ hai của từ…; trong mỗi vòng
    giữ thứ tự cids. Lấy n thẻ đầu thì được nhiều từ nhất."""
    da, vong = Counter(), {}
    for cid in cids:
        vong[cid] = da[nid_cua[cid]]
        da[nid_cua[cid]] += 1
    return sorted(cids, key=vong.get)


class BangChiaThe(BangChon):
    """Bảng cấp × thể (BangChon, mỗi thể một cột): tên bộ theo thể hỏi + thể đích (tien_to, ten_cac_the), bộ trong
    deck chứa chia_deck, Build xong ghi thể hỏi rồi xếp thẻ đúng thứ tự đã chọn. goc() -> thể hỏi đang chọn; tron() ->
    đang chọn thẻ ngẫu nhiên: mỗi động từ một thẻ trước (rai_tu), thẻ trong bộ trộn mọi cấp."""

    def __init__(self, c, goc, tron, **kw):
        self.c, self.goc, self.tron = c, goc, tron
        self.nid_cua = {}  # cid -> nid của các thẻ có sẵn
        super().__init__(**kw)
        self.bang.horizontalHeaderItem(0).setText("Cấp")
        for j, t in enumerate(self.loai):
            o = self.bang.horizontalHeaderItem(3 + j)
            o.setToolTip(f"Số thẻ {TEN_THE.get(t, t)} ({loai_the(t)}) có trong cấp")

    def dat(self, cids):
        ds = {cid for x in cids.values() for cid in x}
        self.nid_cua = dict(mw.col.db.all(f"select id, nid from cards where id in {ids2str(ds)}")) if ds else {}
        super().dat(cids)

    def _kho(self, tag):
        ds = super()._kho(tag)
        return rai_tu(ds, self.nid_cua) if self.tron() else ds

    def _bo(self, chon, loai_cua, kj=()):
        # tên loại của bộ: các thể (ten_cac_the) thay cho tên ngắn nối + của BangChon
        return [(nc, phan, kj_bo, ten_cac_the([t for t in CAC_THE if t in ten.split("+")]) if "+" in ten else ten)
                for nc, phan, kj_bo, ten in super()._bo(chon, loai_cua, kj)]

    def _ten_loai_bo(self, phan, loai_cua):
        return ten_cac_the({loai_cua.get(cid) for _, ds in phan for cid in ds})

    def _tao(self):
        kq = self._lay_the()
        lay = [(tag, ds) for tag, ds in kq.lay if ds]
        if not lay:
            return
        self.luu()
        cha, goc = deck_chua(self.c), self.goc()
        moi_the = bool(self.tach and self.tach())  # mỗi thể một bộ: VB_<thể>; gộp: VB
        cac_bo = []
        for _nc, phan, _kj, loai in self._bo(lay, kq.loai_cua):
            cids = [cid for _, ds in phan for cid in ds]
            if self.tron():
                cids = rai_tu(xep_the(cids, TRON), self.nid_cua)
            ten = ten_bo_loc(f"{LOAI_VB}_{loai}" if moi_the else LOAI_VB)
            cac_bo.append((f"cid:{','.join(map(str, cids))}", f"{cha}::{ten}" if cha else ten, ham_goc(cids, goc)))
        tao_nhieu_bo_loc(self._kem_kj(cac_bo), parent=self.window(), viec=VIEC_CHIA)


class TabChiaThe(QWidget):
    def __init__(self, cau_hinh, luu_cau_hinh, parent=None):
        super().__init__(parent)
        c = self.c = cau_hinh
        self.luu_cau_hinh = luu_cau_hinh
        self.o_dk = QLineEdit(str(c.get("chia_dieu_kien", "(is:new or is:due)") or ""))
        self.o_dk.setPlaceholderText("Cú pháp tìm kiếm của Anki (để trống = mọi thẻ của cấp)")
        self.chon_dk = ChonDieuKien(self.o_dk, self.dem, DIEU_KIEN_SAN)  # chọn mẫu: điền rồi đếm luôn
        qconnect(self.o_dk.returnPressed, self.dem)

        self.chon_thu_tu = QComboBox()
        self.chon_thu_tu.addItems([ten for ten, _ in THU_TU])
        thu_tu = c.get("chia_thu_tu")
        if thu_tu not in _KHOA_THU_TU or goc_da_chon(c) == NGAU_NHIEN:
            thu_tu = TRON
        self.chon_thu_tu.setCurrentIndex(_KHOA_THU_TU.index(thu_tu))
        self.chon_thu_tu.setToolTip("Ngẫu nhiên: mỗi động từ một thẻ, hết từ mới lấy thẻ thứ hai của từ; thẻ trong bộ "
                                    "trộn mọi cấp. Hỏi từ thể Ngẫu nhiên thì luôn ngẫu nhiên.")
        qconnect(self.chon_thu_tu.activated, lambda _i: self.dem())

        self.o_tach = QCheckBox("Mỗi thể một bộ")
        self.o_tach.setToolTip("Tích: mỗi thể đang chọn một bộ thẻ lọc (VB_て, VB_た…); không tích: gộp một bộ (VB)")
        self.o_tach.setChecked(bool(c.get("chia_tach", False)))

        hang_dk = QHBoxLayout()
        hang_dk.addWidget(QLabel("Điều kiện:"))
        hang_dk.addWidget(self.chon_dk)
        hang_dk.addWidget(self.o_dk, 1)
        hang_dk.addWidget(_nut("Đếm lại", self.dem))

        # hàng thể hỏi: mặt trước hiện động từ ở thể này
        self.chon_goc = QComboBox()
        for t in CAC_THE:
            self.chon_goc.addItem(f"{t} — {TEN_THE[t]}", t)
        self.chon_goc.addItem("Ngẫu nhiên — đảo hết", NGAU_NHIEN)
        self.chon_goc.setCurrentIndex(max(0, self.chon_goc.findData(goc_da_chon(c))))
        self.chon_goc.setToolTip(
            "Mặt trước của thẻ hiện động từ ở thể này, hỏi thể đích. Thể khác thể từ điển: chỉ lấy động từ có dạng ở "
            "thể đó. Build xong ghi vào trường Thể gốc của note (mỗi thể đích một mục, bộ tạo sau ghi đè).\n"
            "Ngẫu nhiên: tự tích mọi thể đích, chọn thẻ ngẫu nhiên, gộp một bộ; mỗi thẻ hỏi từ một thể ngẫu nhiên "
            "(đổi mỗi ngày). Đổi lại thể khác thì trả các lựa chọn cũ.")
        qconnect(self.chon_goc.activated, self._doi_goc)
        self._truoc_ngau_nhien = None  # (thể đích, thứ tự, tách) trước khi chọn Ngẫu nhiên
        self.goi_y_goc = QLabel()
        hang_goc = QHBoxLayout()
        hang_goc.addWidget(QLabel("Hỏi từ thể:"))
        hang_goc.addWidget(self.chon_goc)
        hang_goc.addWidget(self.goi_y_goc)
        hang_goc.addStretch()

        # hàng ô tích các thể đích
        dang = set(the_da_chon(c))
        self.o_the = {}
        hang_the = QHBoxLayout()
        hang_the.addWidget(QLabel("Trả lời thể:"))
        for t in CAC_THE:
            o = QCheckBox(t)
            o.setToolTip(f"{TEN_THE[t]}: thẻ {loai_the(t)}")
            o.setChecked(t in dang)
            qconnect(o.toggled, self._doi_the)
            self.o_the[t] = o
            hang_the.addWidget(o)
        hang_the.addSpacing(10)
        hang_the.addWidget(_nut("Mọi thể", lambda: self._dat_the(CAC_THE)))
        hang_the.addWidget(_nut("Bỏ hết", lambda: self._dat_the([])))
        hang_the.addStretch()
        self._khoa_goc()

        hang_chon = QHBoxLayout()
        hang_chon.addWidget(QLabel("Chọn thẻ nào trước:"))
        hang_chon.addWidget(self.chon_thu_tu)
        hang_chon.addSpacing(20)
        hang_chon.addWidget(self.o_tach)
        hang_chon.addStretch()

        self.bang = BangChiaThe(
            c, self._goc, lambda: self._thu_tu() == TRON, so_luong=c.get("chia_so_luong"), dong=dong_mac_dinh(c),
            loai=list(CAC_THE), tim=self._tim, xep=self._xep, luu=self.luu, ten_bo=VIEC_CHIA,
            lay_het=c.get("chia_lay_het"), khoa_cot="chon_chia", tach=self._tach,
            dk_kanji=lambda: self.o_dk.text().strip(), kanji_chung=c,
        )
        self.bang.dat_loai(self._the())
        qconnect(self.o_tach.toggled, lambda _b: (self.bang._cap_nhat_tong(), self.luu()))

        bo_cuc = QVBoxLayout(self)
        bo_cuc.addLayout(hang_dk)
        bo_cuc.addLayout(hang_goc)
        bo_cuc.addLayout(hang_the)
        bo_cuc.addLayout(hang_chon)
        bo_cuc.addWidget(self.bang, 1)
        bo_cuc.addWidget(QLabel(
            f"<small>Thẻ của note {c.get('chia_kieu_note') or KIEU_NOTE}, mỗi thể một loại thẻ (V-辞, V-ます…). "
            f"Build xong ghi thể hỏi vào trường {TRUONG_GOC}. Nháy đúp một ô để mở trong Browser.</small>"))

    def _goc(self):
        """Thể hỏi đang chọn (một thể của CAC_THE hoặc NGAU_NHIEN)."""
        return self.chon_goc.currentData() or GOC_MAC_DINH

    def _thu_tu(self):
        """Khoá THU_TU của ô "Chọn thẻ nào trước"."""
        return _KHOA_THU_TU[self.chon_thu_tu.currentIndex()]

    def _khoa_goc(self):
        """Ô tích trùng thể hỏi: bỏ tích, khoá. Hỏi từ thể ngẫu nhiên: khoá ô "Chọn thẻ nào trước" (ở Ngẫu nhiên)."""
        goc = self._goc()
        self.chon_thu_tu.setEnabled(goc != NGAU_NHIEN)
        for t, o in self.o_the.items():
            o.blockSignals(True)
            if t == goc:
                o.setChecked(False)
            o.setEnabled(t != goc)
            o.setToolTip(f"{TEN_THE[t]}: thẻ {loai_the(t)}" + (" — đang là thể hỏi" if t == goc else ""))
            o.blockSignals(False)
        self.goi_y_goc.setText(
            "<small>(đảo hết: mỗi thẻ hỏi từ một thể ngẫu nhiên ra một thể đích, thứ tự ngẫu nhiên)</small>"
            if goc == NGAU_NHIEN else "<small>(mặt trước hiện động từ ở thể này)</small>")

    def _doi_goc(self, *_):
        goc, dat = self._goc(), None
        if goc == NGAU_NHIEN and self._truoc_ngau_nhien is None:
            # đảo hết: mọi thể đích, chọn thẻ ngẫu nhiên, gộp một bộ; nhớ lựa chọn cũ để trả lại
            self._truoc_ngau_nhien = (self._the(), self.chon_thu_tu.currentIndex(), self.o_tach.isChecked())
            dat = (list(CAC_THE), _KHOA_THU_TU.index(TRON), False)
        elif goc != NGAU_NHIEN and self._truoc_ngau_nhien is not None:
            dat, self._truoc_ngau_nhien = self._truoc_ngau_nhien, None
        self._khoa_goc()
        if dat:
            the, thu_tu, tach = dat
            self.chon_thu_tu.setCurrentIndex(thu_tu)
            self.o_tach.blockSignals(True)
            self.o_tach.setChecked(tach)
            self.o_tach.blockSignals(False)
            for t, o in self.o_the.items():
                o.blockSignals(True)
                o.setChecked(t in the and t != goc)
                o.blockSignals(False)
        self.bang.dat_loai(self._the())
        self.luu()
        if self.bang.cids:  # đã đếm: đếm lại (thể hỏi / thứ tự đổi câu tìm, cách chọn)
            self.dem()

    def _the(self):
        """Các thể đích đang tích, theo thứ tự CAC_THE, trừ thể hỏi."""
        goc = self._goc()
        return [t for t in CAC_THE if self.o_the[t].isChecked() and t != goc]

    def _dat_the(self, ds):
        goc = self._goc()
        for t, o in self.o_the.items():
            o.blockSignals(True)
            o.setChecked(t in ds and t != goc)
            o.blockSignals(False)
        self._doi_the()

    def _doi_the(self, *_):
        self.bang.dat_loai(self._the())
        self.luu()

    def _tach(self):
        ds = self._the()
        return [[t] for t in ds] if self.o_tach.isChecked() and len(ds) > 1 else None

    def _tim(self, tim_dong, the):
        return tim_the(self.c, tim_dong, the, self.o_dk.text().strip(), self._goc())

    def _xep(self, cids):
        return xep_the(cids, self._thu_tu())

    def luu_cot(self):
        self.bang.luu_cot()

    def dem(self):
        if mw.col is None:
            return
        if self.bang.dem():
            self.luu()

    def luu(self):
        self.c["chia_dieu_kien"] = self.o_dk.text().strip()
        self.c["chia_thu_tu"] = self._thu_tu()
        self.c["chia_so_luong"] = self.bang.so_luong()
        self.c["chia_lay_het"] = self.bang.lay_het_luu()
        self.c["chia_the"] = self._the()
        self.c["chia_goc"] = self._goc()
        self.c["chia_tach"] = self.o_tach.isChecked()
        self.luu_cau_hinh(self.c)
