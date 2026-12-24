"""Thẻ kanji kèm thẻ từ, cho 2 tab tạo bộ thẻ lọc: Tạo thẻ mới, Tìm tương ứng.

Mỗi note kanji là một chữ kanji duy nhất (loại thẻ kanji: LOAI_KANJI, JP_KJ = tag config tag_jp_kj). Thẻ kanji luôn là
một bộ thẻ lọc riêng, không chung bộ với loại từ nào: khi ô tách có phần JP_KJ (vd JP_VN | VN_JP + JP_LS | JP_KJ),
add-on lấy mọi chữ kanji (không trùng) trong các thẻ từ đã chọn (mọi loại: JP_VN, VN_JP, JP_LS; đọc ở trường
truong_tu, mặc định Japan), rồi thẻ kanji của các chữ đó thành bộ thẻ lọc riêng. Thẻ kanji lấy mọi trạng thái (mới
hay đã học), trừ thẻ suspend/bury.

Chữ của một note kanji: trường truong_kanji (chữ kanji đầu tiên trong đó), hoặc khi để trống / kiểu note không có
trường đó: trường đầu tiên chỉ chứa đúng một chữ kanji, không có thì chữ kanji đầu tiên của trường sắp xếp.

Điền thẻ kanji theo từ (config moi_dien_kj / tim_dien_kj, ô "✎ KJ" cạnh ô tách): bộ thẻ lọc có thẻ
kanji đã tạo (bấm Build) thì ghi vào note kanji, một bước hoàn tác:
- Expression = âm của chữ trong các từ đã chọn, đưa về âm gốc, nối ・ (随分 -> 随[ずい]; 先生 + 生まれる -> 生[せい・う]);
  âm chỉ có ở các từ "Đã học nhiều" (dưới): phần mở rộng sau "｜", cũng nối ・ (着[つ・ちゃく｜き]);
  cụm không tách được (熟字訓, 当て字) để nguyên sau "、 ": 今[こん]、 今日[きょう]; lỗi dữ liệu (30 分[さんじゅっぷん])
  tự ghép rồi báo. Chỉ hiện âm gặp trong các từ, không lấy âm từ điển: không có âm nào (chỉ có cụm để nguyên, hay không
  có furigana trong từ nào) thì chỉ chữ, không cách đọc: 叔、 叔父[おじ]、 叔母[おば]; 叔. Tách âm: Admin_GenZ/kanji/theo_tu.py
  (add-on Thẻ kanji phải đang bật);
- Note_ = Expression của các từ có chữ đó (câu: đoạn ngắn quanh chữ, theo_tu.ve_co_chu), mỗi từ một dòng, trong khối
  <div class="kj-tu">; sau đó khối thứ hai
  <div class="kj-tu kj-tu-nhieu"> = nhóm liên quan: các từ khác có chữ đó đã học trong cả bộ sưu tập (số từ: config
  kj_hoc_nhieu; cách chọn: kj_lien_quan, kj_phu_am, kj_uu_tien_he_thong, kj_uu_tien_co; ô "★" cạnh ô ✎ KJ; xem
  _lien_quan). Mẫu thẻ hiện hai khối thành
  hai nhóm ngăn bằng vạch kẻ. Chữ không có từ đang ôn (bộ JP_KJ dán danh sách / chọn trong Browser): không có khối đầu,
  nhóm liên quan vẫn có (thiếu từ đã học thì thêm từ chưa học), âm của nó là âm chính của Expression. Mỗi dòng
  có data-on = số lần ôn của từ (mẫu thẻ hiện số nhỏ ở góc ô); từ đọc theo cụm / bị biến âm: data-cum / data-bien
  (ô nền đỏ nhạt / cam, đứng đầu nhóm theo thứ tự đó, hai nhóm riêng); âm gốc của chữ trong từ: data-am (mẫu thẻ
  tô ô theo màu của âm; bấm âm trên Expression: chỉ hiện các từ đọc âm đó); note của từ: data-nid (mẫu thẻ bấm mở
  Browser; chỉ ôn thẻ kanji: tab Tìm + Tạo (Nghe) xuất note có thẻ JP_VN, tab Tìm tương ứng lấy thẻ từ, của
  các từ nhóm "Đang ôn" thay thẻ kanji: tu_dang_on, tu_cua_kanji).
- Audio_JP / Audio_VN (config kj_audio_jp / kj_audio_vn; ghi cùng Note_) = âm thanh tiếng Nhật / tiếng Việt của các từ
  đang ôn (khối đầu của Note_; chữ không có từ đang ôn: nhóm liên quan), lấy ở trường cùng tên của note từ, theo đúng thứ tự ô
  trên thẻ (theo_tu.o_tren_the: ô đặc biệt đứng đầu); ô gộp nhiều note: note đầu tiên có âm thanh; không lặp lại.
  Âm của mỗi ô bọc trong <span data-nid> như dòng Note_ (trình phát của mẫu thẻ: mỗi từ một đoạn màu theo ô). Giữa hai
  âm liền nhau: tiếng ngắt tieng_ngat.NGAT (1 giây: im lặng hoặc tiếng "tinh", config kj_tieng_ngat; <span
  class="kj-im">: trình phát phát nó nhưng không tính là một từ) để ngắt từng từ. Mẫu thẻ: JP-KJ_1 mặt trước phát Audio_JP, mặt sau Audio_VN;
  JP-KJ_2 ngược lại.
Trường được ghi thì làm trống rồi ghi mới: không giữ gì của nội dung cũ (âm cũ, chữ cũ trong Note_)."""

import html
import importlib
import inspect
import os
import random
import re
import struct
import unicodedata
from typing import NamedTuple

from anki.utils import ids2str
from aqt import mw
from aqt.operations import CollectionOp
from aqt.utils import tooltip

from .. import chung
from ..chung.truong import vi_tri as vi_tri_truong
from ..chung.truong import vi_tri_nguon
from .hop_thoai_chung import MAU_CANH, TEN_KJ_1, bo_kj_cung_cho, cac_loai, canh_bao, ten_bo_loc
from .loai import dk_he_thong, loai_cua_the, mid_tu
from .nhom_cau import KANJI, NhomCau, tu_don
from .tieng_ngat import NGAT, TEP_NGAT, dam_bao
from .tieng_ngat import khoa as tieng_ngat

# chữ Hán: CJK Unified Ideographs, mở rộng A, chữ tương thích, mở rộng B trở đi (không tính 々)
_RE_KANJI = re.compile("[㐀-䶿一-鿿豈-﫿\U00020000-\U0003134f]")
_RE_THE = re.compile(r"<[^>]*>")
_RE_AM_THANH = re.compile(r"\[sound:[^\]]+\]")
# Âm im lặng (file trong media, add-on tự ghi): tiếng ngắt của note bản trước (tieng_ngat.NGAT_CU), luôn im lặng.
# Giữa các âm Audio_JP / Audio_VN bây giờ: tiếng ngắt riêng (tieng_ngat.TEP_NGAT). Tên bắt đầu bằng "_": Check Media
# không coi là file thừa.
TEP_IM = "_kj_im.wav"
GIAY_IM = 1  # độ dài âm im lặng (giây)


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
HOC_NHIEU = 5  # mặc định kj_hoc_nhieu: số từ của nhóm liên quan trong Note_ mỗi thẻ kanji
LOP_NHIEU = "kj-tu-nhieu"  # lớp khối Note_ của nhóm liên quan (mẫu thẻ JP_KJ hiện thành nhóm riêng)
# cách chọn nhóm liên quan (config kj_lien_quan): (khoá, chữ ngắn trên nút ★, chữ trong menu của nút)
LIEN_QUAN = (
    ("on_nhieu", "ôn nhiều", "Ôn nhiều nhất"),
    ("ngau_nhien", "ngẫu nhiên", "Ngẫu nhiên: đổi mỗi lần điền"),
    ("xoay_vong", "xoay vòng", "Xoay vòng: các từ tiếp sau lần trước (theo số lần ôn)"),
    ("quen_nhieu", "quên nhiều", "Quên nhiều nhất: bấm Again nhiều nhất"),
)
# cờ của Anki (flag:1..7): tên trên nút ★ khi chưa đặt tên riêng trong Anki (Browser > Flag > Rename)
TEN_CO = ("đỏ", "cam", "xanh lá", "xanh dương", "hồng", "ngọc", "tím")
KIEU_VB = "Japanese_VB"  # mặc định chia_kieu_note (tab_chia_the.KIEU_NOTE): note chia thể, trường sắp xếp là động từ
NGAN = 10  # mặc định kj_note_ngan: câu dài hơn n chữ trong Note_ chỉ lấy đoạn ngắn có chữ, tối đa n chữ


