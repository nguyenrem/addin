"""Thẻ kanji kèm thẻ từ, cho 3 tab tạo bộ thẻ lọc: Tạo thẻ mới, Tìm tương ứng, Tìm theo điểm.

Mỗi note kanji là một chữ kanji duy nhất (loại thẻ kanji: LOAI_KANJI, JP_KJ = tag config tag_jp_kj). Thẻ kanji luôn là
một bộ thẻ lọc riêng, không chung bộ với loại từ nào: khi ô tách có phần JP_KJ (vd JP_VN | VN_JP + JP_LS | JP_KJ),
add-on lấy mọi chữ kanji (không trùng) trong các thẻ từ đã chọn (mọi loại: JP_VN, VN_JP, JP_LS; đọc ở trường
truong_tu, mặc định Japan), rồi thẻ kanji của các chữ đó thành bộ thẻ lọc riêng. Thẻ kanji lấy mọi trạng thái (mới
hay đã học), trừ thẻ suspend/bury.

Chữ của một note kanji: trường truong_kanji (chữ kanji đầu tiên trong đó), hoặc khi để trống / kiểu note không có
trường đó: trường đầu tiên chỉ chứa đúng một chữ kanji, không có thì chữ kanji đầu tiên của trường sắp xếp.

Điền thẻ kanji theo từ (config moi_dien_kj / tim_dien_kj / diem_dien_kj, ô "✎ KJ" cạnh ô tách): bộ thẻ lọc có thẻ
kanji đã tạo (bấm Build) thì ghi vào note kanji, một bước hoàn tác:
- Expression = âm của chữ trong các từ đã chọn, đưa về âm gốc, nối ・ (随分 -> 随[ずい]; 先生 + 生まれる -> 生[せい・う]);
  âm chỉ có ở các từ "Đã học nhiều" (dưới): phần mở rộng sau "｜", cũng nối ・ (着[つ・ちゃく｜き]);
  cụm không tách được (熟字訓, 当て字) để nguyên sau "、 ": 今[こん]、 今日[きょう]; chỉ có cụm để nguyên thì đầu là âm
  đứng một mình KANJIDIC2: 昨[さく]、 昨日[きのう]; lỗi dữ liệu (30 分[さんじゅっぷん]) tự ghép rồi báo. Chữ không có
  furigana trong từ nào: âm đứng một mình KANJIDIC2 (không có thì để trống). Tách âm: them_the_kanji/theo_tu.py
  (add-on Thẻ kanji phải đang bật);
- Note_ = Expression của các từ có chữ đó (câu: đoạn ngắn quanh chữ, theo_tu.ve_co_chu), mỗi từ một dòng, trong khối
  <div class="kj-tu">; sau đó khối thứ hai
  <div class="kj-tu kj-tu-nhieu"> = các từ có chữ đó đã học nhiều nhất trong cả bộ sưu tập (config kj_hoc_nhieu, ô
  "★ học nhiều" cạnh ô ✎ KJ; xem _hoc_nhieu). Mẫu thẻ hiện hai khối thành hai nhóm ngăn bằng vạch kẻ. Mỗi dòng
  có data-on = số lần ôn của từ (mẫu thẻ hiện số nhỏ ở góc ô); từ đọc theo cụm / bị biến âm: data-cum / data-bien
  (ô nền đỏ nhạt / cam, đứng đầu nhóm theo thứ tự đó, hai nhóm riêng); âm gốc của chữ trong từ: data-am (mẫu thẻ
  tô ô theo màu của âm; bấm âm trên Expression: chỉ hiện các từ đọc âm đó); note của từ: data-nid (mẫu thẻ bấm mở
  Browser; chỉ ôn thẻ kanji: tab Tìm + Tạo (Nghe) xuất note JP_VN, tab Tìm tương ứng / Tìm theo điểm lấy thẻ từ, của
  các từ nhóm "Đang ôn" thay thẻ kanji: tu_dang_on, tu_cua_kanji).
- Audio_JP / Audio_VN (config kj_audio_jp / kj_audio_vn; ghi cùng Note_) = âm thanh tiếng Nhật / tiếng Việt của các từ
  đang ôn (khối đầu của Note_, không lấy nhóm "Đã học nhiều"), lấy ở trường cùng tên của note từ, theo đúng thứ tự ô
  trên thẻ (theo_tu.o_tren_the: ô đặc biệt đứng đầu); ô gộp nhiều note: note đầu tiên có âm thanh; không lặp lại.
  Âm của mỗi ô bọc trong <span data-nid> như dòng Note_ (mẫu thẻ tô nút phát theo màu ô). Giữa hai âm liền nhau: âm
  im lặng TEP_IM (GIAY_IM giây, <span class="kj-im">; mẫu thẻ ẩn nút phát của nó) để Anki tự phát ngắt từng từ. Mẫu thẻ:
  mặt trước phát Audio_JP, mặt sau Audio_VN.
Trường được ghi thì làm trống rồi ghi mới: không giữ gì của nội dung cũ (âm cũ, chữ cũ trong Note_)."""

import html
import importlib
import inspect
import os
import re
import struct
import unicodedata
from typing import NamedTuple

from anki.utils import ids2str
from aqt import mw
from aqt.operations import CollectionOp
from aqt.utils import tooltip

from .core import tim_ghi_chu_doi
from .hop_thoai_chung import cac_loai, loai_cua_note, ten_loai

