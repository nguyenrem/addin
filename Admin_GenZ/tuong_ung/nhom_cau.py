"""Deck chứa của các bộ thẻ lọc add-on tạo trong deck_bo_loc, và nhóm câu của thẻ từ (JP_VN / VN_JP / JP_LS).

Thẻ từ chia 2 nhóm câu, mỗi nhóm một deck chứa (config nhom_cau_deck): "漢字_語彙" = từ đơn lẻ, câu đơn; "長文" = câu
ghép, câu dài (tag do phần phan_loai gắn: 漢字 / 単文 / 長文). Trong mỗi deck chứa, các bộ thẻ lọc vẫn chia như cũ theo
ô tách (vd JP | VN+LS). Thẻ kanji (tag_jp_kj) nằm trong deck chứa kanji_deck (mặc định "JP_KJ"); thẻ khác (không phải thẻ từ, không phải kanji) nằm thẳng trong
deck_bo_loc. Vd Daily_JP::復習::Filter::漢字_語彙::JP_Mới_08:30, …::長文::VN+LS_Mới_08:30, …::JP_KJ::JP-KJ_1_Mới_08:30
(và bộ đôi …::JP_KJ::JP-KJ_2_Mới_08:30, hop_thoai_chung.tao_bo_doi). Bộ thẻ kanji tạo từ danh sách dán / note chọn
trong Browser (dan_kanji) nằm riêng trong kanji_pick_deck (mặc định "JP_KJ-Pick", vd …::JP_KJ-Pick::JP-KJ_1_Mới_08:30);
Cập nhật nhóm câu để yên các bộ đó.

Nhóm câu của một note, xét lần lượt:
1. có tag câu ghép (tag_cau_ghep, mặc định 長文) -> ghép;
2. có tag từ / câu đơn (tag_cau_don, mặc định 漢字, 単文) -> đơn;
3. không có các tag đó: đoán theo chữ tiếng Nhật (doan_nhom) của trường truong_tu (mặc định Japan; kiểu note không có
   trường đó: trường sắp xếp).
Ba thẻ JP_VN, VN_JP, JP_LS của một câu là một note: chung tag, chung nhóm. Các note cùng chữ trong trường đó (vd hai
note cùng một từ) cũng chung một nhóm: gắn tag ở một note là đủ.

cap_nhat (menu Admin_GenZ > Ôn tập > "Cập nhật nhóm câu của bộ thẻ lọc…", nút trong hộp Xoá bộ thẻ lọc) đưa các bộ đã tạo về đúng
quy tắc hiện tại, không phải xoá rồi tạo lại: thẻ nằm sai nhóm (vd vừa gắn tag) sang bộ cùng họ ở deck chứa đúng; bộ
tên kiểu cũ đổi tên; bộ nằm sai deck chứa (deck chứa kiểu cũ DECK_CU, vd "1 Từ, câu đơn", "漢字,語彙"; bộ kanji ngoài
cùng) chuyển vào đúng deck chứa; deck chứa kiểu cũ đã trống thì xoá."""

import html
import re
import unicodedata
from collections import Counter, defaultdict
from typing import NamedTuple

from anki.decks import DeckId
from anki.utils import ids2str
from aqt import mw
from aqt.operations import CollectionOp
from aqt.utils import askUser, tooltip

from .. import chung

from .hop_thoai_chung import KJ_1, LOAI_KJ, cac_loai, deck_cha, doc_ten_bo_loc, gom_trong, ten_cac_gom, ten_chuan
from .loai import dk_tu

DON, GHEP, KANJI = "don", "ghep", "kanji"  # nhóm: đơn, ghép (thẻ từ), thẻ kanji; None = thẻ khác
TEN_NGAN = {DON: "đơn", GHEP: "ghép"}
DECK_MAC_DINH = ["漢字_語彙", "長文"]  # nhom_cau_deck mặc định
KANJI_MAC_DINH = "JP_KJ"  # kanji_deck mặc định
PICK_MAC_DINH = "JP_KJ-Pick"  # kanji_pick_deck mặc định
# nhom_cau_deck mặc định của các bản trước: config đã lưu còn giá trị đó thì dùng mặc định mới
MAC_DINH_CU = (["1 Từ, câu đơn", "2 Câu ghép"], ["漢字,語彙", "長文"])
# deck chứa nhóm câu của các bản trước: cap_nhat chuyển bộ sang deck chứa hiện tại, deck chứa trống thì xoá
DECK_CU = {"1 Từ, câu đơn": DON, "2 Câu ghép": GHEP, "漢字,語彙": DON}
CHU_GHEP = 20  # cau_ghep_chu mặc định
TAG_DON_MAC_DINH = ["漢字", "単文"]  # tag_cau_don mặc định
TAG_DON_CU = (["漢字", "語彙"],)  # tag_cau_don mặc định của các bản trước: config đã lưu còn giá trị đó thì dùng mặc định mới

