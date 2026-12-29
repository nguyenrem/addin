"""Đổi tên audio đang có trong trường cho đúng quy tắc tên của Tạo audio (core.py); không giao diện.

Tên đúng của một trường = tên mà Tạo audio sẽ đặt cho nó: note đã có [sound:] đúng mẫu ở một trường audio thì theo cặp
số đó, chưa có thì cặp số mới theo ngày (core.cap_so_moi). Vd Audio_JP là [sound:1600421700000.mp3], Audio_EN là
JP-18-06-2026_391.mp3: Audio_JP thành JP-18-06-2026_392.mp3.
Chỉ đổi tên chưa đúng mẫu. Tên đúng mẫu mà lệch số của note (vd …_014-1.mp3 ở Audio_JP) để yên: file …_014.mp3 có thể
vẫn còn trong media và mới là âm đúng, đổi tên là đè mất nó.

Đổi (doi): gắn thêm tên mới cho file, sửa trường (một bước Undo), rồi bỏ tên cũ nếu không còn ai dùng; dừng giữa chừng
thì trường vẫn có file. Nhiều note chung một file: mỗi note một bản theo số của nó. Không có file tên cũ mà file tên
đúng có sẵn: chỉ sửa trường. Undo / Redo chỉ đổi chữ trong trường: theo_truong đưa file theo (tab_doi_ten gọi).
"""

import collections
import contextlib
import html
import os
import re
import shutil
import unicodedata
import urllib.parse
from typing import NamedTuple

from anki.collection import OpChanges
from anki.errors import NotFoundError
from anki.utils import ids2str

from . import core
from . import google_tts as tts

TEN_HOAN_TAC = "Đổi tên audio"
_RE_SOUND = re.compile(r"\[sound:([^\]]+)\]")
_RE_MP3 = re.compile(r"\.mp3", re.IGNORECASE)
_RE_THUONG = re.compile(r"[a-z0-9._~-]+")  # tên không có kí tự nào phải viết &amp; hay %20
_DAI_NHAN = 60  # số kí tự chữ của note hiện trong bảng


class ChuaDung(NamedTuple):
    """Một trường audio có tên khác tên đúng quy tắc."""

    truong: core.TruongAudio
    cu: str  # tên đang có trong [sound:]
    file: str  # file đó trong media (cu có thể viết &amp;); "" = không có
    moi: str  # tên đúng theo cặp số của note; "" = note chưa có số
    de_yen: str  # lý do không đổi; "" = đổi được


class DuLieu(NamedTuple):
    chua_dung: dict  # {nid: [ChuaDung]} theo thứ tự tạo note
    da_dung: dict  # như core.DuLieu
    media: set  # như core.DuLieu
    bi_dung: set  # khoá (_khoa) các tên đúng (ChuaDung.moi) đang dùng ở một trường / mẫu thẻ nào đó
    nhan: dict  # {nid: chữ của note, để nhận ra trong bảng}
    ngoai: collections.Counter  # kiểu note chưa cấu hình -> số note


class Muc(NamedTuple):
    """Một trường audio sẽ đổi tên."""

    nid: int
    truong: str
    cu: str
    file: str  # "" = không có file tên cũ, file tên mới có sẵn: chỉ sửa trường
    moi: str
    thay: bool  # tên mới đang là file không ai dùng: file đó vào thùng rác trước


class KeHoach(NamedTuple):
    doi: list  # [Muc]
    de_yen: collections.Counter  # lý do -> số trường
    so_moi: list  # tên mới lấy cặp số mới, theo thứ tự


def _khoa(ten):
    return unicodedata.normalize("NFC", ten).casefold()


def con_nhac(col, cac_ten):
    """Khoá (_khoa) các tên .mp3 trong `cac_ten` mà một trường của note hay mẫu thẻ / CSS nào đó còn nhắc tới, dưới mọi
    dạng: [sound:], src=, tên trơn, viết &amp; hay %20."""
    can = {_khoa(t) for t in cac_ten}
    dai = {len(t) for t in can}
    giai_ma = not all(map(_RE_THUONG.fullmatch, can))  # giải mã cả bộ sưu tập chậm gấp đôi việc tìm
    ra = set()

    def xet(chu):
        cac_dang = [chu]
        if giai_ma and "&" in chu:
            cac_dang.append(html.unescape(chu))
        if giai_ma and "%" in cac_dang[-1]:
            cac_dang.append(urllib.parse.unquote(cac_dang[-1]))
        for c in map(_khoa, cac_dang):
            for m in _RE_MP3.finditer(c):
                for n in dai:
                    dau = m.end() - n
                    # kí tự ngay trước là chữ / số / - / _: đuôi của một tên khác dài hơn
                    if dau >= 0 and c[dau:m.end()] in can and not (dau and re.match(r"[\w-]", c[dau - 1])):
                        ra.add(c[dau:m.end()])

    if can:
        for flds in col.db.list("select flds from notes where flds like '%.mp3%'"):
            xet(flds)
        for kieu in col.models.all():
            xet(kieu.get("css") or "")
            for mau in kieu["tmpls"]:
                for k in ("qfmt", "afmt", "bqfmt", "bafmt"):
                    xet(mau.get(k) or "")
    return ra