# chữ Hán: CJK Unified Ideographs, mở rộng A, chữ tương thích, mở rộng B trở đi (không tính 々)
_RE_KANJI = re.compile("[㐀-䶿一-鿿豈-﫿\U00020000-\U0003134f]")
_RE_THE = re.compile(r"<[^>]*>")
_RE_AM_THANH = re.compile(r"\[sound:[^\]]+\]")
# Âm im lặng (file trong media, add-on tự ghi): xen giữa các âm Audio_JP / Audio_VN của thẻ kanji; mẫu thẻ JP-KJ cũng có
# một thẻ âm này (ẩn) để dừng âm Anki đang phát khi khung xem trước phát âm (Anki bỏ cả hàng đang phát để phát nó).
# Tên bắt đầu bằng "_": Check Media không coi là file thừa.
TEP_IM = "_kj_im.wav"
GIAY_IM = 1  # độ dài âm im lặng (giây)
_IM = f'<span class="kj-im">[sound:{TEP_IM}]</span>'


def _wav_im(giay=GIAY_IM, tan_so=8000):
    """File WAV im lặng: PCM 16 bit, một kênh."""
    du = bytes(int(giay * tan_so) * 2)
    return (b"RIFF" + struct.pack("<I", 36 + len(du)) + b"WAVE"
            + b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, tan_so, tan_so * 2, 2, 16)
            + b"data" + struct.pack("<I", len(du)) + du)


def dam_bao_tep_im(col):
    """Ghi TEP_IM vào thư mục media nếu chưa có hay khác nội dung (đổi GIAY_IM). Ghi thẳng file: media.write_data gặp
    tên trùng mà khác nội dung thì đổi tên file; đồng bộ media nhận ra file đã đổi."""
    p, du = os.path.join(col.media.dir(), TEP_IM), _wav_im()
    try:
        with open(p, "rb") as f:
            if f.read() == du:
                return
    except OSError:  # chưa có
        pass
    with open(p, "wb") as f:
        f.write(du)
# khoá config tag của các loại thẻ kanji (mỗi loại một bộ thẻ lọc riêng)
LOAI_KANJI = ("tag_jp_kj",)
HOC_NHIEU = 5  # mặc định kj_hoc_nhieu: số từ đã học nhiều nhất thêm vào Note_ mỗi thẻ kanji
LOP_NHIEU = "kj-tu-nhieu"  # lớp khối Note_ của các từ đó (mẫu thẻ JP_KJ hiện thành nhóm "Đã học nhiều")
NGAN = 10  # mặc định kj_note_ngan: câu dài hơn n chữ trong Note_ chỉ lấy đoạn ngắn có chữ, tối đa n chữ


def so_hoc_nhieu(c):
    """config kj_hoc_nhieu: số từ đã học nhiều nhất thêm vào Note_ mỗi thẻ kanji, 0..50 (0 = tắt)."""
    try:
        return max(0, min(50, int(c.get("kj_hoc_nhieu", HOC_NHIEU))))
    except (TypeError, ValueError):
        return HOC_NHIEU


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


def _doc_am_thanh(nids, cac_ten):
    """{nid note từ: (các thẻ âm thanh của từng trường trong cac_ten, theo thứ tự)}; kiểu note không có trường đó: ()."""
    kq, vi_tri = {}, {}
    if not nids:
        return kq
    for nid, mid, flds in mw.col.db.all(f"select id, mid, flds from notes where id in {ids2str(nids)}"):
        if mid not in vi_tri:
            vi_tri[mid] = [_vi_tri(mid, t) for t in cac_ten]
        cac = flds.split("\x1f")
        kq[nid] = tuple(tuple(_RE_AM_THANH.findall(cac[i])) if i is not None and i < len(cac) else ()
                        for i in vi_tri[mid])
    return kq


# khối nhóm "Đang ôn" trong Note_ (lớp đúng "kj-tu"; khối "Đã học nhiều" là "kj-tu kj-tu-nhieu"); mỗi dòng data-nid
_RE_KHOI_DANG_ON = re.compile(r'<div class="kj-tu"[^>]*>(.*?)</div\s*>', re.IGNORECASE | re.DOTALL)
_RE_DATA_NID = re.compile(r'\bdata-nid="([\d,]+)"')


def tu_dang_on(c, nids_kj):
    """{nid note kanji: [nid note từ của nhóm "Đang ôn" trong Note_ (kj_note)]}: data-nid các dòng khối
    <div class="kj-tu"> (✎ KJ ghi; không lấy khối "Đã học nhiều"), theo thứ tự, không trùng; [] nếu Note_ chưa điền
    hoặc là dạng cũ không có data-nid."""
    ten, kq, vi_tri = c.get("kj_note") or "Note_", {}, {}
    if not nids_kj:
        return kq
    for nid, mid, flds in mw.col.db.all(f"select id, mid, flds from notes where id in {ids2str(nids_kj)}"):
        if mid not in vi_tri:
            vi_tri[mid] = _vi_tri(mid, ten)
        cac, i = flds.split("\x1f"), vi_tri[mid]
        m = _RE_KHOI_DANG_ON.search(cac[i]) if i is not None and i < len(cac) else None
        kq[nid] = list(dict.fromkeys(
            int(x) for g in _RE_DATA_NID.findall(m.group(1)) for x in g.split(",") if x)) if m else []
    return kq