_RE_RT = re.compile(r"<(rt|rp)\b[^>]*>.*?</\1\s*>", re.I | re.S)
_RE_DONG = re.compile(r"<br\s*/?>|</?(?:div|p|li)\b[^>]*>", re.I)
_RE_THE = re.compile(r"<[^>]*>")
_RE_DOC = re.compile(r"\[[^\]]*\]")  # cách đọc furigana kiểu Anki (漢字[かんじ]), [sound:…]
_KET_CAU = ".!?。\n"  # sau NFKC: ！？ thành !?, … thành ..., ． thành .
_PHAY = "、,"  # ， thành ,
_MO, _DONG = "「『(【", "」』)】"
# vế trước của câu ghép: kết thúc bằng trợ từ / dạng nối câu
_NOI = ("て", "で", "たら", "だら", "ば", "が", "けど", "けれど", "けれども", "ので", "のに", "から", "し", "ても", "でも",
        "ながら", "たり", "だり", "なら", "ず", "ずに")
_TRUOC_TO = "うくすつぬふむゆるぐずづぶぷいだ"  # と nối câu (曲がると, 忙しいと, だと) đứng sau các chữ này; こと thì không
# từ nối đầu câu (でも、だから、…): một mình không phải một vế
_TU_NOI = {"だから", "ですから", "それから", "でも", "だけど", "けど", "けれど", "けれども", "しかし", "それで", "そして",
           "それに", "なので", "では", "じゃあ", "じゃ", "ところが", "所が", "それでも", "すると", "そこで", "また", "さらに",
           "つまり", "例えば", "実は", "それなら", "だったら", "もし"}


def chu_nhat(noi_dung):
    """Chữ thuần của một trường: bỏ HTML (xuống dòng giữ là \\n), furigana <rt>, cách đọc [ ], [sound:…]; NFKC
    (？ -> ?, số rộng -> hẹp)."""
    s = _RE_RT.sub("", "" if noi_dung is None else str(noi_dung))  # sfld toàn chữ số: Anki lưu số nguyên
    s = html.unescape(_RE_THE.sub("", _RE_DONG.sub("\n", s)))
    return unicodedata.normalize("NFKC", _RE_DOC.sub("", s)).strip()


def _chu(s):
    """Chỉ chữ (chữ cái, kana, kanji, số): bỏ dấu câu, dấu cách, ký hiệu."""
    return "".join(ch for ch in s if unicodedata.category(ch)[0] in "LN")


def _cau_ve(chu):
    """[[vế, …] của từng câu]: câu ngăn bởi . ! ? 。 xuống dòng, vế ngăn bởi 、 ,; không ngăn trong ngoặc 「」『』()【】, ở
    dấu chấm / phẩy giữa hai chữ số (1.5, 7,600). Bỏ vế, câu không có chữ."""
    cau, ve, hien, sau = [], [], [], 0
    for i, ch in enumerate(chu):
        if ch in _MO:
            sau += 1
        elif ch in _DONG:
            sau = max(0, sau - 1)
        giua_so = 0 < i < len(chu) - 1 and chu[i - 1].isdigit() and chu[i + 1].isdigit()
        if sau or giua_so or ch not in _KET_CAU + _PHAY:
            hien.append(ch)
            continue
        ve.append("".join(hien))
        hien = []
        if ch in _KET_CAU:
            cau.append(ve)
            ve = []
    cau.append(ve + ["".join(hien)])
    return [c for c in ([v for v in c if _chu(v)] for c in cau) if c]


def _ve_noi(ve):
    """Vế kết thúc bằng trợ từ / dạng nối câu (vế trước của câu ghép), vd 新入生で, 見たので, 曲がると."""
    v = _chu(ve)
    if len(v) < 3 or v in _TU_NOI:
        return False
    if v.endswith("と"):
        return v[-2] in _TRUOC_TO
    return v.endswith(_NOI)


