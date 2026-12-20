"""Phần xử lý chính (không giao diện): file audio trong thư mục media mà không note / mẫu thẻ nào dùng.

"Dùng" rộng hơn Tools > Check Media của Anki (thà sót còn hơn xoá nhầm): tên file có trong một trường của note nào đó
hay trong mẫu thẻ / CSS của kiểu note, dưới mọi dạng:
- như Anki: col.media.files_in_str (trường), extract_static_media_files (mẫu thẻ);
- [sound:tên]; thuộc tính src= / data= / href= của mọi thẻ HTML (cả <audio>, <source>; giải mã &amp;, %20); url(tên);
- tên file audio đứng trơn trong chữ (vd trường chỉ ghi "abc.mp3" cho JS phát).
File tên bắt đầu bằng "_" luôn coi là dùng (quy ước của Anki: mẫu thẻ có thể gọi tên đó trong JS). So tên dạng NFC, không
phân biệt hoa thường (Windows coi ABC.mp3 và abc.mp3 là một file).
Xoá = chuyển vào thùng rác media của Anki (col.media.trash_files): khôi phục được ở Tools > Check Media > Restore
Deleted; lần đồng bộ sau xoá cả trên AnkiWeb / điện thoại.
"""

import html
import os
import re
import unicodedata
import urllib.parse
from typing import NamedTuple

DUOI_AUDIO = ["mp3", "m4a", "wav", "ogg", "oga", "opus", "flac", "aac", "amr", "spx", "wma", "aif", "aiff"]
_RE_SOUND = re.compile(r"\[sound:([^\]]+)\]", re.IGNORECASE)
_RE_THUOC = re.compile(r"""\b(?:src|data|href)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""", re.IGNORECASE)
_RE_URL = re.compile(r"""url\(\s*['"]?([^'")]+?)['"]?\s*\)""", re.IGNORECASE)


class FileAudio(NamedTuple):
    ten: str
    co: int  # byte
    sua: float  # lúc sửa (giây, như os.stat)


def _khoa(ten):
    return unicodedata.normalize("NFC", ten).casefold()


def _ten_trong(chu, re_tron):
    """Các tên file có thể có trong chữ `chu` (trường của note, mẫu thẻ, CSS), xem đầu file."""
    ten = [m for m in _RE_SOUND.findall(chu)]
    ten += [a or b or c for a, b, c in _RE_THUOC.findall(chu)]
    ten += _RE_URL.findall(chu)
    ten += re_tron.findall(chu)
    kq = set()
    for t in ten:
        t = t.strip()
        for x in (t, html.unescape(t), urllib.parse.unquote(html.unescape(t))):
            kq.add(_khoa(x))
            kq.add(_khoa(os.path.basename(x.replace("\\", "/"))))
    return kq


def da_dung(col, duoi=DUOI_AUDIO):
    """Khoá (_khoa) tên mọi file mà một trường của note hay mẫu thẻ / CSS của kiểu note đang dùng (xem đầu file)."""
    duoi = sorted({d.lower().lstrip(".") for d in duoi}, key=len, reverse=True)
    # tên file audio đứng trơn: không có dấu cách / ngoặc / dấu nháy, kết thúc bằng một đuôi audio
    re_tron = re.compile(r"""[^\s"'<>()\[\]|]+\.(?:""" + "|".join(map(re.escape, duoi)) + r")\b", re.IGNORECASE)
    dung = set()
    for mid, flds in col.db.all("select mid, flds from notes"):
        chu = flds.replace("\x1f", " ")
        dung.update(map(_khoa, col.media.files_in_str(mid, chu)))
        dung |= _ten_trong(chu, re_tron)
    for m in col.models.all():
        dung.update(map(_khoa, col.media.extract_static_media_files(m["id"])))
        for t in m["tmpls"]:
            for k in ("qfmt", "afmt", "bqfmt", "bafmt"):
                dung |= _ten_trong(t.get(k) or "", re_tron)
        dung |= _ten_trong(m.get("css") or "", re_tron)
    return dung


def _la_audio(ten, duoi):
    return os.path.splitext(ten)[1].lower().lstrip(".") in duoi


def quet(col, duoi=DUOI_AUDIO, thu_muc=None):
    """(số file audio trong thư mục media, [FileAudio] không dùng, xếp theo tên). Chỉ đọc."""
    thu_muc = thu_muc or col.media.dir()
    dung = da_dung(col, duoi)
    duoi = {d.lower().lstrip(".") for d in duoi}
    so, thua = 0, []
    with os.scandir(thu_muc) as cac:
        for f in cac:
            if not f.is_file() or not _la_audio(f.name, duoi):
                continue
            so += 1
            if f.name.startswith("_") or _khoa(f.name) in dung:
                continue
            st = f.stat()
            thua.append(FileAudio(f.name, st.st_size, st.st_mtime))
    thua.sort(key=lambda x: x.ten.casefold())
    return so, thua


def xoa(col, cac_ten, duoi=DUOI_AUDIO):
    """Chuyển các file `cac_ten` vào thùng rác media của Anki. Quét lại trước: file vừa được note dùng (sau lần quét),
    tên bắt đầu bằng "_" hay không còn trong thư mục thì bỏ qua. Trả (số đã chuyển, số bỏ qua)."""
    dung, thu_muc = da_dung(col, duoi), col.media.dir()
    con = [t for t in cac_ten
           if not t.startswith("_") and _khoa(t) not in dung and os.path.isfile(os.path.join(thu_muc, t))]
    if con:
        col.media.trash_files(con)
    return len(con), len(cac_ten) - len(con)
