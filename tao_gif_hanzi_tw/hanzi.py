"""Nét chữ Hán dạng viền cho tiếng Trung và tiếng Đài Loan (file giống hệt nhau trong tao_gif_hanzi và
tao_gif_hanzi_tw).

Hai nguồn, cùng kiểu dữ liệu "viền nét + đường giữa nét":
- "hanzi_writer": Make Me a Hanzi qua gói hanzi-writer-data (jsDelivr), chuẩn Trung Quốc đại lục,
  có cả giản thể lẫn phồn thể. Ô 1024, trục y hướng lên, gốc vẽ ở y = 900.
- "moe": dữ liệu nét của Bộ Giáo dục Đài Loan (教育部 常用國字標準字體筆順) do g0v/zh-stroke-data
  chép lại. Ô 2150, trục y hướng xuống, tâm chữ ở (1024, 1024).
Cả hai được đổi về một hệ chung: ô 1024×1024, trục y hướng xuống, chữ nằm giữa ô.

Mỗi chữ lưu hai file trong collection.media:
- `{chữ}{hậu tố}.svg`: chữ tô đen, số thứ tự nét màu xám (như SVG KanjiVG), kèm dữ liệu đường giữa
  nét (data-median) để tạo lại GIF mà không cần mạng;
- `{chữ}{hậu tố}.gif`: GIF thứ tự nét (ve_gif.tao_gif_vien).
"""

import json
import math
import os
import re
import urllib.parse

from . import chung
from .ve_gif import tao_gif_vien

URL_HANZI_WRITER = "https://cdn.jsdelivr.net/npm/hanzi-writer-data@2.0/{}.json"
URL_MOE = "https://raw.githubusercontent.com/g0v/zh-stroke-data/master/json/{:x}.json"
TEN_NGUON = {"hanzi_writer": "Make Me a Hanzi (hanzi-writer-data)", "moe": "教育部 筆順 (g0v/zh-stroke-data)"}

_MOE_TI_LE = 1024 / 2150
_RE_SO = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_RE_PATH = re.compile(r"<path\b[^>]*>", re.I)
_RE_ID = re.compile(r"""\sid\s*=\s*(["'])s(\d+)\1""")
_RE_D = re.compile(r"""\sd\s*=\s*(["'])(.*?)\1""", re.S)
_RE_GIUA = re.compile(r"""\sdata-median\s*=\s*(["'])(.*?)\1""", re.S)

_DA_TAI = {}  # (nguồn, chữ) -> list nét đã tải trong phiên này (None: nguồn không có chữ đó)


def la_han(c):
    v = ord(c)
    return 0x4E00 <= v <= 0x9FFF or 0x3400 <= v <= 0x4DBF or 0xF900 <= v <= 0xFAFF or 0x20000 <= v <= 0x2EBEF


def tach(chu, bo_qua=""):
    ds = []
    for c in chu:
        if la_han(c) and c not in bo_qua and c not in ds:
            ds.append(c)
    return ds


# ── Đổi dữ liệu về hệ chung ─────────────────────────────────────────────────


