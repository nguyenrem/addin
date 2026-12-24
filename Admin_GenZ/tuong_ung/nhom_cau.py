"""Deck chứa của các bộ thẻ lọc add-on tạo trong deck_bo_loc, và nhóm câu của thẻ từ (JP_VN / VN_JP / JP_LS).

Thẻ từ chia 2 nhóm, mỗi nhóm một deck chứa (config nhom_cau_deck): "2. 漢字_語彙" = từ đơn; "5. 単文_長文" = câu đơn,
câu dài (tag do phần phan_loai gắn: 漢字 / 単文 / 長文). Trong mỗi deck chứa, các bộ thẻ lọc vẫn chia như cũ theo ô tách
(vd JP | VN+LS). Thẻ kanji (tag_jp_kj) nằm trong deck chứa kanji_deck (mặc định "1. JP_KJ"); thẻ khác (không phải thẻ
từ, không phải kanji) nằm thẳng trong deck_bo_loc. Số đầu tên deck chứa để Anki (xếp deck theo tên) xếp đúng thứ tự:
1. JP_KJ, 2. 漢字_語彙, 3. 動詞_活用 (tab Chia thể), 4. 文法 (tab Ngữ pháp), 5. 単文_長文. Vd
Daily_JP::復習::Filter::2. 漢字_語彙::JP_08:30, …::5. 単文_長文::VN+LS_08:30, …::1. JP_KJ::JP_1_08:30
(và bộ đôi …::1. JP_KJ::JP_2_08:30, hop_thoai_chung.tao_bo_doi). Bộ thẻ kanji tạo từ danh sách dán / note chọn
trong Browser (dan_kanji) nằm riêng trong kanji_pick_deck, deck này ở trong deck chứa kanji (mặc định "JP_KJ-Pick", vd
…::1. JP_KJ::JP_KJ-Pick::JP_1_08:30); Cập nhật nhóm câu để yên các bộ đó.

Nhóm của một note (tên trong code: DON = từ, GHEP = câu), xét lần lượt:
1. có tag câu (tag_cau_ghep, mặc định 単文, 長文) -> câu;
2. có tag từ (tag_cau_don, mặc định 漢字) -> từ;
3. không có các tag đó: phân loại chữ của trường truong_tu (mặc định Japan; kiểu note không có trường đó: trường sắp
   xếp) bằng phần phan_loai: từ đơn -> từ; còn lại, không phân loại được (thiếu bộ tách từ, không có chữ Nhật) -> câu
   (deck từ chỉ có từ đơn).
Ba thẻ JP_VN, VN_JP, JP_LS của một câu là một note: chung tag, chung nhóm. Các note cùng chữ trong trường đó (vd hai
note cùng một từ) cũng chung một nhóm: gắn tag ở một note là đủ.

cap_nhat (menu Admin_GenZ > Ôn tập > "Cập nhật nhóm câu của bộ thẻ lọc…", nút trong hộp Xoá bộ thẻ lọc) đưa các bộ đã tạo về đúng
quy tắc hiện tại, không phải xoá rồi tạo lại: thẻ nằm sai nhóm (vd vừa gắn tag) sang bộ cùng họ ở deck chứa đúng; bộ
tên kiểu cũ đổi tên; bộ nằm sai deck chứa (deck chứa kiểu cũ DECK_CU, vd "1 Từ, câu đơn", "漢字,語彙", "長文"; bộ kanji
ngoài cùng) chuyển vào đúng deck chứa; deck chứa kiểu cũ đã trống thì xoá."""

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

from .hop_thoai_chung import LOAI_KJ, TEN_KJ_1, VIEC_GM, cac_loai, deck_cha, doc_ten_bo_loc, gom_trong, ten_cac_gom
from .hop_thoai_chung import GOM_VN
from .hop_thoai_chung import LOAI_EX, LOAI_GM, LOAI_VB, VIEC_CAU, VIEC_CHIA, ghi_tab, tab_cua, ten_chuan
from .loai import dk_tu

