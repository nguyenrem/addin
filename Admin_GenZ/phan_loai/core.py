"""Phân loại note từ vựng và tag tương ứng (không dùng Qt: chạy được ở luồng nền).

Một note các kiểu kieu_note (một tên hoặc danh sách; mặc định Japanese_JP-VN, Japanese_Sentence) và kieu_note_cau
(mặc định Japanese_Sentence) mang đúng một tag phân loại:
- từ đơn (tu_don.phan_loai) -> tag_tu_don (漢字); note kiểu kieu_note_cau (chỉ chứa câu) không bao giờ là từ đơn;
- không phải từ đơn: câu dài (cau.cau_dai) -> tag_cau_dai (長文), còn lại -> tag_cau_don (単文).
xoa_tag_nhat: xoá các tag có chữ Nhật khác, trừ giu_tag (聴解, cả tag con 聴解::…). Tag khác (JP_VN, N3…) giữ nguyên.
Chữ để xét: trường Japan (chữ đọc TTS); Japan trống, hoặc chỉ là cách đọc kana của Expression có kanji
(にじ ごふん <- 二時五分): Expression. Không có chữ Nhật: để yên.
Bộ tách từ (fugashi + unidic-lite) và bảng JMdict (jmdict.tsv) nằm trong thu_vien/ (không đưa lên git, xem config.md)."""

import os
import re
import sys
import threading
from collections import Counter

THU_VIEN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "thu_vien")
_JP = re.compile(r"[぀-ヿ㐀-鿿豈-﫿]")
_KANA = re.compile(r"[぀-ヿ 　ー]+")
_KANJI = re.compile(r"[㐀-鿿]")
_KHOA = threading.Lock()
_jm = None
KIEU = ("Japanese_JP-VN", "Japanese_Sentence")  # mặc định kieu_note
KIEU_CAU = ("Japanese_Sentence",)  # mặc định kieu_note_cau


class ThieuThuVien(Exception):
    """Chưa cài bộ tách từ / bảng JMdict trong thu_vien/."""


class CauHinh:
    """Config của phần phan_loai (dict -> thuộc tính, giá trị lỗi thì về mặc định)."""

    def __init__(self, c):
        self.bat = bool(c.get("bat", True))
        self.kieu_cau = _ds(c.get("kieu_note_cau"), KIEU_CAU)
        self.cac_kieu = list(dict.fromkeys(_ds(c.get("kieu_note"), KIEU) + self.kieu_cau))
        self.tu_don = (c.get("tag_tu_don") or "漢字").strip()
        self.cau_don = (c.get("tag_cau_don") or "単文").strip()
        self.cau_dai = (c.get("tag_cau_dai") or "長文").strip()
        giu = c.get("giu_tag", ["聴解"])
        self.giu = [t.strip() for t in ([giu] if isinstance(giu, str) else giu or []) if t and t.strip()]
        self.xoa_nhat = bool(c.get("xoa_tag_nhat", True))
        self.dai = _so(c.get("cau_dai_chu"), 25, 0)
        self.toi_da = _so(c.get("tu_dong_toi_da"), 300, 0)

    def ba(self):
        return (self.tu_don, self.cau_don, self.cau_dai)

    def ten_kieu(self):
        return " / ".join(self.cac_kieu)


def _ds(v, mac_dinh):
    """Một tên hoặc danh sách tên -> danh sách không trùng, bỏ tên trống; trống: mac_dinh."""
    ds = [str(t).strip() for t in ([v] if isinstance(v, str) else v or []) if str(t or "").strip()]
    return list(dict.fromkeys(ds)) or list(mac_dinh)


def _so(x, mac_dinh, nho_nhat):
    try:
        return max(nho_nhat, int(x))
    except (TypeError, ValueError):
        return mac_dinh


def nap():
    """Nạp bộ tách từ + JMdict (lần đầu; an toàn khi gọi từ nhiều luồng). Trả {dạng: cờ}. Thiếu: ThieuThuVien."""
    global _jm
    with _KHOA:
        if _jm is None:
            p = os.path.join(THU_VIEN, "jmdict.tsv")
            if not os.path.isfile(p):
                raise ThieuThuVien(f"không có {p}")
            if THU_VIEN not in sys.path:
                sys.path.append(THU_VIEN)
            try:
                from . import tu_don  # tạo bộ tách từ (fugashi + unidic-lite)
            except Exception as e:
                raise ThieuThuVien(f"không nạp được fugashi / unidic-lite trong {THU_VIEN}: {e!r}") from e
            _jm = tu_don.nap_jmdict(p)
    return _jm


def chu_cua(e, j):
    """Chữ để xét từ Expression `e` và Japan `j`."""
    nap()
    from .tu_don import chuan

    ce, cj = chuan(e), chuan(j)
    kana = _KANA.fullmatch(cj) and _KANJI.search(ce)
    return j if cj and not kana else e