def _xet_note(na, cau_hinh, media):
    """[ChuaDung] các trường audio của note có tên khác tên đúng quy tắc."""
    ra = []
    for t in cau_hinh.get(na.kieu) or ():
        ten = [x.strip() for x in _RE_SOUND.findall(na.truong.get(t.audio, ""))]
        moi = core.ten_file(*na.neo, t.so) if na.neo else ""
        if not ten or [x.lower() for x in ten] == [moi.lower()]:
            continue
        cu, de_yen = ten[0], ""
        file = next((x for x in (cu, html.unescape(cu)) if x.lower() in media), "")
        if len(ten) > 1:
            de_yen = "trường có nhiều file"
        elif not file:
            de_yen = "" if moi.lower() in media else "không có file trong media"
        elif core.RE_TEN.match(file):
            de_yen = "đúng mẫu nhưng lệch số của note"
        elif not file.lower().endswith(".mp3"):
            de_yen = "không phải .mp3"
        ra.append(ChuaDung(t, cu, file, moi, de_yen))
    return ra


def _nhan(col, nids):
    """{nid: chữ của trường sắp xếp, trống thì của trường đầu tiên có chữ}."""
    ra = {}
    for nid, mid, flds in col.db.all(f"select id, mid, flds from notes where id in {ids2str(nids)}"):
        truong = flds.split("\x1f")
        sap_xep = col.models.get(mid)["sortf"]
        ra[nid] = next(filter(None, map(tts.lam_sach, truong[sap_xep:sap_xep + 1] + truong)), "")[:_DAI_NHAN]
    return ra


def doc(col, nids, cau_hinh):
    """Đọc các note đã chọn: trường audio nào có tên chưa đúng quy tắc (chạy ở luồng phụ, chỉ đọc)."""
    goc = core.doc(col, nids, cau_hinh)
    chua_dung = {na.nid: ds for na in goc.notes if (ds := _xet_note(na, cau_hinh, goc.media))}
    doi_duoc = {nid: [x for x in ds if not x.de_yen] for nid, ds in chua_dung.items()}
    theo_so = {x.moi for ds in doi_duoc.values() for x in ds if x.moi}
    return DuLieu(chua_dung, goc.da_dung, goc.media, con_nhac(col, theo_so),
                  _nhan(col, [nid for nid, ds in doi_duoc.items() if ds]),
                  collections.Counter(na.kieu for na in goc.notes if na.kieu not in cau_hinh))


def lap(dl, chon, ngay, bat_dau):
    """KeHoach đổi tên. chon: tập khoá trường được tích. ngay, bat_dau (0 = tự động): cặp số mới cho note chưa có số,
    như core.lap_ke_hoach."""
    doi, de_yen, so_moi, ke_tiep, da_lay = [], collections.Counter(), [], {}, set()
    for nid, ds in dl.chua_dung.items():
        le = None  # số lẻ mới của note này: các trường của note dùng chung
        for x in ds:
            t, moi = x.truong, x.moi
            if t.khoa not in chon:
                continue
            if x.de_yen:
                de_yen[x.de_yen] += 1
                continue
            if not moi:
                if le is None:
                    le = core.cap_so_moi(ke_tiep, t.tien_to, dl.da_dung.get((t.tien_to.lower(), ngay), ()), bat_dau)
                moi = core.ten_file(t.tien_to, ngay, le, t.so)
                so_moi.append(moi)
            elif _khoa(moi) in dl.bi_dung or moi.lower() in da_lay:
                de_yen["tên đúng quy tắc đang dùng ở chỗ khác"] += 1
                continue
            da_lay.add(moi.lower())
            doi.append(Muc(nid, t.audio, x.cu, x.file, moi, bool(x.file) and moi.lower() in dl.media))
    return KeHoach(doi, de_yen, so_moi)


# ---------- đổi ----------


class KetQua(NamedTuple):
    changes: object  # OpChanges (CollectionOp đọc thuộc tính này)
    da_doi: list  # [Muc] đã sửa trường
    con_dung: int  # số file tên cũ còn chỗ khác dùng: giữ
    loi: list  # câu lỗi


def _media(col):
    return {t.lower(): t for t in os.listdir(col.media.dir())}


def _chep(thu_muc, tu, sang):
    """Chép file trong thư mục media sang tên mới; tên mới đã có thì không đè (OSError)."""
    with open(os.path.join(thu_muc, tu), "rb") as f:
        du_lieu = f.read()
    try:
        da_ghi = core.ghi_file(thu_muc, sang, du_lieu)
    except OSError:  # đĩa đầy…: không để lại file cụt
        with contextlib.suppress(OSError):
            os.remove(os.path.join(thu_muc, sang))
        raise
    if not da_ghi:
        raise FileExistsError(None, f"{sang} vừa có trong media")


