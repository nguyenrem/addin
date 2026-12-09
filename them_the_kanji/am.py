"""Âm On / Kun và bộ thủ của chữ kanji theo KANJIDIC2 (am_on_kun.tsv, bo_thu.tsv, tạo bằng tools/tao_am_on_kun.py).

KANJIDIC2 (c) Electronic Dictionary Research and Development Group, CC BY-SA 4.0
(https://www.edrdg.org/edrdg/licence.html). On viết katakana, Kun viết hiragana: phần sau "." là okurigana, "-" là
tiền / hậu tố; các âm nối bằng "、". Chỉ dùng để đề xuất Expression của thẻ kanji (them.doc_on / doc_kun).
Bộ thủ: bộ Khang Hy (214 bộ) của chữ, tên Hán-Việt theo âm "vietnam" của KANJIDIC2, vd 海 -> 水 Thủy (85).
"""

import os
import threading
import unicodedata

_THU_MUC = os.path.dirname(os.path.abspath(__file__))
_TEP = os.path.join(_THU_MUC, "am_on_kun.tsv")
_TEP_BO = os.path.join(_THU_MUC, "bo_thu.tsv")
_KHOA = threading.Lock()
_DL = None
_BO = None
DANG_BO = "{bo} {ten} ({so})"  # dạng trường Radical mặc định (config "dang_bo"): 水 Thủy (85)


def _dong(tep):
    with open(tep, encoding="utf-8") as f:
        for dong in f:
            if not dong.startswith("#") and dong.strip():
                yield dong.rstrip("\r\n").split("\t")


def _du_lieu():
    global _DL, _BO
    with _KHOA:
        if _DL is None:
            _DL = {x[0]: tuple((x[1:] + ["", "", ""])[:3]) for x in _dong(_TEP)}
            _BO = {x[0]: (x[1], (x + ["", ""])[2]) for x in _dong(_TEP_BO)}
    return _DL


def tra(chu):
    """(On, Kun) của chữ, vd ("ジン、ニン", "ひと、-り、-と"); ("", "") nếu KANJIDIC2 không có (bộ thủ, chữ giản thể…)."""
    return _du_lieu().get(chu, ("", "", ""))[:2]


def bo(chu, dang=None):
    """Bộ thủ của chữ theo dạng `dang` ({bo}: chữ bộ, {ten}: tên Hán-Việt, {so}: số bộ 1–214), vd 海 -> "水 Thủy (85)";
    "" nếu KANJIDIC2 không có chữ này."""
    so = _du_lieu().get(chu, ("", "", ""))[2]
    if not so or so not in _BO:
        return ""
    ky_tu, ten = _BO[so]
    try:
        ra = (dang or DANG_BO).format(bo=ky_tu, ten=ten, so=so)
    except (KeyError, IndexError, ValueError):
        ra = DANG_BO.format(bo=ky_tu, ten=ten, so=so)
    return unicodedata.normalize("NFC", " ".join(ra.split()))  # như Anki lưu trường