def tag_cua(chu, ch, cau=False):
    """Tag phân loại của chữ; None khi không có chữ Nhật. cau: note kiểu kieu_note_cau, chỉ 単文 / 長文."""
    jm = nap()
    from .cau import cau_dai
    from .tu_don import chuan, phan_loai

    if not _JP.search(chuan(chu)):
        return None
    if not cau and phan_loai(chu, jm)[0]:
        return ch.tu_don
    return ch.cau_dai if cau_dai(chu, jm, ch.dai)[0] else ch.cau_don


def _giu(t, ch):
    f = t.casefold()
    return any(f == g.casefold() or f.startswith(g.casefold() + "::") for g in ch.giu)


def tags_moi(tags, tag, ch):
    """Tag của note sau khi phân loại là `tag`: bỏ ba tag phân loại và (xoa_tag_nhat) tag chữ Nhật khác, thêm `tag`."""
    ba = {t.casefold() for t in ch.ba()}
    con = [t for t in tags if t.casefold() not in ba and (_giu(t, ch) or not (ch.xoa_nhat and _JP.search(t)))]
    return con + [tag]


def _khac(a, b):
    return sorted(t.casefold() for t in a) != sorted(t.casefold() for t in b)


def co_phan_loai(tags, ch):
    """Note đã có một trong ba tag phân loại (kể cả tag con 漢字::…)."""
    ba = [t.casefold() for t in ch.ba()]
    return any(t.casefold() == b or t.casefold().startswith(b + "::") for t in tags for b in ba)


def cac_kieu(col, ch):
    """Các kiểu note để phân loại đang có, có trường Expression: [(note type, là kiểu note câu)]."""
    ra = []
    for t in ch.cac_kieu:
        m = col.models.by_name(t)
        if m and "Expression" in [f["name"] for f in m["flds"]]:
            ra.append((m, t in ch.kieu_cau))
    return ra


def _cac_note(col, ch):
    """[(nid, chữ để xét, [tag], là note câu)] mọi note các kiểu kieu_note / kieu_note_cau."""
    kieu = cac_kieu(col, ch)
    if not kieu:
        raise RuntimeError(f"không có kiểu note {ch.ten_kieu()} (có trường Expression)")
    ra = []
    for m, cau in kieu:
        ten = [f["name"] for f in m["flds"]]
        iE, iJ = ten.index("Expression"), ten.index("Japan") if "Japan" in ten else None
        for nid, flds, tags in col.db.all("select id, flds, tags from notes where mid = ?", m["id"]):
            f = flds.split("\x1f")
            ra.append((nid, chu_cua(f[iE], f[iJ] if iJ is not None else ""), tags.split(), cau))
    return ra


def chua_tag(col, ch):
    """nid các note (kieu_note / kieu_note_cau) có chữ Nhật mà chưa có tag phân loại nào."""
    nap()
    from .tu_don import chuan

    return [nid for nid, chu, ts, _ in _cac_note(col, ch) if not co_phan_loai(ts, ch) and _JP.search(chuan(chu))]


class KeHoach:
    def __init__(self):
        self.so_note = 0  # note đã xét
        self.doi = []  # [(nid, tag phân loại)] note cần đổi tag
        self.them = Counter()  # tag phân loại -> số note thêm
        self.go = Counter()  # tag bị gỡ / xoá -> số note
        self.theo_loai = Counter()  # tag phân loại -> số note (mọi note đã xét)
        self.khong_chu = 0  # note không có chữ Nhật (để yên)


def ke_hoach(col, ch, nids=None):
    """Kế hoạch đổi tag (chỉ đọc). nids: chỉ các note này (None = mọi note kiểu kieu_note / kieu_note_cau)."""
    nap()
    chon = set(nids) if nids is not None else None
    kh = KeHoach()
    for nid, chu, ts, cau in _cac_note(col, ch):
        if chon is not None and nid not in chon:
            continue
        kh.so_note += 1
        tag = tag_cua(chu, ch, cau)
        if tag is None:
            kh.khong_chu += 1
            continue
        kh.theo_loai[tag] += 1
        moi = tags_moi(ts, tag, ch)
        if not _khac(ts, moi):
            continue
        kh.doi.append((nid, tag))
        cu = {t.casefold() for t in ts}
        if tag.casefold() not in cu:
            kh.them[tag] += 1
        con = {t.casefold() for t in moi}
        for t in ts:
            if t.casefold() not in con:
                kh.go[t] += 1
    return kh


def ap_dung(col, doi, ch, ten_undo="Phân loại tag từ vựng"):
    """Ghi tag (một bước undo). doi: [(nid, tag phân loại)]. Tag tính lại từ tag hiện tại của note. Trả OpChanges."""
    pos = col.add_custom_undo_entry(ten_undo)
    notes = []
    for nid, tag in doi:
        try:
            n = col.get_note(nid)
        except Exception:
            continue  # note vừa bị xoá
        moi = tags_moi(n.tags, tag, ch)
        if _khac(n.tags, moi):
            n.tags = moi
            notes.append(n)
    if notes:
        col.update_notes(notes)
    return col.merge_undo_entries(pos)