def doan_nhom(chu, nguong=CHU_GHEP):
    """Đoán nhóm của một từ / câu tiếng Nhật (chu_nhat) khi note không có tag nhóm. Ghép khi:
    - từ `nguong` chữ trở lên (mặc định 20; chữ = chữ cái, kana, kanji, số, không tính dấu câu, dấu cách);
    - hoặc từ 12 chữ, có 2 câu trở lên mỗi câu ≥ 4 chữ (câu ngăn bởi 。！？, xuống dòng; はい。 chỉ 2 chữ: không tính);
    - hoặc từ 15 chữ, có 、 sau một vế nối câu (≥ 3 chữ, kết thúc bằng て/で, たら, ば, が, けど, ので, から, のに, し,
      ても, ながら, たり, なら, ず, と sau động từ / tính từ; từ nối đầu câu như でも、だから、 không tính) mà phần sau
      còn ≥ 5 chữ, vd 私は新入生で、今日は入学手続きに来ました。
    Còn lại (từ, cụm từ, câu đơn) là đơn."""
    n = len(_chu(chu))
    if n >= nguong:
        return GHEP
    cau = _cau_ve(chu)
    if n >= 12 and sum(len(_chu("".join(c))) >= 4 for c in cau) >= 2:
        return GHEP
    if n >= 15:
        for c in cau:
            for i in range(len(c) - 1):
                if _ve_noi(c[i]) and len(_chu("".join(c[i + 1:]))) >= 5:
                    return GHEP
    return DON


def _ds_tag(gia_tri):
    """Config tag: list, hoặc chuỗi các tag cách nhau bởi dấu cách / phẩy."""
    if isinstance(gia_tri, str):
        gia_tri = re.split(r"[\s,]+", gia_tri)
    return [t.strip() for t in gia_tri or [] if isinstance(t, str) and t.strip()]


def _co_tag(tags, cac):
    """Một trong các tag `cac` (đã casefold) có trong `tags` (list tag của note); tag con (語彙::N4) cũng tính."""
    return any(t == c or t.startswith(c + "::") for t in tags for c in cac)


def _ten_chua(t):
    """Tên một deck chứa trong config: bỏ khoảng trắng, dấu : ở hai đầu; có "::" (deck lồng nhau) thì bỏ: ""."""
    t = str(t or "").strip().strip(":").strip()
    return "" if "::" in t else t