DON, GHEP, KANJI = "don", "ghep", "kanji"  # nhóm: đơn, ghép (thẻ từ), thẻ kanji; None = thẻ khác
TEN_NGAN = {DON: "từ", GHEP: "câu"}
DECK_MAC_DINH = ["2. 漢字_語彙", "5. 単文_長文"]  # nhom_cau_deck mặc định (số: thứ tự trong deck_bo_loc)
KANJI_MAC_DINH = "1. JP_KJ"  # kanji_deck mặc định
PICK_MAC_DINH = "JP_KJ-Pick"  # kanji_pick_deck mặc định, trong deck chứa kanji
# nhom_cau_deck mặc định của các bản trước: config đã lưu còn giá trị đó thì dùng mặc định mới
MAC_DINH_CU = (["1 Từ, câu đơn", "2 Câu ghép"], ["漢字,語彙", "長文"], ["漢字_語彙", "長文"])
# deck chứa nhóm câu của các bản trước: cap_nhat chuyển bộ sang deck chứa hiện tại, deck chứa trống thì xoá
DECK_CU = {"1 Từ, câu đơn": DON, "2 Câu ghép": GHEP, "漢字,語彙": DON, "長文": GHEP}
TAG_DON_MAC_DINH = ["漢字"]  # tag_cau_don mặc định
TAG_GHEP_MAC_DINH = ["単文", "長文"]  # tag_cau_ghep mặc định
# tag mặc định của các bản trước: config đã lưu còn giá trị đó thì dùng mặc định mới
TAG_DON_CU = (["漢字", "語彙"], ["漢字", "単文"])
TAG_GHEP_CU = (["長文"],)

_RE_RT = re.compile(r"<(rt|rp)\b[^>]*>.*?</\1\s*>", re.I | re.S)
_RE_DONG = re.compile(r"<br\s*/?>|</?(?:div|p|li)\b[^>]*>", re.I)
_RE_THE = re.compile(r"<[^>]*>")
_RE_DOC = re.compile(r"\[[^\]]*\]")  # cách đọc furigana kiểu Anki (漢字[かんじ]), [sound:…]
def chu_nhat(noi_dung):
    """Chữ thuần của một trường: bỏ HTML (xuống dòng giữ là \\n), furigana <rt>, cách đọc [ ], [sound:…]; NFKC
    (？ -> ?, số rộng -> hẹp)."""
    s = _RE_RT.sub("", "" if noi_dung is None else str(noi_dung))  # sfld toàn chữ số: Anki lưu số nguyên
    s = html.unescape(_RE_THE.sub("", _RE_DONG.sub("\n", s)))
    return unicodedata.normalize("NFKC", _RE_DOC.sub("", s)).strip()


def _ds_tag(gia_tri):
    """Config tag: list, hoặc chuỗi các tag cách nhau bởi dấu cách / phẩy."""
    if isinstance(gia_tri, str):
        gia_tri = re.split(r"[\s,]+", gia_tri)
    return [t.strip() for t in gia_tri or [] if isinstance(t, str) and t.strip()]


def _co_tag(tags, cac):
    """Một trong các tag `cac` (đã casefold) có trong `tags` (list tag của note); tag con (語彙::N4) cũng tính."""
    return any(t == c or t.startswith(c + "::") for t in tags for c in cac)


def _la_tu_don(chu):
    """Chữ (của trường, còn HTML / furigana) là từ đơn theo phần phan_loai; thiếu bộ tách từ, lỗi: False."""
    try:
        from ..phan_loai import core

        ch = core.CauHinh(chung.cau_hinh("phan_loai"))
        return core.tag_cua(chu, ch) == ch.tu_don
    except Exception:
        return False