def tu_cua_kanji(c, nids_kj, cac_dich, ghep=True):
    """{nid note kanji: {loại: [nid note từ]}}: các từ nhóm "Đang ôn" của note kanji (tu_dang_on) đổi sang từng loại
    trong `cac_dich` (tag loại từ, vd JP_VN), giữ thứ tự, không trùng: từ thuộc loại đó thì lấy luôn; ghep: từ loại
    khác thì lấy note ghép cặp của nó ở loại đó theo truong_ghep (core.tim_ghi_chu_doi, như tab Tìm tương ứng), không
    ghép được thì bỏ. Chỉ ôn thẻ kanji: tab Tìm + Tạo (Nghe), Tìm tương ứng, Tìm theo điểm lấy các từ này thay thẻ
    kanji (thẻ kanji không có trong các loại từ)."""
    tu = tu_dang_on(c, nids_kj)
    loai = loai_cua_note(list({n for ds in tu.values() for n in ds}), cac_loai(c))
    cap, kq = {}, {}  # cap: (loại từ, loại đích) -> {nid từ: [nid cặp]}
    for k, ds in tu.items():
        theo = kq[k] = {}
        for d in cac_dich:
            ra = []
            for n in ds:
                l = loai.get(n)
                if l == d:
                    ra.append(n)
                elif l and ghep:
                    if (l, d) not in cap:
                        nguon = "nid:" + ",".join(str(x) for x, y in loai.items() if y == l)
                        cap[(l, d)] = tim_ghi_chu_doi(mw.col, l, d, nguon, c["truong_ghep"]).cap
                    ra.extend(cap[(l, d)].get(n, ()))
            theo[d] = list(dict.fromkeys(ra))
    return kq


def kanji_cua_tu(tu, loai):
    """Đảo kết quả tu_cua_kanji: {nid note từ của `loai`: [nid note kanji có từ đó]}."""
    kq = {}
    for k, theo in tu.items():
        for n in theo.get(loai, ()):
            kq.setdefault(n, []).append(k)
    return kq


