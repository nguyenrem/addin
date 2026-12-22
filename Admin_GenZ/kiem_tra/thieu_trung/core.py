"""Phần xử lý chính (không dùng giao diện): đối chiếu note của các loại JP_VN, VN_JP và JP_LS với nhau.

Note của một loại: note có thẻ loại đó (tuong_ung.loai.tim_loai: note từ trong hệ thống), hoặc mang tag của loại
(note chưa Sinh thẻ, vd note mới nhập tag JP_VN). Note loại A thiếu loại B khi nó không có ở loại B (không có thẻ
loại B). Hai note khác nhau của cùng một loại là bản trùng khi có ít nhất một trường ghép trùng nội dung, và không
trường ghép nào cả hai cùng có dữ liệu mà lại khác nhau. Trường chứa media được so theo tên file.
"""

import html
import re
import unicodedata
from typing import NamedTuple

from anki.utils import ids2str

from ...tuong_ung.loai import tim_loai

_RE_MEDIA = re.compile(
    r"\[sound:([^\]]+)\]|\bsrc\s*=\s*[\"']?([^\"'\s>]+)", re.IGNORECASE
)
_RE_THE_HTML = re.compile(r"<[^>]*>")
_RE_KHOANG_TRANG = re.compile(r"\s+")


class GhiChu(NamedTuple):
    nid: int
    khoa: dict  # {tên trường ghép: khoá}, chỉ gồm trường có dữ liệu
    hien_thi: list  # chữ của các trường hiển thị, đã bỏ HTML


class KetQua(NamedTuple):
    so: dict  # loại -> số note
    thieu: dict  # loại -> [(GhiChu, [loại khác note không có])]
    trung: dict  # loại -> [[GhiChu]] các nhóm trùng nhau trong cùng loại


def _gon(text):
    text = unicodedata.normalize("NFC", html.unescape(text))
    return _RE_KHOANG_TRANG.sub(" ", text).strip()


def lay_khoa(noi_dung):
    """Khoá so sánh của một trường: tên file media nếu có, không thì phần chữ."""
    media = {_gon(a or b) for a, b in _RE_MEDIA.findall(noi_dung)}
    media.discard("")
    if media:
        return "|".join(sorted(media))
    return _gon(_RE_THE_HTML.sub("", noi_dung))


def _vi_tri_truong(kieu, ten_truong):
    """{tên trường: vị trí của nó} trong kiểu ghi chú `kieu`, bỏ tên không có."""
    if not kieu:
        return {}
    theo_ten = {f["name"].casefold(): i for i, f in enumerate(kieu["flds"])}
    return {t: theo_ten[t.casefold()] for t in ten_truong if t.casefold() in theo_ten}


def _lay(cac_truong, i):
    return cac_truong[i] if i is not None and i < len(cac_truong) else ""


def _doc(col, loai, truong_ghep, truong_hien_thi):
    """Đọc mọi note của `loai` (có thẻ loại đó, hoặc mang tag của nó) thành [GhiChu], theo thứ tự tạo."""
    nids = col.find_notes(f"({tim_loai(loai)}) OR tag:{loai}")
    if not nids:
        return []
    vi_tri = {}  # mid -> (vị trí trường ghép, vị trí trường hiển thị)
    ket_qua = []
    for nid, mid, flds in col.db.all(
        f"select id, mid, flds from notes where id in {ids2str(nids)} order by id"
    ):
        if mid not in vi_tri:
            kieu = col.models.get(mid)
            vi_tri[mid] = (
                _vi_tri_truong(kieu, truong_ghep),
                _vi_tri_truong(kieu, truong_hien_thi),
            )
        vt_ghep, vt_hien = vi_tri[mid]
        cac_truong = flds.split("\x1f")
        khoa = {t: lay_khoa(_lay(cac_truong, i)) for t, i in vt_ghep.items()}
        hien_thi = [
            _gon(_RE_THE_HTML.sub(" ", _lay(cac_truong, vt_hien.get(t))))
            for t in truong_hien_thi
        ]
        ket_qua.append(GhiChu(nid, {t: k for t, k in khoa.items() if k}, hien_thi))
    return ket_qua


def _ghep_duoc(a, b):
    """Hai ghi chú khác nhau, và trường nào cả hai cùng có dữ liệu thì giống nhau.
    Điều kiện trùng ít nhất một trường do việc tra chỉ mục bảo đảm."""
    return a.nid != b.nid and all(
        a.khoa[t] == b.khoa[t] for t in a.khoa.keys() & b.khoa.keys()
    )


def _chi_muc(ds):
    """(tên trường, khoá) -> [vị trí trong `ds`]."""
    chi_muc = {}
    for i, g in enumerate(ds):
        for cap in g.khoa.items():
            chi_muc.setdefault(cap, []).append(i)
    return chi_muc


def _ung_vien(g, chi_muc):
    return {j for cap in g.khoa.items() for j in chi_muc.get(cap, ())}


def _nhom_trung(ds):
    """Gom các ghi chú trong `ds` ghép được với nhau thành nhóm (chỉ nhóm ≥ 2)."""
    chi_muc = _chi_muc(ds)
    cha = list(range(len(ds)))

    def goc(i):
        while cha[i] != i:
            cha[i] = cha[cha[i]]
            i = cha[i]
        return i

    for i, g in enumerate(ds):
        for j in _ung_vien(g, chi_muc):
            if _ghep_duoc(g, ds[j]):
                cha[goc(i)] = goc(j)
    nhom = {}
    for i, g in enumerate(ds):
        nhom.setdefault(goc(i), []).append(g)
    return [n for n in nhom.values() if len(n) > 1]


def doi_chieu(col, cac_tag, truong_ghep, truong_hien_thi):
    """Đối chiếu các loại trong `cac_tag` (vd JP_VN, VN_JP, JP_LS): note thiếu loại nào, và các nhóm trùng trong
    từng loại."""
    doc = {t: _doc(col, t, truong_ghep, truong_hien_thi) for t in cac_tag}
    co = {t: {g.nid for g in doc[t]} for t in cac_tag}
    thieu = {
        t: [(g, ds) for g in doc[t] if (ds := [k for k in cac_tag if k != t and g.nid not in co[k]])]
        for t in cac_tag
    }
    return KetQua(
        {t: len(doc[t]) for t in cac_tag},
        thieu,
        {t: _nhom_trung(doc[t]) for t in cac_tag},
    )