def so_hoc_nhieu(c):
    """config kj_hoc_nhieu: số từ của nhóm liên quan thêm vào Note_ mỗi thẻ kanji, 0..50 (0 = tắt)."""
    try:
        return max(0, min(50, int(c.get("kj_hoc_nhieu", HOC_NHIEU))))
    except (TypeError, ValueError):
        return HOC_NHIEU


def cach_lien_quan(c):
    """config kj_lien_quan -> khoá hợp lệ của LIEN_QUAN (mặc định "on_nhieu")."""
    gt = c.get("kj_lien_quan")
    return gt if gt in [x[0] for x in LIEN_QUAN] else LIEN_QUAN[0][0]


def co_uu_tien(c):
    """config kj_uu_tien_co -> các cờ ưu tiên của nhóm liên quan (1..7, tăng dần, không trùng); [] = tắt."""
    gt = c.get("kj_uu_tien_co") or []
    ra = set()
    for x in gt if isinstance(gt, (list, tuple)) else [gt]:
        try:
            x = int(x)
        except (TypeError, ValueError):
            continue
        if 1 <= x <= 7:
            ra.add(x)
    return sorted(ra)


def uu_tien_he_thong(c):
    """config kj_uu_tien_he_thong (mặc định bật): nhóm liên quan ưu tiên từ trong hệ thống (note từ có VN_JP / JP_LS,
    vd = 1; loai.dk_he_thong)."""
    return bool(c.get("kj_uu_tien_he_thong", True))


# khoá ★ / ◇ (số gợi ý, cách chọn): tab có bộ riêng (tab Câu: tiền tố "cau_", vd cau_vn_lq_so) đọc ở <tiền tố><khoá>
KHOA_GOI_Y = ("kj_hoc_nhieu", "kj_lien_quan", "kj_phu_am", "kj_uu_tien_he_thong", "kj_uu_tien_co", "vn_lq_so")


def cau_hinh_tab(c, tien_to=""):
    """Config như một tab có ★ / ◇ riêng thấy (tien_to, vd "cau_"): bản sao của `c`, các khoá KHOA_GOI_Y lấy ở
    <tien_to><khoá>, chưa có thì mặc định (không theo tab khác). tien_to "": chính `c` (★ / ◇ chung của tab Tạo thẻ
    mới, tab Tìm)."""
    if not tien_to:
        return c
    v = dict(c)
    for k in KHOA_GOI_Y:
        v.pop(k, None)
        if tien_to + k in c:
            v[k] = c[tien_to + k]
    return v


def ten_co(i):
    """Tên cờ i (1..7): tên riêng đặt trong Anki (config flagLabels), không có thì TEN_CO."""
    try:
        rieng = (mw.col.get_config("flagLabels", {}) or {}).get(str(i)) if mw.col is not None else None
    except Exception:
        rieng = None
    return rieng or TEN_CO[i - 1]


def _chu_thuan(noi_dung):
    return unicodedata.normalize("NFC", html.unescape(_RE_THE.sub("", noi_dung or ""))).strip()


def chu_kanji(noi_dung):
    """Các chữ kanji trong nội dung một trường, theo thứ tự, không trùng."""
    return list(dict.fromkeys(_RE_KANJI.findall(_chu_thuan(noi_dung))))


def _vi_tri(mid, ten):
    """Vị trí trường `ten` (không phân biệt hoa thường) trong kiểu note `mid`; None nếu không có."""
    return vi_tri_truong(mw.col.models.get(mid), ten)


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
_RE_KHOI_LIEN_QUAN = re.compile(rf'<div class="kj-tu {LOP_NHIEU}"[^>]*>(.*?)</div\s*>', re.IGNORECASE | re.DOTALL)
_RE_DATA_NID = re.compile(r'\bdata-nid="([\d,]+)"')


def tu_dang_on_tho(c, nids_kj):
    """Như tu_dang_on nhưng chưa bỏ câu: mọi nid của khối "Đang ôn" (để biết Note_ cũ chỉ có câu)."""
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


def tu_dang_on(c, nids_kj):
    """{nid note kanji: [nid note từ của nhóm "Đang ôn" trong Note_ (kj_note)]}: data-nid các dòng khối
    <div class="kj-tu"> (✎ KJ ghi; không lấy khối "Đã học nhiều"), theo thứ tự, không trùng; [] nếu Note_ chưa điền
    hoặc là dạng cũ không có data-nid. Chỉ từ đơn (Note_ điền trước khi có luật này có thể còn câu: bỏ)."""
    kq = tu_dang_on_tho(c, nids_kj)
    tat_ca = list({n for ds in kq.values() for n in ds})
    don = set(tu_don(mw.col, c, tat_ca)) if tat_ca else set()
    return {k: [n for n in ds if n in don] for k, ds in kq.items()}


def tu_cua_kanji(c, nids_kj, cac_dich):
    """{nid note kanji: {loại: [cid thẻ từ]}}: các từ nhóm "Đang ôn" của note kanji (tu_dang_on), mỗi loại trong
    `cac_dich` (loại từ, vd JP_VN) lấy thẻ loại đó của note từ (cùng note = cùng câu, loai.py), giữ thứ tự, không trùng;
    note không có thẻ loại đó thì bỏ. Chỉ ôn thẻ kanji: tab Tìm + Tạo (Nghe), Tìm tương ứng lấy các thẻ này thay thẻ
    kanji (thẻ kanji không có trong các loại từ)."""
    tu = tu_dang_on(c, nids_kj)
    nids = list({n for ds in tu.values() for n in ds})
    the = {}  # (nid note từ, loại) -> cid
    if nids:
        loai = loai_cua_the(mw.col.db.list(f"select id from cards where nid in {ids2str(nids)}"), cac_dich, c)
        for cid, nid in mw.col.db.all(f"select id, nid from cards where id in {ids2str(loai)} order by ord, id"):
            the.setdefault((nid, loai[cid]), cid)
    return {k: {d: list(dict.fromkeys(the[(n, d)] for n in ds if (n, d) in the)) for d in cac_dich}
            for k, ds in tu.items()}


def kanji_cua_tu(tu, loai):
    """Đảo kết quả tu_cua_kanji: {cid thẻ từ của `loai`: [nid note kanji có từ đó]}."""
    kq = {}
    for k, theo in tu.items():
        for n in theo.get(loai, ()):
            kq.setdefault(n, []).append(k)
    return kq