class KanjiKem:
    """Tìm thẻ kanji của một loại (vd tag_jp_kj; xem LOAI_KANJI) của các chữ kanji trong các
    thẻ / note từ. Đọc note một lần rồi nhớ; gọi lam_moi trước mỗi lần đếm / tìm để đọc lại."""

    def __init__(self, c, khoa_kj="tag_jp_kj"):
        self.c = c  # đọc kj_hoc_nhieu lúc dùng (ô "★ học nhiều" sửa thẳng vào dict này)
        self.kj = (c.get(khoa_kj) or "").strip()  # tag thẻ kanji, vd JP_KJ
        self.loai_tu = cac_loai(c)  # các loại từ (JP_VN, VN_JP, JP_LS): tag thẻ kanji phải khác các tag này
        self.truong_tu = c.get("truong_tu") or ""
        self.truong_kanji = c.get("truong_kanji") or ""
        # điền thẻ kanji theo từ: trường Expression của thẻ từ; Expression, Note_ của note kanji; dạng Note_
        self.truong_doc_tu = c.get("truong_doc_tu") or "Expression"
        self.kj_expression = c.get("kj_expression") or "Expression"
        self.kj_note = c.get("kj_note") or "Note_"
        self.kj_note_dang = "goc" if c.get("kj_note_dang") == "goc" else "ruby"
        # âm thanh tiếng Nhật / tiếng Việt các từ đang ôn: tên trường (cùng tên ở note từ và note kanji); "" = không ghi
        self.kj_audio = tuple((c.get(t, md) or "").strip() for t, md in (("kj_audio_jp", "Audio_JP"),
                                                                         ("kj_audio_vn", "Audio_VN")))
        # câu dài hơn n chữ trong Note_: chỉ lấy đoạn ngắn có chữ kanji, tối đa n chữ (0 = chép nguyên câu)
        try:
            self.kj_note_ngan = max(0, int(c.get("kj_note_ngan", NGAN)))
        except (TypeError, ValueError):
            self.kj_note_ngan = NGAN
        # tên ngắn trong tên bộ thẻ lọc, như ten_loai: JP_KJ -> KJ (JP đã là của JP_VN)
        moi = [*cac_loai(c), *((c.get(k) or "").strip() for k in LOAI_KANJI)]
        self.ngan = ten_loai([self.kj], list(dict.fromkeys(t for t in moi if t))) if self.kj else ""
        self.lam_moi()

    def co(self):
        """Có loại thẻ kanji này không: config có tag thẻ kanji, khác tag các loại từ."""
        return bool(self.kj) and self.kj not in self.loai_tu

    def lam_moi(self):
        self._the = None  # {chữ: [cid thẻ kanji lấy được]}; None = chưa đọc
        self._co_note = set()  # các chữ có note kanji (kể cả khi mọi thẻ của nó bị suspend)
        self.khong_ro = 0  # số note kanji không nhận ra chữ
        self._chu_note = {}  # nid note kanji -> chữ
        self._chu_cua = {}  # nid note từ -> [chữ kanji]
        self._doc_cua = {}  # nid note từ -> (Expression, trường từ): điền thẻ kanji theo từ
        self._nid_cua = {}  # cid thẻ từ -> nid
        self._hoc = None  # {chữ: [nid note từ đã học]} trong cả bộ sưu tập; None = chưa đọc (xem _doc_hoc)
        self._on = {}  # nid note từ đã học -> số lần ôn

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
        self._chu_note = chu_note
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
                vi_tri[mid] = (_vi_tri(mid, self.truong_tu), _vi_tri(mid, self.truong_doc_tu))
            cac, (i, i_doc) = flds.split("\x1f"), vi_tri[mid]
            tu = cac[i] if i is not None and i < len(cac) else str(sfld)
            self._chu_cua[nid] = chu_kanji(tu)
            self._doc_cua[nid] = (cac[i_doc] if i_doc is not None and i_doc < len(cac) else "", tu)
        for n in can:  # note đã bị xoá
            self._chu_cua.setdefault(n, [])
            self._doc_cua.setdefault(n, ("", ""))

    def _doc_hoc(self):
        """Đọc các từ đã học trong cả bộ sưu tập (không chỉ bộ thẻ lọc): self._hoc {chữ kanji: [nid]}, self._on {nid:
        số lần ôn}. Note từ = mọi note thuộc kiểu note của các note mang tag loại từ (JP_VN, VN_JP, JP_LS; kể cả note
        cùng kiểu mà thiếu tag), trừ note kanji. Chỉ lấy note đã ôn ít nhất một lần (lần bấm trả lời; đổi lịch tay
        không tính) và còn thẻ không bị suspend."""
        self._hoc, self._on = {}, {}
        if self._the is None:
            self._doc_kanji()
        tags = cac_loai(self.c)
        nids = mw.col.find_notes(" or ".join(f'"tag:{t}"' for t in tags)) if tags else []
        if not nids:
            return
        mids = mw.col.db.list(f"select distinct mid from notes where id in {ids2str(nids)}")
        on = dict(mw.col.db.all(
            "select c.nid, count() from revlog r join cards c on c.id = r.cid join notes n on n.id = c.nid"
            f" where n.mid in {ids2str(mids)} and r.ease > 0 group by c.nid"
        ))
        if not on:
            return
        tat = set(mw.col.db.list(  # mọi thẻ của note đều suspend
            f"select nid from cards where nid in {ids2str(on)} group by nid having sum(queue != -1) = 0"
        ))
        hoc = [n for n in on if n not in tat and n not in self._chu_note]
        self._doc_tu(hoc)
        for n in hoc:
            self._on[n] = on[n]
            for ch in self._chu_cua.get(n, ()):
                self._hoc.setdefault(ch, []).append(n)

    def nids_tu(self, cids):
        """nid các note từ của các thẻ từ `cids`, theo thứ tự, không trùng."""
        can = [c for c in cids if c not in self._nid_cua]
        if can:
            self._nid_cua.update(mw.col.db.all(f"select id, nid from cards where id in {ids2str(can)}"))
        return list(dict.fromkeys(self._nid_cua[c] for c in cids if c in self._nid_cua))

    def kem_note(self, nids):
        """Thẻ kanji kèm các note từ `nids`: (các chữ kanji trong các note đó, theo thứ tự, không trùng; [cid thẻ
        kanji của các chữ đó, trừ thẻ suspend/bury]; các chữ chưa có note kanji)."""
        self._doc_tu(nids)
        chu = list(dict.fromkeys(ch for n in nids for ch in self._chu_cua.get(n, ())))
        if self._the is None:
            self._doc_kanji()
        the = list(dict.fromkeys(c for ch in chu for c in self._the.get(ch, ())))
        return chu, the, [ch for ch in chu if ch not in self._co_note]

    def chu_cua(self, nid):
        """Các chữ kanji trong trường từ của note từ `nid`, theo thứ tự, không trùng."""
        self._doc_tu([nid])
        return self._chu_cua[nid]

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
    """Các loại thẻ kanji theo config, thứ tự LOAI_KANJI: [JP_KJ]."""
    return [KanjiKem(c, kj) for kj in LOAI_KANJI]


def kem(cac, ds, theo_the=True):
    """Thẻ kanji kèm các thẻ (theo_the) / note từ `ds`: [(KanjiKem, các chữ kanji, [cid thẻ kanji], các chữ chưa có
    note kanji)], mỗi loại kanji trong `cac` (thứ tự LOAI_KANJI) có chữ kanji, bất kể loại từ của `ds`. Thẻ đã có ở
    loại trước thì bỏ (note mang hai tag kanji)."""
    kq, da_co = [], set()
    for k in cac:
        if not k.co():
            continue
        chu, the, thieu = k.kem_the(ds) if theo_the else k.kem_note(ds)
        the = [c for c in the if c not in da_co]
        da_co.update(the)
        if chu:
            kq.append((k, chu, the, thieu))
    return kq


def tom_tat(kem_):
    """Phần về thẻ kanji trong dòng tổng (kem_ như kem()), vd " + <b>75 thẻ JP_KJ</b> (120 chữ kanji,
    chưa có thẻ: 45 JP_KJ)"."""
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


# ---------- điền thẻ kanji theo từ ----------

