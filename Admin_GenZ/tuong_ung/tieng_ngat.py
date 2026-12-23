"""Tiếng ngắt giữa các âm Audio_JP / Audio_VN của thẻ kanji (✎ KJ, kanji.ke_hoach): file TEP_NGAT trong media, dài
GIAY giây: im lặng hoặc một tiếng "tinh" (add-on tự tạo, chỉ thư viện chuẩn). Chọn ở Admin_GenZ › Ôn tập › Tiếng ngắt
giữa các từ (thẻ kanji) (config kj_tieng_ngat): đổi tiếng = ghi lại nội dung file, note không đổi; đồng bộ media
mang file mới sang điện thoại. Khác kanji.TEP_IM (_kj_im.wav): luôn im lặng (ngắt của note bản trước).
Note của bản trước (ngắt bằng _kj_im.wav): chọn tiếng thì hỏi đổi sang TEP_NGAT, một bước hoàn tác."""

import math
import os
import struct
import tempfile

from aqt import mw
from aqt.operations import CollectionOp
from aqt.qt import QActionGroup, QMenu, qconnect
from aqt.sound import av_player
from aqt.utils import askUser, tooltip

from .. import chung

TEP_NGAT = "_kj_ngat.wav"  # tên bắt đầu bằng "_": Check Media không coi là file thừa
GIAY = 1.0  # độ dài cả file (giây)
TRUOC = 0.3  # im lặng trước tiếng tinh (giây)
TAN_SO = 22050
NGAT = f'<span class="kj-im">[sound:{TEP_NGAT}]</span>'  # .kj-im: trình phát của mẫu thẻ không tính là một từ
NGAT_CU = '<span class="kj-im">[sound:_kj_im.wav]</span>'  # bản trước
MENU = "Tiếng ngắt giữa các từ (thẻ kanji)"
# (khoá, tên trong menu, (hoà âm [(Hz, biên độ)], tắt dần (s), độ dài tiếng (s), biên độ đỉnh)); "im": im lặng
CAC_TIENG = (
    ("im", "Im lặng", None),
    ("chuong", "Chuông nhẹ", (((1318.5, 1), (2637, .35), (3955.5, .12)), .14, .6, .30)),
    ("tinh", "Tinh cao, ngắn", (((1760, 1), (3520, .2)), .05, .25, .30)),
    ("tram", "Trầm ấm", (((880, 1), (1760, .25), (2640, .08)), .09, .4, .35)),
)


def khoa(c):
    """config kj_tieng_ngat -> khoá hợp lệ của CAC_TIENG (mặc định "im")."""
    gt = c.get("kj_tieng_ngat")
    return gt if gt in [x[0] for x in CAC_TIENG] else CAC_TIENG[0][0]


def wav(k):
    """Nội dung WAV (PCM 16 bit, một kênh) của tiếng `k`: TRUOC giây im, tiếng tinh tắt dần, rồi im cho đủ GIAY giây."""
    tham_so = next(t for kk, _, t in CAC_TIENG if kk == k)
    mau = [0.0] * int(GIAY * TAN_SO)
    if tham_so is not None:
        hoa_am, tat, dai, dinh = tham_so
        n, dau = int(dai * TAN_SO), int(TRUOC * TAN_SO)
        tho = []
        for i in range(n):
            t = i / TAN_SO
            bao = min(1.0, t / 0.003) * math.exp(-t / tat) * min(1.0, (n - i) / (0.02 * TAN_SO))
            tho.append(bao * sum(a * math.sin(2 * math.pi * f * t) for f, a in hoa_am))
        dinh_tho = max(abs(x) for x in tho)
        mau[dau:dau + n] = [x / dinh_tho * dinh for x in tho]
    du = struct.pack(f"<{len(mau)}h", *(round(x * 32767) for x in mau))
    return (b"RIFF" + struct.pack("<I", 36 + len(du)) + b"WAVE"
            + b"fmt " + struct.pack("<IHHIIHH", 16, 1, 1, TAN_SO, TAN_SO * 2, 2, 16)
            + b"data" + struct.pack("<I", len(du)) + du)


