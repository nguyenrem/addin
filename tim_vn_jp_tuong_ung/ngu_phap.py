"""Thẻ ngữ pháp (kiểu note gm_kieu_note, mặc định Japanese_GM; mỗi note một điểm ngữ pháp): liên kết câu ví dụ.
Phần lõi, không giao diện (hộp liên kết: hop_lien_ket.py).

Liên kết chỉ lưu trong trường gm_truong_vd (mặc định Note_) của note ngữ pháp: khối <div class="gm-vd"> do add-on
ghi (chữ người dùng tự ghi ngoài khối giữ nguyên), mỗi câu một dòng
  <span data-nid="1,2,3" data-bt="ちゅう">Expression của câu, furigana thành <ruby></span>
- data-nid: mọi note của câu (JP_VN, VN_JP, JP_LS ghép cặp được với nhau, core.chia_cau; JP_VN trước): mẫu thẻ bấm
  dòng thì pycmd("kjtu:1,2,3") mở Preview như Note_ thẻ JP_KJ; còn một note là tìm lại được câu.
- data-bt: biến thể (không bắt buộc), vd ちゅう / じゅう của "N + 中 (ちゅう / じゅう)": mẫu thẻ tô màu, lọc theo biến thể.
Không gắn tag, không sửa note câu. Mỗi lần ghi một note ngữ pháp thì dựng lại cả khối: chữ theo Expression hiện tại
của câu, nid theo câu hiện tại (vd vừa Sinh thẻ thêm VN_JP), câu trùng gộp một dòng, câu đã xoá hết note thì bỏ.
"""

import html
import re
import unicodedata
from typing import NamedTuple

from anki.collection import OpChanges
from anki.utils import ids2str

from .core import chia_cau
from .hop_thoai_chung import cac_loai, chu_thuan
from .kanji import addon_the_kanji

LOP = "gm-vd"  # lớp khối add-on ghi trong Note_ của note ngữ pháp
TEN_HOAN_TAC = "Liên kết ngữ pháp"
KIEU_NOTE = "Japanese_GM"  # mặc định gm_kieu_note
TRUONG_VD = "Note_"  # mặc định gm_truong_vd
TRUONG_NGHIA = "Mean_VI"  # nghĩa của điểm ngữ pháp: hiện trong hộp liên kết
_RE_MO = re.compile(r'<div class="' + LOP + r'"[^>]*>', re.IGNORECASE)
_RE_DIV = re.compile(r"<div\b[^>]*>|</div\s*>", re.IGNORECASE)
_RE_DONG = re.compile(r"<span\b([^>]*)>", re.IGNORECASE)
_RE_THUOC = re.compile(r'\bdata-(nid|bt)="([^"]*)"')
_RE_BR_CUOI = re.compile(r"(?:\s|&nbsp;)*<br\s*/?>(?:\s|&nbsp;)*$", re.IGNORECASE)
_RE_NGOAC = re.compile(r"[(（]([^()（）]*)[)）]")
_RE_TACH_BT = re.compile(r"[/／・、,，;；]")
_RE_GACH = re.compile(r"[/／]")
_RE_CONG = re.compile(r"[+＋]")
_RE_XUONG_DONG = re.compile(r"<br\s*/?>|</?(?:div|p|li)\b[^>]*>", re.IGNORECASE)
_RE_THE_HTML = re.compile(r"<[^>]*>")
_RE_BO_DOC = re.compile(r"([々㐀-䶿一-鿿豈-﫿])\[[^\[\]]*\]")
# furigana 漢字[かんじ] -> <ruby> khi không có add-on Thẻ kanji (theo_tu.ruby kỹ hơn: kana đầu cách đọc, dấu câu dính)
_RE_FURI = re.compile(r" ?([々㐀-䶿一-鿿豈-﫿]+)\[([^\[\]]+)\]")
_RE_KHOI = re.compile(r"<br\s*/?>|</?(?:div|p|li|ul|ol)\b[^>]*>", re.IGNORECASE)


def _vi_tri_khoi(noi_dung):
    """(đầu, cuối) của khối gm-vd trong Note_, None nếu không có. Đếm <div> lồng nhau."""
    m = _RE_MO.search(noi_dung or "")
    if not m:
        return None
    sau = 1
    for d in _RE_DIV.finditer(noi_dung, m.end()):
        sau += -1 if d.group(0).startswith("</") else 1
        if sau == 0:
            return m.start(), d.end()
    return m.start(), len(noi_dung)