# ô "✎ KJ" (config moi_dien_kj / tim_dien_kj / diem_dien_kj): (khoá, nhãn, chú thích)
DIEN_KJ = (
    ("ca", "✎ KJ: Expression + Note_",
     "Bấm Build tạo bộ thẻ lọc có thẻ kanji xong thì ghi vào note kanji (một bước hoàn tác). Làm trống trường "
     "rồi ghi mới, không giữ gì của nội dung cũ:\n"
     "• Expression = âm của chữ trong các từ đã chọn, đưa về âm gốc, nối ・: "
     "随分 → 随[ずい]; 先生 + 生まれる → 生[せい・う]; 一緒 → 一[いち]. Âm chỉ có ở các từ \"Đã học nhiều\": sau "
     "｜ (着[つ・ちゃく｜き]). Từ đọc cả cụm (今日[きょう], 二十日[はつか]…) "
     "để nguyên, sau âm riêng: "
     "今[こん]、 今日[きょう]; chỉ có cụm (西瓜) hay không có furigana trong từ nào: âm đứng một mình KANJIDIC2 "
     "(西[にし]、 西瓜[すいか])\n"
     "• Note_ = Expression của các từ có chữ đó, mỗi từ một dòng; câu chỉ lấy đoạn ngắn có chữ. Thêm nhóm \"Đã học "
     "nhiều\": các từ có chữ đó học nhiều lần nhất từ trước tới giờ (số từ: ô ★ bên cạnh). Trên thẻ: bấm một dòng mở "
     "thẻ gốc, số nhỏ ở góc ô = số lần ôn, từ đọc theo cụm (nền đỏ nhạt) rồi từ biến âm (nền cam) đứng đầu nhóm\n"
     "• Audio_JP / Audio_VN = âm thanh tiếng Nhật / tiếng Việt của các từ đang ôn (không lấy nhóm \"Đã học nhiều\"), "
     f"đúng thứ tự ô trên thẻ: trái sang phải, trên xuống dưới, giữa các âm có khoảng im lặng {GIAY_IM} giây. Mặt trước phát "
     "Audio_JP, mặt sau Audio_VN\n"
     "Giữ đến lần tạo bộ thẻ lọc sau. Huỷ hộp Build thì không ghi gì"),
    ("expr", "✎ KJ: chỉ Expression",
     "Chỉ ghi Expression của thẻ kanji (âm trong các từ đã chọn); Note_, Audio_JP, Audio_VN để nguyên"),
    ("note", "✎ KJ: chỉ Note_",
     "Chỉ ghi Note_ của thẻ kanji (Expression của các từ + nhóm \"Đã học nhiều\") và Audio_JP / Audio_VN (âm thanh "
     "các từ đang ôn); Expression để nguyên"),
    ("khong", "✎ KJ: không điền", "Không đổi note kanji: chỉ kèm thẻ kanji vào bộ thẻ lọc"),
)
TEN_HOAN_TAC = "Điền thẻ kanji theo từ"


def kieu_dien(gia_tri):
    """Giá trị config của ô ✎ KJ -> khoá hợp lệ (mặc định "ca")."""
    return gia_tri if gia_tri in [x[0] for x in DIEN_KJ] else "ca"


def addon_the_kanji(ten=""):
    """Module của add-on Thẻ kanji: them_the_kanji (ten "") hoặc module con them_the_kanji.<ten>, vd "theo_tu" (có dữ
    liệu KANJIDIC2), "them"; None nếu add-on đó không có / đang tắt."""
    try:
        am = mw.addonManager
        if hasattr(am, "isEnabled") and not am.isEnabled("them_the_kanji"):
            return None
        return importlib.import_module("them_the_kanji" + (f".{ten}" if ten else ""))
    except Exception:
        return None


def theo_tu():
    """Module them_the_kanji.theo_tu; None nếu add-on Thẻ kanji không có / đang tắt."""
    return addon_the_kanji("theo_tu")


def _tu_da_hoc(k, tt, ch, cat):
    """Các từ có chữ `ch` đã học, trong cả bộ sưu tập (không chỉ bộ thẻ lọc): {khoá dòng (theo_tu.khoa_tu): [tổng số
    lần ôn, nid nhỏ nhất, [(lần ôn, nid, Expression hiện, có cắt)]]}. Một từ = các note cùng chữ (thẻ JP_VN, VN_JP, JP_LS
    của cùng một từ): cộng số lần ôn. Câu: chỉ đoạn ngắn có chữ (cat = theo_tu.ve_co_chu; None = chép nguyên câu), như
    nhóm đang ôn. Từ chưa học lần nào không có (KanjiKem._doc_hoc)."""
    if k._hoc is None:
        k._doc_hoc()
    nhom = {}
    for n in k._hoc.get(ch, ()):
        goc = k._doc_cua[n][0] or k._doc_cua[n][1]
        e = cat(goc, ch, k.kj_note_ngan) if cat and k.kj_note_ngan else goc
        khoa = tt.khoa_tu(e)
        if not khoa:
            continue
        g = nhom.setdefault(khoa, [0, n, []])
        g[0] += k._on[n]
        g[1] = min(g[1], n)
        g[2].append((k._on[n], n, e, e != goc))
    return nhom


def _hoc_nhieu(da_hoc, bo, so):
    """Nhóm "Đã học nhiều" trong Note_ thẻ kanji: tối đa `so` từ trong `da_hoc` (_tu_da_hoc) học nhiều lần nhất, trừ
    các từ có khoá trong `bo` (nhóm đang ôn); bằng nhau thì từ có trước (note tạo trước). Trả (Expression từng note,
    nid từng note: một từ nhiều note thì lặp lại, khoi_note gộp một dòng, note ôn nhiều nhất đứng đầu; số từ; số câu
    dài đã cắt)."""
    chon = sorted((g for khoa, g in da_hoc.items() if khoa not in bo), key=lambda g: (-g[0], g[1]))[:so]
    tu, nids, so_cat = [], [], 0
    for g in chon:
        cac = sorted(g[2], key=lambda x: (-x[0], x[1]))
        tu += [x[2] for x in cac]
        nids += [x[1] for x in cac]
        so_cat += cac[0][3]
    return tu, nids, len(chon), so_cat


