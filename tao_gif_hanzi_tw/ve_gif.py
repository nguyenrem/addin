"""Vẽ GIF thứ tự nét, giống KanjiStrokeService.GenerateStrokeGifAsync của TextToImageWebAPI.
File này giống hệt nhau trong tao_gif_kanji và tao_gif_hanzi.

- 25 khung/giây (40 ms). Mỗi nét có max(2, ms_moi_net // 40) khung, nét đang viết dài dần.
- Nền trắng, lưới đứt nét đen 1 px [4, 4] qua tâm (không khử răng cưa).
- tao_gif (KanjiVG, nét là đường giữa): nét đã xong #2c2c2c dày 3.5, nét đang viết #D9531F dày 4
  (đơn vị KanjiVG 109×109), đầu và góc tròn.
- tao_gif_vien (nét là hình viền: Make Me a Hanzi, Bộ Giáo dục Đài Loan): tô viền nét cùng màu như
  trên; nét đang viết lộ dần theo một "cọ" dày chạy dọc đường giữa của nét, như Hanzi Writer.
- Khung cuối: mọi nét #1A1A1A, giữ ms_giu_cuoi. GIF lặp mãi.

Vẽ bằng QPainter, mã hoá GIF89a (LZW) bằng Python thuần, không cần Pillow. Mỗi khung sau chỉ ghi
vùng chữ nhật đổi so với khung trước (disposal "giữ nguyên"), nên file nhỏ và tạo nhanh.
"""

import math
import re
import struct

from aqt.qt import QColor, QImage, QPainter, QPainterPath, QPen, QPointF, QPolygonF, Qt

MS_KHUNG = 40
MAU_LUOI = (0, 0, 0)
MAU_XONG = (0x2C, 0x2C, 0x2C)
MAU_DANG = (0xD9, 0x53, 0x1F)
MAU_CUOI = (0x1A, 0x1A, 0x1A)
_TRANG = (255, 255, 255)

_RE_SO = re.compile(r"[MmLlHhVvCcSsQqTtAaZz]|[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?")
_SO_THAM_SO = {"m": 2, "l": 2, "h": 1, "v": 1, "c": 6, "s": 4, "q": 4, "t": 2, "a": 7}


# ── Path SVG -> đường gấp khúc ─────────────────────────────────────────────