def doc_lien_ket(noi_dung):
    """Note_ của note ngữ pháp -> [(nids, biến thể)] các câu đã liên kết, theo thứ tự dòng."""
    vt = _vi_tri_khoi(noi_dung)
    if not vt:
        return []
    ra = []
    for m in _RE_DONG.finditer(noi_dung, vt[0], vt[1]):
        thuoc = dict(_RE_THUOC.findall(m.group(1)))
        nids = tuple(int(x) for x in thuoc.get("nid", "").split(",") if x.strip().isdigit())
        if nids:
            ra.append((nids, html.unescape(thuoc.get("bt", "")).strip()))
    return ra


def gop(cu, khoi):
    """Note_ mới: thay khối gm-vd cũ bằng `khoi` (khối rỗng = xoá khối, cả <br> ngay trước nó); chưa có khối: Note_
    trống -> khối, Note_ có chữ của người dùng -> giữ chữ đó, thêm <br> + khối ở cuối (như theo_tu.gop_note)."""
    cu = cu or ""
    vt = _vi_tri_khoi(cu)
    if vt:
        truoc = cu[: vt[0]] if khoi else _RE_BR_CUOI.sub("", cu[: vt[0]])
        return truoc + khoi + cu[vt[1]:]
    if not chu_thuan(cu):
        return khoi
    return cu + ("<br>" + khoi if khoi else "")


def _ruby(expression):
    tt = addon_the_kanji("theo_tu")
    if tt is not None and hasattr(tt, "ruby"):
        return tt.ruby(expression)
    chu = re.sub(r"(?:&nbsp;|\s)+", " ", _RE_KHOI.sub(" ", expression or "")).strip()
    return _RE_FURI.sub(lambda m: m.group(0) if m.group(2).startswith("sound:")
                        else f"<ruby><rb>{m.group(1)}</rb><rt>{m.group(2)}</rt></ruby>", chu)


def khoa_tim(chu):
    """Chữ để so khi tìm (ô lọc của hộp liên kết): NFKC, chữ thường, bỏ dấu cách."""
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", chu or "").casefold())


def bien_the_goi_y(ten):
    """Biến thể gợi ý theo trường tên của điểm ngữ pháp (HTML; furigana 漢字[かな] bỏ phần đọc), mỗi biến thể ≤ 12 ký tự
    (không tính chú thích trong ngoặc):
    1. ngoặc có dấu ngăn / ・ 、 , ; : các phần trong ngoặc — vd "N + 中 (ちゅう / じゅう)" -> ちゅう, じゅう; ngoặc không
       có dấu ngăn là chú thích, giữ nguyên trong biến thể — vd "Adj(i)-くない";
    2. từng dòng, các phần ngăn bằng / ngoài ngoặc: phần đầu bỏ đoạn chung phía trước (tới dấu + cuối), phần đầu không
       có + thì phần cuối bỏ đoạn chung phía sau (từ dấu + đầu) — vd "別に + V-ない / Adj-くない / N + ではない" ->
       V-ない, Adj-くない, N + ではない; "V-る / V-た + 通りに" -> V-る, V-た.
    Mẫu thẻ Japanese_JP-GM (gmGoiY, ở cả hai mặt) tính y như vậy để tô màu: sửa thì sửa cả hai."""
    chu = _RE_THE_HTML.sub("", _RE_XUONG_DONG.sub("\n", ten or "")).replace("&nbsp;", " ")
    chu = _RE_BO_DOC.sub(r"\1", html.unescape(chu))
    ra = []

    def them(x):
        x = re.sub(r"\s+", " ", x).strip()
        if x and len(_RE_NGOAC.sub("", x)) <= 12 and x not in ra:
            ra.append(x)

    for trong in _RE_NGOAC.findall(chu):
        phan = _RE_TACH_BT.split(trong)
        if len(phan) > 1:
            for x in phan:
                them(x)
    for dong in chu.split("\n"):
        phan = _RE_GACH.split(_RE_NGOAC.sub(lambda m: " " if _RE_TACH_BT.search(m.group(1)) else m.group(0), dong))
        if len(phan) < 2:
            continue
        if _RE_CONG.search(phan[0]):
            phan[0] = _RE_CONG.split(phan[0])[-1]
        elif _RE_CONG.search(phan[-1]):
            phan[-1] = _RE_CONG.split(phan[-1])[0]
        for x in phan:
            them(x)
    return ra