class KanjiKem:
    """Tìm thẻ kanji của một loại (vd tag_jp_kj; xem LOAI_KANJI) của các chữ kanji trong các
    thẻ / note từ. Chỉ lấy từ đơn (tu_don: tag tag_cau_don, mặc định 漢字): chữ của bộ thẻ kanji, cách đọc, các từ
    trong Note_ (cả nhóm liên quan) đều từ từ đơn, câu (単文, 長文) không lấy. Đọc note một lần rồi nhớ; gọi lam_moi
    trước mỗi lần đếm / tìm để đọc lại."""

    def __init__(self, c, khoa_kj="tag_jp_kj"):
        # đọc kj_hoc_nhieu, kj_lien_quan, kj_phu_am, kj_uu_tien_he_thong, kj_uu_tien_co lúc dùng (nút "★" sửa thẳng vào
        # dict này)
        self.c = c
        self.kj = (c.get(khoa_kj) or "").strip()  # tag thẻ kanji, vd JP_KJ
        self.loai_tu = cac_loai(c)  # các loại từ (JP_VN, VN_JP, JP_LS): tag thẻ kanji phải khác tên các loại này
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
        # tên loại trong tên bộ thẻ lọc: JP-KJ_1 (bộ đôi JP-KJ_2 tự tạo sau khi Build, hop_thoai_chung.tao_bo_doi)
        self.ngan = TEN_KJ_1 if self.kj else ""  # loại trong tên bộ thẻ lọc (JP_1)
        self.lam_moi()

    def co(self):
        """Có loại thẻ kanji này không: config có tag thẻ kanji, khác tên các loại từ."""
        return bool(self.kj) and self.kj not in self.loai_tu

    def lam_moi(self):
        self._the = None  # {chữ: [cid thẻ kanji lấy được]}; None = chưa đọc
        self._co_note = set()  # các chữ có note kanji (kể cả khi mọi thẻ của nó bị suspend)
        self.khong_ro = 0  # số note kanji không nhận ra chữ
        self._chu_note = {}  # nid note kanji -> chữ
        self._chu_cua = {}  # nid note từ -> [chữ kanji]
        self._doc_cua = {}  # nid note từ -> (Expression, trường từ): điền thẻ kanji theo từ
        self._nid_cua = {}  # cid thẻ từ -> nid
        self._don = {}  # nid note -> là từ đơn không (tu_don)
        self._hoc = None  # {chữ: [nid note từ đã học]} trong cả bộ sưu tập; None = chưa đọc (xem _doc_hoc)
        self._on = {}  # nid note từ đã học -> số lần ôn
        self._quen = {}  # nid note từ đã học -> số lần bấm Again
        self._moi = None  # {chữ: [nid note từ chưa học lần nào]}; None = chưa đọc (xem _doc_moi)
        self._co = {}  # (các cờ) -> {nid note từ có thẻ mang một trong các cờ đó} (nids_co)
        self._he = None  # {nid note từ trong hệ thống} (nids_he_thong); None = chưa đọc

    def _doc_kanji(self):
        """Đọc mọi note kanji: chữ của từng note, rồi thẻ chính (JP-KJ_1, ord 0) không suspend/bury của chúng."""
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
                f"select id, nid from cards where nid in {ids2str(chu_note)} and ord = 0 and queue >= 0 order by nid"
            ):
                self._the.setdefault(chu_note[nid], []).append(cid)

    def _doc_tu(self, nids):
        """Đọc (và nhớ) các chữ kanji trong trường từ (truong_tu; kiểu note không có thì trường sắp xếp, chung.truong) và
        cách đọc (furigana của truong_doc_tu; kiểu note không có thì của trường từ, vd V-辞 của Japanese_VB: 会[あ]う)."""
        can = [n for n in nids if n not in self._chu_cua]
        if not can:
            return
        vi_tri = {}
        for nid, mid, flds, sfld in mw.col.db.all(
            f"select id, mid, flds, sfld from notes where id in {ids2str(can)}"
        ):
            if mid not in vi_tri:
                kieu = mw.col.models.get(mid)
                i = (vi_tri_nguon(kieu, self.truong_tu) or [None])[0]
                i_doc = vi_tri_truong(kieu, self.truong_doc_tu)
                vi_tri[mid] = (i, i if i_doc is None else i_doc)
            cac, (i, i_doc) = flds.split("\x1f"), vi_tri[mid]
            tu = cac[i] if i is not None and i < len(cac) else str(sfld)
            self._chu_cua[nid] = chu_kanji(tu)
            self._doc_cua[nid] = (cac[i_doc] if i_doc is not None and i_doc < len(cac) else "", tu)
        for n in can:  # note đã bị xoá
            self._chu_cua.setdefault(n, [])
            self._doc_cua.setdefault(n, ("", ""))

    def _kieu_note_tu(self):
        """Kiểu note của note từ: [mid] các kiểu note từ (loai.mid_tu: vd Japanese_JP-VN, Japanese_Sentence); [] nếu không có."""
        return mid_tu(self.c)

    def tu_don(self, nids):
        """Các note trong `nids` là từ đơn (nhom_cau.tu_don), theo thứ tự, không trùng; nhớ kết quả tới lam_moi."""
        nids = list(dict.fromkeys(nids))
        can = [n for n in nids if n not in self._don]
        if can:
            don = set(tu_don(mw.col, self.c, can))
            self._don.update((n, n in don) for n in can)
        return [n for n in nids if self._don[n]]

    def _doc_hoc(self):
        """Đọc các từ đã học trong cả bộ sưu tập (không chỉ bộ thẻ lọc): self._hoc {chữ kanji: [nid]}, self._on {nid:
        số lần ôn: mọi thẻ của note}, self._quen {nid: số lần bấm Again}. Note từ = mọi note từ đơn thuộc kiểu note từ
        (kể cả note ngoài hệ thống: chỉ có thẻ JP_VN), trừ note kanji. Chỉ lấy note đã ôn ít nhất một lần (lần bấm trả lời;
        đổi lịch tay không tính) và còn thẻ không bị suspend."""
        self._hoc, self._on, self._quen = {}, {}, {}
        if self._the is None:
            self._doc_kanji()
        mids = self._kieu_note_tu()
        if not mids:
            return
        on = {n: (so, quen) for n, so, quen in mw.col.db.all(
            "select c.nid, count(), sum(r.ease = 1) from revlog r join cards c on c.id = r.cid"
            f" join notes n on n.id = c.nid where n.mid in {ids2str(mids)} and r.ease > 0 group by c.nid"
        )}
        if not on:
            return
        tat = set(mw.col.db.list(  # mọi thẻ của note đều suspend
            f"select nid from cards where nid in {ids2str(on)} group by nid having sum(queue != -1) = 0"
        ))
        hoc = self.tu_don(n for n in on if n not in tat and n not in self._chu_note)
        self._doc_tu(hoc)
        for n in hoc:
            self._on[n], self._quen[n] = on[n]
            for ch in self._chu_cua.get(n, ()):
                self._hoc.setdefault(ch, []).append(n)

    def _doc_moi(self):
        """Đọc các từ chưa học lần nào (note từ như _doc_hoc, còn thẻ không bị suspend): self._moi {chữ kanji: [nid]},
        note tạo trước đứng trước. Chỉ đọc khi cần: nhóm liên quan của chữ không có từ đang ôn thiếu từ đã học."""
        if self._hoc is None:
            self._doc_hoc()
        self._moi = {}
        mids = self._kieu_note_tu()
        if not mids:
            return
        con = mw.col.db.list(
            f"select c.nid from cards c join notes n on n.id = c.nid where n.mid in {ids2str(mids)}"
            " group by c.nid having sum(c.queue != -1) > 0 order by c.nid"
        )
        moi = self.tu_don(n for n in con if n not in self._on and n not in self._chu_note)
        self._doc_tu(moi)
        for n in moi:
            for ch in self._chu_cua.get(n, ()):
                self._moi.setdefault(ch, []).append(n)

    def nids_co(self, cac_co):
        """nid các note từ (không phải note kanji) có thẻ không suspend mang một trong các cờ `cac_co` (1..7)."""
        khoa = tuple(sorted(cac_co))
        if khoa not in self._co:
            if self._the is None:
                self._doc_kanji()
            self._co[khoa] = {n for n in mw.col.db.list(
                f"select distinct nid from cards where queue != -1 and (flags & 7) in {ids2str(khoa)}"
            ) if n not in self._chu_note} if khoa else set()
        return self._co[khoa]

    def nids_he_thong(self):
        """nid các note từ trong hệ thống (VN_JP hoặc JP_LS có dữ liệu; loai.dk_he_thong)."""
        if self._he is None:
            self._he = set(mw.col.find_notes(dk_he_thong(self.c)))
        return self._he

    def nids_tu(self, cids):
        """nid các note từ của các thẻ từ `cids`, theo thứ tự, không trùng."""
        can = [c for c in cids if c not in self._nid_cua]
        if can:
            self._nid_cua.update(mw.col.db.all(f"select id, nid from cards where id in {ids2str(can)}"))
        return list(dict.fromkeys(self._nid_cua[c] for c in cids if c in self._nid_cua))

    def kem_note(self, nids):
        """Thẻ kanji kèm các note từ đơn trong `nids` (câu bỏ qua): (các chữ kanji trong các note đó, theo thứ tự,
        không trùng; [cid thẻ kanji của các chữ đó, trừ thẻ suspend/bury]; các chữ chưa có note kanji)."""
        nids = self.tu_don(nids)
        self._doc_tu(nids)
        return self.kem_chu(ch for n in nids for ch in self._chu_cua.get(n, ()))

    def kem_chu(self, cac_chu):
        """Thẻ kanji của các chữ `cac_chu`: (các chữ, theo thứ tự, không trùng; [cid thẻ kanji, trừ thẻ suspend/bury];
        các chữ chưa có note kanji)."""
        chu = list(dict.fromkeys(cac_chu))
        if self._the is None:
            self._doc_kanji()
        the = list(dict.fromkeys(c for ch in chu for c in self._the.get(ch, ())))
        return chu, the, [ch for ch in chu if ch not in self._co_note]

    def la_note_kanji(self, nid):
        """Chữ của note kanji `nid`; None nếu không phải note kanji của loại này."""
        if self._the is None:
            self._doc_kanji()
        return self._chu_note.get(nid)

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


