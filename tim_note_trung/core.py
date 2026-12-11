"""Phần xử lý chính (không giao diện): tìm note trùng hệt nhau và xoá bản thừa.

Hai note "trùng hệt" khi cùng kiểu note và mọi trường giống nhau từng kí tự. Tag và lịch ôn không tính. Các note
tương ứng khác kiểu (JP-VN / VN-JP / JP-LS cùng một từ, "+N thẻ cùng nội dung" trên preview thẻ gốc) không phải trùng.

Xoá: mỗi nhóm giữ một note; tag của note bị xoá gộp vào note giữ; danh sách data-nid="…" (dòng Note_ của thẻ
kanji) trỏ tới note bị xoá đổi sang note giữ. Tất cả là một bước Undo.
"""

import html
import re
import time
from typing import NamedTuple

from anki.collection import OpChanges
from anki.errors import NotFoundError
from anki.utils import ids2str

TEN_HOAN_TAC = "Xoá note trùng"
_RE_NID = re.compile(r'(data-nid=")([\d,]*)(")')
_RE_THE_HTML = re.compile(r"<[^>]*>|\[sound:[^\]]*\]")
_RE_KHOANG_TRANG = re.compile(r"\s+")


class GhiChu(NamedTuple):
    nid: int
    kieu: str  # tên kiểu note
    chu: str  # trường sắp xếp (trống thì trường đầu có chữ), đã bỏ HTML
    deck: str  # deck gốc (thẻ đang ở deck lọc: deck trước khi vào lọc)
    so_the: int
    luot_on: int
    tags: str


def _gon(noi_dung):
    return _RE_KHOANG_TRANG.sub(" ", html.unescape(_RE_THE_HTML.sub(" ", noi_dung))).strip()


def ngay_tao(nid):
    return time.strftime("%d/%m/%Y", time.localtime(nid / 1000))


def tim(col):
    """Mọi nhóm note trùng hệt (≥ 2 note): [[GhiChu]]. Note nên giữ đứng đầu nhóm: nhiều lượt ôn nhất,
    bằng nhau thì note tạo trước."""
    hang = col.db.all(
        "select n.id, n.mid, n.flds, n.tags from notes n join"
        " (select mid, flds from notes group by mid, flds having count(*) > 1) d"
        " on n.mid = d.mid and n.flds = d.flds"
    )
    if not hang:
        return []
    ds = ids2str(h[0] for h in hang)
    dids = {}
    for nid, did in col.db.all(f"select nid, iif(odid, odid, did) from cards where nid in {ds} order by nid, ord"):
        dids.setdefault(nid, []).append(did)
    on = dict(col.db.all(
        f"select c.nid, count(*) from revlog r join cards c on c.id = r.cid where c.nid in {ds} group by c.nid"))
    kieu, nhom = {}, {}
    for nid, mid, flds, tags in hang:
        if mid not in kieu:
            m = col.models.get(mid)
            kieu[mid] = (m["name"], m["sortf"]) if m else (str(mid), 0)
        ten, sf = kieu[mid]
        truong = flds.split("\x1f")
        chu = _gon(truong[sf]) if sf < len(truong) else ""
        chu = chu or next((c for c in map(_gon, truong) if c), "")
        d = dids.get(nid, [])
        deck = ", ".join(dict.fromkeys(col.decks.name(x) for x in d))
        nhom.setdefault((mid, flds), []).append(GhiChu(nid, ten, chu, deck, len(d), on.get(nid, 0), tags.strip()))
    ra = [sorted(n, key=lambda g: (-g.luot_on, g.nid)) for n in nhom.values()]
    ra.sort(key=lambda n: (n[0].kieu, n[0].chu, n[0].nid))
    return ra


def _doi_nid(danh_sach, doi):
    """"1,2,3" với 2 -> 1: "1,3" (bỏ trùng, giữ thứ tự)."""
    nids = (doi.get(int(x), int(x)) for x in danh_sach.split(",") if x)
    return ",".join(dict.fromkeys(str(n) for n in nids))


def xoa(col, cap):
    """cap: [(nid giữ, [nid xoá])]. Note không còn trùng hệt với note giữ (vừa sửa) hoặc đã mất thì bỏ qua.
    Trả (OpChanges, số note xoá, số note sửa data-nid, số note bỏ qua)."""
    doi, sua, bo_qua = {}, {}, 0  # nid xoá -> nid giữ; nid -> note cần ghi
    for giu, cac_xoa in cap:
        try:
            g = col.get_note(giu)
        except NotFoundError:
            bo_qua += len(cac_xoa)
            continue
        co = {t.casefold() for t in g.tags}
        them = False
        for x in cac_xoa:
            try:
                n = col.get_note(x)
            except NotFoundError:
                bo_qua += 1
                continue
            if x == giu or n.mid != g.mid or n.fields != g.fields:
                bo_qua += 1
                continue
            doi[x] = giu
            for t in n.tags:
                if t.casefold() not in co:
                    co.add(t.casefold())
                    g.tags.append(t)
                    them = True
        if them:
            sua[giu] = g
    if not doi:
        return OpChanges(), 0, 0, bo_qua
    so_kj = 0
    for nid in col.db.list("select id from notes where flds like '%data-nid=%'"):
        if nid in doi:
            continue
        n = sua.get(nid) or col.get_note(nid)
        moi = [_RE_NID.sub(lambda m: m[1] + _doi_nid(m[2], doi) + m[3], f) for f in n.fields]
        if moi != n.fields:
            n.fields = moi
            sua[nid] = n
            so_kj += 1
    pos = col.add_custom_undo_entry(TEN_HOAN_TAC)
    if sua:
        col.update_notes(list(sua.values()))
    col.remove_notes(list(doi))
    return col.merge_undo_entries(pos), len(doi), so_kj, bo_qua