class KeHoach(NamedTuple):
    viec: list  # [(nid note kanji, {tên trường: giá trị mới})], chỉ note có đổi
    expr: list  # [(chữ, Expression cũ, Expression mới)] các note đổi Expression
    so_note: int  # số note đổi Note_
    khong_am: list  # chữ không có furigana trong từ nào: Expression = âm đứng một mình KANJIDIC2
    nguyen: list  # cụm để nguyên (không tách được), vd ["今日[きょう]"]
    sua: list  # [(cụm gốc, cụm đã ghép)]: nghi lỗi dữ liệu, nên sửa note từ
    ghep: list  # [(cụm gốc, kết quả)]: okurigana đứng ngoài đã ghép, vd ("其[そ]の", "其[その]")
    cat: int = 0  # số câu chỉ lấy đoạn ngắn có chữ kanji (kj_note_ngan)
    so_nhieu: int = 0  # nhóm "Đã học nhiều": tối đa mỗi chữ (kj_hoc_nhieu; 0 = tắt)
    nhieu: int = 0  # số từ thêm vào nhóm đó (mọi note kanji)
    nhieu_note: int = 0  # số note kanji có nhóm đó
    so_am: int = 0  # số note đổi Audio_JP / Audio_VN (âm thanh các từ đang ôn)


