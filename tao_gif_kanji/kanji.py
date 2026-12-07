"""Tách kanji trong câu, tạo thẻ img và đọc nét chữ từ SVG KanjiVG.

Giống TextConverterService.ConvertToImgTags và KanjiStrokeService của dự án TextToImageWebAPI:
- mỗi kanji (không lặp) cho ra <img src="漢.svg"><img src="漢.gif">; kana, dấu câu bị bỏ;
- nét chữ là các thẻ <path> có id kết thúc bằng "-s<số>", xếp theo số đó.
"""

import html
import re
import time
import unicodedata
import urllib.error
import urllib.request

URL_KANJIVG = "https://raw.githubusercontent.com/KanjiVG/kanjivg/master/kanji/{:05x}.svg"

_RE_THE_HTML = re.compile(r"<[^>]*>")
_RE_NGOAC = re.compile(r"\[[^\]]*\]")  # furigana 漢字[かんじ] và [sound:…]
_RE_PATH = re.compile(r"<path\b[^>]*>", re.I)
_RE_ID = re.compile(r"""\sid\s*=\s*(["'])(.*?)\1""", re.S)
_RE_D = re.compile(r"""\sd\s*=\s*(["'])(.*?)\1""", re.S)
_RE_SO_NET = re.compile(r"-s(\d+)$")

_DA_TAI = {}  # kanji -> bytes SVG đã tải trong phiên này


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


def chu_tron(noi_dung):
    """Nội dung trường -> chữ thuần: bỏ thẻ HTML, &nbsp;…, furigana [..] và [sound:…]."""
    s = html.unescape(_RE_THE_HTML.sub(" ", noi_dung))
    s = _RE_NGOAC.sub("", s)
    return unicodedata.normalize("NFC", s).strip()


def lay_nguon(note, cac_truong):
    """Trường nguồn đầu tiên (theo thứ tự cấu hình) có chữ -> (tên trường, chữ thuần)."""
    for ten in cac_truong:
        if ten in note:
            chu = chu_tron(note[ten])
            if chu:
                return ten, chu
    return None, ""


def tach_kanji(chu, bo_qua=""):
    ds = []
    for c in chu:
        if la_kanji(c) and c not in bo_qua and c not in ds:
            ds.append(c)
    return ds


def the_img(k, co_svg=True, co_gif=True):
    return (f'<img src="{k}.svg">' if co_svg else "") + (f'<img src="{k}.gif">' if co_gif else "")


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


def tai_svg(k, cho=15):
    """Tải SVG của kanji từ KanjiVG (GitHub). Trả bytes, hoặc None nếu KanjiVG không có (404).
    Lỗi mạng thử lại 3 lần (chờ 0.6 s, 1.2 s) rồi mới báo lỗi."""
    if k in _DA_TAI:
        return _DA_TAI[k]
    yeu_cau = urllib.request.Request(
        URL_KANJIVG.format(ord(k)), headers={"User-Agent": "Anki add-on tao_gif_kanji"}
    )
    loi = None
    for lan in range(3):
        try:
            with urllib.request.urlopen(yeu_cau, timeout=cho) as tra_loi:
                du_lieu = tra_loi.read()
            _DA_TAI[k] = du_lieu
            return du_lieu
        except urllib.error.HTTPError as e:
            if e.code == 404:
                _DA_TAI[k] = None
                return None
            loi = e
        except Exception as e:  # mạng, SSL, hết giờ
            loi = e
        if lan < 2:
            time.sleep(0.6 * (lan + 1))
    raise loi
