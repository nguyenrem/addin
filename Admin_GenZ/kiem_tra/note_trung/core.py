"""Phần xử lý chính (không giao diện): tìm note trùng, gộp vào một note giữ và xoá bản thừa.

Hai cách so (cửa sổ chọn):
- CHU (mặc định): note từ (kieu_note_tu, vd Japanese_JP-VN, Japanese_Sentence) cùng kiểu, cùng chữ Nhật và cùng cách
  đọc. Chữ Nhật = truong_tu (Japan; trống thì truong_doc_tu bỏ furigana), chuẩn NFKC, bỏ HTML / âm thanh / dấu câu /
  khoảng trắng. Cách đọc = truong_doc_tu (Expression) đọc theo luật furigana của Anki (gốc = chữ từ dấu cách trước tới
  "["); còn kanji không furigana = chưa biết cách đọc: khớp khi chữ đó chỉ có một cách đọc (có từ hai cách: không gộp).
  Bản dịch khác chữ vẫn là trùng. Bỏ qua câu ví dụ ngữ pháp (gm_tag_vd, EX_GM: nhập theo bảng, tab Ngữ pháp dùng). Câu
  nghe (cau_uu_tien_tag, mặc định 聴解 Video) chỉ trùng với câu cùng bài (tag con đầu tiên, vd 聴解::2026-05-23::01, như
  ngữ cảnh câu nghe): mỗi bài một đoạn ghi âm, gộp thì bài kia hụt câu; câu nghe chưa có tag con không gộp.
- HET: cùng kiểu note (mọi kiểu) và mọi trường giống nhau từng kí tự. Tag và lịch ôn không tính.
Các loại thẻ của một note (JP_VN / VN_JP / JP_LS) là một note, không phải trùng.

Note nên giữ đứng đầu nhóm: nhiều lượt ôn nhất, rồi note trong hệ thống (trường điều khiển VN_JP / JP_LS có dữ liệu),
rồi nhiều trường có dữ liệu nhất, rồi tạo trước.

Gộp: mỗi nhóm giữ một note; tag của note bị xoá gộp vào note giữ; cách CHU: trường trống của note giữ lấy nội dung từ
note bị xoá (theo thứ tự trong nhóm; trường điều khiển cũng vậy), thẻ loại note giữ chưa có (vd VN_JP / JP_LS khi note
giữ chưa vào hệ thống) của note bị xoá chuyển sang note giữ: giữ lịch ôn và deck, Anki không sinh thẻ mới; danh sách
data-nid="…" (dòng Note_ của thẻ kanji…) trỏ tới note bị xoá đổi sang note giữ; rồi xoá. Tất cả là một bước Undo.
"""

import html
import re
import time
import unicodedata
from typing import NamedTuple, Optional

from anki.collection import OpChanges
from anki.errors import NotFoundError
from anki.utils import ids2str

from ... import chung
from ...tuong_ung import loai, ngu_canh

CHU, HET = "chu", "het"  # cách so: cùng chữ Nhật + cách đọc (note từ) / trùng hệt mọi trường
TEN_HOAN_TAC = {CHU: "Gộp note trùng", HET: "Xoá note trùng"}
NGHE = ("聴解", "Video")  # mặc định cau_uu_tien_tag: tag câu nghe
_RE_NID = re.compile(r'(data-nid=")([\d,]*)(")')
_RE_THE_HTML = re.compile(r"<[^>]*>|\[sound:[^\]]*\]")
_RE_KHOANG_TRANG = re.compile(r"\s+")
_RE_HTML = re.compile(r"<[^>]*>")
_RE_AM = re.compile(r"\[sound:[^\]]*\]")
_RE_NHUNG = re.compile(r"<(?:img|video|audio|iframe|object|embed)\b", re.I)  # chỉ có ảnh / video vẫn là có dữ liệu
_RE_FURI = re.compile(r" ?([^ >]+?)\[(.+?)\]")  # như furigana của Anki: gốc = chữ từ dấu cách trước tới "["
_RE_NGOAC = re.compile(r"\[[^\]]*\]")
_RE_DAU = re.compile(r"[\s、。，．,.!！?？・･「」『』【】〈〉《》（）()〜~…‥：:；;\"'“”‘’]+")
_RE_KANJI = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff々〆ヵヶ]")


class GhiChu(NamedTuple):
    nid: int
    kieu: str  # tên kiểu note
    chu: str  # cách HET: trường sắp xếp (trống thì trường đầu có chữ); CHU: trường chữ; đã bỏ HTML
    deck: str  # deck gốc (thẻ đang ở deck lọc: deck trước khi vào lọc)
    so_the: int
    luot_on: int
    tags: str
    doc: str = ""  # cách CHU: cách đọc theo furigana (trống: chưa có furigana)
    nghia: str = ""  # cách CHU: nghĩa tiếng Việt (Mean_VI), đã bỏ HTML