def _so(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


def _lat_y(d):
    """Path Make Me a Hanzi (y hướng lên) -> y hướng xuống: y' = 900 - y (toạ độ tương đối: -y)."""
    ra, lenh, chan = [], None, 0
    for t in _RE_SO.findall(d):
        if t.isalpha():
            lenh, chan = t, 0
            ra.append(t)
            continue
        v = float(t)
        if chan % 2:  # số thứ 2 của mỗi cặp là y
            v = -v if lenh.islower() else 900 - v
        ra.append(_so(v))
        chan += 1
    return " ".join(ra)


def tu_hanzi_writer(du_lieu):
    d = json.loads(du_lieu)
    return [
        (_lat_y(vien), [(float(x), 900 - float(y)) for x, y in giua])
        for vien, giua in zip(d["strokes"], d["medians"])
    ]


def _moe(p):
    return (p["x"] - 1024) * _MOE_TI_LE + 512, (p["y"] - 1024) * _MOE_TI_LE + 512


def tu_moe(du_lieu):
    net = []
    for n in json.loads(du_lieu):
        phan = []
        for lenh in n["outline"]:
            loai = lenh["type"]
            if loai in ("M", "L"):
                diem = [_moe(lenh)]
            elif loai == "Q":
                diem = [_moe(lenh["begin"]), _moe(lenh["end"])]
            elif loai == "C":
                diem = [_moe(lenh["begin"]), _moe(lenh["mid"]), _moe(lenh["end"])]
            else:
                continue
            phan.append(loai + " " + " ".join(f"{_so(x)} {_so(y)}" for x, y in diem))
        if phan:
            net.append((" ".join(phan) + " Z", [_moe(p) for p in n["track"]]))
    return net


# ── Tải ─────────────────────────────────────────────────────────────────────


def biet_khong_co(k, nguon):
    """Nguồn đã báo không có chữ này (404) trong phiên Anki hiện tại."""
    return (nguon, k) in _DA_TAI and _DA_TAI[(nguon, k)] is None


def tai_net(k, nguon):
    """list (viền, đường giữa) của chữ k theo hệ chung, hoặc None nếu nguồn không có chữ đó."""
    khoa = (nguon, k)
    if khoa not in _DA_TAI:
        if nguon == "moe":
            du_lieu = chung.tai(URL_MOE.format(ord(k)))
            _DA_TAI[khoa] = None if du_lieu is None else tu_moe(du_lieu)
        else:
            du_lieu = chung.tai(URL_HANZI_WRITER.format(urllib.parse.quote(k)))
            _DA_TAI[khoa] = None if du_lieu is None else tu_hanzi_writer(du_lieu)
    return _DA_TAI[khoa]


# ── SVG tĩnh ────────────────────────────────────────────────────────────────


def tao_svg(k, net, nguon):
    """SVG 109×109 (như KanjiVG): nét tô đen, số thứ tự nét xám ở đầu nét, kèm data-median."""
    duong, so = [], []
    for i, (vien, giua) in enumerate(net, 1):
        diem = " ".join(f"{round(x)},{round(y)}" for x, y in giua)
        duong.append(f'<path id="s{i}" d="{vien}" data-median="{diem}"/>')
        if not giua:
            continue
        (x0, y0), (x1, y1) = giua[0], giua[1] if len(giua) > 1 else giua[0]
        dai = math.dist((x0, y0), (x1, y1)) or 1.0
        x = min(988, max(36, x0 - (x1 - x0) / dai * 60))
        y = min(988, max(36, y0 - (y1 - y0) / dai * 60))
        so.append(f'<text x="{round(x)}" y="{round(y)}">{i}</text>')
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<svg xmlns="http://www.w3.org/2000/svg" width="109" height="109" viewBox="0 0 1024 1024">\n'
        f"<!-- {k}: {TEN_NGUON.get(nguon, nguon)}; tạo bởi add-on Anki {chung.ten_addon()} -->\n"
        '<g fill="#1a1a1a">\n' + "\n".join(duong) + "\n</g>\n"
        '<g font-family="Arial, sans-serif" font-size="72" fill="#808080" stroke="#ffffff" stroke-width="14"'
        ' paint-order="stroke" text-anchor="middle" dominant-baseline="central">\n' + "\n".join(so) + "\n</g>\n"
        "</svg>\n"
    )


def doc_svg(svg):
    """SVG do tao_svg tạo -> list (viền, đường giữa); [] nếu không phải SVG của add-on."""
    net = []
    for the in _RE_PATH.findall(svg):
        m_id, m_d, m_giua = _RE_ID.search(the), _RE_D.search(the), _RE_GIUA.search(the)
        if not (m_id and m_d and m_giua):
            continue
        try:
            giua = [tuple(float(v) for v in p.split(",")) for p in m_giua.group(2).split()]
        except ValueError:
            return []
        if any(len(p) != 2 for p in giua):
            return []
        net.append((int(m_id.group(2)), m_d.group(2), giua))
    net.sort(key=lambda x: x[0])
    return [(d, giua) for _, d, giua in net]


# ── Làm media cho một chữ ───────────────────────────────────────────────────


def lam(col, k, cfg, ten_file, nguon):
    """Tạo GIF / SVG còn thiếu của chữ k (chạy ở luồng phụ). Trả như xu_ly.lam của bản tiếng Nhật."""
    kq = {"gif": False, "svg": False, "khong_co": False, "loi": None, "so_net": 0}
    thu_muc = col.media.dir()
    ten_svg, ten_gif = ten_file(k, "svg"), ten_file(k, "gif")
    co_svg = os.path.exists(os.path.join(thu_muc, ten_svg))
    co_gif = os.path.exists(os.path.join(thu_muc, ten_gif))
    can_gif = cfg["ghi_de_gif"] or not co_gif
    if not (can_gif or not co_svg):
        return kq
    net = []
    if co_svg:
        with open(os.path.join(thu_muc, ten_svg), encoding="utf-8", errors="replace") as f:
            net = doc_svg(f.read())
    if not co_svg or (can_gif and not net):
        try:
            tai = tai_net(k, nguon)
        except Exception as e:
            kq["loi"] = str(e) or type(e).__name__
            return kq
        if not tai:
            kq["khong_co"] = True
            return kq
        if not co_svg:
            chung.ghi_media(col, ten_svg, tao_svg(k, tai, nguon).encode("utf-8"))
            kq["svg"] = True
        if not net:
            net = tai
    if can_gif:
        gif = tao_gif_vien(net, cfg["kich_thuoc"], cfg["ms_moi_net"], cfg["ms_giu_cuoi"])
        chung.ghi_media(col, ten_gif, gif)
        kq["gif"] = True
        kq["so_net"] = len(net)
    return kq