class NhomCau:
    """Config nhóm câu, deck chứa (đọc một lần). cua_note / cua_the / nhom_the đọc lại tag, chữ của note mỗi lần gọi
    (tag có thể vừa đổi). c: config của add-on; None = đọc config."""

    def __init__(self, c=None):
        c = c if c is not None else chung.cau_hinh("tuong_ung")
        deck = c.get("nhom_cau_deck", DECK_MAC_DINH)
        ten = [_ten_chua(t) for t in ([deck] if isinstance(deck, str) else deck or [])][:2]
        if ten in MAC_DINH_CU:  # mặc định của bản trước (config đã lưu): mặc định mới
            ten = list(DECK_MAC_DINH)
        self.bat = len(ten) == 2 and all(ten) and ten[0].casefold() != ten[1].casefold()
        self.ten = dict(zip((DON, GHEP), ten)) if self.bat else {}  # nhóm -> deck chứa
        kj_deck = _ten_chua(c.get("kanji_deck", KANJI_MAC_DINH))
        if kj_deck and kj_deck.casefold() not in {t.casefold() for t in self.ten.values()}:
            self.ten[KANJI] = kj_deck
        # deck chứa bộ thẻ kanji tạo từ danh sách / note chọn (trong_pick); không phải nhóm (không có trong self.ten):
        # cap_nhat không nhận các bộ trong đó. Trùng deck chứa khác: bỏ
        pick = _ten_chua(c.get("kanji_pick_deck", PICK_MAC_DINH))
        self.pick = "" if pick.casefold() in {t.casefold() for t in self.ten.values()} else pick
        self.c = c
        self.loai = cac_loai(c)
        self.kj = (c.get("tag_jp_kj") or "").strip()
        self.kj_ngan = KJ_1 if self.kj else ""  # tên loại của bộ thẻ kanji (bộ đôi: KJ_2)
        self.truong = (c.get("truong_tu") or "").strip()
        tag_don = c.get("tag_cau_don", TAG_DON_MAC_DINH)
        self.tag_don = _ds_tag(TAG_DON_MAC_DINH if tag_don in TAG_DON_CU else tag_don)
        self.tag_ghep = _ds_tag(c.get("tag_cau_ghep", ["長文"]))
        try:
            self.nguong = max(1, int(c.get("cau_ghep_chu") or CHU_GHEP))
        except (TypeError, ValueError):
            self.nguong = CHU_GHEP

    def cac_nhom(self):
        """Các nhóm của thẻ từ khi chia bộ, theo thứ tự tạo: đơn, ghép, rồi None (thẻ không phải thẻ từ)."""
        return [DON, GHEP, None] if self.bat else [None]

    def ten_deck(self, nhom):
        """Deck chứa của nhóm (DON / GHEP / KANJI, sau deck_bo_loc); "" = thẳng trong deck_bo_loc (None, nhóm câu
        đang tắt, kanji_deck trống)."""
        return self.ten.get(nhom, "")

    def trong_nhom(self, nhom, ten):
        """Tên bộ thẻ lọc (sau deck_bo_loc) đặt trong deck chứa của nhóm, vd "漢字_語彙::JP_Tìm_08:30"."""
        d = self.ten_deck(nhom)
        return f"{d}::{ten}" if d else ten

    def trong_pick(self, ten):
        """Tên bộ thẻ kanji tạo từ danh sách dán / note chọn trong Browser (sau deck_bo_loc): trong kanji_pick_deck, vd
        "JP_KJ-Pick::JP-KJ_1_Mới_08:30"; kanji_pick_deck trống: như bộ thẻ kanji khác (trong_nhom KANJI)."""
        return f"{self.pick}::{ten}" if self.pick else self.trong_nhom(KANJI, ten)

    def goi_y(self):
        """Một dòng giải thích cho chú thích các ô / nút tạo bộ thẻ lọc; "" khi tắt."""
        if not self.bat:
            return ""
        return (f"Thẻ từ chia tiếp 2 nhóm câu, mỗi nhóm một deck trong deck chứa bộ thẻ lọc: {self.ten[DON]} (từ, câu "
                f"đơn; tag {', '.join(self.tag_don) or '-'}) và {self.ten[GHEP]} (câu ghép, câu dài; tag "
                f"{', '.join(self.tag_ghep) or '-'}); không có tag thì đoán theo chữ. Gắn tag sau khi tạo: menu Admin_GenZ > Ôn tập > "
                "Cập nhật nhóm câu.")

    def _tim_tu(self):
        """Câu tìm các thẻ từ (loai.dk_tu), không có tag kanji."""
        if not self.loai:
            return ""
        return dk_tu(self.c) + (f' -"tag:{self.kj}"' if self.kj and self.kj not in self.loai else "")

    def cua_note(self, nids):
        """{nid: DON / GHEP} của các note từ trong `nids`; note khác (kanji, note ngoài hệ thống) không có trong kết quả.
        Chia nhóm tắt: {}."""
        tim = self._tim_tu()
        if not (self.bat and nids and tim):
            return {}
        tu = set(mw.col.find_notes(tim))
        can = [n for n in dict.fromkeys(nids) if n in tu]
        if not can:
            return {}
        ghep, don = [t.casefold() for t in self.tag_ghep], [t.casefold() for t in self.tag_don]
        vi_tri, khoa_cua = {}, {}
        co = defaultdict(lambda: [False, False, ""])  # khoá câu -> [có tag ghép, có tag đơn, chữ]
        for nid, mid, flds, sfld, tags in mw.col.db.all(
            f"select id, mid, flds, sfld, tags from notes where id in {ids2str(tu)}"
        ):
            if mid not in vi_tri:
                kieu = mw.col.models.get(mid)
                ten = [f["name"].casefold() for f in kieu["flds"]] if kieu else []
                vi_tri[mid] = ten.index(self.truong.casefold()) if self.truong.casefold() in ten else None
            truong = flds.split("\x1f")
            i = vi_tri[mid]
            chu = chu_nhat(truong[i] if i is not None and i < len(truong) else sfld)
            khoa = re.sub(r"\s+", "", chu) or f"#{nid}"  # trường trống: không gộp các note trống với nhau
            khoa_cua[nid] = khoa
            ds_tag = [t.casefold() for t in tags.split()]
            x = co[khoa]
            x[0] = x[0] or _co_tag(ds_tag, ghep)
            x[1] = x[1] or _co_tag(ds_tag, don)
            x[2] = x[2] or chu
        doan = {}
        kq = {}
        for nid in can:
            k = khoa_cua.get(nid)
            if k is None:
                continue
            co_ghep, co_don, chu = co[k]
            if co_ghep:
                kq[nid] = GHEP
            elif co_don:
                kq[nid] = DON
            else:
                if k not in doan:
                    doan[k] = doan_nhom(chu, self.nguong)
                kq[nid] = doan[k]
        return kq

    def cua_the(self, cids):
        """{cid: DON / GHEP} như cua_note, theo note của thẻ."""
        if not (self.bat and cids):
            return {}
        note_cua = dict(mw.col.db.all(f"select id, nid from cards where id in {ids2str(cids)}"))
        nhom = self.cua_note(set(note_cua.values()))
        return {cid: nhom[nid] for cid, nid in note_cua.items() if nid in nhom}

    def nhom_the(self, cids):
        """{cid: nhóm đúng} của mọi thẻ `cids`: thẻ từ DON / GHEP (cua_the; nhóm câu tắt: None), thẻ kanji KANJI
        (kanji_deck trống: None), thẻ khác None."""
        kq = dict.fromkeys(cids)
        if not cids:
            return kq
        kq.update(self.cua_the(list(cids)))
        if KANJI in self.ten and self.kj:
            kq.update(dict.fromkeys(mw.col.find_cards(f'"tag:{self.kj}" cid:{",".join(map(str, cids))}'), KANJI))
        return kq