def ke_hoach(k, nids_tu, cids_kj, kieu="ca"):
    """Việc điền thẻ kanji theo từ (KeHoach) cho thẻ kanji `cids_kj` (loại k: KanjiKem) theo các note từ `nids_tu`
    (thứ tự = thứ tự âm / dòng Note_); None nếu không điền (kieu "khong", add-on Thẻ kanji tắt). Chỉ đọc."""
    tt = theo_tu()
    if tt is None or kieu not in ("ca", "expr", "note") or not cids_kj:
        return None
    if k._the is None:
        k._doc_kanji()
    nids_tu = [n for n in nids_tu if n not in k._chu_note]  # note kanji không phải từ
    k._doc_tu(nids_tu)
    tu_cua = {}  # chữ -> [nid từ có chữ đó]
    for n in nids_tu:
        for ch in k._chu_cua.get(n, ()):
            tu_cua.setdefault(ch, []).append(n)
    nids_kj = list(dict.fromkeys(n for (n,) in mw.col.db.execute(
        f"select nid from cards where id in {ids2str(cids_kj)}")))
    viec, expr, khong_am, nguyen, sua, ghep = [], [], [], [], [], []
    so_note = cat = 0
    ve_co_chu = getattr(tt, "ve_co_chu", None)  # add-on Thẻ kanji bản cũ không có: chép nguyên câu
    am_rieng = getattr(tt, "am_dung_rieng", None)  # bản cũ không có: chữ không furigana để nguyên Expression
    # âm chỉ có ở nhóm "Đã học nhiều" sau "｜": add-on Thẻ kanji bản cũ (không có mo_rong) thì nối chung ・
    co_mo_rong = "mo_rong" in inspect.signature(tt.expression_kanji).parameters
    # Note_: id note từ (mẫu thẻ bấm vào mở Browser), chữ của thẻ (dòng đọc theo cụm tô nền khác);
    # add-on Thẻ kanji bản cũ không nhận nids / chu
    tham_so = inspect.signature(tt.khoi_note).parameters
    co_nid, co_chu = "nids" in tham_so, "chu" in tham_so
    # nhóm "Đã học nhiều", số lần ôn ở góc mỗi ô: add-on Thẻ kanji bản cũ (không có khoa_tu / lop / so_on) thì không có
    so_nhieu = so_hoc_nhieu(k.c) if "lop" in tham_so and hasattr(tt, "khoa_tu") else 0
    co_on = "so_on" in tham_so
    nhieu = nhieu_note = so_am = 0
    # âm thanh các từ đang ôn theo thứ tự ô trên thẻ: add-on Thẻ kanji bản cũ (không có o_tren_the) thì không ghi
    o_tren_the = getattr(tt, "o_tren_the", None) if co_chu else None
    am_tu = _doc_am_thanh(nids_tu, k.kj_audio) if o_tren_the and kieu in ("ca", "note") and any(k.kj_audio) else {}
    vi_tri = {}
    for nid, mid, flds in mw.col.db.all(f"select id, mid, flds from notes where id in {ids2str(nids_kj)}"):
        ch = k._chu_note.get(nid)
        if not ch or ch not in tu_cua:
            continue
        if mid not in vi_tri:
            kieu_note = mw.col.models.get(mid)
            ten = [f["name"] for f in kieu_note["flds"]] if kieu_note else []
            i_e, i_n = _vi_tri(mid, k.kj_expression), _vi_tri(mid, k.kj_note)
            i_am = [_vi_tri(mid, t) for t in k.kj_audio]
            vi_tri[mid] = ((i_e, ten[i_e] if i_e is not None else ""), (i_n, ten[i_n] if i_n is not None else ""),
                           [(i, ten[i], j) for j, i in enumerate(i_am) if i is not None])
        (i_e, ten_e), (i_n, ten_n), cac_am_thanh = vi_tri[mid]
        cac = flds.split("\x1f")
        moi = {}
        # nhóm 1 (đang ôn) = các từ của bộ thẻ lọc; nhóm 2 = các từ đã học nhiều nhất (_hoc_nhieu, khi so_nhieu > 0).
        # Thẻ từ không có Expression: chép trường từ (Japan); câu: chỉ đoạn ngắn có chữ ch
        nids1 = list(tu_cua[ch])
        goc1 = [k._doc_cua[n][0] or k._doc_cua[n][1] for n in nids1]
        tu1 = [ve_co_chu(e, ch, k.kj_note_ngan) for e in goc1] if ve_co_chu and k.kj_note_ngan else goc1
        da_hoc = _tu_da_hoc(k, tt, ch, ve_co_chu) if so_nhieu or co_on else {}
        tu2, nids2, so2, cat2 = (_hoc_nhieu(da_hoc, {tt.khoa_tu(e) for e in tu1}, so_nhieu) if so_nhieu
                                 else ([], [], 0, 0))
        if kieu in ("ca", "expr") and i_e is not None and i_e < len(cac):
            cac_am, mo_rong, cac_cum = [], [], []
            nhom1 = set(nids1)
            for n in nids1 + list(dict.fromkeys(nids2)):  # âm của cả hai nhóm: đang ôn trước, rồi đã học nhiều
                kq = tt.am_trong_tu(k._doc_cua[n][0])
                vao = cac_am if n in nhom1 or not co_mo_rong else mo_rong  # nhóm "Đã học nhiều": phần mở rộng
                vao += [x for x in kq.am.get(ch, ()) if x not in cac_am and x not in vao]
                cac_cum += [x for x in kq.cum.get(ch, ()) if x not in cac_cum]
                nguyen += [x for x in kq.cum.get(ch, ()) if x not in nguyen]
                sua += [x for x in kq.sua if ch in x[1] and x not in sua]
                ghep += [x for x in kq.ghep if ch in x[1] and x not in ghep]
            # làm trống rồi ghi mới: không lấy gì từ Expression cũ (cụm để nguyên mà không có âm riêng: đầu là âm
            # đứng một mình KANJIDIC2; không có furigana trong từ nào: cũng âm đó, không có thì để trống)
            e_moi = None
            if cac_am or mo_rong or cac_cum:
                e_moi = tt.expression_kanji(ch, cac_am, cac_cum, **({"mo_rong": mo_rong} if co_mo_rong else {}))
            elif am_rieng is not None:
                e_moi = am_rieng(ch)
                if ch not in khong_am:
                    khong_am.append(ch)
            if e_moi is not None and e_moi != cac[i_e]:
                moi[ten_e] = e_moi
                expr.append((ch, cac[i_e], e_moi))
        if kieu in ("ca", "note") and i_n is not None and i_n < len(cac):
            cat += sum(a != b for a, b in zip(goc1, tu1))
            them = {**({"chu": ch} if co_chu else {}),
                    **({"so_on": {khoa: g[0] for khoa, g in da_hoc.items()}} if co_on else {})}
            # làm trống Note_ rồi ghi khối mới; khối thứ hai: các từ có chữ đã học nhiều nhất, ngoài các từ đang ôn
            n_moi = tt.khoi_note(tu1, k.kj_note_dang, **({"nids": nids1} if co_nid else {}), **them)
            if so2:
                n_moi += tt.khoi_note(tu2, k.kj_note_dang, lop=LOP_NHIEU, **({"nids": nids2} if co_nid else {}), **them)
                nhieu, nhieu_note, cat = nhieu + so2, nhieu_note + 1, cat + cat2
            if n_moi != cac[i_n]:
                moi[ten_n] = n_moi
                so_note += 1
        if am_tu and cac_am_thanh:
            # Audio_JP / Audio_VN: làm trống rồi ghi các thẻ âm thanh của các từ đang ôn (tu1, như khối đầu Note_), ô
            # theo thứ tự trên thẻ; ô gộp nhiều note: note đầu tiên có âm thanh ở trường đó; không lặp lại. Âm của mỗi ô
            # bọc trong <span data-nid> (như dòng Note_): nút phát không mang tên file, mẫu thẻ dựa vào đó tô nút theo
            # màu ô (màu âm). Giữa hai âm liền nhau (trong ô và giữa các ô): âm im lặng _IM
            cac_o = o_tren_the(tu1, nids1, ch)
            doi_am = False
            for i_a, ten_a, j in cac_am_thanh:  # j: chỉ số trong k.kj_audio (0 tiếng Nhật, 1 tiếng Việt)
                da, phan = set(), []
                for o in cac_o:
                    a = next((am_tu[n][j] for n in o.nids if n in am_tu and am_tu[n][j]), ())
                    a = [x for x in dict.fromkeys(a) if x not in da]
                    if a:
                        da.update(a)
                        phan.append(f'<span data-nid="{",".join(str(n) for n in o.nids)}">{_IM.join(a)}</span>')
                if i_a < len(cac) and _IM.join(phan) != cac[i_a]:
                    moi[ten_a] = _IM.join(phan)
                    doi_am = True
            so_am += doi_am
        if moi:
            viec.append((nid, moi))
    return KeHoach(viec, expr, so_note, khong_am, nguyen, sua, ghep, cat, so_nhieu, nhieu, nhieu_note, so_am)