def phan_tich_duong(d, ti_le, buoc=1.0):
    """Path SVG (toạ độ 109×109) -> list đường gấp khúc theo pixel (nhân ti_le).
    Đường cong chia nhỏ còn khoảng `buoc` pixel một đoạn."""
    tok = _RE_SO.findall(d)
    cac_duong, cur = [], None
    x = y = x0 = y0 = 0.0
    dk3 = dk2 = None  # điểm điều khiển cuối của C/S và Q/T (để phản chiếu cho S/T)
    lenh, i, n = None, 0, len(tok)

    def them(px, py):
        nonlocal cur
        if cur is None:
            cur = [(x * ti_le, y * ti_le)]
            cac_duong.append(cur)
        cur.append((px * ti_le, py * ti_le))

    def cong(diem):  # đường cong Bézier bậc 2/3 từ (x, y)
        dai = sum(math.dist(a, b) for a, b in zip(diem, diem[1:])) + math.dist(diem[0], diem[-1])
        so_doan = max(2, math.ceil(dai / 2 * ti_le / buoc))
        bac = len(diem) - 1
        for j in range(1, so_doan + 1):
            t = j / so_doan
            u = 1 - t
            he_so = (u * u, 2 * u * t, t * t) if bac == 2 else (u * u * u, 3 * u * u * t, 3 * u * t * t, t * t * t)
            them(sum(h * p[0] for h, p in zip(he_so, diem)), sum(h * p[1] for h, p in zip(he_so, diem)))

    while i < n:
        if tok[i].isalpha():
            lenh = tok[i]
            i += 1
        if lenh is None:
            break
        thuong = lenh.lower()
        tuong_doi = lenh.islower()
        if thuong == "z":
            if cur is not None and (x, y) != (x0, y0):
                them(x0, y0)
            x, y = x0, y0
            cur, dk3, dk2, lenh = None, None, None, None
            continue
        k = _SO_THAM_SO[thuong]
        so = tok[i : i + k]
        if len(so) < k or any(t.isalpha() for t in so):
            break
        so = [float(t) for t in so]
        i += k
        if thuong in "hv":
            gia_tri = so[0] + ((x if thuong == "h" else y) if tuong_doi else 0)
            so = [gia_tri, y] if thuong == "h" else [x, gia_tri]
        elif tuong_doi:
            so = [v + (x if j % 2 == 0 else y) for j, v in enumerate(so)] if thuong != "a" else so[:5] + [so[5] + x, so[6] + y]
        if thuong == "m":
            x = x0 = so[0]
            y = y0 = so[1]
            cur = [(x * ti_le, y * ti_le)]
            cac_duong.append(cur)
            dk3 = dk2 = None
            lenh = "l" if tuong_doi else "L"  # cặp số tiếp theo sau M là L
            continue
        if thuong in "lhv":
            them(so[0], so[1])
            dk3 = dk2 = None
        elif thuong == "c":
            cong([(x, y), (so[0], so[1]), (so[2], so[3]), (so[4], so[5])])
            dk3, dk2 = (so[2], so[3]), None
        elif thuong == "s":
            p1 = (2 * x - dk3[0], 2 * y - dk3[1]) if dk3 else (x, y)
            cong([(x, y), p1, (so[0], so[1]), (so[2], so[3])])
            dk3, dk2 = (so[0], so[1]), None
        elif thuong == "q":
            cong([(x, y), (so[0], so[1]), (so[2], so[3])])
            dk3, dk2 = None, (so[0], so[1])
        elif thuong == "t":
            p1 = (2 * x - dk2[0], 2 * y - dk2[1]) if dk2 else (x, y)
            cong([(x, y), p1, (so[0], so[1])])
            dk3, dk2 = None, p1
        else:  # "a": KanjiVG không dùng cung tròn, nối thẳng tới điểm cuối
            them(so[5], so[6])
            dk3 = dk2 = None
        x, y = (so[5], so[6]) if thuong == "a" else (so[-2], so[-1])
    return cac_duong


def _do_dai(cac_duong):
    return sum(math.dist(a, b) for pts in cac_duong for a, b in zip(pts, pts[1:]))


def _cat(cac_duong, con):
    """Phần đầu dài `con` pixel của nét (như SKPathMeasure.GetSegment(0, con))."""
    ket_qua = []
    for pts in cac_duong:
        if con <= 1e-9:
            break
        phan = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            l = math.dist(a, b)
            if l >= con:
                t = con / l if l else 0.0
                phan.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
                con = 0
                break
            phan.append(b)
            con -= l
        ket_qua.append(phan)
    return ket_qua


# ── Vẽ khung ────────────────────────────────────────────────────────────────


def _but(mau, rong):
    but = QPen(QColor(*mau))
    but.setWidthF(rong)
    but.setCapStyle(Qt.PenCapStyle.RoundCap)
    but.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    return but


def _nen(kt):
    anh = QImage(kt, kt, QImage.Format.Format_RGB32)
    anh.fill(QColor(*_TRANG))
    but = QPen(QColor(*MAU_LUOI))
    but.setWidthF(1)
    but.setCapStyle(Qt.PenCapStyle.FlatCap)
    but.setDashPattern([4.0, 4.0])
    p = QPainter(anh)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
    p.setPen(but)
    p.drawLine(QPointF(kt / 2, 0), QPointF(kt / 2, kt))
    p.drawLine(QPointF(0, kt / 2), QPointF(kt, kt / 2))
    p.end()
    return anh


def _ve(anh, cac_duong, but):
    p = QPainter(anh)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(but)
    for pts in cac_duong:
        if len(pts) == 1:
            p.drawPoint(QPointF(*pts[0]))
        elif pts:
            p.drawPolyline(QPolygonF([QPointF(px, py) for px, py in pts]))
    p.end()