def kieu_gm(col, c):
    """Kiểu note ngữ pháp (dict) theo config gm_kieu_note; None nếu không có."""
    return col.models.by_name((c.get("gm_kieu_note") or KIEU_NOTE).strip())


def _vi_tri(kieu, ten):
    ten = (ten or "").casefold()
    return next((i for i, f in enumerate(kieu["flds"]) if f["name"].casefold() == ten), None)


def doc_truong(col, nids, ten):
    """{nid: nội dung trường `ten`} (kiểu note không có trường đó: trường sắp xếp), đọc thẳng bảng notes."""
    kq, vi_tri = {}, {}
    nids = list(nids)
    for i in range(0, len(nids), 5000):
        for nid, mid, flds, sfld in col.db.all(
            f"select id, mid, flds, sfld from notes where id in {ids2str(nids[i:i + 5000])}"
        ):
            if mid not in vi_tri:
                kieu = col.models.get(mid)
                vi_tri[mid] = _vi_tri(kieu, ten) if kieu else None
            cac, j = flds.split("\x1f"), vi_tri[mid]
            kq[nid] = cac[j] if j is not None and j < len(cac) else str(sfld)
    return kq


class Diem(NamedTuple):
    """Một điểm ngữ pháp (note ngữ pháp)."""

    nid: int
    ten: str  # trường từ (truong_tu, vd Japan), chữ thuần; trống thì nghĩa
    nghia: str  # Mean_VI, chữ thuần
    lk: list  # [(nids, biến thể)] các câu đã liên kết, theo thứ tự trong Note_
    bt: list  # biến thể gợi ý: theo tên (bien_the_goi_y), rồi các biến thể đã dùng


def doc_diem(col, c):
    """Mọi điểm ngữ pháp, theo tên. [] nếu chưa có kiểu note ngữ pháp."""
    kieu = kieu_gm(col, c)
    if not kieu:
        return []
    nids = col.models.nids(kieu["id"])
    ten = doc_truong(col, nids, c.get("truong_tu") or "Japan")
    nghia = doc_truong(col, nids, TRUONG_NGHIA) if _vi_tri(kieu, TRUONG_NGHIA) is not None else {}
    vd = doc_truong(col, nids, c.get("gm_truong_vd") or TRUONG_VD)
    ra = []
    for n in nids:
        t, ng = chu_thuan(ten.get(n, "")), chu_thuan(nghia.get(n, ""))
        lk = doc_lien_ket(vd.get(n, ""))
        bt = bien_the_goi_y(str(ten.get(n, "")))  # HTML: cần xuống dòng
        bt += [b for b in dict.fromkeys(b for _, b in lk) if b and b not in bt]
        ra.append(Diem(n, t or ng, ng, lk, bt))
    return sorted(ra, key=lambda d: (khoa_tim(d.ten), d.nid))


class Cau(NamedTuple):
    nids: tuple  # các note của câu, theo thứ tự loại (JP_VN trước)
    chu: str  # trường từ (truong_tu) của note đầu, chữ thuần


def chia(col, c):
    """{nid: nids câu của nó}: mọi note mang tag loại (JP_VN, VN_JP, JP_LS); note không ghép được câu nào (trống trường
    ghép, trùng, khớp nhiều câu) là câu một note."""
    tags = cac_loai(c)
    cc = chia_cau(col, tags, c.get("truong_ghep") or [])
    kq = {}
    for x in cc.cau:
        nids = tuple(x[t] for t in tags if t in x)
        for n in nids:
            kq[n] = nids
    for n in cc.loai:
        kq.setdefault(n, (n,))
    return kq


def doc_cau(col, c):
    """(các câu [Cau], mới thêm trước; {nid: vị trí câu trong danh sách})."""
    cua = chia(col, c)
    ds = sorted(set(cua.values()), key=lambda x: -max(x))
    chu = doc_truong(col, [x[0] for x in ds], c.get("truong_tu") or "Japan")
    cau = [Cau(x, chu_thuan(chu.get(x[0], ""))) for x in ds]
    return cau, {n: i for i, x in enumerate(ds) for n in x}