def loc_dieu_kien(cids, dieu_kien):
    """Các thẻ trong `cids` thoả câu tìm `dieu_kien` (vd "(is:new or is:due)"), giữ thứ tự; "" = mọi thẻ. Câu tìm lỗi:
    SearchError."""
    if not dieu_kien or not cids:
        return list(cids)
    thoa = set(mw.col.find_cards(f"cid:{ids2str(cids)[1:-1]} ({dieu_kien})"))
    return [c for c in cids if c in thoa]


def kem(cac, ds, theo_the=True, dieu_kien=""):
    """Thẻ kanji kèm các thẻ (theo_the) / note từ `ds`: [(KanjiKem, các chữ kanji, [cid thẻ kanji], các chữ chưa có
    note kanji)], mỗi loại kanji trong `cac` (thứ tự LOAI_KANJI) có chữ kanji, bất kể loại từ của `ds`. Thẻ đã có ở
    loại trước thì bỏ (note mang hai tag kanji). dieu_kien (câu tìm của Anki, vd "(is:new or is:due)"): chỉ lấy thẻ
    kanji thoả; "" = mọi thẻ (trừ suspend/bury)."""
    kq, da_co = [], set()
    for k in cac:
        if not k.co():
            continue
        chu, the, thieu = k.kem_the(ds) if theo_the else k.kem_note(ds)
        the = loc_dieu_kien(the, dieu_kien)
        the = [c for c in the if c not in da_co]
        da_co.update(the)
        if chu:
            kq.append((k, chu, the, thieu))
    return kq


def tom_tat(kem_, khoa=""):
    """Phần về thẻ kanji trong dòng tổng (kem_ như kem()), vd " + <b>75 thẻ JP_KJ</b> (120 chữ kanji,
    chưa có thẻ: 45 JP_KJ)". khoa: phần "chưa có thẻ" là câu cảnh báo bấm được (hop_thoai_chung.canh_bao; các thẻ:
    the_chua_co)."""
    if not kem_:
        return ""
    the = "".join(f" + <b>{len(t)} thẻ {html.escape(k.kj)}</b>" for k, _, t, _ in kem_)
    so_chu = len({ch for _, chu, _, _ in kem_ for ch in chu})
    thieu = ", ".join(f"{len(th)} {html.escape(k.kj)}" for k, _, _, th in kem_ if th)
    chua = ""
    if thieu:
        chu = f"chưa có thẻ: {thieu}"
        chua = ", " + (canh_bao(chu, khoa) if khoa else f"<span style='color:{MAU_CANH}'>{chu}</span>")
    return f"{the} ({so_chu} chữ kanji{chua})"


def the_chua_co(kem_, cids):
    """Các thẻ từ trong `cids` có chữ kanji chưa có thẻ (kem_ = kem() theo chính các thẻ `cids`): câu cảnh báo
    "chưa có thẻ" của tom_tat."""
    kq = {}
    for k, _, _, thieu in kem_:
        if thieu:
            thieu = set(thieu)
            nid_cua = {c: k._nid_cua[c] for c in cids if c in k._nid_cua}
            k._doc_tu(list(set(nid_cua.values())))
            kq.update((c, None) for c, n in nid_cua.items() if thieu.intersection(k.chu_cua(n)))
    return list(kq)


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