class _Kieu(NamedTuple):  # một kiểu note từ: tên, vị trí trường chữ / đọc / nghĩa (None: không có), trường điều khiển
    ten: str
    chu: Optional[int]
    doc: Optional[int]
    nghia: Optional[int]
    dk: tuple


def _gon(noi_dung):
    return _RE_KHOANG_TRANG.sub(" ", html.unescape(_RE_THE_HTML.sub(" ", noi_dung))).strip()


def _tho(noi_dung):
    """Chữ để so: bỏ âm thanh, thẻ HTML (không chèn dấu cách: furigana không lệch), &nbsp; thành dấu cách."""
    return html.unescape(_RE_HTML.sub("", _RE_AM.sub("", noi_dung))).replace("\xa0", " ")


def co_du_lieu(noi_dung):
    """Trường có dữ liệu: còn chữ, [sound:…] hay ảnh / video sau khi bỏ thẻ HTML và khoảng trắng."""
    if _RE_NHUNG.search(noi_dung):
        return True
    return bool(_RE_KHOANG_TRANG.sub("", html.unescape(_RE_HTML.sub("", noi_dung)).replace("\xa0", "")))


def khoa_chu(noi_dung):
    """Khoá chữ Nhật: NFKC, bỏ HTML / âm thanh / dấu câu / khoảng trắng."""
    return _RE_DAU.sub("", unicodedata.normalize("NFKC", _tho(noi_dung)))


def cach_doc(noi_dung):
    """Cách đọc theo furigana kiểu Anki (日本[にほん] 語[ご] -> にほんご), bỏ dấu câu / khoảng trắng; None nếu còn kanji
    không có furigana (chưa biết cách đọc)."""
    s = _RE_FURI.sub(lambda m: m.group(2), unicodedata.normalize("NFKC", _tho(noi_dung)))
    s = _RE_DAU.sub("", s)
    return None if _RE_KANJI.search(s) else s


def ngay_tao(nid):
    return time.strftime("%d/%m/%Y", time.localtime(nid / 1000))


def _the_va_on(col, nids):
    """{nid: [deck gốc của từng thẻ]}, {nid: số lượt ôn}."""
    ds = ids2str(nids)
    dids = {}
    for nid, did in col.db.all(f"select nid, iif(odid, odid, did) from cards where nid in {ds} order by nid, ord"):
        dids.setdefault(nid, []).append(did)
    on = dict(col.db.all(
        f"select c.nid, count(*) from revlog r join cards c on c.id = r.cid where c.nid in {ds} group by c.nid"))
    return dids, on


def _ten_deck(col, dids, nho):
    for d in dids:
        if d not in nho:
            nho[d] = col.decks.name(d)
    return ", ".join(dict.fromkeys(nho[d] for d in dids))


def tim(col):
    """Cách HET: mọi nhóm note trùng hệt (≥ 2 note): [[GhiChu]]. Note nên giữ đứng đầu nhóm: nhiều lượt ôn nhất,
    bằng nhau thì note tạo trước."""
    hang = col.db.all(
        "select n.id, n.mid, n.flds, n.tags from notes n join"
        " (select mid, flds from notes group by mid, flds having count(*) > 1) d"
        " on n.mid = d.mid and n.flds = d.flds"
    )
    if not hang:
        return []
    dids, on = _the_va_on(col, [h[0] for h in hang])
    kieu, nhom, nho = {}, {}, {}
    for nid, mid, flds, tags in hang:
        if mid not in kieu:
            m = col.models.get(mid)
            kieu[mid] = (m["name"], m["sortf"]) if m else (str(mid), 0)
        ten, sf = kieu[mid]
        truong = flds.split("\x1f")
        chu = _gon(truong[sf]) if sf < len(truong) else ""
        chu = chu or next((c for c in map(_gon, truong) if c), "")
        d = dids.get(nid, [])
        nhom.setdefault((mid, flds), []).append(
            GhiChu(nid, ten, chu, _ten_deck(col, d, nho), len(d), on.get(nid, 0), tags.strip()))
    ra = [sorted(n, key=lambda g: (-g.luot_on, g.nid)) for n in nhom.values()]
    ra.sort(key=lambda n: (n[0].kieu, n[0].chu, n[0].nid))
    return ra


def _cac_kieu(col, c):
    """{mid: _Kieu} của các kiểu note từ có trường chữ hoặc trường đọc."""
    t_chu = str(c.get("truong_tu") or "Japan").strip()
    t_doc = str(c.get("truong_doc_tu") or "Expression").strip()
    ra = {}
    for m in loai.cac_kieu(c, col):
        vt = {f["name"]: i for i, f in enumerate(m["flds"])}
        if t_chu in vt or t_doc in vt:
            ra[m["id"]] = _Kieu(m["name"], vt.get(t_chu), vt.get(t_doc), vt.get("Mean_VI"),
                                tuple(vt[t] for t in loai.TRUONG_DK if t in vt))
    return ra


