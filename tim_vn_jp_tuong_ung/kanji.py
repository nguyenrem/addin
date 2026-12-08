"""Thẻ kanji đi kèm thẻ từ, cho 3 tab tạo bộ thẻ lọc: Tạo thẻ mới, Tìm tương ứng, Tìm theo điểm.

Mỗi note kanji là một chữ kanji duy nhất. Hai loại, mỗi loại đi cặp với một loại từ (CAP_KANJI): JP_KJ (tag config
tag_jp_kj) với JP_VN, VN_KJ (tag_vn_kj) với VN_JP. Khi bộ thẻ lọc có thẻ của loại từ đi cặp, add-on lấy mọi chữ
kanji (không trùng) trong các thẻ từ đã chọn (mọi loại: JP_VN, VN_JP, JP_LS; đọc ở trường truong_tu, mặc định
Japan), rồi thêm thẻ kanji của các chữ đó vào cùng bộ với loại từ đi cặp. Thẻ kanji lấy mọi trạng thái (mới hay
đã học), trừ thẻ suspend/bury.

Chữ của một note kanji: trường truong_kanji (chữ kanji đầu tiên trong đó), hoặc khi để trống / kiểu note không có
trường đó: trường đầu tiên chỉ chứa đúng một chữ kanji, không có thì chữ kanji đầu tiên của trường sắp xếp."""

import html
import re
import unicodedata

from anki.utils import ids2str
from aqt import mw
from aqt.qt import QCheckBox

from .hop_thoai_chung import cac_loai, ten_loai

# chữ Hán: CJK Unified Ideographs, mở rộng A, chữ tương thích, mở rộng B trở đi (không tính 々)
_RE_KANJI = re.compile("[㐀-䶿一-鿿豈-﫿\U00020000-\U0003134f]")
_RE_THE = re.compile(r"<[^>]*>")
# (khoá config tag thẻ kanji, khoá tag loại từ đi cặp, đuôi khoá config ô tích "Kèm …" của mỗi tab, vd moi_kanji)
CAP_KANJI = (("tag_jp_kj", "tag_jp_vn", "kanji"), ("tag_vn_kj", "tag_vn_jp", "kanji_vn"))


def _chu_thuan(noi_dung):
    return unicodedata.normalize("NFC", html.unescape(_RE_THE.sub("", noi_dung or ""))).strip()


def chu_kanji(noi_dung):
    """Các chữ kanji trong nội dung một trường, theo thứ tự, không trùng."""
    return list(dict.fromkeys(_RE_KANJI.findall(_chu_thuan(noi_dung))))


def _vi_tri(mid, ten):
    """Vị trí trường `ten` (không phân biệt hoa thường) trong kiểu note `mid`; None nếu không có."""
    kieu = mw.col.models.get(mid)
    if not kieu or not ten:
        return None
    ten = ten.casefold()
    return next((i for i, f in enumerate(kieu["flds"]) if f["name"].casefold() == ten), None)