# ô "✎ KJ" (config moi_dien_kj / tim_dien_kj): (khoá, nhãn, chú thích)
DIEN_KJ = (
    ("ca", "✎ KJ: Expression + Note_",
     "Bấm Build tạo bộ thẻ lọc có thẻ kanji xong thì ghi vào note kanji (một bước hoàn tác). Làm trống trường "
     "rồi ghi mới, không giữ gì của nội dung cũ:\n"
     "Chỉ lấy từ đơn (tag 漢字), câu không lấy.\n"
     "• Expression = âm của chữ trong các từ đơn đã chọn, đưa về âm gốc, nối ・: "
     "随分 → 随[ずい]; 先生 + 生まれる → 生[せい・う]; 一緒 → 一[いち]. Âm chỉ có ở các từ \"Đã học nhiều\": sau "
     "｜ (着[つ・ちゃく｜き]). Từ đọc cả cụm (今日[きょう], 二十日[はつか]…) "
     "để nguyên, sau âm riêng: "
     "今[こん]、 今日[きょう]; chỉ có cụm (叔父, 叔母) hay không có furigana trong từ nào: chỉ chữ, không cách đọc, "
     "không lấy âm từ điển (叔、 叔父[おじ]、 叔母[おば])\n"
     "• Note_ = Expression của các từ đơn có chữ đó, mỗi từ một dòng; từ dài chỉ lấy đoạn ngắn có chữ. Thêm nhóm liên "
     "quan: các từ đơn khác có chữ đó đã học từ trước tới giờ (số từ, cách chọn: nút ★ bên cạnh). Trên thẻ: bấm một dòng mở "
     "thẻ gốc, số nhỏ ở góc ô = số lần ôn, từ đọc theo cụm (nền đỏ nhạt) rồi từ biến âm (nền cam) đứng đầu nhóm\n"
     "• Audio_JP / Audio_VN = âm thanh tiếng Nhật / tiếng Việt của các từ đang ôn (chữ không có từ đang ôn: nhóm liên "
     "quan), "
     "đúng thứ tự ô trên thẻ: trái sang phải, trên xuống dưới, giữa các âm có tiếng ngắt 1 giây (im lặng hoặc tiếng "
     "tinh: Admin_GenZ › Ôn tập › Tiếng ngắt giữa các từ). JP-KJ_1: mặt trước phát Audio_JP, mặt sau Audio_VN; "
     "JP-KJ_2 ngược lại\n"
     "Giữ đến lần tạo bộ thẻ lọc sau. Huỷ hộp Build thì không ghi gì"),
    ("expr", "✎ KJ: chỉ Expression",
     "Chỉ ghi Expression của thẻ kanji (âm trong các từ đã chọn); Note_, Audio_JP, Audio_VN để nguyên"),
    ("note", "✎ KJ: chỉ Note_",
     "Chỉ ghi Note_ của thẻ kanji (Expression của các từ + nhóm liên quan) và Audio_JP / Audio_VN (âm thanh "
     "các từ đang ôn); Expression để nguyên"),
    ("khong", "✎ KJ: không điền", "Không đổi note kanji: chỉ kèm thẻ kanji vào bộ thẻ lọc"),
)
TEN_HOAN_TAC = "Điền thẻ kanji theo từ"


def kieu_dien(gia_tri):
    """Giá trị config của ô ✎ KJ -> khoá hợp lệ (mặc định "ca")."""
    return gia_tri if gia_tri in [x[0] for x in DIEN_KJ] else "ca"


def bo_kj_kem(c, cac_bo, dieu_kien="", parent=None):
    """Bộ JP_1 sau một lần tạo của tab không có ô kanji (Câu, Ngữ pháp, Chia thể): mọi tab dùng chung một cặp JP_1 /
    JP_2, tạo xong thì thẻ kanji của các từ trong các bộ vừa tạo vào cặp đó. cac_bo: [(câu tìm "cid:…", tên, …)] của
    tao_nhieu_bo_loc. Thẻ JP-KJ_1 (thoả dieu_kien, trừ suspend / bury) của các chữ kanji trong các từ có thẻ ở các bộ
    đó: từ đơn của kiểu note từ (KanjiKem.kem_the: câu không lấy) và động từ của kiểu note chia thể (chia_kieu_note,
    mặc định Japanese_VB); thẻ kiểu note khác (điểm ngữ pháp…) không lấy. [] khi không có thẻ nào; không thì
    [(câu tìm, tên, khi_tao)] để
    thêm vào cuối cac_bo: tên trong deck chứa kanji (nhom_cau KANJI); deck đó đã có cặp JP_1 / JP_2 thì gộp vào
    (mo_tao_bo_loc, gop_bo_kj), chưa có thì tạo cặp mới. khi_tao: ✎ KJ (kiểu moi_dien_kj của tab Tạo thẻ mới) theo các
    từ đó cho các thẻ kanji chưa nằm trong bộ JP_1 của deck chứa đó (thẻ đã có giữ Note_ của lần điền trước)."""
    cids = [int(x) for tim, *_ in cac_bo if str(tim).startswith("cid:") for x in str(tim)[4:].split(",") if x.isdigit()]
    vb = mw.col.models.by_name(c.get("chia_kieu_note") or KIEU_VB)
    mids = set(mid_tu(c)) | ({vb["id"]} if vb else set())
    if cids:
        tu = {cid for cid, mid in mw.col.db.all(
            f"select c.id, n.mid from cards c join notes n on n.id = c.nid where c.id in {ids2str(cids)}") if mid in mids}
        cids = [x for x in cids if x in tu]
    cac_k = [k for k in cac_kanji(c) if k.co()]
    the = list(dict.fromkeys(x for _, _, t, _ in kem(cac_k, cids, dieu_kien=dieu_kien) for x in t)) if cids else []
    if not the:
        return []
    ten = NhomCau(c).trong_nhom(KANJI, ten_bo_loc(TEN_KJ_1))
    cu1, _ = bo_kj_cung_cho(ten)
    da_co = set(mw.col.db.list(f"select id from cards where did in {ids2str(cu1)}")) if cu1 else set()
    moi = [x for x in the if x not in da_co]
    dien = ham_dien(cac_k, cids, moi, kieu_dien(c.get("moi_dien_kj")), parent) if moi else None
    return [(f"cid:{','.join(map(str, the))}", ten, dien)]


def addon_the_kanji(ten=""):
    """Module của phần Thẻ kanji (Admin_GenZ/kanji, ten "") hoặc module con kanji.<ten>, vd "theo_tu" (có dữ liệu
    KANJIDIC2), "them"; None nếu phần đó không nạp được."""
    try:
        return importlib.import_module(f"{__name__.split('.')[0]}.kanji" + (f".{ten}" if ten else ""))
    except Exception:
        return None


def theo_tu():
    """Module kanji.theo_tu của Admin_GenZ; None nếu phần Thẻ kanji không nạp được."""
    return addon_the_kanji("theo_tu")


def _nhom_tu(k, tt, ch, cat, nids):
    """Các note từ `nids` (có chữ `ch`) gộp theo từ: {khoá dòng (theo_tu.khoa_tu): [tổng số lần ôn, nid nhỏ nhất,
    [(lần ôn, nid, Expression hiện, có cắt)], tổng số lần bấm Again]}. Một từ = các note cùng chữ (vd hai câu cùng
    một từ): cộng số lần ôn (mỗi note: mọi thẻ JP_VN / VN_JP / JP_LS của nó). Câu: chỉ đoạn ngắn có chữ (cat =
    theo_tu.ve_co_chu; None = chép nguyên câu), như nhóm đang ôn."""
    nhom = {}
    for n in nids:
        goc = k._doc_cua[n][0] or k._doc_cua[n][1]
        e = cat(goc, ch, k.kj_note_ngan) if cat and k.kj_note_ngan else goc
        khoa = tt.khoa_tu(e)
        if not khoa:
            continue
        g = nhom.setdefault(khoa, [0, n, [], 0])
        g[0] += k._on.get(n, 0)
        g[1] = min(g[1], n)
        g[2].append((k._on.get(n, 0), n, e, e != goc))
        g[3] += k._quen.get(n, 0)
    return nhom


def _tu_da_hoc(k, tt, ch, cat):
    """Các từ có chữ `ch` đã học, trong cả bộ sưu tập (không chỉ bộ thẻ lọc), như _nhom_tu. Từ chưa học lần nào
    không có (KanjiKem._doc_hoc)."""
    if k._hoc is None:
        k._doc_hoc()
    return _nhom_tu(k, tt, ch, cat, k._hoc.get(ch, ()))


def _tu_chua_hoc(k, tt, ch, cat):
    """Các từ có chữ `ch` chưa học lần nào (KanjiKem._doc_moi), như _nhom_tu."""
    if k._moi is None:
        k._doc_moi()
    return _nhom_tu(k, tt, ch, cat, k._moi.get(ch, ()))