def _gan(thu_muc, media, chung, tu, sang):
    """Gắn tên `sang` cho file `tu`: hard link, khỏi chép nội dung, nhớ vào chung {tên cũ (viết thường): tên mới đang
    chung một file trên đĩa}. File đã gắn một tên mới rồi, hay ổ đĩa không có hard link: chép bản riêng."""
    that = media.get(tu.lower(), tu)
    if tu.lower() not in chung:
        try:
            os.link(os.path.join(thu_muc, that), os.path.join(thu_muc, sang))
            chung[tu.lower()] = sang
            return
        except FileExistsError:
            raise
        except OSError:
            pass
    _chep(thu_muc, that, sang)


def _bo_ten(col, cac_ten, chung, giu):
    """Bỏ các tên không còn ai dùng, trừ `giu` và tên bắt đầu bằng "_" (quy ước của Anki: mẫu thẻ dùng). Tên phải giữ mà
    đang chung file trên đĩa với tên kia (`chung` của _gan) thì tách tên kia thành bản riêng: sau này sửa file này không
    lây sang file kia. Trả (số tên giữ lại, [câu lỗi])."""
    thu_muc, media, loi, so_giu = col.media.dir(), _media(col), [], 0
    con = con_nhac(col, cac_ten) | {_khoa(t) for t in giu}
    for ten in dict.fromkeys(t.lower() for t in cac_ten if t.lower() in media):
        try:
            if _khoa(ten) not in con and not ten.startswith("_"):
                os.remove(os.path.join(thu_muc, media[ten]))
                continue
            so_giu += 1
            if ten in chung:
                kia = os.path.join(thu_muc, chung[ten])
                shutil.copyfile(kia, kia + ".tmp")
                os.replace(kia + ".tmp", kia)
        except OSError as e:
            loi.append(f"{media[ten]}: {e.strerror or e}")
    return so_giu, loi


def doi(col, nids, cau_hinh, chon, ngay, bat_dau, giu=()):
    """Đổi tên (xem đầu file), giữ các file trong `giu` (vd file mẫu). Đọc note và lập lại danh sách ngay ở đây: từ lúc
    xem trước, note và media có thể đã đổi."""
    ke_hoach = lap(doc(col, nids, cau_hinh), chon, ngay, bat_dau)
    thu_muc, media, loi, theo_note, chung = col.media.dir(), _media(col), [], {}, {}
    can_cho = [media[x.moi.lower()] for x in ke_hoach.doi if x.thay and x.moi.lower() in media]
    if can_cho:
        col.media.trash_files(can_cho)
    for x in ke_hoach.doi:
        try:
            if x.file:
                _gan(thu_muc, media, chung, x.file, x.moi)
        except OSError as e:
            loi.append(f"{x.cu}: {e.strerror or e}")
            continue
        theo_note.setdefault(x.nid, []).append(x)
    if not theo_note:
        return KetQua(OpChanges(), [], 0, loi)
    pos = col.add_custom_undo_entry(TEN_HOAN_TAC)
    notes = []
    for nid, ds in theo_note.items():
        note = col.get_note(nid)
        for x in ds:
            note[x.truong] = _RE_SOUND.sub(lambda _, ten=x.moi: f"[sound:{ten}]", note[x.truong])
        notes.append(note)
    col.update_notes(notes)
    changes = col.merge_undo_entries(pos)
    da_doi = [x for ds in theo_note.values() for x in ds]
    con_dung, loi_bo = _bo_ten(col, [x.file for x in da_doi if x.file], chung, giu)
    return KetQua(changes, da_doi, con_dung, loi + loi_bo)


# ---------- Undo / Redo ----------


def dang_ten_moi(col, muc):
    """Trường của `muc` đang ghi tên mới (True), tên cũ (False), hay thứ khác / note không còn (None)."""
    try:
        note = col.get_note(muc.nid)
    except NotFoundError:
        return None
    ten = [x.strip() for x in _RE_SOUND.findall(note[muc.truong] if muc.truong in note else "")]
    return True if ten == [muc.moi] else False if ten == [muc.cu] else None


def theo_truong(col, cac_muc, ten_moi, giu=()):
    """Undo (ten_moi=False) / Redo (True) vừa đổi chữ trong trường của cả lượt `cac_muc`: đưa file về tên mà trường đang
    ghi, bỏ tên kia nếu không còn ai dùng. Trả (số file đã đưa về, [câu lỗi])."""
    thu_muc, media, chung, loi, so = col.media.dir(), _media(col), {}, [], 0
    cap = [(x.moi, x.file) if ten_moi else (x.file, x.moi) for x in cac_muc if x.file]
    for ten, kia in cap:
        if ten.lower() in media or kia.lower() not in media:
            continue
        try:
            _gan(thu_muc, media, chung, kia, ten)
            media[ten.lower()] = ten
            so += 1
        except OSError as e:
            loi.append(f"{kia}: {e.strerror or e}")
    return so, loi + _bo_ten(col, [kia for _, kia in cap], chung, giu)[1]