class KanjiKem:
    """Tìm thẻ kanji của một loại (vd tag_jp_kj, đi cặp với tag_jp_vn; xem CAP_KANJI) của các chữ kanji trong các
    thẻ / note từ. Đọc note một lần rồi nhớ; gọi lam_moi trước mỗi lần đếm / tìm để đọc lại."""

    def __init__(self, c, khoa_kj="tag_jp_kj", khoa_tu="tag_jp_vn", khoa_o="kanji"):
        self.kj = (c.get(khoa_kj) or "").strip()  # tag thẻ kanji, vd JP_KJ
        self.tu = c.get(khoa_tu) or ""  # loại từ đi cặp: thẻ kanji vào cùng bộ với loại này, vd JP_VN
        self.khoa_o = khoa_o  # ô tích "Kèm …" của tab lưu ở config "<tab>_<khoa_o>", vd moi_kanji
        self.truong_tu = c.get("truong_tu") or ""
        self.truong_kanji = c.get("truong_kanji") or ""
        # tên ngắn trong tên bộ thẻ lọc, như ten_loai: JP_KJ -> KJ (JP đã là của JP_VN), VN_KJ -> VN_KJ
        moi = [*cac_loai(c), *((c.get(k) or "").strip() for k, _, _ in CAP_KANJI)]
        self.ngan = ten_loai([self.kj], list(dict.fromkeys(t for t in moi if t))) if self.kj else ""
        self.lam_moi()

    def co(self):
        """Có kèm thẻ kanji không: config có tag thẻ kanji và tag loại từ đi cặp."""
        return bool(self.kj and self.tu and self.kj != self.tu)

    def lam_moi(self):
        self._the = None  # {chữ: [cid thẻ kanji lấy được]}; None = chưa đọc
        self._co_note = set()  # các chữ có note kanji (kể cả khi mọi thẻ của nó bị suspend)
        self.khong_ro = 0  # số note kanji không nhận ra chữ
        self._chu_cua = {}  # nid note từ -> [chữ kanji]
        self._nid_cua = {}  # cid thẻ từ -> nid

    def _doc_kanji(self):
        """Đọc mọi note kanji: chữ của từng note, rồi các thẻ không suspend/bury của chúng."""
        self._the, self._co_note, self.khong_ro = {}, set(), 0
        if not self.co():
            return
        nids = mw.col.find_notes(f'"tag:{self.kj}"')
        if not nids:
            return
        chu_note, vi_tri = {}, {}
        for nid, mid, flds, sfld in mw.col.db.all(
            f"select id, mid, flds, sfld from notes where id in {ids2str(nids)}"
        ):
            if mid not in vi_tri:
                vi_tri[mid] = _vi_tri(mid, self.truong_kanji)
            cac, i = flds.split("\x1f"), vi_tri[mid]
            if i is not None:
                ds = chu_kanji(cac[i]) if i < len(cac) else []
                chu = ds[0] if ds else None
            else:  # tự dò: trường đầu tiên chỉ có đúng một chữ kanji, không thì chữ đầu của trường sắp xếp
                chu = next((t for t in map(_chu_thuan, cac) if _RE_KANJI.fullmatch(t)), None)
                chu = chu or next(iter(chu_kanji(str(sfld))), None)
            if chu:
                chu_note[nid] = chu
            else:
                self.khong_ro += 1
        self._co_note = set(chu_note.values())
        if chu_note:
            for cid, nid in mw.col.db.all(
                f"select id, nid from cards where nid in {ids2str(chu_note)} and queue >= 0 order by nid, ord"
            ):
                self._the.setdefault(chu_note[nid], []).append(cid)

    def _doc_tu(self, nids):
        """Đọc (và nhớ) các chữ kanji trong trường từ (truong_tu; kiểu note không có thì trường sắp xếp)."""
        can = [n for n in nids if n not in self._chu_cua]
        if not can:
            return
        vi_tri = {}
        for nid, mid, flds, sfld in mw.col.db.all(
            f"select id, mid, flds, sfld from notes where id in {ids2str(can)}"
        ):
            if mid not in vi_tri:
                vi_tri[mid] = _vi_tri(mid, self.truong_tu)
            cac, i = flds.split("\x1f"), vi_tri[mid]
            self._chu_cua[nid] = chu_kanji(cac[i] if i is not None and i < len(cac) else str(sfld))
        for n in can:  # note đã bị xoá
            self._chu_cua.setdefault(n, [])

    def kem_note(self, nids):
        """Thẻ kanji kèm các note từ `nids`: (các chữ kanji trong các note đó, theo thứ tự, không trùng; [cid thẻ
        kanji của các chữ đó, trừ thẻ suspend/bury]; các chữ chưa có note kanji)."""
        self._doc_tu(nids)
        chu = list(dict.fromkeys(ch for n in nids for ch in self._chu_cua.get(n, ())))
        if self._the is None:
            self._doc_kanji()
        the = list(dict.fromkeys(c for ch in chu for c in self._the.get(ch, ())))
        return chu, the, [ch for ch in chu if ch not in self._co_note]

    def kem_the(self, cids):
        """Như kem_note, cho các thẻ từ `cids`; thẻ kanji không lặp lại thẻ đã có trong `cids`."""
        can = [c for c in cids if c not in self._nid_cua]
        if can:
            self._nid_cua.update(mw.col.db.all(f"select id, nid from cards where id in {ids2str(can)}"))
        nids = list(dict.fromkeys(self._nid_cua[c] for c in cids if c in self._nid_cua))
        chu, the, thieu = self.kem_note(nids)
        co = set(cids)
        return chu, [c for c in the if c not in co], thieu