def _dau(tang, uu_tien=(), he=()):
    """Dấu ưu tiên của các từ trong các tầng ứng viên (như _lien_quan): {khoá từ: (tầng đầu tiên có từ, có cờ, trong
    hệ thống)}, xét mọi note của từ ở mọi tầng (học hay chưa). Trong hệ thống: có note trong `he` (nid note từ có
    VN_JP / JP_LS, nids_he_thong). Có cờ: có note trong hệ thống mang cờ ưu tiên (`uu_tien`: nid note có thẻ mang cờ,
    nids_co; thẻ nào của note mang cờ cũng được), note ngoài hệ thống có cờ không tính; `he` trống (tắt ưu tiên hệ
    thống): có note mang cờ."""
    tang_cua, gop = {}, {}
    for t, nhom in enumerate(tang):
        for khoa, g in nhom.items():
            tang_cua.setdefault(khoa, t)
            gop.setdefault(khoa, []).extend(x[1] for x in g[2])
    dau = {}
    for khoa, nids in gop.items():
        trong = [n for n in nids if n in he]
        dau[khoa] = (tang_cua[khoa], any(n in uu_tien for n in (trong if he else nids)), bool(trong))
    return dau


def _hang(tang, uu_tien=(), he=()):
    """Hạng ưu tiên của các từ trong các tầng ứng viên (như _lien_quan): {khoá từ: hạng}; {} = không ưu tiên. Theo
    _dau: 0 = có cờ (trong hệ thống mang cờ); 1 = trong hệ thống; 2 = còn lại. Từ chỉ có ở tầng sau (t >= 1, vd chưa
    học, lấy thêm cho đủ) mà không có cờ: 1 + 2t nếu trong hệ thống, không thì 2 + 2t: vẫn sau mọi từ của tầng trước."""
    if not uu_tien and not he:
        return {}
    return {khoa: 0 if co else (1 if trong else 2) + 2 * t for khoa, (t, co, trong) in _dau(tang, uu_tien, he).items()}


def _lien_quan(tang, bo, so, cach="on_nhieu", am_cua=None, da_co=(), cu=(), uu_tien=(), he=()):
    """Nhóm liên quan trong Note_ thẻ kanji: tối đa `so` từ, trừ các từ có khoá trong `bo` (nhóm đang ôn). tang: các
    tầng ứng viên ({khoá: nhóm} như _nhom_tu), tầng trước hết rồi mới tới tầng sau (vd đã học, rồi chưa học); một từ có
    ở nhiều tầng (note đã học + note chưa học của cùng từ) chỉ lấy ở tầng trước. Trong mỗi tầng xếp theo cach
    (LIEN_QUAN): on_nhieu = ôn nhiều nhất; quen_nhieu = bấm Again nhiều nhất (rồi ôn nhiều); ngau_nhien = xáo trộn,
    đổi mỗi lần gọi; xoay_vong = như on_nhieu, bắt đầu ngay sau từ cuối cùng (theo thứ tự đó) của lần trước (`cu`: nid
    các note của nhóm liên quan cũ), hết thì quay lại đầu. Bằng nhau thì từ có trước (note tạo trước). Ưu tiên (điều
    kiện phụ: không thêm từ ngoài các tầng), theo hạng (_hang): VN_JP / JP_LS có cờ > VN_JP / JP_LS (note trong hệ
    thống) > còn lại (từ chỉ có ở tầng sau vẫn sau mọi từ tầng trước, trừ khi có cờ). uu_tien: nid các note có cờ ưu
    tiên (kj_uu_tien_co); he: nid các note trong hệ thống (kj_uu_tien_he_thong; trống: chỉ cờ: có cờ > còn lại). Lấy
    hết hạng trước rồi mới tới hạng sau; trong mỗi hạng theo thứ tự trên. am_cua(nhóm) -> các âm của chữ trong từ:
    có thì phủ âm trong mỗi hạng: mỗi âm chưa có (tính cả các âm `da_co` của nhóm đang ôn, của các từ đã lấy ở hạng
    trước) lấy một từ trước, rồi mới lấy thêm từ cùng hạng.
    Trả (Expression từng note, nid từng note: một từ nhiều note thì lặp lại, khoi_note gộp một dòng, note ôn nhiều nhất
    đứng đầu; số từ; số câu dài đã cắt)."""
    hang = _hang(tang, uu_tien, he)
    xep, thay = [], set(bo)
    for nhom in tang:
        ds = [(khoa, g) for khoa, g in nhom.items() if khoa not in thay]
        thay.update(nhom)
        ds.sort(key=(lambda p: (-p[1][3], -p[1][0], p[1][1])) if cach == "quen_nhieu" else (lambda p: (-p[1][0], p[1][1])))
        if cach == "ngau_nhien":
            random.shuffle(ds)
        elif cach == "xoay_vong":
            truoc = [i for i, (_, g) in enumerate(ds) if any(x[1] in cu for x in g[2])]
            if truoc:
                ds = ds[truoc[-1] + 1:] + ds[: truoc[-1] + 1]
        xep += ds
    xep.sort(key=lambda p: hang.get(p[0], 3))  # ổn định: trong mỗi hạng giữ thứ tự trên
    chon, phu = [], set(da_co)
    for h in dict.fromkeys(hang.get(khoa, 3) for khoa, _ in xep):
        ds = [g for khoa, g in xep if hang.get(khoa, 3) == h]
        if am_cua is not None:
            da = set()
            for g in ds:
                if len(chon) >= so:
                    break
                am = set(am_cua(g))
                if am - phu:
                    chon.append(g)
                    da.add(id(g))
                    phu |= am
            ds = [g for g in ds if id(g) not in da]
        for g in ds[: max(0, so - len(chon))]:
            chon.append(g)
            if am_cua is not None:
                phu |= set(am_cua(g))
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
    khong_am: list  # chữ không có âm riêng trong từ nào (chỉ có cụm, hay không furigana): Expression chỉ chữ
    nguyen: list  # cụm để nguyên (không tách được), vd ["今日[きょう]"]
    sua: list  # [(cụm gốc, cụm đã ghép)]: nghi lỗi dữ liệu, nên sửa note từ
    ghep: list  # [(cụm gốc, kết quả)]: okurigana đứng ngoài đã ghép, vd ("其[そ]の", "其[その]")
    cat: int = 0  # số câu chỉ lấy đoạn ngắn có chữ kanji (kj_note_ngan)
    so_nhieu: int = 0  # nhóm liên quan: tối đa mỗi chữ (kj_hoc_nhieu; 0 = tắt)
    nhieu: int = 0  # số từ thêm vào nhóm đó (mọi note kanji)
    nhieu_note: int = 0  # số note kanji có nhóm đó
    so_am: int = 0  # số note đổi Audio_JP / Audio_VN (âm thanh các từ đang ôn)
    rieng: int = 0  # số note kanji không có từ đang ôn: chỉ nhóm liên quan, âm thanh của nhóm đó
    chua_hoc: int = 0  # số từ chưa học lần nào thêm vào nhóm liên quan (chữ không có từ đang ôn, thiếu từ đã học)
    cach: str = "on_nhieu"  # cách chọn nhóm liên quan (LIEN_QUAN)
    phu_am: bool = False  # nhóm liên quan phủ mọi âm
    co: tuple = ()  # cờ ưu tiên của nhóm liên quan (kj_uu_tien_co)
    so_co: int = 0  # số từ có cờ đã lấy vào nhóm liên quan (mọi note kanji)
    he: bool = False  # nhóm liên quan ưu tiên từ trong hệ thống (kj_uu_tien_he_thong)
    so_he: int = 0  # số từ trong hệ thống đã lấy vào nhóm liên quan (mọi note kanji)


