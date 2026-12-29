"""Ngữ cảnh của câu nghe: thẻ câu mang tag nghe (data-tag, vd 聴解 Video; loại 単文 / 長文) hiện vài câu cùng nhóm trước
+ sau (mẫu thẻ: mặt sau JP_VN / VN_JP / JP_LS, <div id="vn-ngc">).

Nhóm (mondai) = tag con của một tag nghe trên note, vd 聴解::2026-05-23::01, Video::2026-08-25::03: chỉ lấy các câu
mang đúng tag đó (kiểu note nào cũng được). Thứ tự trong nhóm: theo tên file đầu của trường âm thanh,
<đầu>-<dd-mm-yyyy>_<số>[-<phụ>], vd JP-06-01-2026_190.mp3 (audio cắt nhỏ, tạo theo ngày): ngày 06-01-2026, số 190 (xep).
Lấy data-so câu mỗi phía trong nhóm: câu đầu nhóm chỉ có câu sau, câu cuối nhóm chỉ có câu trước. Note chưa có tag
nhóm (câu thêm sau): các câu mang tag nghe cùng ngày ghi, trừ câu đã thuộc một nhóm.

Thông số nằm trên chính div của mẫu (một chỗ cho cả máy tính và AnkiDroid): data-tag (các tag nghe, cách nhau dấu
cách), data-loai (các tag loại câu; trống: mọi câu), data-so (số câu mỗi phía), data-truong (trường âm thanh).
Máy tính: card_will_show ghi vào div data-ngc = JSON {ngay, ds: [{nid, jp, vi, am: [file], la}]} (jp = Expression hoặc
Japan, vi = Mean_VI, la: câu đang học); mẫu dựng danh sách, nghe từng câu / cả đoạn. AnkiDroid: mẫu tự tìm, cùng luật
(ngcNhom / ngcChon / ngcXep). Không ghi gì vào note."""

import html
import json
import re
from collections import Counter

from anki.utils import ids2str
from aqt import gui_hooks, mw

RE_DIV = re.compile(r'<div id="vn-ngc"[^>]*>')
RE_THUOC = re.compile(r'\bdata-(tag|loai|so|truong)="([^"]*)"')
RE_AM = re.compile(r"\[sound:([^\]]+)\]")
RE_TEN = re.compile(r"^(.*?[-_])(\d{2}-\d{2}-\d{4})_(\d+)(?:-(\d+))?\.\w+$")


def khoa(ten):
    """Tên file -> (đầu + ngày, ngày, số, số phụ), None nếu không đúng dạng <đầu>-<dd-mm-yyyy>_<số>[-<phụ>]."""
    m = RE_TEN.match(ten or "")
    return (m.group(1) + m.group(2), m.group(2), int(m.group(3)), int(m.group(4) or 0)) if m else None


def thong_so(div):
    """Thẻ mở <div id="vn-ngc" …> -> ([tag nghe], [loại], số câu mỗi phía, trường âm thanh)."""
    t = {k: html.unescape(v) for k, v in RE_THUOC.findall(div)}
    try:
        so = max(1, int(t.get("so") or 3))
    except ValueError:
        so = 3
    return (t.get("tag") or "聴解").split(), (t.get("loai") or "").split(), so, (t.get("truong") or "Audio_JP").strip()


def co_tag(tags, t):
    """Danh sách tag có tag t hoặc tag con của nó (không phân biệt hoa thường, như tag: trong câu tìm của Anki)."""
    t = t.casefold()
    return any(x.casefold() == t or x.casefold().startswith(t + "::") for x in tags)


def nhom_cua(tags, nghe):
    """Tag nhóm của note: tag con đầu tiên (theo chữ) của một tag nghe, vd 聴解::2026-05-23::01; None: chưa có nhóm."""
    con = sorted({x for x in tags for t in nghe if x.casefold().startswith(t.casefold() + "::")}, key=str.casefold)
    return con[0] if con else None


def xep(ds):
    """Các câu [(khoá audio | None, nid, …)] -> (thứ tự, ngày của nhóm). Ngày của nhóm = ngày audio có nhiều câu nhất
    (bằng nhau: ngày sớm hơn). Câu có audio ngày đó theo số (số phụ, nid). Câu còn lại (audio tạo lại vào ngày khác, tên
    file khác dạng) theo nid, mỗi câu chen ngay sau câu có nid nhỏ hơn gần nhất (không có: lên đầu): nhập hàng loạt thì
    nid liên tiếp theo thứ tự gốc. Mẫu thẻ (ngcXep, AnkiDroid) làm y như vậy."""
    dem = Counter(x[0][1] for x in ds if x[0])
    ngay = min(dem, key=lambda d: (-dem[d], "-".join(reversed(d.split("-"))))) if dem else ""
    goc = sorted((x for x in ds if x[0] and x[0][1] == ngay), key=lambda x: (x[0][2], x[0][3], x[1]))
    for x in sorted((x for x in ds if not (x[0] and x[0][1] == ngay)), key=lambda x: x[1]):
        truoc = [i for i, y in enumerate(goc) if y[1] < x[1]]
        goc.insert(max(truoc, key=lambda i: goc[i][1]) + 1 if truoc else 0, x)
    return goc, ngay