def dam_bao(col, k):
    """Ghi TEP_NGAT (tiếng `k`) vào thư mục media nếu chưa có hay khác nội dung. Ghi thẳng file: media.write_data gặp
    tên trùng mà khác nội dung thì đổi tên file; đồng bộ media nhận ra file đã đổi."""
    p, du = os.path.join(col.media.dir(), TEP_NGAT), wav(k)
    try:
        with open(p, "rb") as f:
            if f.read() == du:
                return
    except OSError:  # chưa có
        pass
    with open(p, "wb") as f:
        f.write(du)


def nghe_thu(k):
    """Phát tiếng `k` (file tạm, không đụng media)."""
    p = os.path.join(tempfile.gettempdir(), f"admin_genz_ngat_{k}.wav")
    with open(p, "wb") as f:
        f.write(wav(k))
    av_player.play_file(p)


def note_cu(col):
    """nid các note còn ngắt kiểu cũ (NGAT_CU)."""
    return col.db.list("select id from notes where flds like ?", f"%{NGAT_CU}%")


def doi_note_cu(col, nids):
    """NGAT_CU -> NGAT trong mọi trường của các note `nids`, một bước hoàn tác."""
    pos = col.add_custom_undo_entry("Đổi tiếng ngắt thẻ kanji")
    notes = []
    for nid in nids:
        try:
            note = col.get_note(nid)
        except Exception:  # note đã bị xoá
            continue
        doi = False
        for ten, gt in note.items():
            if NGAT_CU in gt:
                note[ten] = gt.replace(NGAT_CU, NGAT)
                doi = True
        if doi:
            notes.append(note)
    if notes:
        col.update_notes(notes)
    return col.merge_undo_entries(pos)


def menu(cau_hinh, luu, cha=None):
    """Menu con chọn tiếng (dấu chấm ở tiếng đang dùng). Chọn: lưu config, ghi TEP_NGAT, phát thử; còn note ngắt kiểu
    cũ thì hỏi đổi. cau_hinh(): config phần tuong_ung; luu(c): lưu config đó."""
    m = QMenu(MENU, cha or mw)
    nhom = QActionGroup(m)
    cac = {}
    for k, chu, _ in CAC_TIENG:
        a = m.addAction(chu)
        a.setCheckable(True)
        nhom.addAction(a)
        qconnect(a.triggered, lambda _b=False, k=k: _chon(k, cau_hinh, luu))
        cac[k] = a

    def hien():
        if mw.col is not None:
            cac[khoa(cau_hinh())].setChecked(True)

    qconnect(m.aboutToShow, hien)
    m.setToolTipsVisible(True)
    for a in cac.values():
        a.setToolTip(f"Giữa hai âm liền nhau của Audio_JP / Audio_VN (file {TEP_NGAT}, {GIAY:g} giây). Chọn là phát thử")
    return m


def _chon(k, cau_hinh, luu):
    if mw.col is None:
        return
    c = cau_hinh()
    c["kj_tieng_ngat"] = k
    luu(c)
    dam_bao(mw.col, k)
    nghe_thu(k)
    ten = next(chu for kk, chu, _ in CAC_TIENG if kk == k)
    nids = note_cu(mw.col) if k != "im" else []
    if not nids:
        tooltip(f"Tiếng ngắt thẻ kanji: {ten}.", parent=mw)
        return
    if not askUser(f"Tiếng ngắt thẻ kanji: {ten}.\n\n{len(nids)} note kanji còn ngắt bằng khoảng lặng cũ (_kj_im.wav). "
                   f"Đổi sang tiếng mới ({TEP_NGAT}) luôn?\nChỉ đổi thẻ âm ngắt, không đụng âm của từ. "
                   "Hoàn tác: Edit > Undo.", parent=mw, title=chung.TEN):
        tooltip(f"Tiếng ngắt thẻ kanji: {ten}. Note cũ đổi dần khi ✎ KJ ghi lại.", period=5000, parent=mw)
        return
    CollectionOp(mw, lambda col: doi_note_cu(col, nids)).success(
        lambda _r: tooltip(f"Đã đổi tiếng ngắt ở {len(nids)} note kanji: {ten}. Hoàn tác: Edit > Undo.", period=5000,
                           parent=mw)).run_in_background()