def ke_hoach(k, nids_tu, cids_kj, kieu="ca"):
    """Việc điền thẻ kanji theo từ (KeHoach) cho thẻ kanji `cids_kj` (loại k: KanjiKem) theo các note từ `nids_tu`
    (chỉ từ đơn; thứ tự = thứ tự âm / dòng Note_; thẻ kanji không có từ nào trong đó: nhóm đang ôn trống); None nếu không điền
    (kieu "khong", add-on Thẻ kanji tắt). Chỉ đọc."""
    tt = theo_tu()
    if tt is None or kieu not in ("ca", "expr", "note") or not cids_kj:
        return None
    if k._the is None:
        k._doc_kanji()
    nids_tu = k.tu_don(n for n in nids_tu if n not in k._chu_note)  # note kanji không phải từ; câu không lấy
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
    # âm chỉ có ở nhóm "Đã học nhiều" sau "｜": add-on Thẻ kanji bản cũ (không có mo_rong) thì nối chung ・
    co_mo_rong = "mo_rong" in inspect.signature(tt.expression_kanji).parameters
    # Note_: id note từ (mẫu thẻ bấm vào mở Browser), chữ của thẻ (dòng đọc theo cụm tô nền khác);
    # add-on Thẻ kanji bản cũ không nhận nids / chu
    tham_so = inspect.signature(tt.khoi_note).parameters
    co_nid, co_chu = "nids" in tham_so, "chu" in tham_so
    # nhóm liên quan, số lần ôn ở góc mỗi ô: add-on Thẻ kanji bản cũ (không có khoa_tu / lop / so_on) thì không có
    co_lien_quan = "lop" in tham_so and hasattr(tt, "khoa_tu")
    so_nhieu = so_hoc_nhieu(k.c) if co_lien_quan else 0
    cach, phu_am = cach_lien_quan(k.c), bool(k.c.get("kj_phu_am"))
    cac_co = co_uu_tien(k.c) if co_lien_quan else []
    uu_tien = k.nids_co(cac_co)  # note từ có cờ ưu tiên: trong các từ lọc được (như cũ), từ có cờ lấy trước
    he = uu_tien_he_thong(k.c) if co_lien_quan else False
    trong_he = k.nids_he_thong() if he else set()  # note trong hệ thống có cờ > trong hệ thống > có thẻ mang cờ
    so_co = so_he = 0
    co_on = "so_on" in tham_so
    nhieu = nhieu_note = so_am = rieng = chua_hoc = 0
    # âm thanh các từ đang ôn theo thứ tự ô trên thẻ: add-on Thẻ kanji bản cũ (không có o_tren_the) thì không ghi
    o_tren_the = getattr(tt, "o_tren_the", None) if co_chu else None
    ghi_am = bool(o_tren_the and kieu in ("ca", "note") and any(k.kj_audio))
    am_tu = {}  # nid note từ -> các thẻ âm thanh (_doc_am_thanh), đọc khi cần
    am_trong = {}  # (nid note từ, chữ) -> các âm của chữ trong từ (phủ âm)

    def am_cua_tu(n, ch):
        if (n, ch) not in am_trong:
            am_trong[(n, ch)] = tuple(tt.am_trong_tu(k._doc_cua[n][0]).am.get(ch, ()))
        return am_trong[(n, ch)]

    vi_tri = {}
    for nid, mid, flds in mw.col.db.all(f"select id, mid, flds from notes where id in {ids2str(nids_kj)}"):
        ch = k._chu_note.get(nid)
        if not ch:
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
        # nhóm 1 (đang ôn) = các từ của bộ thẻ lọc; nhóm 2 = nhóm liên quan (_lien_quan, khi so_nhieu > 0). Thẻ từ
        # không có Expression: chép trường từ (Japan); câu: chỉ đoạn ngắn có chữ ch. Không có từ đang ôn (bộ JP_KJ dán
        # danh sách): nhóm liên quan luôn có (★ tắt: HOC_NHIEU từ), thiếu từ đã học thì thêm từ chưa học
        nids1 = list(tu_cua.get(ch, ()))
        goc1 = [k._doc_cua[n][0] or k._doc_cua[n][1] for n in nids1]
        tu1 = [ve_co_chu(e, ch, k.kj_note_ngan) for e in goc1] if ve_co_chu and k.kj_note_ngan else goc1
        so = so_nhieu or (HOC_NHIEU if co_lien_quan and not nids1 else 0)
        da_hoc = _tu_da_hoc(k, tt, ch, ve_co_chu) if so or co_on else {}
        tang = [da_hoc]
        if so and not nids1 and len(da_hoc) < so:
            tang.append(_tu_chua_hoc(k, tt, ch, ve_co_chu))
        elif so and (uu_tien or trong_he):
            # cờ / note trong hệ thống ở note chưa học của một từ đã học (vd note khác của cùng từ chưa ôn): từ đó vẫn
            # tính. Tầng này chỉ có từ đã ở tầng đã học, _lien_quan bỏ trùng nên không thêm từ nào (chỉ để xếp hạng)
            co_moi = {khoa: g for khoa, g in _tu_chua_hoc(k, tt, ch, ve_co_chu).items()
                      if khoa in da_hoc and any(x[1] in uu_tien or x[1] in trong_he for x in g[2])}
            if co_moi:
                tang.append(co_moi)
        am_cua = (lambda g, ch=ch: am_cua_tu(g[2][0][1], ch)) if so and phu_am else None
        da_co = {a for n in nids1 for a in am_cua_tu(n, ch)} if am_cua else ()
        cu = ()
        if so and cach == "xoay_vong" and i_n is not None and i_n < len(cac):
            m = _RE_KHOI_LIEN_QUAN.search(cac[i_n])
            cu = {int(x) for g in _RE_DATA_NID.findall(m.group(1)) for x in g.split(",") if x} if m else ()
        tu2, nids2, so2, cat2 = (_lien_quan(tang, {tt.khoa_tu(e) for e in tu1}, so, cach, am_cua, da_co, cu, uu_tien,
                                            trong_he) if so else ([], [], 0, 0))
        if (uu_tien or trong_he) and so2:  # từ ưu tiên đã lấy: note nào của từ cũng tính (như _lien_quan)
            dau = _dau(tang, uu_tien, trong_he)
            lay = [dau[khoa] for khoa in {tt.khoa_tu(e) for e in tu2} if khoa in dau]
            so_co += sum(co for _, co, _ in lay)
            so_he += sum(trong for _, _, trong in lay)
        if not nids1:
            rieng += 1
            chua_hoc += sum(1 for khoa in dict.fromkeys(tt.khoa_tu(e) for e in tu2) if khoa not in da_hoc)
        if kieu in ("ca", "expr") and i_e is not None and i_e < len(cac):
            cac_am, mo_rong, cac_cum = [], [], []
            nhom1 = set(nids1)
            for n in nids1 + list(dict.fromkeys(nids2)):  # âm của cả hai nhóm: đang ôn trước, rồi nhóm liên quan
                kq = tt.am_trong_tu(k._doc_cua[n][0])
                # nhóm liên quan: phần mở rộng; không có từ đang ôn: âm chính
                vao = cac_am if n in nhom1 or not nhom1 or not co_mo_rong else mo_rong
                vao += [x for x in kq.am.get(ch, ()) if x not in cac_am and x not in vao]
                cac_cum += [x for x in kq.cum.get(ch, ()) if x not in cac_cum]
                nguyen += [x for x in kq.cum.get(ch, ()) if x not in nguyen]
                sua += [x for x in kq.sua if ch in x[1] and x not in sua]
                ghep += [x for x in kq.ghep if ch in x[1] and x not in ghep]
            # làm trống rồi ghi mới: không lấy gì từ Expression cũ, không lấy âm từ điển. Không có âm riêng nào
            # (chỉ có cụm để nguyên, hay không có furigana trong từ nào): chỉ chữ (đầu của cụm, hay cả Expression)
            e_moi = tt.expression_kanji(ch, cac_am, cac_cum, **({"mo_rong": mo_rong} if co_mo_rong else {})) or ch
            if not (cac_am or mo_rong) and ch not in khong_am:
                khong_am.append(ch)
            if e_moi != cac[i_e]:
                moi[ten_e] = e_moi
                expr.append((ch, cac[i_e], e_moi))
        if kieu in ("ca", "note") and i_n is not None and i_n < len(cac):
            cat += sum(a != b for a, b in zip(goc1, tu1))
            them = {**({"chu": ch} if co_chu else {}),
                    **({"so_on": {khoa: g[0] for khoa, g in da_hoc.items()}} if co_on else {})}
            # làm trống Note_ rồi ghi khối mới; khối thứ hai: nhóm liên quan, ngoài các từ đang ôn
            n_moi = tt.khoi_note(tu1, k.kj_note_dang, **({"nids": nids1} if co_nid else {}), **them)
            if so2:
                n_moi += tt.khoi_note(tu2, k.kj_note_dang, lop=LOP_NHIEU, **({"nids": nids2} if co_nid else {}), **them)
                nhieu, nhieu_note, cat = nhieu + so2, nhieu_note + 1, cat + cat2
            if n_moi != cac[i_n]:
                moi[ten_n] = n_moi
                so_note += 1
        if ghi_am and cac_am_thanh:
            # Audio_JP / Audio_VN: làm trống rồi ghi các thẻ âm thanh của các từ đang ôn (tu1, như khối đầu Note_; không
            # có từ đang ôn: nhóm liên quan), ô theo thứ tự trên thẻ; ô gộp nhiều note: note đầu tiên có âm thanh ở
            # trường đó; không lặp lại. Âm của mỗi ô bọc trong <span data-nid> (như dòng Note_): nút phát không mang
            # tên file, mẫu thẻ dựa vào đó tô nút theo màu ô (màu âm). Giữa hai âm liền nhau (trong ô và giữa các ô):
            # tiếng ngắt NGAT (tieng_ngat)
            cac_o = o_tren_the(tu1, nids1, ch) if nids1 else o_tren_the(tu2, nids2, ch)
            can = [n for o in cac_o for n in o.nids if n not in am_tu]
            am_tu.update(_doc_am_thanh(can, k.kj_audio))
            doi_am = False
            for i_a, ten_a, j in cac_am_thanh:  # j: chỉ số trong k.kj_audio (0 tiếng Nhật, 1 tiếng Việt)
                da, phan = set(), []
                for o in cac_o:
                    a = next((am_tu[n][j] for n in o.nids if n in am_tu and am_tu[n][j]), ())
                    a = [x for x in dict.fromkeys(a) if x not in da]
                    if a:
                        da.update(a)
                        phan.append(f'<span data-nid="{",".join(str(n) for n in o.nids)}">{NGAT.join(a)}</span>')
                if i_a < len(cac) and NGAT.join(phan) != cac[i_a]:
                    moi[ten_a] = NGAT.join(phan)
                    doi_am = True
            so_am += doi_am
        if moi:
            viec.append((nid, moi))
    return KeHoach(viec, expr, so_note, khong_am, nguyen, sua, ghep, cat, so_nhieu, nhieu, nhieu_note, so_am, rieng,
                   chua_hoc, cach, phu_am and bool(so_nhieu or rieng), tuple(cac_co) if so_nhieu or rieng else (),
                   so_co, he and bool(so_nhieu or rieng), so_he)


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
    if kh.so_nhieu or kh.rieng:
        cac_co = "+".join(map(ten_co, kh.co))
        uu = (["VN_JP / JP_LS trước" + (f" (cờ {cac_co}: trước nhất)" if cac_co else "")] if kh.he
              else [f"cờ {cac_co} trước"] * bool(cac_co))
        cach = ", ".join([next(n for khoa, n, _ in LIEN_QUAN if khoa == kh.cach), *uu] + ["phủ âm"] * kh.phu_am)
        so = [f"{kh.so_he} từ VN_JP / JP_LS"] * kh.he + [f"{kh.so_co} từ có cờ"] * bool(kh.co)
        co = f" ({', '.join(so)})" if so else ""
        dong.append(f"★ Nhóm liên quan ({cach}, tối đa {kh.so_nhieu or HOC_NHIEU} từ / chữ, ngoài các từ đang ôn): "
                    + (f"{kh.nhieu} từ ở {kh.nhieu_note} note kanji{co}" if kh.nhieu
                       else "không chữ nào có từ đã học khác"))
    if kh.rieng:
        dong.append(f"◇ {kh.rieng} chữ không có từ đang ôn: Note_ chỉ có nhóm liên quan, âm thanh của nhóm đó"
                    + (f"; thêm {kh.chua_hoc} từ chưa học (thiếu từ đã học)" if kh.chua_hoc else ""))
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
        dong.append(f"Không có âm riêng trong từ nào (chỉ có cụm, hay không có furigana): Expression chỉ chữ, "
                    f"không cách đọc ({len(kh.khong_am)}): {' '.join(kh.khong_am)}")
    return chu, dong


