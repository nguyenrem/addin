"""Furigana kiểu Anki `漢字[かんじ]` cho trường Expression, chép từ "Python Fill > Furigana" của dự án TextToImageWebAPI:
- add_furigana, fix_furigana_spaces: ClaudeFill/language_tools.py;
- quy tắc chọn (de_xuat): ClaudeFillService.PythonFillAsync. Expression đã có [ ] thì chỉ sửa dấu cách, chưa có thì
  điền furigana từ cột tiếng Nhật.

Khác code cũ: code cũ coi dòng không có kana là tiếng Trung và điền pinyin. Thẻ kanji chỉ có một chữ kanji, không có
kana, nên ở đây luôn là furigana tiếng Nhật.

pykakasi 2.3.0 (GPLv3+) cùng jaconv, deprecated, wrapt (bản Python thuần) nằm trong vendor/.
"""

import os
import re
import sys
import threading

_VENDOR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor")
_KHOA = threading.Lock()
_kks = None

# như code cũ: kanji là khối CJK chính U+4E00–U+9FFF (chữ mở rộng A, B… pykakasi cũng không biết cách đọc)
_RE_CACH_NHOM = re.compile(r"(?<=[^一-鿿\s])([一-鿿]+\[[^\]]+\])")
_RE_CACH_MO = re.compile(r"(?<=[^一-鿿\s])([一-鿿]+\[)")
_RE_NGOAI_BMP = re.compile("([\U00010000-\U0010ffff]+)")  # chữ mở rộng B trở đi (𠂊…), emoji


def _la_kanji(c):
    return "一" <= c <= "鿿"


def _kakasi():
    """pykakasi.Kakasi dùng chung. Lần đầu nạp từ điển ~10 MB, mất ~0.3 s."""
    global _kks
    with _KHOA:
        if _kks is None:
            if _VENDOR not in sys.path:
                sys.path.append(_VENDOR)  # để cuối: thư viện có sẵn được ưu tiên
            import pykakasi

            _kks = pykakasi.Kakasi()
        return _kks


def _tach(text):
    """Như Kakasi.convert, nhưng giữ nguyên chữ ngoài BMP: pykakasi bỏ mất chúng ("𠂊" -> rỗng) hoặc lặp chữ trước đó
    ("漢𠂊" -> 漢漢)."""
    for i, phan in enumerate(_RE_NGOAI_BMP.split(text)):
        if i % 2:
            yield {"orig": phan, "hira": phan}
        elif phan:
            yield from _kakasi().convert(phan)


def add_furigana(text):
    """Câu tiếng Nhật -> dạng 漢字[かんじ] (language_tools.add_furigana). Mỗi cụm có kanji mà pykakasi đọc được thành
    kanji[cách đọc] + kana đuôi; một dấu cách trước mỗi cụm kanji[…] đứng sau chữ khác (trừ đầu chuỗi)."""
    output = ""
    for item in _tach(text):
        orig, hira = item["orig"], item["hira"]
        if any(_la_kanji(c) for c in orig) and orig != hira:
            kanji_end = len(orig)
            for i in range(len(orig) - 1, -1, -1):
                if _la_kanji(orig[i]):
                    kanji_end = i + 1
                    break
            kana_suffix, kanji_part, reading = orig[kanji_end:], orig[:kanji_end], hira
            if kana_suffix and reading.endswith(kana_suffix):
                reading = reading[: -len(kana_suffix)]
            # khác code cũ: pykakasi không biết cách đọc (hira rỗng, vd 龘) thì giữ nguyên chữ, không ghi 龘[]
            output += f"{kanji_part}[{reading}]{kana_suffix}" if reading else orig
        else:
            output += orig
    # bước 1: bỏ dấu cách giữa hai kanji liền nhau (pykakasi có thể chèn)
    chars, ra, i = list(output), [], 0
    while i < len(chars):
        ra.append(chars[i])
        if _la_kanji(chars[i]):
            j = i + 1
            while j < len(chars) and chars[j] == " ":
                j += 1
            if j < len(chars) and _la_kanji(chars[j]):
                i = j
                continue
        i += 1
    # bước 2: một dấu cách trước mỗi cụm kanji[…] đứng sau chữ không phải kanji, không phải khoảng trắng
    return _RE_CACH_NHOM.sub(r" \1", "".join(ra))


def fix_furigana_spaces(text):
    """Expression đã có dạng kanji[…] (language_tools.fix_furigana_spaces): chỉ thêm một dấu cách trước cụm kanji[
    đứng sau chữ không phải kanji, không phải khoảng trắng."""
    return _RE_CACH_MO.sub(r" \1", text)


def co_furigana(text):
    """Như code cũ: có cả "[" và "]" là đã ở dạng kanji[furigana]."""
    return "[" in text and "]" in text


def cach_doc(chu):
    """Các cách đọc (hiragana) pykakasi biết cho một chữ kanji, không trùng, theo thứ tự trong từ điển; [] nếu không
    biết (vd chữ mở rộng B 𠂊)."""
    _kakasi()
    from pykakasi.kanji import Itaiji, Kanwa

    k = Itaiji().convert(chu)
    ra = []
    for yomi, _dieu_kien in (Kanwa().load(k) or {}).get(k, []) if k else []:
        if yomi and yomi not in ra:
            ra.append(yomi)
    return ra