# ---------- đưa các bộ đã tạo về đúng quy tắc hiện tại ----------


class _Bo(NamedTuple):
    """Một bộ thẻ lọc add-on đã tạo."""

    did: int
    ten: str  # tên đầy đủ
    nhom: object  # nhóm của deck chứa đang ở (DON / GHEP / KANJI); None = thẳng trong deck_bo_loc
    la: str  # tên lá theo quy tắc hiện tại (ten_chuan), vd "JP_Mới_08:30": khoá của họ bộ
    loai: str  # phần loại trong tên, vd "JP", "JP-KJ_1"


class _Viec(NamedTuple):
    """Việc của một họ bộ thẻ lọc: các bộ cùng tên lá (theo quy tắc hiện tại) ở các deck chứa khác nhau."""

    la: str
    doi_ten: list  # [(did, tên cũ, tên mới)]: tên kiểu cũ, nằm sai deck chứa
    dids: dict  # nhóm -> did của bộ giữ nhóm đó; nhóm có thẻ mà chưa có bộ: tạo bộ mới
    cu: dict  # nhóm -> set(cid) đang ở bộ giữ nhóm đó
    moi: dict  # nhóm -> [cid] sau khi chuyển
    chuyen: list  # [(cid, nhóm của bộ đang ở, nhóm đúng)]
    xoa: list  # [(did, tên)] bộ có thẻ mà thẻ chuyển hết đi


def _chua(nc):
    """{tên deck chứa (casefold): nhóm} của deck chứa hiện tại và deck chứa kiểu cũ (DECK_CU)."""
    chua = {t.casefold(): g for t, g in DECK_CU.items()}
    chua.update({t.casefold(): g for g, t in nc.ten.items()})
    return chua


def _cac_bo_loc(nc):
    """(tiền tố deck_bo_loc, [_Bo]) các bộ thẻ lọc add-on đã tạo: tên kiểu add-on đặt (mới hoặc cũ), nằm thẳng trong
    deck_bo_loc hoặc trong một deck chứa (hiện tại hoặc kiểu cũ), có thể qua một deck gom (hop_thoai_chung.deck_gom,
    vd "漢字_語彙::VN+LS::VN_Mới_08:30": tên lá kèm deck gom "VN+LS::VN_Mới_08:30", các nhóm câu cùng tên đó một họ).
    Bộ tên khác, bộ nằm sâu hơn: để yên."""
    cha = deck_cha()
    tien_to = f"{cha}::" if cha else ""
    chua, gom = _chua(nc), {t.casefold() for t in ten_cac_gom()}
    kq = []
    for d in mw.col.decks.all_names_and_ids(include_filtered=True):
        if not mw.col.decks.is_filtered(d.id):
            continue
        ten = d.name
        if tien_to:
            if ten[: len(tien_to)].casefold() != tien_to.casefold():
                continue
            ten = ten[len(tien_to):]
        phan = ten.split("::")
        cha_gom = phan[-2] if len(phan) > 1 and phan[-2].casefold() in gom else ""
        dau = phan[: -2 if cha_gom else -1]
        if len(dau) == 1 and dau[0].casefold() in chua:
            nhom = chua[dau[0].casefold()]
        elif not dau:
            nhom = None
        else:
            continue
        doc = doc_ten_bo_loc(phan[-1])
        if doc is not None:
            la = ten_chuan(phan[-1])
            kq.append(_Bo(d.id, d.name, nhom, f"{cha_gom}::{la}" if cha_gom else la, doc[0]))
    return tien_to, kq


