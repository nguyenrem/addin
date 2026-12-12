"""Nhóm câu của thẻ từ (JP_VN / VN_JP / JP_LS) khi tạo bộ thẻ lọc: "đơn" = từ đơn lẻ, câu đơn; "ghép" = câu ghép, câu
dài. Mỗi nhóm một deck chứa trong deck_bo_loc (config nhom_cau_deck, mặc định "1 Từ, câu đơn" và "2 Câu ghép"), trong đó
các bộ thẻ lọc vẫn chia như cũ theo ô tách (vd JP_VN | VN_JP + JP_LS). Thẻ kanji (tag_jp_kj) và thẻ không thuộc loại từ
nào không chia nhóm: bộ của chúng nằm thẳng trong deck_bo_loc như trước.

Nhóm của một note, xét lần lượt:
1. có tag câu ghép (tag_cau_ghep, mặc định 長文) -> ghép;
2. có tag từ / câu đơn (tag_cau_don, mặc định 漢字, 語彙) -> đơn;
3. không có các tag đó: đoán theo chữ tiếng Nhật (doan_nhom) của trường truong_tu (mặc định Japan; kiểu note không có
   trường đó: trường sắp xếp).
Các note cùng một câu (cùng chữ trong trường đó, vd note JP_VN, VN_JP, JP_LS của một câu) chung một nhóm: gắn tag ở một
note là đủ.

Gắn tag sau khi đã tạo bộ: cap_nhat (menu JP_VN > "Cập nhật nhóm câu của bộ thẻ lọc…", nút trong hộp Xoá bộ thẻ lọc)
chuyển thẻ đang nằm sai nhóm sang bộ cùng tên ở nhóm kia, không phải xoá rồi tạo lại."""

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

from .hop_thoai_chung import RE_TEN_BO_LOC, cac_loai, deck_cha

DON, GHEP = "don", "ghep"
TEN_NGAN = {DON: "đơn", GHEP: "ghép"}
DECK_MAC_DINH = ["1 Từ, câu đơn", "2 Câu ghép"]
CHU_GHEP = 20  # cau_ghep_chu mặc định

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