def tu_don(col, c, nids):
    """Các note trong `nids` là từ đơn, theo thứ tự: như nhom_cau (note trong hệ thống: NhomCau.cua_note; note khác:
    tag câu > tag từ > phân loại theo chữ của trường truong_tu)."""
    if not nids:
        return []
    nc = NhomCau(c)
    kq = nc.cua_note(nids) if nc.bat else {}
    don, ghep = [t.casefold() for t in nc.tag_don], [t.casefold() for t in nc.tag_ghep]
    con = [n for n in nids if n not in kq]
    if con:
        vi_tri = {}
        for nid, mid, flds, sfld, tags in col.db.all(
            f"select id, mid, flds, sfld, tags from notes where id in {ids2str(con)}"
        ):
            ds_tag = [t.casefold() for t in tags.split()]
            if _co_tag(ds_tag, ghep):
                kq[nid] = None
            elif _co_tag(ds_tag, don):
                kq[nid] = DON
            else:
                if mid not in vi_tri:
                    kieu = col.models.get(mid)
                    ten = [f["name"].casefold() for f in kieu["flds"]] if kieu else []
                    vi_tri[mid] = ten.index(nc.truong.casefold()) if nc.truong.casefold() in ten else None
                truong, i = flds.split("\x1f"), vi_tri[mid]
                kq[nid] = DON if _la_tu_don(truong[i] if i is not None and i < len(truong) else str(sfld)) else None
    return [n for n in nids if kq.get(n) == DON]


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
        # deck chứa bộ thẻ kanji tạo từ danh sách / note chọn (trong_pick), trong deck chứa kanji; không phải nhóm (không
        # có trong self.ten): cap_nhat không nhận các bộ trong đó. Không có deck chứa kanji mà trùng deck chứa khác: bỏ
        pick = _ten_chua(c.get("kanji_pick_deck", PICK_MAC_DINH))
        trung = KANJI not in self.ten and pick.casefold() in {t.casefold() for t in self.ten.values()}
        self.pick = "" if trung else pick
        self.c = c
        self.loai = cac_loai(c)
        self.kj = (c.get("tag_jp_kj") or "").strip()
        self.kj_ngan = TEN_KJ_1 if self.kj else ""  # tên loại của bộ thẻ kanji (bộ đôi: TEN_KJ_2)
        self.truong = (c.get("truong_tu") or "").strip()
        tag_don, tag_ghep = c.get("tag_cau_don", TAG_DON_MAC_DINH), c.get("tag_cau_ghep", TAG_GHEP_MAC_DINH)
        self.tag_don = _ds_tag(TAG_DON_MAC_DINH if tag_don in TAG_DON_CU else tag_don)
        self.tag_ghep = _ds_tag(TAG_GHEP_MAC_DINH if tag_ghep in TAG_GHEP_CU else tag_ghep)

    def cac_nhom(self):
        """Các nhóm của thẻ từ khi chia bộ, theo thứ tự tạo: đơn, ghép, rồi None (thẻ không phải thẻ từ)."""
        return [DON, GHEP, None] if self.bat else [None]

    def ten_deck(self, nhom):
        """Deck chứa của nhóm (DON / GHEP / KANJI, sau deck_bo_loc); "" = thẳng trong deck_bo_loc (None, nhóm câu
        đang tắt, kanji_deck trống)."""
        return self.ten.get(nhom, "")

    def ten_ngan(self, nhom):
        """Tên nhóm trong dòng tổng của bảng chọn, vd "câu: JP 20"; "" = không ghi."""
        return TEN_NGAN.get(nhom, "")

    def trong_nhom(self, nhom, ten):
        """Tên bộ thẻ lọc (sau deck_bo_loc) đặt trong deck chứa của nhóm, vd "2. 漢字_語彙::JP_08:30"."""
        d = self.ten_deck(nhom)
        return f"{d}::{ten}" if d else ten

    def trong_pick(self, ten):
        """Tên bộ thẻ kanji tạo từ danh sách dán / note chọn trong Browser (sau deck_bo_loc): trong kanji_pick_deck, deck
        này trong deck chứa kanji, vd "1. JP_KJ::JP_KJ-Pick::JP_1_08:30" (không có deck chứa kanji:
        "JP_KJ-Pick::…"); kanji_pick_deck trống: như bộ thẻ kanji khác (trong_nhom KANJI)."""
        return self.trong_nhom(KANJI, f"{self.pick}::{ten}" if self.pick else ten)

    def goi_y(self):
        """Một dòng giải thích cho chú thích các ô / nút tạo bộ thẻ lọc; "" khi tắt."""
        if not self.bat:
            return ""
        return (f"Thẻ từ chia tiếp 2 nhóm, mỗi nhóm một deck trong deck chứa bộ thẻ lọc: {self.ten[DON]} (từ đơn; tag "
                f"{', '.join(self.tag_don) or '-'}) và {self.ten[GHEP]} (câu đơn, câu dài; tag "
                f"{', '.join(self.tag_ghep) or '-'}); không có tag thì phân loại theo chữ. Gắn tag sau khi tạo: menu "
                "Admin_GenZ > Ôn tập > Cập nhật nhóm câu.")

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
        co = defaultdict(lambda: [False, False, ""])  # khoá câu -> [có tag câu, có tag từ, chữ của trường]
        for nid, mid, flds, sfld, tags in mw.col.db.all(
            f"select id, mid, flds, sfld, tags from notes where id in {ids2str(tu)}"
        ):
            if mid not in vi_tri:
                kieu = mw.col.models.get(mid)
                ten = [f["name"].casefold() for f in kieu["flds"]] if kieu else []
                vi_tri[mid] = ten.index(self.truong.casefold()) if self.truong.casefold() in ten else None
            truong = flds.split("\x1f")
            i = vi_tri[mid]
            goc = truong[i] if i is not None and i < len(truong) else str(sfld)
            chu = chu_nhat(goc)
            khoa = re.sub(r"\s+", "", chu) or f"#{nid}"  # trường trống: không gộp các note trống với nhau
            khoa_cua[nid] = khoa
            ds_tag = [t.casefold() for t in tags.split()]
            x = co[khoa]
            x[0] = x[0] or _co_tag(ds_tag, ghep)
            x[1] = x[1] or _co_tag(ds_tag, don)
            x[2] = x[2] or goc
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
                    doan[k] = DON if _la_tu_don(chu) else GHEP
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


