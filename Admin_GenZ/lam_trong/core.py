"""Làm trống một trường ở các note đã chọn (phần lõi, không giao diện): thong_ke(col, nids) cho hộp chọn trường,
ghi(col, nids, tên trường). Kiểu note khác nhau thì trường cùng tên (không phân biệt hoa thường) tính chung."""

import html
import re
from typing import NamedTuple

from anki.collection import OpChanges
from anki.utils import ids2str

from ..chung.truong import vi_tri, vi_tri_sap_xep

TEN_HOAN_TAC = "Làm trống trường"  # + tên trường
_DAI_VI_DU = 80  # số ký tự của ví dụ
_RE_THE = re.compile(r"<(?!img\b)[^>]*>")  # ví dụ bỏ thẻ HTML, giữ <img …>: biết trường có ảnh
# xét thẻ trống như Anki (Tools > Empty Cards)
_RE_NHU_TRONG = re.compile(r"(?:\s|</?(?:br|div) ?/?>)*", re.IGNORECASE)  # nội dung coi như trống
_RE_CHU_THICH = re.compile(r"<!--.*?-->", re.DOTALL)
_RE_NHAN = re.compile(r"{{\s*([#^/]?)\s*(.*?)\s*}}", re.DOTALL)
_LUON_CO = {"Card", "Type", "Deck", "Subdeck", "CardFlag"}  # {{Card}}… trong mẫu thẻ; {{Tags}}: khi note có tag


class Truong(NamedTuple):
    ten: str
    so_note: int  # note có nội dung ở trường này
    vi_du: str  # nội dung của note đầu tiên có
    sap_xep: list  # tên các kiểu note mà đây là trường sắp xếp (chữ hiện trong Browser)
    the_trong: int  # số thẻ sẽ không còn gì ở mặt trước nếu làm trống trường này


def _vi_du(chu):
    gon = " ".join(html.unescape(_RE_THE.sub(" ", chu)).split()) or chu
    return gon if len(gon) <= _DAI_VI_DU else gon[:_DAI_VI_DU] + "…"


def _doc_mau(qfmt):
    """Mặt trước của mẫu thẻ -> [("#" / "^" / "/" / "", tên trường)], vd {{#X}} -> ("#", "X"),
    {{furigana:X}} -> ("", "X")."""
    return [(dau, ten if dau else ten.rsplit(":", 1)[-1])
            for dau, ten in _RE_NHAN.findall(_RE_CHU_THICH.sub("", qfmt))]


def _trong(mau, co):
    """Mặt trước (_doc_mau) không hiện trường nào khi chỉ các trường `co` có nội dung (chữ gõ sẵn trong mẫu không
    tính)."""
    hien = [True]
    for dau, ten in mau:
        if dau == "/":
            hien.pop()
        elif dau:
            hien.append(hien[-1] and (ten in co) == (dau == "#"))
        elif hien[-1] and ten in co:
            return False
    return True


def _dem_the_trong(kieu, cac_note, the):
    """{tên trường: số thẻ đang có mà làm trống trường đó thì trống mặt trước}. Kiểu cloze: không xét."""
    if kieu["type"] != 0:
        return {}
    ten = [f["name"] for f in kieu["flds"]]
    mau = {t["ord"]: _doc_mau(t["qfmt"]) for t in kieu["tmpls"]}
    can = {so: {t for _, t in m} for so, m in mau.items()}  # các tên có trong mặt trước
    nho, ra = {}, {}  # nho: (loại thẻ, các tên có nội dung) -> các trường giữ cho thẻ khỏi trống
    for nid, tags, truong in cac_note:
        co = {t for t, chu in zip(ten, truong) if not _RE_NHU_TRONG.fullmatch(chu)} | _LUON_CO
        if tags.strip():
            co.add("Tags")
        for so in the.get(nid, ()):
            khoa = (so, frozenset(co & can[so]))
            if khoa not in nho:
                nho[khoa] = [] if _trong(mau[so], khoa[1]) else [
                    t for t in khoa[1] if t in ten and _trong(mau[so], khoa[1] - {t})]
            for t in nho[khoa]:
                ra[t] = ra.get(t, 0) + 1
    return ra


def thong_ke(col, nids):
    """[Truong] mọi trường của các note `nids`: kiểu nhiều note trước, theo thứ tự trường trong kiểu note."""
    ds = ids2str(nids)
    theo_kieu, the = {}, {}
    for nid, mid, tags, flds in col.db.all(f"select id, mid, tags, flds from notes where id in {ds}"):
        theo_kieu.setdefault(mid, []).append((nid, tags, flds.split("\x1f")))
    for nid, so in col.db.all(f"select nid, ord from cards where nid in {ds}"):
        the.setdefault(nid, []).append(so)
    gop = {}  # tên trường (casefold) -> [các mục của Truong]
    for mid, cac_note in sorted(theo_kieu.items(), key=lambda x: -len(x[1])):
        kieu = col.models.get(mid)
        muc = [gop.setdefault(f["name"].casefold(), [f["name"], 0, "", [], 0]) for f in kieu["flds"]]
        muc[vi_tri_sap_xep(kieu)][3].append(kieu["name"])
        for _nid, _tags, truong in cac_note:
            for m, chu in zip(muc, truong):
                if chu:
                    m[1] += 1
                    m[2] = m[2] or _vi_du(chu)
        for ten, so_the in _dem_the_trong(kieu, cac_note, the).items():
            gop[ten.casefold()][4] += so_the
    return [Truong(*m) for m in gop.values()]


class KetQua(NamedTuple):
    changes: OpChanges
    so_note: int  # note đã làm trống


def ghi(col, nids, ten):
    """Làm trống trường `ten` ở các note `nids` trong một bước hoàn tác; note không có trường đó, hoặc trường đã trống,
    thì bỏ qua. Không note nào có gì để xoá thì không ghi gì. Trả KetQua."""
    vt, can = {}, []
    for nid, mid, flds in col.db.all(f"select id, mid, flds from notes where id in {ids2str(nids)}"):
        if mid not in vt:
            vt[mid] = vi_tri(col.models.get(mid), ten)
        if vt[mid] is not None and flds.split("\x1f")[vt[mid]]:
            can.append(nid)
    if not can:
        return KetQua(OpChanges(), 0)
    pos = col.add_custom_undo_entry(f"{TEN_HOAN_TAC} {ten}")
    # lệnh Find and Replace của Anki: nhanh hơn update_notes khoảng 20 lần
    kq = col.find_and_replace(note_ids=can, search="(?s).+", replacement="", regex=True, field_name=ten,
                              match_case=False)
    return KetQua(col.merge_undo_entries(pos), kq.count)
