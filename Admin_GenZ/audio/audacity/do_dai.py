"""Độ dài (giây) của file âm thanh mp3 / wav, chỉ dùng thư viện chuẩn (Anki không có mutagen / ffprobe).

- mp3: đếm mọi frame MPEG (bỏ thẻ ID3v2 đầu file, ID3v1 cuối file, frame Xing / Info / VBRI không chứa âm thanh),
  cộng số mẫu của từng frame: đúng cả file CBR lẫn VBR.
- wav: số mẫu = kích thước khối data / block align (PCM); định dạng nén thì theo khối fact, không có thì theo byte rate.
Định dạng khác: None."""

import os

DUOI = (".mp3", ".wav")  # các đuôi đo được

# kbps theo (MPEG1?, layer); chỉ số 0 (free format) và 15 (cấm) không dùng
_BITRATE = {
    (True, 1): (0, 32, 64, 96, 128, 160, 192, 224, 256, 288, 320, 352, 384, 416, 448),
    (True, 2): (0, 32, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320, 384),
    (True, 3): (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320),
    (False, 1): (0, 32, 48, 56, 64, 80, 96, 112, 128, 144, 160, 176, 192, 224, 256),
    (False, 2): (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160),
    (False, 3): (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160),
}
_TAN_SO = {3: (44100, 48000, 32000), 2: (22050, 24000, 16000), 0: (11025, 12000, 8000)}  # theo mã phiên bản


def _frame(b, i):
    """(độ dài byte, số mẫu, tần số) của frame MPEG bắt đầu ở b[i]; None nếu không phải đầu frame."""
    if b[i] != 0xFF or b[i + 1] & 0xE0 != 0xE0:
        return None
    phien_ban, layer = (b[i + 1] >> 3) & 3, 4 - ((b[i + 1] >> 1) & 3)  # phiên bản 1 = cấm; layer 4 = cấm
    ma_bit, ma_tan, dem = b[i + 2] >> 4, (b[i + 2] >> 2) & 3, (b[i + 2] >> 1) & 1
    if phien_ban == 1 or layer == 4 or ma_bit in (0, 15) or ma_tan == 3:
        return None
    mpeg1 = phien_ban == 3
    bit = _BITRATE[(mpeg1, layer)][ma_bit] * 1000
    tan = _TAN_SO[phien_ban][ma_tan]
    if layer == 1:
        return (12 * bit // tan + dem) * 4, 384, tan
    mau = 1152 if layer == 2 or mpeg1 else 576
    return mau // 8 * bit // tan + dem, mau, tan


def _mp3(b):
    i = 0
    if b[:3] == b"ID3" and len(b) >= 10:
        i = 10 + ((b[6] & 0x7F) << 21 | (b[7] & 0x7F) << 14 | (b[8] & 0x7F) << 7 | (b[9] & 0x7F))
        if b[5] & 0x10:  # có footer
            i += 10
    het = len(b) - (128 if b[-128:-125] == b"TAG" else 0)
    giay, dau = 0.0, True
    while i + 4 <= het:
        f = _frame(b, i)
        if f is None:  # rác giữa các frame: dò tới đầu frame kế
            i += 1
            continue
        dai, mau, tan = f
        if i + dai > het:  # frame cụt cuối file
            break
        # frame đầu chứa thẻ Xing / Info / VBRI: chỉ có thông tin, giải mã ra không có âm thanh
        if not (dau and any(t in b[i + 4:i + min(dai, 64)] for t in (b"Xing", b"Info", b"VBRI"))):
            giay += mau / tan
        dau = False
        i += dai
    return giay or None


def _wav(b):
    if b[:4] != b"RIFF" or b[8:12] != b"WAVE":
        return None
    i, kieu, tan, byte_giay, khoi, fact, data = 12, None, 0, 0, 0, None, None
    while i + 8 <= len(b):
        ma, n = b[i:i + 4], int.from_bytes(b[i + 4:i + 8], "little")
        than = b[i + 8:i + 8 + n]
        if ma == b"fmt " and len(than) >= 14:
            kieu = int.from_bytes(than[0:2], "little")
            tan = int.from_bytes(than[4:8], "little")
            byte_giay = int.from_bytes(than[8:12], "little")
            khoi = int.from_bytes(than[12:14], "little")
        elif ma == b"fact" and len(than) >= 4:
            fact = int.from_bytes(than[0:4], "little")
        elif ma == b"data":
            data = min(n, len(b) - i - 8)  # n = 0xFFFFFFFF khi ghi luồng: lấy tới hết file
        i += 8 + n + (n & 1)
    if data is None or not tan:
        return None
    if kieu in (1, 3, 0xFFFE) and khoi:  # PCM, float, extensible
        return data // khoi / tan
    if fact is not None:
        return fact / tan
    return data / byte_giay if byte_giay else None


def do_dai(duong_dan):
    """Độ dài giây của file; None nếu không đọc được hay không phải mp3 / wav."""
    duoi = os.path.splitext(duong_dan)[1].lower()
    if duoi not in DUOI:
        return None
    try:
        with open(duong_dan, "rb") as f:
            b = f.read()
    except OSError:
        return None
    return _mp3(b) if duoi == ".mp3" else _wav(b)
