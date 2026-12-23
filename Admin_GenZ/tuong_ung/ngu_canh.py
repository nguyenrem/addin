"""Ngữ cảnh của câu nghe: thẻ câu mang tag 聴解 (loại 単文 / 長文) hiện vài câu cùng tag trước + sau trong cùng ngày ghi
(mẫu thẻ: mặt sau JP_VN / VN_JP / JP_LS, <div id="vn-ngc">). Ngày ghi + thứ tự lấy từ tên file đầu của trường âm thanh,
vd JP-06-01-2026_190.mp3 (audio cắt nhỏ, tạo theo ngày): ngày 06-01-2026, số 190.

Thông số nằm trên chính div của mẫu (một chỗ cho cả máy tính và AnkiDroid): data-tag (tag câu nghe), data-loai (các tag
loại câu, cách nhau dấu cách; trống: mọi câu), data-so (số câu mỗi phía), data-truong (trường âm thanh).
Máy tính: card_will_show ghi vào div data-ngc = JSON {ngay, ds: [{nid, jp, vi, am: [file], la}]} (jp = Expression hoặc
Japan, vi = Mean_VI, la: câu đang học); mẫu dựng danh sách, nghe từng câu / cả đoạn. AnkiDroid: mẫu tự tìm. Không ghi gì
vào note."""

import html
import json
import re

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
    """Thẻ mở <div id="vn-ngc" …> -> (tag, [loại], số câu mỗi phía, trường âm thanh)."""
    t = {k: html.unescape(v) for k, v in RE_THUOC.findall(div)}
    try:
        so = max(1, int(t.get("so") or 3))
    except ValueError:
        so = 3
    return (t.get("tag") or "聴解").strip(), (t.get("loai") or "").split(), so, (t.get("truong") or "Audio_JP").strip()


def ngu_canh(col, note, tag, loai, so, truong):
    """{ngay, ds} của note: so câu mang tag (cùng ngày ghi; kiểu note nào cũng được, như mẫu thẻ trên AnkiDroid: câu
    nghe tách sang Japanese_Sentence vẫn thấy từ 聴解 của Japanese_JP-VN) trước + sau nó theo số trong tên file; None:
    note không phải câu nghe (thiếu tag / loại / trường, tên file khác dạng) hoặc không có câu nào khác."""
    if truong not in note or not note.has_tag(tag) or (loai and not any(note.has_tag(x) for x in loai)):
        return None
    am = RE_AM.findall(note[truong])
    k = khoa(am[0]) if am else None
    if not k:
        return None
    from .loai import thoat

    nids = col.find_notes(f'"tag:{thoat(tag)}" "{thoat(truong)}:*{thoat(k[0])}\\_*"')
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
        kk = khoa(cac[0]) if cac else None
        if not kk or kk[0] != k[0]:
            continue
        lay = lambda t, f=f, i_lay=i_lay: f[i_lay[t]] if t in i_lay and i_lay[t] < len(f) else ""  # noqa: E731
        ds.append(((kk[2], kk[3], nid), {"nid": str(nid), "jp": lay("Expression") or lay("Japan"), "vi": lay("Mean_VI"),
                                         "am": cac, "la": nid == note.id}))
    ds.sort(key=lambda x: x[0])
    vt = next((j for j, (_, d) in enumerate(ds) if d["la"]), None)
    if vt is None or len(ds) < 2:
        return None
    return {"ngay": k[1], "ds": [d for _, d in ds[max(0, vt - so): vt + so + 1]]}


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