def _chua_cu_trong(col, tien_to, nc, bo_di=()):
    """[(did, tên)] các deck chứa kiểu cũ (DECK_CU, trừ tên đang dùng làm deck chứa) trong deck_bo_loc không còn thẻ
    nào, không còn deck con nào ngoài các bộ `bo_di` (did sẽ đổi tên đi / xoá)."""
    cu = {t.casefold() for t in DECK_CU} - {t.casefold() for t in nc.ten.values()}
    ds = col.decks.all_names_and_ids(include_filtered=True)
    kq = []
    for d in ds:
        if d.name[: len(tien_to)].casefold() != tien_to.casefold() or d.name[len(tien_to):].casefold() not in cu:
            continue
        if col.decks.is_filtered(d.id):
            continue
        con = [x.id for x in ds if x.name.casefold().startswith(d.name.casefold() + "::")]
        if all(x in bo_di for x in con) and not col.decks.card_count(DeckId(d.id), include_subdecks=False):
            kq.append((d.id, d.name[len(tien_to):]))
    return kq


def _nha(nc, b):
    """Nhóm của chỗ bộ `b` đang nằm: nhóm của deck chứa; bộ ngoài cùng tên loại kanji (LOAI_KJ, vd KJ_Mới_08:30 của
    bản trước) thuộc nhóm kanji khi có deck chứa kanji."""
    if b.nhom is None and nc.kj and b.loai in LOAI_KJ and KANJI in nc.ten:
        return KANJI
    return b.nhom


def ke_hoach(nc):
    """(tiền tố deck_bo_loc, [_Viec] các họ bộ cần đổi, [(did, tên)] deck chứa kiểu cũ sẽ trống: xoá).
    Thẻ về nhóm đúng (nhom_the: thẻ từ theo tag rồi đoán theo chữ, thẻ kanji vào deck chứa kanji). Mỗi nhóm của một họ
    giữ một bộ: bộ nằm ở chỗ của nhóm đó (_nha); không có thì bộ mà mọi thẻ đều thuộc nhóm đó; vẫn không có thì tạo bộ
    mới. Bộ giữ nhóm đổi tên theo quy tắc hiện tại, vào deck chứa của nhóm; bộ có thẻ mà không giữ nhóm nào: thẻ chuyển
    hết đi, xoá bộ; bộ trống (đã học hết): đổi tên theo chỗ đang nằm, tên đó đã có bộ khác của họ thì xoá."""
    tien_to, ds = _cac_bo_loc(nc)
    if not ds:
        return tien_to, [], _chua_cu_trong(mw.col, tien_to, nc)
    the = mw.col.db.all(f"select id, did from cards where did in {ids2str([b.did for b in ds])} order by did, due, id")
    nhom_the = nc.nhom_the([cid for cid, _ in the])
    cua_bo = defaultdict(list)
    for cid, did in the:
        cua_bo[did].append(cid)
    ho = defaultdict(list)
    for b in ds:
        ho[b.la].append(b)
    viec, bo_di = [], set()
    for la, cac in ho.items():
        moi, o = defaultdict(list), {}
        for b in cac:
            for cid in cua_bo[b.did]:
                moi[nhom_the.get(cid)].append(cid)
                o[cid] = b
        dich = {g: tien_to + nc.trong_nhom(g, la) for g in {*moi, *(_nha(nc, b) for b in cac)}}
        giu = {}  # nhóm -> bộ giữ nhóm đó
        for hop in (lambda b, g: _nha(nc, b) == g,
                    lambda b, g: cua_bo[b.did] and all(nhom_the.get(c) == g for c in cua_bo[b.did])):
            for g in moi:
                ung = [b for b in cac if g not in giu and b not in giu.values() and hop(b, g)]
                if ung:  # bộ có thẻ (đỡ chuyển thẻ), bộ đã đúng tên, bộ nhiều thẻ
                    giu[g] = max(ung, key=lambda b: (bool(cua_bo[b.did]), b.ten == dich[g], len(cua_bo[b.did])))
        ten_moi = {b.did: dich[g] for g, b in giu.items()}
        dung = {t.casefold() for t in ten_moi.values()}
        thua = []
        trong = [b for b in cac if b not in giu.values() and not cua_bo[b.did]]
        for b in sorted(trong, key=lambda b: b.ten != dich[_nha(nc, b)]):  # bộ đã đúng tên giữ tên trước
            t = dich[_nha(nc, b)]
            if t.casefold() in dung:
                thua.append(b)
            else:
                ten_moi[b.did] = t
                dung.add(t.casefold())
        doi_ten = [(b.did, b.ten, ten_moi[b.did]) for b in cac if ten_moi.get(b.did, b.ten) != b.ten]
        chuyen = [(cid, o[cid].nhom, g) for g, ds_ in moi.items() for cid in ds_ if giu.get(g) is not o[cid]]
        xoa = [(b.did, b.ten) for b in cac if (b not in giu.values() and cua_bo[b.did]) or b in thua]
        bo_di.update(d for d, _, _ in doi_ten)
        bo_di.update(d for d, _ in xoa)
        if doi_ten or chuyen or xoa:
            viec.append(_Viec(
                la, doi_ten, {g: b.did for g, b in giu.items()}, {g: set(cua_bo[b.did]) for g, b in giu.items()},
                dict(moi), chuyen, xoa,
            ))
    return tien_to, viec, _chua_cu_trong(mw.col, tien_to, nc, bo_di)