def xem_truoc(kh):
    """(chữ thêm vào dòng tổng, các dòng chú thích) của một KeHoach; ("", []) nếu None."""
    if kh is None:
        return "", []
    chu = f" · ✎ KJ: Expression <b>{len(kh.expr)}</b>, Note_ <b>{kh.so_note}</b>" + \
        (f", âm thanh <b>{kh.so_am}</b>" if kh.so_am else "")
    dong = []
    if kh.expr:
        dong.append(f"✎ Expression thẻ kanji sẽ đổi ({len(kh.expr)}):")
        dong += ["  ".join(f"{e_moi}" for _, _, e_moi in kh.expr[i: i + 12]) for i in range(0, len(kh.expr), 12)]
    if kh.so_note:
        dong.append(f"✎ Note_ sẽ đổi: {kh.so_note} note kanji (Expression của các từ có chữ đó)")
    if kh.so_am:
        dong.append(f"♪ Audio_JP / Audio_VN sẽ đổi: {kh.so_am} note kanji (âm thanh các từ đang ôn, theo thứ tự ô)")
    if kh.so_nhieu:
        dong.append(f"★ Nhóm \"Đã học nhiều\" (tối đa {kh.so_nhieu} từ / chữ, ngoài các từ đang ôn): "
                    + (f"{kh.nhieu} từ ở {kh.nhieu_note} note kanji" if kh.nhieu else "không chữ nào có từ đã học khác"))
    if kh.cat:
        dong.append(f"✂ Câu: chỉ lấy đoạn ngắn có chữ kanji (vế có chữ, rồi các cụm quanh chữ) ({kh.cat} câu)")
    if kh.nguyen:
        dong.append(f"Cụm để nguyên (熟字訓 / 当て字, không tách được theo âm KANJIDIC2) ({len(kh.nguyen)}):")
        dong += ["  ".join(kh.nguyen[i: i + 10]) for i in range(0, len(kh.nguyen), 10)]
    if kh.sua:
        dong.append(f"Nghi lỗi dữ liệu, đã tự ghép, nên sửa note từ ({len(kh.sua)}):")
        dong += [f"  {a} ⇒ {b}" for a, b in kh.sua]
    if kh.ghep:
        dong.append(f"Okurigana đứng ngoài, đã ghép ({len(kh.ghep)}): "
                    + "  ".join(f"{a} ⇒ {b}" for a, b in kh.ghep))
    if kh.khong_am:
        dong.append(f"Không có furigana trong từ nào: Expression = âm đứng một mình KANJIDIC2 ({len(kh.khong_am)}): "
                    f"{' '.join(kh.khong_am)}")
    return chu, dong


def _ghi(col, viec):
    if any(TEP_IM in gt for _, moi in viec for gt in moi.values()):
        dam_bao_tep_im(col)
    pos = col.add_custom_undo_entry(TEN_HOAN_TAC)
    notes = []
    for nid, moi in viec:
        try:
            note = col.get_note(nid)
        except Exception:  # note đã bị xoá
            continue
        doi = False
        for ten, gt in moi.items():
            if ten in note and note[ten] != gt:
                note[ten] = gt
                doi = True
        if doi:
            notes.append(note)
    if notes:
        col.update_notes(notes)
    return col.merge_undo_entries(pos)


def ham_dien(cac_k, tu, cids_kj, kieu, parent=None, theo_the=True):
    """Hàm gọi khi bộ thẻ lọc có thẻ kanji `cids_kj` đã tạo: đọc lại note (có thể đã đổi từ lúc xem trước), tính
    KeHoach theo các thẻ từ `tu` (theo_the: cid thẻ; không: nid note) rồi ghi, một bước hoàn tác TEN_HOAN_TAC; None
    nếu không điền."""
    if kieu not in ("ca", "expr", "note") or not cids_kj or not cac_k:
        return None

    def chay():
        if mw.col is None:
            return
        cha = parent if parent is not None and not _da_huy(parent) else mw
        viec, so_expr, so_note, so_am = [], 0, 0, 0
        for k in cac_k:
            k.lam_moi()
            kh = ke_hoach(k, k.nids_tu(tu) if theo_the else list(tu), cids_kj, kieu)
            if kh is None:
                tooltip("✎ KJ: cần add-on Thẻ kanji (them_the_kanji) đang bật để tách âm.", parent=cha)
                return
            viec += kh.viec
            so_expr, so_note, so_am = so_expr + len(kh.expr), so_note + kh.so_note, so_am + kh.so_am
        if not viec:
            tooltip("✎ KJ: thẻ kanji đã đúng, không đổi gì.", parent=cha)
            return
        bao = (f"✎ Thẻ kanji: Expression {so_expr} note, Note_ {so_note} note"
               + (f", âm thanh {so_am} note" if so_am else "") + ". Hoàn tác: Edit > Undo.")
        CollectionOp(cha, lambda col: _ghi(col, viec)).success(lambda _r: tooltip(bao, period=6000, parent=cha)
                                                              ).run_in_background()

    return chay


def _da_huy(w):
    try:
        from aqt import sip

        return sip.isdeleted(w)
    except Exception:
        return False