class NhomCau:
    """Config nhóm câu (đọc một lần). cua_note / cua_the đọc lại tag, chữ của note mỗi lần gọi (tag có thể vừa đổi).
    c: config của add-on; None = đọc config."""

    def __init__(self, c=None):
        c = c if c is not None else (mw.addonManager.getConfig(__name__) or {})
        deck = c.get("nhom_cau_deck", DECK_MAC_DINH)
        ten = [str(t).strip().strip(":").strip() for t in ([deck] if isinstance(deck, str) else deck or [])][:2]
        self.bat = len(ten) == 2 and all(ten) and ten[0].casefold() != ten[1].casefold()
        self.ten = dict(zip((DON, GHEP), ten)) if self.bat else {}
        self.loai = cac_loai(c)
        self.kj = (c.get("tag_jp_kj") or "").strip()
        self.truong = (c.get("truong_tu") or "").strip()
        self.tag_don = _ds_tag(c.get("tag_cau_don", ["漢字", "語彙"]))
        self.tag_ghep = _ds_tag(c.get("tag_cau_ghep", ["長文"]))
        try:
            self.nguong = max(1, int(c.get("cau_ghep_chu") or CHU_GHEP))
        except (TypeError, ValueError):
            self.nguong = CHU_GHEP

    def cac_nhom(self):
        """Các nhóm khi chia bộ, theo thứ tự tạo: đơn, ghép, rồi None (thẻ không chia nhóm, vd không phải thẻ từ)."""
        return [DON, GHEP, None] if self.bat else [None]

    def ten_deck(self, nhom):
        """Deck chứa của nhóm (sau deck_bo_loc); "" = không chia nhóm (None, hoặc chia nhóm đang tắt)."""
        return self.ten.get(nhom, "")

    def trong_nhom(self, nhom, ten):
        """Tên bộ thẻ lọc (sau deck_bo_loc) đặt trong deck chứa của nhóm, vd "1 Từ, câu đơn::Tìm JP 08:30"."""
        d = self.ten_deck(nhom)
        return f"{d}::{ten}" if d else ten

    def goi_y(self):
        """Một dòng giải thích cho chú thích các ô / nút tạo bộ thẻ lọc; "" khi tắt."""
        if not self.bat:
            return ""
        return (f"Thẻ từ chia tiếp 2 nhóm câu, mỗi nhóm một deck trong deck chứa bộ thẻ lọc: {self.ten[DON]} (từ, câu "
                f"đơn; tag {', '.join(self.tag_don) or '-'}) và {self.ten[GHEP]} (câu ghép, câu dài; tag "
                f"{', '.join(self.tag_ghep) or '-'}); không có tag thì đoán theo chữ. Gắn tag sau khi tạo: menu JP_VN > "
                "Cập nhật nhóm câu.")

    def _tim_tu(self):
        """Câu tìm các note từ: có tag một loại từ, không có tag kanji."""
        if not self.loai:
            return ""
        tim = "(" + " or ".join(f'"tag:{l}"' for l in self.loai) + ")"
        return tim + (f' -"tag:{self.kj}"' if self.kj and self.kj not in self.loai else "")

    def cua_note(self, nids):
        """{nid: DON / GHEP} của các note từ trong `nids`; note khác (kanji, không có tag loại từ) không có trong kết quả.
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


# ---------- cập nhật nhóm của các bộ đã tạo ----------


class _Viec(NamedTuple):
    """Một họ bộ thẻ lọc cùng tên lá (vd "Tìm JP 08:30" ở deck chứa đơn, ghép, hoặc thẳng trong deck_bo_loc = None)."""

    la: str
    dids: dict  # nhóm đang ở -> did
    cu: dict  # nhóm -> [cid] đang ở
    moi: dict  # nhóm -> [cid] sau khi chuyển (bộ đang có mà không còn thẻ: [])
    chuyen: list  # [(cid, nhóm đang ở, nhóm đúng)]


def _ho_bo_loc(nc):
    """(tiền tố deck_bo_loc, {tên lá: {nhóm đang ở: did}}) của các bộ thẻ lọc add-on đã tạo: mọi bộ thẻ lọc thẳng trong
    deck_bo_loc hoặc trong deck chứa của một nhóm (như hộp Xoá bộ thẻ lọc); deck_bo_loc trống: bộ ngoài cùng có tên
    kiểu add-on đặt."""
    cha = deck_cha()
    tien_to = f"{cha}::" if cha else ""
    chua = [(g, nc.ten_deck(g) + "::") for g in (DON, GHEP)]
    ho = defaultdict(dict)
    for d in mw.col.decks.all_names_and_ids(include_filtered=True):
        if not mw.col.decks.is_filtered(d.id):
            continue
        ten = d.name
        if tien_to:
            if ten[: len(tien_to)].casefold() != tien_to.casefold():
                continue
            ten = ten[len(tien_to):]
        nhom = None
        for g, t in chua:
            if ten[: len(t)].casefold() == t.casefold():
                nhom, ten = g, ten[len(t):]
                break
        if "::" in ten or (not tien_to and not RE_TEN_BO_LOC.match(ten)):
            continue  # nằm sâu hơn, hoặc ngoài cùng mà không phải tên add-on đặt
        ho[ten][nhom] = d.id
    return tien_to, ho


def ke_hoach(nc):
    """(tiền tố deck_bo_loc, [_Viec] các họ có thẻ nằm sai nhóm). Thẻ từ về nhóm đúng (cua_note: tag, rồi đoán theo
    chữ); thẻ khác (kanji…) ở yên bộ đang ở."""
    if not nc.bat:
        return "", []
    tien_to, ho = _ho_bo_loc(nc)
    o = {did: (la, g) for la, v in ho.items() for g, did in v.items()}
    if not o:
        return tien_to, []
    the = mw.col.db.all(f"select id, nid, did from cards where did in {ids2str(o)} order by did, due, id")
    nhom_cua = nc.cua_note({nid for _, nid, _ in the})
    cu, moi, chuyen = defaultdict(dict), defaultdict(dict), defaultdict(list)
    for cid, nid, did in the:
        la, g = o[did]
        dung = nhom_cua.get(nid, g)
        cu[la].setdefault(g, []).append(cid)
        moi[la].setdefault(dung, []).append(cid)
        if dung != g:
            chuyen[la].append((cid, g, dung))
    viec = []
    for la, dids in ho.items():
        if not chuyen[la]:
            continue
        m = dict(moi[la])
        for g in cu[la]:  # bộ có thẻ mà chuyển hết đi: [] = xoá (bộ vốn trống, vd đã học hết: để yên)
            m.setdefault(g, [])
        viec.append(_Viec(la, dict(dids), dict(cu[la]), m, chuyen[la]))
    return tien_to, viec


def _ten_nhom(nc, g):
    return nc.ten_deck(g) if g else "chưa chia nhóm"


def mo_ta(nc, viec, toi_da=12):
    """Chữ (không HTML) cho hộp hỏi: mỗi họ một dòng, vd "• Tìm JP 08:30: 3 thẻ 1 Từ, câu đơn → 2 Câu ghép (bộ mới)";
    cuối là các bộ sẽ xoá (không còn thẻ)."""
    dong, xoa = [], []
    for v in viec:
        phan = []
        for (a, b), n in Counter((a, b) for _, a, b in v.chuyen).items():
            phan.append(f"{n} thẻ {_ten_nhom(nc, a)} → {_ten_nhom(nc, b)}" + (" (bộ mới)" if b not in v.dids else ""))
        dong.append(f"• {v.la}: " + "; ".join(phan))
        xoa += [nc.trong_nhom(g, v.la) for g, ds in v.moi.items() if not ds and g in v.dids]
    if len(dong) > toi_da:
        dong = dong[:toi_da] + [f"… và {len(dong) - toi_da} họ bộ khác"]
    if xoa:
        dong.append("Bộ không còn thẻ, sẽ xoá: " + ", ".join(xoa))
    return "\n".join(dong)


def lam(col, tien_to, nc, viec):
    """Chuyển thẻ theo ke_hoach, một bước hoàn tác "Cập nhật nhóm câu":
    1. thẻ chuyển nhóm về deck gốc trước (bộ thẻ lọc không lấy thẻ đang ở bộ khác);
    2. mỗi bộ có đổi: câu tìm = đúng các thẻ của nó (cid:…), dựng lại; nhóm chưa có bộ: tạo bộ cùng tên lá trong deck
       chứa của nhóm, tuỳ chọn (dời lịch, thứ tự, xem trước…) chép từ một bộ cùng họ;
    3. bộ không còn thẻ: xoá."""
    pos = col.add_custom_undo_entry("Cập nhật nhóm câu")
    odid = dict(col.db.all(
        f"select id, odid from cards where id in {ids2str([cid for v in viec for cid, _, _ in v.chuyen])}"
    ))
    ve = defaultdict(list)
    for cid, od in odid.items():
        if od:
            ve[od].append(cid)
    for od, ids in ve.items():
        col.set_deck(ids, DeckId(od))  # set_deck tự gỡ thẻ khỏi bộ lọc, trả lại hạn ôn cũ
    xoa = []
    for v in viec:
        mau = next(iter(v.dids.values()))
        for g, ds in v.moi.items():
            did = v.dids.get(g)
            if not ds:
                if did:
                    xoa.append(DeckId(did))
                continue
            if did and set(ds) == set(v.cu.get(g, [])):
                continue
            bo = col.sched.get_or_create_filtered_deck(DeckId(did or 0))
            if not did:
                bo.config.CopyFrom(col.sched.get_or_create_filtered_deck(DeckId(mau)).config)
                bo.name = tien_to + nc.trong_nhom(g, v.la)
            tim = bo.config.search_terms
            if not tim:
                tim.add()
            del tim[1:]  # bộ add-on tạo chỉ có một câu tìm
            tim[0].search = "cid:" + ",".join(map(str, ds))
            tim[0].limit = max(tim[0].limit, len(ds))
            col.sched.add_or_update_filtered_deck(bo)
    if xoa:
        col.decks.remove(xoa)
    return col.merge_undo_entries(pos)


def cap_nhat(parent=None, c=None, xong=None):
    """Hỏi rồi chuyển thẻ của các bộ thẻ lọc đã tạo về đúng nhóm câu (sau khi gắn tag). xong(): gọi sau khi chuyển."""
    parent = parent or mw
    if mw.col is None:
        return
    nc = NhomCau(c)
    if not nc.bat:
        tooltip("Chia nhóm câu đang tắt (config nhom_cau_deck).", parent=parent)
        return
    tien_to, viec = ke_hoach(nc)
    if not viec:
        tooltip("Các bộ thẻ lọc đã đúng nhóm câu.", parent=parent)
        return
    so = sum(len(v.chuyen) for v in viec)
    hoi = (
        f"Chuyển {so} thẻ sang đúng nhóm câu (tag {', '.join(nc.tag_ghep) or '-'}: câu ghép; tag "
        f"{', '.join(nc.tag_don) or '-'}: từ, câu đơn; không có tag: đoán theo chữ). Note cùng câu chung nhóm.\n\n"
        f"{mo_ta(nc, viec)}\n\nThẻ khác giữ nguyên bộ. Hoàn tác: Edit > Undo. Chuyển?"
    )
    if not askUser(hoi, parent=parent, title="Cập nhật nhóm câu"):
        return

    def da_xong(_):
        tooltip(f"Đã chuyển {so} thẻ sang đúng nhóm câu.<br>Hoàn tác: Edit > Undo.", period=5000, parent=parent)
        if xong:
            xong()

    CollectionOp(parent, lambda col: lam(col, tien_to, nc, viec)).success(da_xong).run_in_background()