def _bang_mau():
    """256 màu: thang xám (nền, lưới, nét xong, nét cuối và viền khử răng cưa của chúng),
    trắng→cam, xám đậm→cam, đen→cam (viền nét đang viết)."""
    mau = []

    def them(c):
        v = 0xFF000000 | (round(c[0]) << 16) | (round(c[1]) << 8) | round(c[2])
        if v not in mau:
            mau.append(v)

    def tron(a, b, t):
        return tuple(a[j] + (b[j] - a[j]) * t for j in range(3))

    for v in range(0, 256, 2):
        them((v, v, v))
    them(_TRANG)
    for k in range(1, 65):
        them(tron(_TRANG, MAU_DANG, k / 64))
    for k in range(1, 48):
        them(tron(MAU_XONG, MAU_DANG, k / 48))
    for k in range(1, 16):
        them(tron(MAU_LUOI, MAU_DANG, k / 16))
    mau += [mau[-1]] * (256 - len(mau))
    return mau[:256]


def _chi_so(anh, bang):
    """Ảnh RGB32 -> bytes chỉ số màu (w*h), mỗi điểm lấy màu gần nhất trong bảng."""
    q = anh.convertToFormat(QImage.Format.Format_Indexed8, bang)
    w, h, dong = q.width(), q.height(), q.bytesPerLine()
    con_tro = q.constBits()
    con_tro.setsize(q.sizeInBytes())
    tho = bytes(con_tro)
    if dong == w:
        return tho[: w * h]
    return b"".join(tho[y * dong : y * dong + w] for y in range(h))


# ── Mã hoá GIF ─────────────────────────────────────────────────────────────


def _lzw(px, co=8):
    xoa = 1 << co
    het = xoa + 1
    rong, ma_moi = co + 1, het + 1
    bang = {}
    ra = bytearray()
    tich, so_bit = xoa, rong  # mã xoá đầu tiên
    it = iter(px)
    truoc = next(it)
    for b in it:
        khoa = (truoc << 8) | b
        ma = bang.get(khoa)
        if ma is not None:
            truoc = ma
            continue
        tich |= truoc << so_bit
        so_bit += rong
        while so_bit >= 8:
            ra.append(tich & 0xFF)
            tich >>= 8
            so_bit -= 8
        if ma_moi < 4096:
            bang[khoa] = ma_moi
            ma_moi += 1
            if ma_moi > (1 << rong) and rong < 12:
                rong += 1
        else:  # bảng đầy: phát mã xoá, làm lại từ đầu
            tich |= xoa << so_bit
            so_bit += rong
            bang.clear()
            rong, ma_moi = co + 1, het + 1
        truoc = b
    for ma in (truoc, het):
        tich |= ma << so_bit
        so_bit += rong
        while so_bit >= 8:
            ra.append(tich & 0xFF)
            tich >>= 8
            so_bit -= 8
    if so_bit:
        ra.append(tich & 0xFF)
    return ra


def _khoi(du_lieu):
    ra = bytearray()
    for i in range(0, len(du_lieu), 255):
        doan = du_lieu[i : i + 255]
        ra.append(len(doan))
        ra += doan
    ra.append(0)
    return ra


