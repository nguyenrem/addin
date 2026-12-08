"""Âm On / Kun của chữ kanji theo KANJIDIC2 (am_on_kun.tsv, tạo bằng tools/tao_am_on_kun.py).

KANJIDIC2 (c) Electronic Dictionary Research and Development Group, CC BY-SA 4.0
(https://www.edrdg.org/edrdg/licence.html). On viết katakana, Kun viết hiragana: phần sau "." là okurigana, "-" là
tiền / hậu tố; các âm nối bằng "、", đúng dạng mẫu thẻ JP-KJ / VN-KJ đọc (khối Âm On / Kun).
"""

import os
import threading

_TEP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "am_on_kun.tsv")
_KHOA = threading.Lock()
_DL = None


def _du_lieu():
    global _DL
    with _KHOA:
        if _DL is None:
            dl = {}
            with open(_TEP, encoding="utf-8") as f:
                for dong in f:
                    if dong.startswith("#") or not dong.strip():
                        continue
                    k, on, kun = (dong.rstrip("\r\n").split("\t") + ["", ""])[:3]
                    dl[k] = (on, kun)
            _DL = dl
    return _DL


def tra(chu):
    """(On, Kun) của chữ, vd ("ジン、ニン", "ひと、-り、-と"); ("", "") nếu KANJIDIC2 không có (bộ thủ, chữ giản thể…)."""
    return _du_lieu().get(chu, ("", ""))