def _ten_nhom(nc, g):
    return nc.ten_deck(g) or ("ngoài deck chứa" if g is None else TEN_NGAN.get(g, "kanji"))


def mo_ta(nc, tien_to, viec, chua_xoa=(), toi_da=12):
    """Chữ (không HTML) cho hộp hỏi: mỗi họ một dòng tên, dưới là từng việc, vd "• JP_Mới_08:30" / "    1 Từ, câu
    đơn::Mới JP N2-5 08:30 → 漢字_語彙::JP_Mới_08:30" / "    3 thẻ 漢字_語彙 → 長文 (bộ mới)"; quá toi_da họ thì
    gọn lại; cuối là các bộ, deck chứa sẽ xoá."""
    dong, xoa, so_ho = [], [], 0
    for v in viec:
        phan = [f"{cu[len(tien_to):]} → {moi[len(tien_to):]}" for _, cu, moi in v.doi_ten]
        for (a, b), n in Counter((a, b) for _, a, b in v.chuyen).items():
            phan.append(f"{n} thẻ {_ten_nhom(nc, a)} → {_ten_nhom(nc, b)}" + (" (bộ mới)" if b not in v.dids else ""))
        xoa += [t[len(tien_to):] for _, t in v.xoa]
        if phan:
            so_ho += 1
            if so_ho <= toi_da:
                dong += [f"• {v.la}", *(f"    {p}" for p in phan)]
    if so_ho > toi_da:
        dong.append(f"… và {so_ho - toi_da} họ bộ khác")
    if xoa:
        dong.append("Bộ không còn thẻ (thẻ đã chuyển sang bộ khác / đã học hết), sẽ xoá: " + ", ".join(xoa))
    if chua_xoa:
        dong.append("Deck chứa kiểu cũ đã trống, sẽ xoá: " + ", ".join(t for _, t in chua_xoa))
    return "\n".join(dong)


