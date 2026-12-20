"""Tách kanji trong câu và đọc nét chữ từ SVG KanjiVG.

Giống TextConverterService.ConvertToImgTags và KanjiStrokeService của dự án TextToImageWebAPI:
- mỗi kanji (không lặp) cho ra <img src="漢.svg"><img src="漢.gif">; kana, dấu câu bị bỏ;
- nét chữ là các thẻ <path> có id kết thúc bằng "-s<số>", xếp theo số đó.
"""

import re

from . import tien_ich

URL_KANJIVG = "https://raw.githubusercontent.com/KanjiVG/kanjivg/master/kanji/{:05x}.svg"

_RE_PATH = re.compile(r"<path\b[^>]*>", re.I)
_RE_ID = re.compile(r"""\sid\s*=\s*(["'])(.*?)\1""", re.S)
_RE_D = re.compile(r"""\sd\s*=\s*(["'])(.*?)\1""", re.S)
_RE_SO_NET = re.compile(r"-s(\d+)$")

_DA_TAI = {}  # kanji -> bytes SVG đã tải trong phiên này (None: KanjiVG không có)


def la_kanji(c):
    v = ord(c)
    return (
        0x4E00 <= v <= 0x9FFF
        or 0x3400 <= v <= 0x4DBF
        or 0xF900 <= v <= 0xFAFF
        or 0x2E80 <= v <= 0x2EFF
        or 0x2F00 <= v <= 0x2FDF
        or v == 0x3005  # 々
    )


def tach_kanji(chu, bo_qua=""):
    ds = []
    for c in chu:
        if la_kanji(c) and c not in bo_qua and c not in ds:
            ds.append(c)
    return ds


def doc_net(svg):
    """Nội dung SVG KanjiVG -> list chuỗi path "d" theo thứ tự nét."""
    net = []
    for the in _RE_PATH.findall(svg):
        m_id, m_d = _RE_ID.search(the), _RE_D.search(the)
        if not m_id or not m_d or not m_d.group(2).strip():
            continue
        m = _RE_SO_NET.search(m_id.group(2))
        if m:
            net.append((int(m.group(1)), m_d.group(2)))
    net.sort(key=lambda x: x[0])
    return [d for _, d in net]


def biet_khong_co(k):
    """KanjiVG đã trả 404 cho kanji này trong phiên Anki hiện tại."""
    return k in _DA_TAI and _DA_TAI[k] is None


def tai_svg(k):
    """Tải SVG của kanji từ KanjiVG (GitHub). Trả bytes, hoặc None nếu KanjiVG không có (404)."""
    if k not in _DA_TAI:
        _DA_TAI[k] = tien_ich.tai(URL_KANJIVG.format(ord(k)))
    return _DA_TAI[k]