class NhomCauTach(NhomCau):
    """Nhóm của tab Câu (tab_cau): mỗi tag câu (tag_cau_ghep, mặc định 単文, 長文) một nhóm, một deck trong deck chứa
    câu, vd "5. 単文_長文::単文::JP_08:30", "5. 単文_長文::長文::JP_08:30"; note mang nhiều tag đó vào nhóm của tag
    sau cùng (câu có cả 単文 lẫn 長文: 長文). Thẻ kanji kèm theo vẫn vào deck chứa kanji. Bộ nằm sâu hai tầng nên
    cap_nhat để yên."""

    def __init__(self, c=None):
        super().__init__(c)
        self.chua_cau = self.ten.get(GHEP) or DECK_MAC_DINH[1]

    def cac_nhom(self):
        return [*self.tag_ghep, None]

    def ten_deck(self, nhom):
        return f"{self.chua_cau}::{nhom}" if nhom in self.tag_ghep else super().ten_deck(nhom)

    def ten_ngan(self, nhom):
        return nhom if nhom in self.tag_ghep else super().ten_ngan(nhom)

    def goi_y(self):
        if not self.tag_ghep:
            return ""
        return ("Câu chia theo tag, mỗi tag một bộ: " + ", ".join(f"{t} → {self.ten_deck(t)}" for t in self.tag_ghep)
                + (f" (câu có nhiều tag: {self.tag_ghep[-1]})" if len(self.tag_ghep) > 1 else "") + ".")

    def cua_the(self, cids):
        """{cid: tag câu} theo tag của note; thẻ không có tag câu nào không có trong kết quả."""
        if not (cids and self.tag_ghep):
            return {}
        tags = [t.casefold() for t in self.tag_ghep]
        kq = {}
        for cid, t in mw.col.db.all(
            f"select c.id, n.tags from cards c join notes n on n.id = c.nid where c.id in {ids2str(cids)}"
        ):
            ds = [x.casefold() for x in t.split()]
            g = next((self.tag_ghep[i] for i in reversed(range(len(tags))) if _co_tag(ds, [tags[i]])), None)
            if g:
                kq[cid] = g
        return kq