def _ghi(col, viec, tieng="im"):
    """Ghi `viec` [(nid, {trường: giá trị})], một bước hoàn tác TEN_HOAN_TAC. Có tiếng ngắt: ghi file của nó (tiếng
    `tieng`, tieng_ngat) và âm im lặng TEP_IM (ngắt bản trước) vào media nếu chưa có."""
    if any(TEP_NGAT in gt for _, moi in viec for gt in moi.values()):
        dam_bao_tep_im(col)
        dam_bao(col, tieng)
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
        viec, so_expr, so_note, so_am = [], 0, 0, 0
        for k in cac_k:
            k.lam_moi()
            kh = ke_hoach(k, k.nids_tu(tu) if theo_the else list(tu), cids_kj, kieu)
            if kh is None:
                tooltip("✎ KJ: phần Thẻ kanji (Admin_GenZ/kanji) không nạp được: không tách âm được.",
                        parent=chung.song(parent))
                return
            viec += kh.viec
            so_expr, so_note, so_am = so_expr + len(kh.expr), so_note + kh.so_note, so_am + kh.so_am
        if not viec:
            tooltip("✎ KJ: thẻ kanji đã đúng, không đổi gì.", parent=chung.song(parent))
            return
        bao = (f"✎ Thẻ kanji: Expression {so_expr} note, Note_ {so_note} note"
               + (f", âm thanh {so_am} note" if so_am else "") + ". Hoàn tác: Edit > Undo.")
        # ghi nền: hộp gọi (parent) có thể đóng trước khi xong, nên không làm cha của việc ghi
        tieng = tieng_ngat(cac_k[0].c)
        CollectionOp(mw, lambda col: _ghi(col, viec, tieng)).success(
            lambda _r: tooltip(bao, period=6000, parent=chung.song(parent))).run_in_background()

    return chay
