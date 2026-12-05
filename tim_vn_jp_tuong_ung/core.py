"""Phần xử lý chính (không dùng giao diện): tìm ghi chú tương ứng giữa hai tag.

Hai ghi chú là một cặp khi:
  - có ít nhất một trường ghép (theo tên, ví dụ Audio_JP) trùng nội dung, và
  - không trường ghép nào cả hai cùng có dữ liệu mà lại khác nhau.
Trường chứa media ([sound:...] hoặc src="...") được so theo tên file,
trường chữ được so sau khi bỏ HTML và khoảng trắng thừa.
"""

import html
import re
import unicodedata
from typing import NamedTuple

from anki.utils import ids2str

_RE_MEDIA = re.compile(
    r"\[sound:([^\]]+)\]|\bsrc\s*=\s*[\"']?([^\"'\s>]+)", re.IGNORECASE
)
_RE_THE_HTML = re.compile(r"<[^>]*>")
_RE_KHOANG_TRANG = re.compile(r"\s+")


class KetQua(NamedTuple):
    nids: list  # id các ghi chú đích tìm được
    so_goc: int  # số ghi chú gốc thoả điều kiện
    so_goc_co_du_lieu: int  # trong đó: số ghi chú có dữ liệu ở trường ghép
    so_goc_co_cap: int  # trong đó: số ghi chú tìm được cặp
    nids_goc: list = []  # id các ghi chú gốc thoả điều kiện
    cap: dict = {}  # id ghi chú gốc -> [id ghi chú đích tương ứng]


def _gon(text: str) -> str:
    text = unicodedata.normalize("NFC", html.unescape(text))
    return _RE_KHOANG_TRANG.sub(" ", text).strip()


def lay_khoa(noi_dung: str) -> str:
    """Khoá so sánh của một trường: tên file media nếu có, không thì phần chữ."""
    media = {_gon(a or b) for a, b in _RE_MEDIA.findall(noi_dung)}
    media.discard("")
    if media:
        return "|".join(sorted(media))
    return _gon(_RE_THE_HTML.sub("", noi_dung))


def _vi_tri_truong(col, mid, ten_truong):
    """{tên trường ghép: vị trí của nó} trong kiểu ghi chú `mid`."""
    kieu = col.models.get(mid)
    if not kieu:
        return {}
    theo_ten = {f["name"].casefold(): i for i, f in enumerate(kieu["flds"])}
    return {
        ten: theo_ten[ten.casefold()]
        for ten in ten_truong
        if ten.casefold() in theo_ten
    }


def _doc_khoa(col, nids, ten_truong):
    """[(nid, {tên trường: khoá})], bỏ ghi chú trống hết các trường ghép."""
    if not nids:
        return []
    vi_tri_theo_kieu = {}
    ket_qua = []
    for nid, mid, flds in col.db.all(
        f"select id, mid, flds from notes where id in {ids2str(nids)}"
    ):
        if mid not in vi_tri_theo_kieu:
            vi_tri_theo_kieu[mid] = _vi_tri_truong(col, mid, ten_truong)
        cac_truong = flds.split("\x1f")
        khoa = {}
        for ten, i in vi_tri_theo_kieu[mid].items():
            if i < len(cac_truong):
                k = lay_khoa(cac_truong[i])
                if k:
                    khoa[ten] = k
        if khoa:
            ket_qua.append((nid, khoa))
    return ket_qua


def _khong_lech(a, b):
    """Trường nào cả hai cùng có dữ liệu thì phải giống nhau."""
    return all(a[ten] == b[ten] for ten in a.keys() & b.keys())


def tim_ghi_chu_doi(col, tag_goc, tag_dich, dieu_kien, ten_truong):
    """Tìm ghi chú mang `tag_dich` ứng với các ghi chú mang `tag_goc` thoả
    `dieu_kien` (cú pháp tìm kiếm của Anki, ví dụ "(rated:1:1 or rated:1:2)"),
    ghép cặp theo các trường có tên trong `ten_truong`.
    """
    dieu_kien = (dieu_kien or "").strip()
    tim = f"tag:{tag_goc}" + (f" ({dieu_kien})" if dieu_kien else "")
    nids_goc = list(col.find_notes(tim))
    goc = _doc_khoa(col, nids_goc, ten_truong)
    chi_muc = {}  # (tên trường, khoá) -> [vị trí trong `goc`]
    for i, (_, khoa) in enumerate(goc):
        for cap in khoa.items():
            chi_muc.setdefault(cap, []).append(i)

    tim_duoc = []
    goc_co_cap = set()
    cap = {}
    if chi_muc:
        bo_qua = set(nids_goc)  # ghi chú mang cả hai tag không tự ghép với chính nó
        nids_dich = [
            nid for nid in col.find_notes(f"tag:{tag_dich}") if nid not in bo_qua
        ]
        for nid, khoa in _doc_khoa(col, nids_dich, ten_truong):
            ung_vien = {i for cap in khoa.items() for i in chi_muc.get(cap, ())}
            khop = {i for i in ung_vien if _khong_lech(khoa, goc[i][1])}
            if khop:
                tim_duoc.append(nid)
                goc_co_cap |= khop
                for i in khop:
                    cap.setdefault(goc[i][0], []).append(nid)
    return KetQua(tim_duoc, len(nids_goc), len(goc), len(goc_co_cap), nids_goc, cap)