def _nghe(c):
    v = c.get("cau_uu_tien_tag")
    ds = v.split() if isinstance(v, str) else list(v or [])
    return [str(t).strip() for t in ds if str(t).strip()] or list(NGHE)


def _khoa(k, truong, tags, nid, tvd, nghe):
    """(chữ, cách đọc | None, bài) của một note từ; None: không xét (câu ví dụ ngữ pháp / không có chữ Nhật)."""
    if tvd and ngu_canh.co_tag(tags, tvd):
        return None
    chu = khoa_chu(truong[k.chu]) if k.chu is not None else ""
    if not chu and k.doc is not None:
        chu = khoa_chu(_RE_NGOAC.sub("", truong[k.doc]))
    if not chu:
        return None
    bai = ngu_canh.nhom_cua(tags, nghe)
    if bai is not None:
        bai = bai.casefold()
    elif any(ngu_canh.co_tag(tags, t) for t in nghe):
        bai = f"#{nid}"  # câu nghe chưa có bài (tag con): không gộp với câu nào
    return chu, (cach_doc(truong[k.doc]) if k.doc is not None else None), bai


def tim_cung_chu(col, c=None):
    """Cách CHU: mọi nhóm note từ cùng chữ Nhật + cách đọc (≥ 2 note): [[GhiChu]], note nên giữ đứng đầu nhóm.
    c: config phần tuong_ung (None: đọc config)."""
    c = c if c is not None else chung.cau_hinh("tuong_ung")
    kieu = _cac_kieu(col, c)
    if not kieu:
        return []
    tvd, nghe = loai.tag_vd(c), _nghe(c)
    theo = {}
    for nid, mid, flds, tags in col.db.all(f"select id, mid, flds, tags from notes where mid in {ids2str(kieu)}"):
        truong = flds.split("\x1f")
        kh = _khoa(kieu[mid], truong, tags.split(), nid, tvd, nghe)
        if kh:
            theo.setdefault((mid, kh[0], kh[2]), []).append((nid, mid, kh[1], truong, tags))
    nhom = []
    for v in theo.values():
        if len(v) < 2:
            continue
        theo_doc = {}
        for x in v:
            if x[2] is not None:
                theo_doc.setdefault(x[2], []).append(x)
        if len(theo_doc) <= 1:
            nhom.append(v)
            continue
        # chữ có nhiều cách đọc (何[なに] / 何[なん]…): mỗi cách một nhóm; note chưa có furigana không biết thuộc cách
        # nào: không gộp
        nhom += [g for g in theo_doc.values() if len(g) > 1]
    if not nhom:
        return []
    dids, on = _the_va_on(col, [x[0] for g in nhom for x in g])
    nho, ra = {}, []
    for g in nhom:
        ds = []
        for nid, mid, doc, truong, tags in g:
            k = kieu[mid]
            d = dids.get(nid, [])
            chu = _gon(truong[k.chu]) if k.chu is not None else ""
            chu = chu or (_gon(_RE_NGOAC.sub("", truong[k.doc])) if k.doc is not None else "")
            gc = GhiChu(nid, k.ten, chu, _ten_deck(col, d, nho), len(d), on.get(nid, 0), tags.strip(), doc or "",
                        _gon(truong[k.nghia]) if k.nghia is not None else "")
            he = any(co_du_lieu(truong[i]) for i in k.dk)
            ds.append(((-gc.luot_on, not he, -sum(map(co_du_lieu, truong)), nid), gc))
        ds.sort(key=lambda x: x[0])
        ra.append([gc for _, gc in ds])
    ra.sort(key=lambda n: (n[0].kieu, n[0].chu, n[0].nid))
    return ra


def _doi_nid(danh_sach, doi):
    """"1,2,3" với 2 -> 1: "1,3" (bỏ trùng, giữ thứ tự)."""
    nids = (doi.get(int(x), int(x)) for x in danh_sach.split(",") if x)
    return ",".join(dict.fromkeys(str(n) for n in nids))


def _kiem_cung_chu(col, c):
    """Hàm (note giữ, note xoá) -> còn cùng nhóm cách CHU không (đọc lại lúc gộp: note có thể vừa sửa)."""
    kieu = _cac_kieu(col, c)
    tvd, nghe = loai.tag_vd(c), _nghe(c)

    def khoa(n):
        k = kieu.get(n.mid)
        return _khoa(k, n.fields, n.tags, n.id, tvd, nghe) if k else None

    def cung(g, n):
        a, b = khoa(g), khoa(n)
        return (a is not None and b is not None and a[0] == b[0] and a[2] == b[2]
                and (a[1] is None or b[1] is None or a[1] == b[1]))

    return cung


