"""Loại thẻ (JP_VN / VN_JP / JP_LS / JP_KJ): loại thẻ của kiểu note từ, hoặc tag.

Từ vựng: một kiểu note (config kieu_note_tu, mặc định Japanese_JP-VN) ba loại thẻ, tên = tên loại: JP_VN (thẻ chính,
ord 0), VN_JP, JP_LS. Note "trong hệ thống" = có dữ liệu ở trường điều khiển VN_JP hoặc JP_LS ("1": có thẻ loại đó;
Sinh thẻ điền). Thẻ loại l = thẻ loại thẻ tên l của note trong hệ thống, hoặc của note mang tag l (note mới nhập tag
JP_VN, chưa Sinh thẻ: thẻ JP_VN của nó là loại JP_VN, như trước khi gộp). Một note = một câu: thẻ cùng câu = thẻ cùng
note. Note của kiểu đó ngoài hệ thống, không tag loại, không thuộc loại nào, như note không tag trước khi gộp.
Loại không phải tên loại thẻ của kiểu note từ (vd JP_KJ: thẻ kanji; mọi loại khi kiểu note từ chưa gộp) theo tag."""

import re

from anki.utils import ids2str
from aqt import mw

from .. import chung

KIEU_TU = "Japanese_JP-VN"  # mặc định kieu_note_tu
TRUONG_DK = ("VN_JP", "JP_LS")  # trường điều khiển: có dữ liệu = có thẻ loại cùng tên


def thoat(s):
    """Chuỗi trong câu tìm của Anki: thoát \\ " * _ (_ và * là ký tự đại diện, cả trong tên kiểu / loại thẻ / trường)."""
    return re.sub(r'([\\"*_])', r"\\\1", s)


def _c(c):
    return c if c is not None else chung.cau_hinh("tuong_ung")


def cac_loai(c):
    """Các loại thẻ từ theo thứ tự config: JP_VN, VN_JP, JP_LS (tên loại thẻ của kiểu note từ); để trống thì bỏ loại
    đó."""
    return list(dict.fromkeys(t for t in (c.get("tag_jp_vn"), c.get("tag_vn_jp"), c.get("tag_jp_ls")) if t))


def kieu_tu(c=None):
    """Tên kiểu note từ (kieu_note_tu)."""
    return (_c(c).get("kieu_note_tu") or KIEU_TU).strip()


def _kieu(c=None, col=None):
    col = col if col is not None else mw.col
    return col.models.by_name(kieu_tu(c)) if col is not None else None


def ord_loai(c=None, col=None):
    """{tên loại thẻ: ord} của kiểu note từ; {} nếu không có kiểu đó."""
    k = _kieu(c, col)
    return {t["name"]: t["ord"] for t in k["tmpls"]} if k else {}


def la_loai_tu(l, c=None, col=None):
    """Loại `l` là loại thẻ của kiểu note từ (không chỉ theo tag)."""
    return l in ord_loai(c, col)


def _truong_dk(c=None, col=None):
    k = _kieu(c, col)
    return [f["name"] for f in k["flds"] if f["name"] in TRUONG_DK] if k else []


def dk_he_thong(c=None, col=None):
    """Câu tìm các note từ trong hệ thống (mọi thẻ của chúng): kiểu note từ, có dữ liệu ở VN_JP hoặc JP_LS. Kiểu đó
    chưa có trường điều khiển (chưa gộp): câu tìm không ra gì. col: None = mw.col."""
    co = _truong_dk(c, col)
    if not co:
        return "nid:0"
    dk = " OR ".join(f"{thoat(t)}:_*" for t in co)
    return f'("note:{thoat(kieu_tu(c))}" ({dk}))'


def tim_loai(l, c=None, col=None):
    """Câu tìm thẻ loại `l`: loại thẻ của kiểu note từ (note trong hệ thống, hoặc mang tag l), loại khác theo tag.
    Vd ("note:Japanese\\_JP-VN" "card:VN\\_JP" (VN\\_JP:_* OR JP\\_LS:_* OR "tag:VN\\_JP"))."""
    if la_loai_tu(l, c, col):
        dk = " OR ".join([*(f"{thoat(t)}:_*" for t in _truong_dk(c, col)), f'"tag:{thoat(l)}"'])
        return f'("note:{thoat(kieu_tu(c))}" "card:{thoat(l)}" ({dk}))'
    return f'"tag:{l}"'


def tim_cac_loai(cac, c=None, col=None):
    """Câu tìm thẻ thuộc một trong các loại `cac`; [] = không thẻ nào."""
    cac = list(cac)
    if not cac:
        return "nid:0"
    return tim_loai(cac[0], c, col) if len(cac) == 1 else "(" + " OR ".join(tim_loai(l, c, col) for l in cac) + ")"


def dk_tu(c=None, col=None):
    """Câu tìm note từ: note có thẻ thuộc một loại từ (cac_loai; tim_loai). find_cards: mọi thẻ loại từ."""
    return tim_cac_loai(cac_loai(_c(c)), c, col)


def loai_cua_the(cids, cac, c=None):
    """{cid: loại} của các thẻ `cids` thuộc một trong các loại `cac`; thẻ thuộc nhiều loại (thẻ từ mang cả tag
    JP_KJ) lấy loại đứng trước."""
    kq = {}
    if not cids:
        return kq
    ds = f"cid:{ids2str(cids)[1:-1]}"
    for l in cac:
        for cid in mw.col.find_cards(f"{ds} {tim_loai(l, c)}"):
            kq.setdefault(cid, l)
    return kq


def the_cung_cau(cids, dich, c=None, ca_tam_dung=False):
    """{cid: {loại: cid}}: thẻ loại `dich` (loại thẻ của kiểu note từ) cùng note với các thẻ `cids`, trừ chính nó;
    ca_tam_dung False: bỏ thẻ suspend / bury."""
    dich = [l for l in dict.fromkeys(dich) if la_loai_tu(l, c)]
    if not cids or not dich:
        return {}
    nids = mw.col.db.list(f"select distinct nid from cards where id in {ids2str(cids)}")
    loai = loai_cua_the(
        mw.col.db.list(f"select id from cards where nid in {ids2str(nids)}"
                       + ("" if ca_tam_dung else " and queue >= 0")), dich, c)
    theo_note = {}
    for cid, nid in mw.col.db.all(f"select id, nid from cards where id in {ids2str(loai)}"):
        theo_note.setdefault(nid, {})[loai[cid]] = cid
    kq = {}
    for cid, nid in mw.col.db.all(f"select id, nid from cards where id in {ids2str(cids)}"):
        cung = {l: k for l, k in theo_note.get(nid, {}).items() if k != cid}
        if cung:
            kq[cid] = cung
    return kq