class _Bo(NamedTuple):
    """Một bộ thẻ lọc add-on đã tạo."""

    did: int
    ten: str  # tên đầy đủ
    nhom: object  # nhóm của deck chứa đang ở (DON / GHEP / KANJI); None = thẳng trong deck_bo_loc
    la: str  # tên lá theo quy tắc hiện tại (ten_chuan), vd "JP_08:30": cùng tab, khoá của họ bộ
    loai: str  # phần loại trong tên (theo quy tắc hiện tại), vd "JP", "JP_1"
    tab: str  # tab tạo ra bộ (VIEC): nhiệm vụ trong tên bản trước, hoặc đã ghi nhớ (tab_cua); "" = không rõ


class _Viec(NamedTuple):
    """Việc của một họ bộ thẻ lọc: các bộ cùng tên lá (theo quy tắc hiện tại) ở các deck chứa khác nhau."""

    la: str
    tab: str  # tab của họ (_Bo.tab): bộ đổi tên / tạo mới ghi nhớ tab này (ghi_tab)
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
    vd "2. 漢字_語彙::VN+LS::VN_08:30": tên lá kèm deck gom "VN+LS::VN_08:30", các nhóm câu cùng tên đó một họ).
    Bộ tên khác, bộ nằm sâu hơn, bộ của tab Ngữ pháp (tab VIEC_GM hoặc loại GM / EX, kể cả khi nằm thẳng trong
    deck_bo_loc: bộ câu ví dụ có thẻ từ nhưng không chia nhóm câu), tab Chia thể (VIEC_CHIA hoặc loại VB…, thẻ động từ)
    và tab Câu (VIEC_CAU, bộ nằm sâu hai tầng, NhomCauTach): để yên. Tab của bộ: nhiệm vụ trong tên bản trước, không
    có thì tab đã ghi nhớ (tab_cua)."""
    cha = deck_cha()
    tien_to = f"{cha}::" if cha else ""
    chua, gom = _chua(nc), {t.casefold() for t in ten_cac_gom()}
    tabs = tab_cua(mw.col)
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
        if doc is None:
            continue
        tab = doc[1] or tabs.get(d.id, "")
        if tab in (VIEC_GM, VIEC_CHIA, VIEC_CAU) or doc[0] in (LOAI_GM, LOAI_EX) or doc[0].split("_")[0] == LOAI_VB:
            continue
        la = ten_chuan(phan[-1])
        kq.append(_Bo(d.id, d.name, nhom, f"{cha_gom}::{la}" if cha_gom else la, doc[0], tab))
    return tien_to, kq


def _chua_cu_trong(col, tien_to, nc, bo_di=()):
    """[(did, tên)] các deck chứa kiểu cũ (DECK_CU, trừ tên đang dùng làm deck chứa) trong deck_bo_loc không còn thẻ
    nào; deck con (mọi tầng) chỉ còn các bộ `bo_di` (did sẽ đổi tên đi / xoá) và deck thường không có thẻ (deck gom
    VN+LS đã hết bộ)."""
    cu = {t.casefold() for t in DECK_CU} - {t.casefold() for t in nc.ten.values()}
    ds = col.decks.all_names_and_ids(include_filtered=True)
    kq = []
    for d in ds:
        if d.name[: len(tien_to)].casefold() != tien_to.casefold() or d.name[len(tien_to):].casefold() not in cu:
            continue
        if col.decks.is_filtered(d.id):
            continue
        con = [x.id for x in ds if x.name.casefold().startswith(d.name.casefold() + "::")]
        if all(x in bo_di or not col.decks.is_filtered(x) and not col.decks.card_count(DeckId(x), include_subdecks=False)
               for x in con) and not col.decks.card_count(DeckId(d.id), include_subdecks=False):
            kq.append((d.id, d.name[len(tien_to):]))
    return kq


def _nha(nc, b):
    """Nhóm của chỗ bộ `b` đang nằm: nhóm của deck chứa; bộ ngoài cùng tên loại kanji (LOAI_KJ, vd JP_1_08:30, KJ_Mới_08:30 của
    bản trước) thuộc nhóm kanji khi có deck chứa kanji, trừ cặp của bộ JP trong deck GOM_VN (vd
    JP_1+JP_2::JP_1_08:30)."""
    cap_vn = b.la.casefold().startswith(f"{GOM_VN}::".casefold())
    if b.nhom is None and nc.kj and b.loai in LOAI_KJ and not cap_vn and KANJI in nc.ten:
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
        ho[(b.tab, b.la)].append(b)  # cùng tên, khác tab (vd Mới và Tìm cùng phút): hai họ
    viec, bo_di = [], set()
    for (tab, la), cac in ho.items():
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
                la, tab, doi_ten, {g: b.did for g, b in giu.items()}, {g: set(cua_bo[b.did]) for g, b in giu.items()},
                dict(moi), chuyen, xoa,
            ))
    return tien_to, viec, _chua_cu_trong(mw.col, tien_to, nc, bo_di)


def _ten_nhom(nc, g):
    return nc.ten_deck(g) or ("ngoài deck chứa" if g is None else TEN_NGAN.get(g, "kanji"))


def mo_ta(nc, tien_to, viec, chua_xoa=(), toi_da=12):
    """Chữ (không HTML) cho hộp hỏi: mỗi họ một dòng tên, dưới là từng việc, vd "• JP_08:30" / "    1 Từ, câu
    đơn::Mới JP N2-5 08:30 → 2. 漢字_語彙::JP_08:30" / "    3 thẻ 2. 漢字_語彙 → 5. 単文_長文 (bộ mới)"; quá toi_da họ thì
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
    3. đổi tên: bộ vào đúng deck chứa (Anki tự tạo deck chứa chưa có), tên theo quy tắc hiện tại (tên bản trước có
       nhiệm vụ: ghi nhớ tab, ghi_tab);
    4. mỗi bộ có đổi thẻ: câu tìm = đúng các thẻ của nó (cid:…), dựng lại; nhóm chưa có bộ: tạo bộ cùng tên lá trong
       deck chứa của nhóm, tuỳ chọn (dời lịch, thứ tự, xem trước…) chép từ một bộ cùng họ;
    5. deck chứa kiểu cũ đã trống (chua_xoa, xem lại lúc làm): xoá.
    Bộ xoá ở bước 2 là deck con cuối cùng của một deck gom (VN+LS) không có thẻ: xoá luôn deck gom đó."""
    pos = col.add_custom_undo_entry("Cập nhật nhóm câu")
    mau = {}  # họ -> tuỳ chọn của một bộ trong họ, đọc trước khi xoá bộ
    for v in viec:
        did = next(iter([*v.dids.values(), *(d for d, _ in v.xoa)]), None)
        if did and any(g not in v.dids for g in v.moi):
            mau[(v.tab, v.la)] = col.sched.get_or_create_filtered_deck(DeckId(did)).config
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
            ghi_tab(col, did, v.tab)
    for v in viec:
        for g, ds in v.moi.items():
            did = v.dids.get(g)
            if did and set(ds) == v.cu.get(g, set()):
                continue
            bo = col.sched.get_or_create_filtered_deck(DeckId(did or 0))
            if not did:
                if (v.tab, v.la) in mau:
                    bo.config.CopyFrom(mau[(v.tab, v.la)])
                bo.name = tien_to + nc.trong_nhom(g, v.la)
            tim = bo.config.search_terms
            if not tim:
                tim.add()
            del tim[1:]  # bộ add-on tạo chỉ có một câu tìm
            tim[0].search = "cid:" + ",".join(map(str, ds))
            tim[0].limit = max(tim[0].limit, len(ds))
            moi = col.sched.add_or_update_filtered_deck(bo).id
            if not did:
                ghi_tab(col, moi, v.tab)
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
        f"Nhóm: tag {', '.join(nc.tag_don) or '-'} = từ đơn ({nc.ten_deck(DON)}); tag {', '.join(nc.tag_ghep) or '-'} = "
        f"câu đơn, câu dài ({nc.ten_deck(GHEP)}); không có tag: phân loại theo chữ; note cùng câu chung nhóm.\n\n"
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