def _gop(col, cap, cung, dien, ten_hoan_tac):
    """cap: [(nid giữ, [nid xoá])]; cung(note giữ, note xoá): còn trùng không; dien: ô trống của note giữ lấy từ note
    xoá, thẻ loại note giữ chưa có (vd VN_JP / JP_LS khi note giữ chưa vào hệ thống) của note xoá chuyển sang note giữ
    (giữ lịch ôn và deck; note xoá đầu tiên có loại đó, theo thứ tự). Note đã mất / không còn trùng với note giữ (vừa
    sửa) / là note giữ của cặp khác thì bỏ qua.
    Trả (OpChanges, số note xoá, số note sửa data-nid, số note bỏ qua, số ô đã điền, số thẻ đã chuyển)."""
    doi, sua, bo_qua, so_o = {}, {}, 0, 0  # nid xoá -> nid giữ; nid -> note cần ghi
    cac_giu = {giu for giu, _ in cap}
    nhan = {}  # nid giữ -> [nid xoá đã nhận, theo thứ tự]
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
            if x in cac_giu or x in doi or n.mid != g.mid or not cung(g, n):
                bo_qua += 1
                continue
            doi[x] = giu
            nhan.setdefault(giu, []).append(x)
            for t in n.tags:
                if t.casefold() not in co:
                    co.add(t.casefold())
                    g.tags.append(t)
                    them = True
            if dien:
                for i, b in enumerate(n.fields[: len(g.fields)]):
                    if not co_du_lieu(g.fields[i]) and co_du_lieu(b):
                        g.fields[i] = b
                        so_o += 1
                        them = True
        if them:
            sua[giu] = g
    if not doi:
        return OpChanges(), 0, 0, bo_qua, 0, 0
    chuyen = []  # thẻ của note xoá sang note giữ
    if dien:
        co_ord, the_xoa = {}, {}
        for nid, o in col.db.all(f"select nid, ord from cards where nid in {ids2str(nhan)}"):
            co_ord.setdefault(nid, set()).add(o)
        for cid, nid, o in col.db.all(f"select id, nid, ord from cards where nid in {ids2str(doi)} order by ord, id"):
            the_xoa.setdefault(nid, []).append((cid, o))
        for giu, cac in nhan.items():
            da = co_ord.setdefault(giu, set())
            for x in cac:
                for cid, o in the_xoa.get(x, []):
                    if o not in da:
                        da.add(o)
                        the = col.get_card(cid)
                        the.nid = giu
                        chuyen.append(the)
    so_kj = 0
    # note giữ vừa nhận ô có data-nid (từ note xoá) chưa có trong DB: xét cả chúng
    cac = dict.fromkeys(list(col.db.list("select id from notes where flds like '%data-nid=%'")) + list(sua))
    for nid in cac:
        if nid in doi:
            continue
        n = sua.get(nid) or col.get_note(nid)
        moi = [_RE_NID.sub(lambda m: m[1] + _doi_nid(m[2], doi) + m[3], f) for f in n.fields]
        if moi != n.fields:
            n.fields = moi
            sua[nid] = n
            so_kj += 1
    pos = col.add_custom_undo_entry(ten_hoan_tac)
    if chuyen:  # trước khi ghi note: note giữ đã có thẻ loại đó thì Anki không sinh thẻ mới
        col.update_cards(chuyen)
    if sua:
        col.update_notes(list(sua.values()))
    col.remove_notes(list(doi))
    return col.merge_undo_entries(pos), len(doi), so_kj, bo_qua, so_o, len(chuyen)


def xoa(col, cap):
    """Cách HET: cap [(nid giữ, [nid xoá])]; note xoá phải còn trùng hệt note giữ. Tag gộp, data-nid đổi, xoá.
    Trả (OpChanges, số note xoá, số note sửa data-nid, số note bỏ qua, 0, 0)."""
    return _gop(col, cap, lambda g, n: n.fields == g.fields, False, TEN_HOAN_TAC[HET])


def gop(col, cap, c=None):
    """Cách CHU: cap [(nid giữ, [nid xoá theo thứ tự nhóm])]; note xoá phải còn cùng chữ + cách đọc với note giữ. Tag
    gộp, ô trống của note giữ điền từ note xoá, thẻ loại note giữ chưa có chuyển sang note giữ, data-nid đổi, xoá.
    c: config phần tuong_ung (None: đọc config).
    Trả (OpChanges, số note xoá, số note sửa data-nid, số note bỏ qua, số ô đã điền, số thẻ đã chuyển)."""
    c = c if c is not None else chung.cau_hinh("tuong_ung")
    return _gop(col, cap, _kiem_cung_chu(col, c), True, TEN_HOAN_TAC[CHU])