def lam(col, tien_to, nc, viec, chua_xoa=()):
    """Làm theo ke_hoach, một bước hoàn tác "Cập nhật nhóm câu":
    1. thẻ chuyển nhóm về deck gốc trước (bộ thẻ lọc không lấy thẻ đang ở bộ khác);
    2. xoá bộ không còn thẻ (trước khi đổi tên: tên của nó có thể là tên mới của bộ khác);
    3. đổi tên: bộ vào đúng deck chứa (Anki tự tạo deck chứa chưa có), tên theo quy tắc hiện tại;
    4. mỗi bộ có đổi thẻ: câu tìm = đúng các thẻ của nó (cid:…), dựng lại; nhóm chưa có bộ: tạo bộ cùng tên lá trong
       deck chứa của nhóm, tuỳ chọn (dời lịch, thứ tự, xem trước…) chép từ một bộ cùng họ;
    5. deck chứa kiểu cũ đã trống (chua_xoa, xem lại lúc làm): xoá.
    Bộ xoá ở bước 2 là deck con cuối cùng của một deck gom (VN+LS) không có thẻ: xoá luôn deck gom đó."""
    pos = col.add_custom_undo_entry("Cập nhật nhóm câu")
    mau = {}  # họ -> tuỳ chọn của một bộ trong họ, đọc trước khi xoá bộ
    for v in viec:
        did = next(iter([*v.dids.values(), *(d for d, _ in v.xoa)]), None)
        if did and any(g not in v.dids for g in v.moi):
            mau[v.la] = col.sched.get_or_create_filtered_deck(DeckId(did)).config
    cids = [cid for v in viec for cid, _, _ in v.chuyen]
    ve = defaultdict(list)
    for cid, od in col.db.all(f"select id, odid from cards where id in {ids2str(cids)}") if cids else []:
        if od:
            ve[od].append(cid)
    for od, ids in ve.items():
        col.set_deck(ids, DeckId(od))  # set_deck tự gỡ thẻ khỏi bộ lọc, trả lại hạn ôn cũ
    xoa = [DeckId(d) for v in viec for d, _ in v.xoa]
    if xoa:
        col.decks.remove(xoa + gom_trong(col, xoa))
    for v in viec:
        for did, _, ten in v.doi_ten:
            col.decks.rename(DeckId(did), ten)
    for v in viec:
        for g, ds in v.moi.items():
            did = v.dids.get(g)
            if did and set(ds) == v.cu.get(g, set()):
                continue
            bo = col.sched.get_or_create_filtered_deck(DeckId(did or 0))
            if not did:
                if v.la in mau:
                    bo.config.CopyFrom(mau[v.la])
                bo.name = tien_to + nc.trong_nhom(g, v.la)
            tim = bo.config.search_terms
            if not tim:
                tim.add()
            del tim[1:]  # bộ add-on tạo chỉ có một câu tìm
            tim[0].search = "cid:" + ",".join(map(str, ds))
            tim[0].limit = max(tim[0].limit, len(ds))
            col.sched.add_or_update_filtered_deck(bo)
    da_bao = {d for d, _ in chua_xoa}
    trong = [DeckId(d) for d, _ in _chua_cu_trong(col, tien_to, nc) if d in da_bao]
    if trong:
        col.decks.remove(trong)  # deck thường không còn thẻ, không còn deck con
    return col.merge_undo_entries(pos)


def cap_nhat(parent=None, c=None, xong=None):
    """Hỏi rồi đưa các bộ thẻ lọc đã tạo về đúng quy tắc hiện tại (ke_hoach): thẻ đúng nhóm câu (sau khi gắn tag),
    tên, deck chứa đúng. xong(): gọi sau khi làm xong."""
    parent = parent or mw
    if mw.col is None:
        return
    nc = NhomCau(c)
    tien_to, viec, chua_xoa = ke_hoach(nc)
    if not (viec or chua_xoa):
        tooltip("Các bộ thẻ lọc đã đúng nhóm câu, đúng tên.", parent=parent)
        return
    so, doi = sum(len(v.chuyen) for v in viec), sum(len(v.doi_ten) for v in viec)
    phan = ([f"chuyển {so} thẻ sang đúng nhóm"] if so else []) + ([f"đổi tên / chỗ {doi} bộ"] if doi else [])
    hoi = (
        f"Cập nhật bộ thẻ lọc theo quy tắc hiện tại: {', '.join(phan) or 'xoá deck chứa kiểu cũ đã trống'}.\n"
        f"Nhóm câu: tag {', '.join(nc.tag_ghep) or '-'} = câu ghép; tag {', '.join(nc.tag_don) or '-'} = từ, câu đơn; "
        "không có tag: đoán theo chữ; note cùng câu chung nhóm.\n\n"
        f"{mo_ta(nc, tien_to, viec, chua_xoa)}\n\nThẻ không đổi lịch ôn. Hoàn tác: Edit > Undo. Làm?"
    )
    if not askUser(hoi, parent=parent, title="Cập nhật nhóm câu"):
        return

    def da_xong(_):
        chu = ", ".join(([f"chuyển {so} thẻ"] if so else []) + ([f"đổi tên / chỗ {doi} bộ"] if doi else []))
        tooltip(f"Đã cập nhật bộ thẻ lọc{': ' + chu if chu else ''}.<br>Hoàn tác: Edit > Undo.", period=5000,
                parent=chung.song(parent))
        if xong:
            xong()

    CollectionOp(parent, lambda col: lam(col, tien_to, nc, viec, chua_xoa)).success(da_xong).run_in_background()