def cac_kanji(c):
    """Các loại thẻ kanji theo config, thứ tự CAP_KANJI: [JP_KJ, VN_KJ]."""
    return [KanjiKem(c, kj, tu, o) for kj, tu, o in CAP_KANJI]


def kem(cac, ds, loai_cua, theo_the=True):
    """Thẻ kanji kèm các thẻ (theo_the) / note từ `ds`: [(KanjiKem, các chữ kanji, [cid thẻ kanji], các chữ chưa có
    note kanji)], mỗi loại kanji trong `cac` (thứ tự CAP_KANJI) có thẻ / note của loại từ đi cặp (loai_cua: {id:
    loại}) và có chữ kanji. Thẻ đã có ở loại trước thì bỏ (note mang cả hai tag kanji)."""
    kq, da_co = [], set()
    for k in cac:
        if not any(loai_cua.get(i) == k.tu for i in ds):
            continue
        chu, the, thieu = k.kem_the(ds) if theo_the else k.kem_note(ds)
        the = [c for c in the if c not in da_co]
        da_co.update(the)
        if chu:
            kq.append((k, chu, the, thieu))
    return kq


def tom_tat(kem_):
    """Phần về thẻ kanji trong dòng tổng (kem_ như kem()), vd " + <b>75 thẻ JP_KJ</b> + <b>70 thẻ VN_KJ</b>
    (120 chữ kanji, chưa có thẻ: 45 JP_KJ, 50 VN_KJ)"."""
    if not kem_:
        return ""
    the = "".join(f" + <b>{len(t)} thẻ {html.escape(k.kj)}</b>" for k, _, t, _ in kem_)
    so_chu = len({ch for _, chu, _, _ in kem_ for ch in chu})
    thieu = ", ".join(f"{len(th)} {html.escape(k.kj)}" for k, _, _, th in kem_ if th)
    chua = f", <span style='color:red'>chưa có thẻ: {thieu}</span>" if thieu else ""
    return f"{the} ({so_chu} chữ kanji{chua})"


def goi_y(kem_):
    """Gợi ý (tooltip) của dòng tổng (kem_ như kem()): mọi chữ chưa có thẻ, không cắt bớt (các loại kanji thiếu
    đúng cùng các chữ thì chung một danh sách), số note kanji không nhận ra chữ."""
    nhom = {}  # các chữ thiếu -> các loại kanji thiếu đúng các chữ đó
    for k, _, _, thieu in kem_:
        if thieu:
            nhom.setdefault(tuple(thieu), []).append(k.kj)
    dong = []
    for thieu, cac_kj in nhom.items():
        dong.append(f"Chữ kanji chưa có thẻ {', '.join(cac_kj)} ({len(thieu)}):")
        dong += [" ".join(thieu[i : i + 40]) for i in range(0, len(thieu), 40)]
    dong += [
        f"{k.khong_ro} note {k.kj} không nhận ra chữ kanji: đặt truong_kanji trong config (tên trường chứa chữ kanji)."
        for k, *_ in kem_
        if k.khong_ro
    ]
    return "\n".join(dong)


def o_kem(kanji, bat, nguon="các thẻ đã chọn"):
    """Ô tích "Kèm JP_KJ" / "Kèm VN_KJ" (đặt cạnh nút tạo bộ thẻ lọc); ẩn khi config không có tag của loại đó."""
    o = QCheckBox(f"Kèm {kanji.kj}")
    o.setChecked(bool(bat))
    o.setToolTip(
        f"Thêm thẻ {kanji.kj} của mọi chữ kanji (không trùng) có trong {nguon} (trường {kanji.truong_tu or 'sắp xếp'}),"
        f" vào cùng bộ thẻ lọc với thẻ {kanji.tu}; chỉ khi có thẻ {kanji.tu}. Lấy mọi thẻ {kanji.kj}, mới hay đã"
        " học, trừ thẻ suspend/bury."
    )
    if not kanji.co():  # chỉ ẩn: show() khi chưa nằm trong cửa sổ nào sẽ mở nó thành cửa sổ riêng
        o.hide()
    return o