def _chuan(col, lk, cua):
    """Liên kết [(nids, biến thể)] theo câu hiện tại: nids = câu hiện tại của note đầu tiên còn trong `cua` ({nid: nids
    câu}); không note nào còn trong đó: các note còn trong bộ sưu tập; không còn note nào: bỏ. Câu trùng: một liên
    kết, biến thể của liên kết đầu (trống thì của liên kết sau)."""
    nids_cu = {n for nids, _ in lk for n in nids if n not in cua}
    con = set(col.db.list(f"select id from notes where id in {ids2str(nids_cu)}")) if nids_cu else set()
    moi = {}
    for nids, bt in lk:
        n = next((n for n in nids if n in cua), None)
        cau = cua[n] if n is not None else tuple(x for x in nids if x in con)
        if cau and (cau not in moi or (not moi[cau] and bt)):
            moi[cau] = moi.get(cau) or bt
    return list(moi.items())


def _dong(col, c, nids, bt):
    """Một dòng của khối: Expression (truong_doc_tu; trống thì trường từ) của note đầu, furigana thành <ruby>."""
    note = col.get_note(nids[0])
    ten_doc, ten_tu = c.get("truong_doc_tu") or "Expression", c.get("truong_tu") or "Japan"
    chu = note[ten_doc] if ten_doc in note and chu_thuan(note[ten_doc]) else (
        note[ten_tu] if ten_tu in note else note.fields[0])
    thuoc = f' data-nid="{",".join(map(str, nids))}"' + (f' data-bt="{html.escape(bt)}"' if bt else "")
    return f"<span{thuoc}>{_ruby(chu)}</span>"


def dung_khoi(col, c, lk, cua=None):
    """Các liên kết lk [(nids, biến thể)] -> khối HTML ("" nếu không còn câu nào), theo câu hiện tại (_chuan; cua
    None = đọc lại)."""
    lk = _chuan(col, lk, chia(col, c) if cua is None else cua)
    if not lk:
        return ""
    return f'<div class="{LOP}">' + "<br>".join(_dong(col, c, nids, bt) for nids, bt in lk) + "</div>"


class KetQua(NamedTuple):
    changes: OpChanges
    them: int  # số câu thêm liên kết
    doi: int  # số câu đổi biến thể
    bo: int  # số câu bỏ liên kết
    so_diem: int  # số note ngữ pháp đã ghi


def sua(col, c, viec):
    """viec: [(nid note ngữ pháp, them [nids câu], bo [nids câu], biến thể)]: liên kết các câu `them` với biến thể đó
    (câu đã liên kết: đổi biến thể), bỏ liên kết các câu `bo`; dựng lại khối của các note đó (dung_khoi). Một bước
    hoàn tác TEN_HOAN_TAC; note không đổi gì thì không ghi."""
    ten_vd = c.get("gm_truong_vd") or TRUONG_VD
    cua = chia(col, c)
    notes, so_them, so_doi, so_bo = [], 0, 0, 0
    for gm, them, bo, bt in viec:
        note = col.get_note(gm)
        if ten_vd not in note:
            raise Exception(f"Kiểu note ngữ pháp không có trường {ten_vd} (config gm_truong_vd).")
        lk = _chuan(col, doc_lien_ket(note[ten_vd]), cua)
        bt = (bt or "").strip()
        for cau in bo:
            cau = cua.get(cau[0], tuple(cau))
            truoc = len(lk)
            lk = [x for x in lk if not set(x[0]) & set(cau)]
            so_bo += truoc > len(lk)
        for cau in them:
            cau = cua.get(cau[0], tuple(cau))
            i = next((i for i, x in enumerate(lk) if set(x[0]) & set(cau)), None)
            if i is None:
                lk.append((cau, bt))
                so_them += 1
            elif lk[i][1] != bt:
                lk[i] = (lk[i][0], bt)
                so_doi += 1
        moi = gop(note[ten_vd], dung_khoi(col, c, lk, cua))
        if moi != note[ten_vd]:
            note[ten_vd] = moi
            notes.append(note)
    if not notes:
        return KetQua(OpChanges(), so_them, so_doi, so_bo, 0)
    pos = col.add_custom_undo_entry(TEN_HOAN_TAC)
    col.update_notes(notes)
    return KetQua(col.merge_undo_entries(pos), so_them, so_doi, so_bo, len(notes))