def _vung_doi(a, b, w, h):
    """Hình chữ nhật nhỏ nhất bao các điểm khác nhau giữa hai khung: (x0, y0, x1, y1) hoặc None."""
    dong_doi = [y for y in range(h) if a[y * w : (y + 1) * w] != b[y * w : (y + 1) * w]]
    if not dong_doi:
        return None
    x0, x1 = w, -1
    for y in dong_doi:
        v = int.from_bytes(a[y * w : (y + 1) * w], "big") ^ int.from_bytes(b[y * w : (y + 1) * w], "big")
        x0 = min(x0, w - 1 - (v.bit_length() - 1) // 8)
        x1 = max(x1, w - 1 - ((v & -v).bit_length() - 1) // 8)
    return x0, dong_doi[0], x1, dong_doi[-1]


class _Gif:
    def __init__(self, w, h, bang):
        self.w, self.h = w, h
        trang = 0xFF000000 | (255 << 16) | (255 << 8) | 255
        self.ra = bytearray(b"GIF89a")
        self.ra += struct.pack("<HHBBB", w, h, 0xF7, bang.index(trang), 0)
        for c in bang:
            self.ra += bytes(((c >> 16) & 0xFF, (c >> 8) & 0xFF, c & 0xFF))
        self.ra += b"!\xff\x0bNETSCAPE2.0\x03\x01\x00\x00\x00"  # lặp mãi
        self.truoc = None

    def khung(self, px, tre_cs):
        w, h = self.w, self.h
        vung = (0, 0, w - 1, h - 1) if self.truoc is None else _vung_doi(self.truoc, px, w, h)
        if vung is None:  # khung y hệt khung trước: ghi 1 điểm để giữ thời gian chờ
            vung = (0, 0, 0, 0)
        x0, y0, x1, y1 = vung
        self.ra += b"!\xf9\x04\x04" + struct.pack("<H", tre_cs) + b"\x00\x00"
        self.ra += b"," + struct.pack("<HHHHB", x0, y0, x1 - x0 + 1, y1 - y0 + 1, 0)
        du_lieu = b"".join(px[y * w + x0 : y * w + x1 + 1] for y in range(y0, y1 + 1))
        self.ra += b"\x08" + _khoi(_lzw(du_lieu))
        self.truoc = px

    def xong(self):
        return bytes(self.ra + b";")


# ── Tạo GIF ─────────────────────────────────────────────────────────────────


def tao_gif(cac_net, kich_thuoc=300, ms_moi_net=600, ms_giu_cuoi=2000):
    """cac_net: list chuỗi path "d" (KanjiVG) theo thứ tự nét -> bytes GIF."""
    if not cac_net:
        raise ValueError("không có nét nào")
    ti_le = kich_thuoc / 109
    duong = [phan_tich_duong(d, ti_le) for d in cac_net]
    dai = [_do_dai(x) for x in duong]
    so_khung = max(2, ms_moi_net // MS_KHUNG)
    bang = _bang_mau()
    gif = _Gif(kich_thuoc, kich_thuoc, bang)
    but_xong = _but(MAU_XONG, 3.5 * ti_le)
    but_dang = _but(MAU_DANG, 4 * ti_le)
    nen = _nen(kich_thuoc)
    for i, d in enumerate(duong):
        if i:
            _ve(nen, duong[i - 1], but_xong)
        for f in range(1, so_khung + 1):
            anh = nen.copy()
            _ve(anh, _cat(d, dai[i] * f / so_khung), but_dang)
            gif.khung(_chi_so(anh, bang), MS_KHUNG // 10)
    anh = _nen(kich_thuoc)
    _ve(anh, [pts for x in duong for pts in x], _but(MAU_CUOI, 3.5 * ti_le))
    gif.khung(_chi_so(anh, bang), ms_giu_cuoi // 10)
    return gif.xong()


# ── Nét dạng viền (ô 1024×1024, trục y hướng xuống) ─────────────────────────

_RONG_CO = 200  # bề rộng "cọ" làm lộ nét (đơn vị 1024), như STROKE_WIDTH của Hanzi Writer
_SO_THAM_SO_VIEN = {"m": 2, "l": 2, "q": 4, "c": 6}


def _duong_vien(d, ti_le):
    """Path viền một nét (M/L/Q/C/Z) -> QPainterPath theo pixel."""
    tok = _RE_SO.findall(d)
    path = QPainterPath()
    path.setFillRule(Qt.FillRule.WindingFill)
    x = y = 0.0
    lenh, i, n = None, 0, len(tok)

    def diem(px, py):
        return QPointF(px * ti_le, py * ti_le)

    while i < n:
        if tok[i].isalpha():
            lenh = tok[i]
            i += 1
        if lenh is None:
            break
        thuong = lenh.lower()
        if thuong == "z":
            path.closeSubpath()
            lenh = None
            continue
        k = _SO_THAM_SO_VIEN.get(thuong)
        if k is None:  # Make Me a Hanzi chỉ dùng M, L, Q, C, Z
            break
        so = tok[i : i + k]
        if len(so) < k or any(t.isalpha() for t in so):
            break
        so = [float(t) for t in so]
        i += k
        if lenh.islower():
            so = [v + (x if j % 2 == 0 else y) for j, v in enumerate(so)]
        if thuong == "m":
            path.moveTo(diem(so[0], so[1]))
            lenh = "l" if lenh.islower() else "L"
        elif thuong == "l":
            path.lineTo(diem(so[0], so[1]))
        elif thuong == "q":
            path.quadTo(diem(so[0], so[1]), diem(so[2], so[3]))
        else:
            path.cubicTo(diem(so[0], so[1]), diem(so[2], so[3]), diem(so[4], so[5]))
        x, y = so[-2], so[-1]
    return path


def _duong_giua(cac_diem, ti_le):
    """Đường giữa của nét -> đường gấp khúc theo pixel, kéo dài đầu nét thêm nửa bề rộng cọ để
    khung đầu chưa lộ gì (như extendStart của Hanzi Writer)."""
    pts = [(px * ti_le, py * ti_le) for px, py in cac_diem]
    if len(pts) >= 2:
        (x0, y0), (x1, y1) = pts[0], pts[1]
        dai = math.dist(pts[0], pts[1])
        if dai:
            k = _RONG_CO / 2 * ti_le / dai
            pts.insert(0, (x0 - (x1 - x0) * k, y0 - (y1 - y0) * k))
    return [pts]


def _lop(anh):
    lop = QImage(anh.size(), QImage.Format.Format_ARGB32_Premultiplied)
    lop.fill(Qt.GlobalColor.transparent)
    return lop


def _to(anh, vien, mau):
    p = QPainter(anh)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.fillPath(vien, QColor(*mau))
    p.end()


def _lo_net(anh, vien, giua, con, but_co, mau):
    """Tô phần của nét `vien` mà cọ đã quét qua khi chạy `con` pixel dọc đường giữa `giua`."""
    net = _lop(anh)
    _to(net, vien, mau)
    co = _lop(anh)
    _ve(co, _cat(giua, con), but_co)
    p = QPainter(net)
    p.setCompositionMode(QPainter.CompositionMode.CompositionMode_DestinationIn)
    p.drawImage(0, 0, co)  # vẽ cả ảnh nên chạm mọi điểm: ngoài vệt cọ thành trong suốt
    p.end()
    p = QPainter(anh)
    p.drawImage(0, 0, net)
    p.end()


def tao_gif_vien(cac_net, kich_thuoc=300, ms_moi_net=600, ms_giu_cuoi=2000):
    """cac_net: list (path viền, list điểm (x, y) đường giữa) theo thứ tự nét, toạ độ ô 1024×1024
    trục y hướng xuống -> bytes GIF."""
    if not cac_net:
        raise ValueError("không có nét nào")
    ti_le = kich_thuoc / 1024
    vien = [_duong_vien(d, ti_le) for d, _ in cac_net]
    giua = [_duong_giua(m, ti_le) for _, m in cac_net]
    dai = [_do_dai(g) for g in giua]
    so_khung = max(2, ms_moi_net // MS_KHUNG)
    bang = _bang_mau()
    gif = _Gif(kich_thuoc, kich_thuoc, bang)
    but_co = _but((0, 0, 0), _RONG_CO * ti_le)
    nen = _nen(kich_thuoc)
    for i in range(len(cac_net)):
        if i:
            _to(nen, vien[i - 1], MAU_XONG)
        for f in range(1, so_khung + 1):
            anh = nen.copy()
            if f == so_khung:  # khung cuối của nét: tô đủ viền
                _to(anh, vien[i], MAU_DANG)
            else:
                _lo_net(anh, vien[i], giua[i], dai[i] * f / so_khung, but_co, MAU_DANG)
            gif.khung(_chi_so(anh, bang), MS_KHUNG // 10)
    anh = _nen(kich_thuoc)
    for v in vien:
        _to(anh, v, MAU_CUOI)
    gif.khung(_chi_so(anh, bang), ms_giu_cuoi // 10)
    return gif.xong()
