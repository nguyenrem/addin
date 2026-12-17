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


class ChiaCau(NamedTuple):
    cau: list  # [{tag: nid}]: mỗi câu một nhóm note ghép cặp được với nhau, mỗi tag một note
    loai: dict  # {nid: tag} mọi note mang một trong các tag (kể cả note ngoài câu)
    khoa: dict  # {nid: {tên trường ghép: khoá}} các note có dữ liệu ở trường ghép
    khong_khoa: list  # [nid] note trống mọi trường ghép: không ghép được với note nào
    trung: list  # [(nid, nid đã có)]: note cùng câu, cùng tag với một note đã có
    mo_ho: list  # [nid] note khớp nhiều câu không gộp được với nhau


def chia_cau(col, tags, ten_truong):
    """Chia các note mang một trong `tags` thành câu: các note ghép cặp được với nhau (như tim_ghi_chu_doi) vào một
    nhóm, mỗi tag một note. Note mang nhiều tag tính theo tag đứng trước; xét note theo thứ tự tag rồi nid (JP_VN
    trước). Note khớp hai câu rời (vd JP_LS chung Audio_JP với câu này, Audio_VN với câu kia) thì gộp hai câu, nếu
    chúng không lệch nhau (như dong_bo_tuong_ung). Note trùng (câu khớp đã có note cùng tag) và note khớp nhiều câu
    không gộp được thì đứng ngoài, không vào câu nào."""
    loai = {}
    for t in tags:
        for n in col.find_notes(f'"tag:{t}"'):
            loai.setdefault(n, t)
    khoa = dict(_doc_khoa(col, list(loai), ten_truong))
    thu_tu = {t: i for i, t in enumerate(tags)}
    cau, khoa_cau, chi_muc = [], [], {}  # chi_muc: (tên trường, khoá) -> {vị trí câu}
    trung, mo_ho = [], []
    for n in sorted(khoa, key=lambda n: (thu_tu[loai[n]], n)):
        t, k = loai[n], khoa[n]
        khop = sorted(u for u in {u for cap in k.items() for u in chi_muc.get(cap, ())} if _khong_lech(k, khoa_cau[u]))
        co_tag = [u for u in khop if t in cau[u]]
        if co_tag:
            trung.append((n, cau[co_tag[0]][t]))
            continue
        if any(cau[a].keys() & cau[b].keys() or not _khong_lech(khoa_cau[a], khoa_cau[b])
               for i, a in enumerate(khop) for b in khop[i + 1:]):
            mo_ho.append(n)
            continue
        if khop:
            u = khop[0]
            for v in khop[1:]:  # gộp các câu rời vào câu đầu
                cau[u].update(cau[v])
                khoa_cau[u].update(khoa_cau[v])
                for cap in khoa_cau[v].items():
                    chi_muc[cap].discard(v)
                    chi_muc[cap].add(u)
                cau[v] = {}
        else:
            u = len(cau)
            cau.append({})
            khoa_cau.append({})
        cau[u][t] = n
        khoa_cau[u].update(k)
        for cap in k.items():
            chi_muc.setdefault(cap, set()).add(u)
    khong_khoa = sorted(n for n in loai if n not in khoa)
    return ChiaCau([c for c in cau if c], loai, khoa, khong_khoa, trung, mo_ho)


def tim_ghi_chu_doi(col, tag_goc, tag_dich, dieu_kien, ten_truong, nids_goc=None):
    """Tìm ghi chú mang `tag_dich` ứng với các ghi chú mang `tag_goc` thoả
    `dieu_kien` (cú pháp tìm kiếm của Anki, ví dụ "(rated:1:1 or rated:1:2)"),
    ghép cặp theo các trường có tên trong `ten_truong`.
    nids_goc: id ghi chú gốc đã chọn sẵn (vd tab Tìm tương ứng: đã lọc theo điểm, thêm từ của thẻ kanji), dùng thay
    cho tìm theo `tag_goc` + `dieu_kien`.
    """
    if nids_goc is None:
        dieu_kien = (dieu_kien or "").strip()
        nids_goc = list(col.find_notes(f"tag:{tag_goc}" + (f" ({dieu_kien})" if dieu_kien else "")))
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