def ngu_canh(col, note, tag, loai, so, truong):
    """{ngay, ds} của note: so câu cùng nhóm trước + sau nó (thứ tự: xep); note chưa có tag nhóm: so câu mang tag nghe
    cùng ngày ghi (theo tên file), chưa thuộc nhóm nào. Kiểu note nào cũng được, như mẫu thẻ trên AnkiDroid (câu nghe
    tách sang Japanese_Sentence vẫn thấy câu của Japanese_JP-VN). None: note không phải câu nghe (thiếu tag / loại /
    trường; chưa có nhóm mà tên file khác dạng) hoặc không có câu nào khác. tag: các tag nghe (chuỗi: cách nhau dấu cách)."""
    nghe = tag.split() if isinstance(tag, str) else list(tag)
    if truong not in note or not any(co_tag(note.tags, t) for t in nghe) or (
            loai and not any(co_tag(note.tags, x) for x in loai)):
        return None
    from .loai import thoat

    nhom = nhom_cua(note.tags, nghe)
    k = None
    if nhom:
        tim = f'"tag:{thoat(nhom)}"'
    else:
        am = RE_AM.findall(note[truong])
        k = khoa(am[0]) if am else None
        if not k:
            return None
        tim = ("(" + " OR ".join(f'"tag:{thoat(t)}"' for t in nghe) + ")"
               + "".join(f' -"tag:{thoat(t)}::*"' for t in nghe) + f' "{thoat(truong)}:*{thoat(k[0])}\\_*"')
    nids = col.find_notes(tim)
    if len(nids) < 2:
        return None
    vi_tri = {}  # mid -> (vị trí trường âm thanh, {tên: vị trí} các trường lấy chữ)
    ds = []
    for nid, mid, flds in col.db.all(f"select id, mid, flds from notes where id in {ids2str(nids)}"):
        if mid not in vi_tri:
            kieu = col.models.get(mid)
            ten = [f_["name"] for f_ in kieu["flds"]] if kieu else []
            vi_tri[mid] = (ten.index(truong) if truong in ten else None,
                           {k_: ten.index(k_) for k_ in ("Expression", "Japan", "Mean_VI") if k_ in ten})
        i_am, i_lay = vi_tri[mid]
        f = flds.split("\x1f")
        cac = RE_AM.findall(f[i_am]) if i_am is not None and i_am < len(f) else []
        if not cac:  # không có âm thanh: không nghe được, không tính
            continue
        kk = khoa(cac[0])
        if k and (not kk or kk[0] != k[0]):  # chưa có nhóm: chỉ câu cùng đầu + ngày ghi
            continue
        lay = lambda t, f=f, i_lay=i_lay: f[i_lay[t]] if t in i_lay and i_lay[t] < len(f) else ""  # noqa: E731
        ds.append((kk, nid, {"nid": str(nid), "jp": lay("Expression") or lay("Japan"), "vi": lay("Mean_VI"),
                             "am": cac, "la": nid == note.id}))
    ds, ngay = xep(ds)
    vt = next((j for j, x in enumerate(ds) if x[2]["la"]), None)
    if vt is None or len(ds) < 2:
        return None
    return {"ngay": ngay, "ds": [x[2] for x in ds[max(0, vt - so): vt + so + 1]]}


def ghi(text, col, note):
    """HTML thẻ có <div id="vn-ngc">: thêm data-ngc (ngu_canh, null: không phải câu nghe) vào div đó."""
    m = RE_DIV.search(text)
    if not m:
        return text
    du_lieu = ngu_canh(col, note, *thong_so(m.group(0)))
    them = html.escape(json.dumps(du_lieu, ensure_ascii=False), quote=True)
    return text[: m.start()] + '<div id="vn-ngc" data-ngc="' + them + '"' + m.group(0)[len('<div id="vn-ngc"'):] + text[m.end():]


def _card_will_show(text, card, kind):
    if '<div id="vn-ngc"' not in text or mw.col is None:
        return text
    try:
        return ghi(text, mw.col, card.note())
    except Exception:  # lỗi đọc: thẻ vẫn hiện, không có ngữ cảnh
        import traceback

        traceback.print_exc()
        return text


def cai_dat():
    gui_hooks.card_will_show.append(_card_will_show)
