"""Mở âm thanh của thẻ bằng Audacity: mỗi file một track trong cùng một cửa sổ, nối đuôi nhau theo thứ tự thẻ.

Cách mở: ghi file LOF của Audacity (mỗi dòng `file "đường dẫn" offset <giây bắt đầu>`; giây = tổng độ dài các file
trước, do_dai) rồi chạy Audacity với file đó. Chỉ đọc file trong collection.media, không ghi gì vào đó.

Lấy âm thanh nào:
- Như Anki phát: các [sound:] đã render của mặt trước rồi mặt sau từng thẻ.
- Theo trường (hop_truong): các [sound:] trong các trường chọn của note từng thẻ, theo thứ tự trường của kiểu note.
Cả hai: bỏ trùng, bỏ file "_…" (của mẫu thẻ, vd âm im lặng). Video và định dạng không đo được độ dài (chỉ đo mp3 /
wav): bỏ, báo số file.

Lệnh (phím tắt: config phần "audacity"; "theo trường": phim_..._truong):
- Thẻ đang hiện (phim_the): màn ôn, cửa sổ Preview.
- Cả bộ (phim_bo): bộ đang học (màn ôn, màn hình bộ: nút NUT ở hàng nút dưới; danh sách deck: bánh răng); cửa sổ
  Preview: bộ của thẻ đang xem. Thứ tự theo due (bộ thẻ lọc: thứ tự trong bộ).
- Thẻ đã chọn trong Browser: Browser > Admin_GenZ (phim_bo).
Admin_GenZ > Kiểm tra và chuột phải khi ôn: menu con MENU; cửa sổ Preview: nút "Audacity".
"""

import html
import os
import re
import shutil
import subprocess
import tempfile
from collections import Counter

from anki.sound import SoundOrVideoTag
from anki.utils import ids2str
from aqt import gui_hooks, mw, sip
from aqt.operations import QueryOp
from aqt.qt import QAction, QDialog, QDialogButtonBox, QMenu, QPushButton, QTimer, qconnect
from aqt.utils import askUser, showWarning, tooltip

from ... import chung
from .do_dai import DUOI, do_dai

PHAN = "audacity"
MENU = "Âm thanh bằng Audacity"  # menu con ở Admin_GenZ > Kiểm tra và chuột phải khi ôn
THE = "Mở âm thanh thẻ đang hiện bằng Audacity"
BO = "Mở âm thanh cả bộ bằng Audacity"
CHON = "Mở âm thanh thẻ đã chọn bằng Audacity"
THEO_TRUONG = " theo trường…"  # thêm vào tên lệnh: hỏi trường (hop_truong)
NUT = "Âm thanh (Audacity)"  # nút ở hàng nút dưới màn hình của bộ
LENH_NUT = "admin_genz_audacity"
NHIEU = 300  # quá số file này thì hỏi lại (mỗi file một track: Audacity mở rất lâu)
LOF = os.path.join(tempfile.gettempdir(), "admin_genz_audacity.lof")
_RE_AM = re.compile(r"\[sound:(.+?)\]")  # như Anki
# trình phát có thanh chạy của mẫu (#ls-thanh, tuong_ung/thanh_nghe): mẫu tự phát trường data-truong, không có thẻ
# âm thanh của Anki cho trường đó ở mặt đó
_RE_TRINH_PHAT = re.compile(r'<div\b[^>]*\bid="ls-thanh"[^>]*\bdata-truong="([^"]*)"')


def _phim(khoa):
    return lambda: chung.cau_hinh(PHAN).get(khoa) or ""


def tim_audacity():
    """Đường dẫn Audacity: config duong_dan; trống thì chỗ cài mặc định trên Windows, rồi PATH. None nếu không thấy."""
    p = (chung.cau_hinh(PHAN).get("duong_dan") or "").strip()
    if p:
        return p if os.path.isfile(p) else None
    for goc in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
                os.path.join(os.environ.get("LOCALAPPDATA") or "", "Programs")):
        p = os.path.join(goc or "", "Audacity", "Audacity.exe")
        if goc and os.path.isfile(p):
            return p
    return shutil.which("audacity")


def _note_cua(col, cids):
    """[(cid, mid, các trường)] theo thứ tự `cids`."""
    hang = {cid: (mid, flds) for cid, mid, flds in col.db.execute(
        f"select c.id, n.mid, n.flds from cards c join notes n on n.id = c.nid where c.id in {ids2str(cids)}")}
    return [(cid, hang[cid][0], hang[cid][1].split("\x1f")) for cid in cids if cid in hang]


def _ten_truong(col, mid):
    nt = col.models.get(mid)
    return [f["name"] for f in nt["flds"]] if nt else []


def truong_co_am(col, cids):
    """[(tên trường, số file)] của các trường có [sound:] trong note các thẻ, theo lần gặp đầu (thứ tự thẻ, thứ tự
    trường); trường cùng tên ở các kiểu note khác nhau tính chung."""
    dem = {}
    for _cid, mid, cac in _note_cua(col, cids):
        for ten, gt in zip(_ten_truong(col, mid), cac):
            am = _RE_AM.findall(gt)
            if am:
                dem.setdefault(ten, set()).update(html.unescape(a) for a in am)
    return [(ten, len(s)) for ten, s in dem.items()]


def _file_the(col, cids):
    for cid in cids:
        card = col.get_card(cid)
        for mat, tags in ((card.question(), card.question_av_tags()), (card.answer(), card.answer_av_tags())):
            m = _RE_TRINH_PHAT.search(mat)
            if m:
                note, truong = card.note(), html.unescape(m.group(1))
                if truong in note:
                    yield from (html.unescape(a) for a in _RE_AM.findall(note[truong]))
            for tag in tags:
                if isinstance(tag, SoundOrVideoTag):
                    yield tag.filename


def _file_truong(col, cids, truong):
    for _cid, mid, cac in _note_cua(col, cids):
        for ten, gt in zip(_ten_truong(col, mid), cac):
            if ten in truong:
                yield from (html.unescape(a) for a in _RE_AM.findall(gt))


def gom(col, cids, truong=None):
    """Âm thanh của các thẻ `cids` theo thứ tự thẻ: như Anki phát, hoặc chỉ các trường `truong`. Trả
    ([(đường dẫn, giây)], [tên file thiếu trong collection.media], [tên file không đo được độ dài])."""
    thu_muc = col.media.dir()
    da, co, thieu, khac = set(), [], [], []
    for ten in (_file_truong(col, cids, set(truong)) if truong else _file_the(col, cids)):
        if ten.startswith("_") or ten in da:
            continue
        da.add(ten)
        p = os.path.join(thu_muc, ten)
        if not os.path.isfile(p):
            thieu.append(ten)
            continue
        giay = do_dai(p)
        if giay is None:
            khac.append(ten)
        else:
            co.append((p, giay))
    return co, thieu, khac


def viet_lof(co, duong_dan):
    """Ghi file LOF `duong_dan` (UTF-8 có BOM: tên file tiếng Nhật): file sau bắt đầu ở chỗ file trước hết. Trả tổng
    giây."""
    t, dong = 0.0, []
    for p, giay in co:
        dong.append(f'file "{os.path.normpath(p)}" offset {t:.3f}')
        t += giay
    with open(duong_dan, "w", encoding="utf-8-sig") as f:
        f.write("\n".join(dong) + "\n")
    return t


def _thoi_gian(giay):
    phut, giay = divmod(round(giay), 60)
    return f"{phut} phút {giay} giây" if phut else f"{giay} giây"


def _mo(exe, kq, cha, truong=None):
    cha = chung.song(cha)  # Preview / Browser có thể đã đóng trong lúc gom
    co, thieu, khac = kq
    bo = []
    if khac:
        duoi = Counter(os.path.splitext(t)[1].lower() or "không đuôi" for t in khac)
        bo.append("bỏ " + ", ".join(f"{n} file {d}" for d, n in duoi.most_common()))
    if thieu:
        bo.append(f"{len(thieu)} file không có trong collection.media")
    them = f" ({'; '.join(bo)})" if bo else ""
    cua = f" ({', '.join(truong)})" if truong else ""
    if not co:
        tooltip(f"Không có file âm thanh {' / '.join(d.lstrip('.') for d in DUOI)} nào{cua}{them}.", parent=cha)
        return
    if len(co) > NHIEU and not askUser(f"Mở {len(co)} file trong Audacity (mỗi file một track)? Audacity sẽ mở khá "
                                       "lâu.", parent=cha, title=chung.TEN):
        return
    tong = viet_lof(co, LOF)
    try:
        subprocess.Popen([exe, LOF])
    except OSError as e:
        showWarning(f"Không chạy được Audacity ({exe}): {e}", parent=cha, title=chung.TEN)
        return
    tooltip(f"Audacity: {len(co)} file{cua}, {_thoi_gian(tong)}{them}.", period=5000, parent=cha)


def mo(cids, parent=None, theo_truong=False):
    """Mở âm thanh của các thẻ `cids` bằng Audacity (gom ở luồng nền: nhiều thẻ thì render lâu). theo_truong: hỏi
    trường trước (hop_truong), chỉ lấy âm thanh các trường đó."""
    if mw.col is None:
        return
    cha = parent or mw
    if not cids:
        tooltip("Không có thẻ nào.", parent=cha)
        return
    exe = tim_audacity()
    if exe is None:
        showWarning("Không tìm thấy Audacity. Cài Audacity, hoặc ghi đường dẫn Audacity.exe vào Admin_GenZ > "
                    "Cài đặt… > audacity > duong_dan.", parent=cha, title=chung.TEN)
        return
    truong = None
    if theo_truong:
        truong = chon_truong(cids, cha)
        if not truong:
            return
    QueryOp(parent=cha, op=lambda col: gom(col, cids, truong),
            success=lambda kq: _mo(exe, kq, cha, truong)).with_progress("Đang gom âm thanh…").run_in_background()


def chon_truong(cids, cha):
    """Hộp chọn trường (lưu lựa chọn vào config); trả tên các trường, None nếu huỷ / không có trường nào có âm thanh."""
    from .hop_truong import HopTruong

    cac = truong_co_am(mw.col, cids)
    if not cac:
        tooltip("Các thẻ này không có trường nào có âm thanh.", parent=cha)
        return None
    c = chung.cau_hinh(PHAN)
    hop = HopTruong(cha, len(cids), cac, c.get("truong") or [])
    if hop.exec() != QDialog.DialogCode.Accepted:
        return None
    c["truong"] = hop.chon()
    chung.ghi_cau_hinh(PHAN, c)
    return c["truong"]


def mo_the(card, parent=None, theo_truong=False):
    if card is None:
        tooltip("Không có thẻ đang hiện (dùng khi đang ôn hoặc xem Preview).", parent=parent or mw)
        return
    mo([card.id], parent, theo_truong)


def mo_bo(did, parent=None, theo_truong=False):
    """Mọi thẻ của bộ `did` (cả bộ con) theo thứ tự due."""
    if mw.col is None:
        return
    dids = mw.col.decks.deck_and_child_ids(did)
    mo(mw.col.db.list(f"select id from cards where did in {ids2str(dids)} order by due, ord, id"), parent, theo_truong)


def _the_dang_on():
    return mw.reviewer.card if mw.state == "review" else None


def _bo_dang_hoc(theo_truong=False):
    if mw.col is not None:
        mo_bo(mw.col.decks.get_current_id(), theo_truong=theo_truong)


def _hanh_dong(cha, chu, ham, khoa, goi_y=""):
    a = QAction(chu, cha)
    a.setShortcuts(chung.cac_phim(_phim(khoa)))
    a.setToolTip(goi_y or chu)
    qconnect(a.triggered, ham)
    return a


def _bon_lenh(cha, the, bo, goi_y_bo="", cua_so=None):
    """Bốn lệnh (QAction của `cha`): thẻ / cả bộ, như Anki phát / theo trường. the(), bo(): Card / did hiện tại
    (None: không có). cua_so: cửa sổ cha của hộp chọn trường / tiến trình (None: cửa sổ chính)."""
    def lenh(lay, ham, tt):
        return lambda: ham(lay(), cua_so, tt)

    return [_hanh_dong(cha, THE, lenh(the, mo_the, False), "phim_the"),
            _hanh_dong(cha, BO, lenh(bo, _mo_bo_hoac_bao, False), "phim_bo", goi_y_bo),
            _hanh_dong(cha, THE + THEO_TRUONG, lenh(the, mo_the, True), "phim_the_truong",
                       "Chọn trường (vd Audio_JP), chỉ lấy âm thanh của các trường đó"),
            _hanh_dong(cha, BO + THEO_TRUONG, lenh(bo, _mo_bo_hoac_bao, True), "phim_bo_truong", goi_y_bo)]


def _mo_bo_hoac_bao(did, parent, theo_truong):
    if did is None:
        mo_the(None, parent)
    else:
        mo_bo(did, parent, theo_truong)


def _menu_con(cha, cac):
    m = QMenu(MENU, cha)
    m.setToolTipsVisible(True)
    m.addActions(cac[:2])
    m.addSeparator()
    m.addActions(cac[2:])
    return m


def _chuot_phai(reviewer, menu):
    """Màn ôn > chuột phải: menu con MENU, các lệnh như ở Admin_GenZ > Kiểm tra."""
    menu.addSeparator()
    cac = _bon_lenh(menu, lambda: reviewer.card, lambda: mw.col.decks.get_current_id() if mw.col else None)
    menu.addMenu(_menu_con(menu, cac))


def _preview(p):
    """Cửa sổ Preview: bốn lệnh (phím tắt chạy ngay), nút "Audacity" mở menu của chúng ở hàng nút dưới (hàng nút dựng
    lúc open(), sau hook này)."""

    def bo():
        card = p.card()
        return card.did if card is not None else None

    cac = _bon_lenh(p, p.card, bo, "Bộ của thẻ đang xem (thẻ trong bộ thẻ lọc: bộ thẻ lọc đó)", p)
    p.addActions(cac)

    def them_nut():
        hop = getattr(p, "bbox", None)
        if sip.isdeleted(p) or hop is None:
            return
        nut = QPushButton("Audacity")
        nut.setAutoDefault(False)
        nut.setMenu(_menu_con(nut, cac))
        hop.addButton(nut, QDialogButtonBox.ButtonRole.ActionRole)

    QTimer.singleShot(0, them_nut)


def _nut_duoi(xu_ly, links):
    """Màn hình của bộ (bấm tên bộ ở danh sách deck): nút NUT cuối hàng nút dưới (sau Rebuild / Empty / Options…)."""
    links.append(["", LENH_NUT, NUT])

    def xu_ly_moi(url):
        if url == LENH_NUT:
            _bo_dang_hoc()
            return False
        return xu_ly(url)

    return xu_ly_moi


def _menu_bo(menu, did):
    """Danh sách deck > bánh răng của bộ."""
    qconnect(menu.addAction(BO).triggered, lambda: mo_bo(did))


def _them_menu():
    a = chung.them_menu("kiem_tra", MENU, lambda: None, thu_tu=40)
    a.setMenu(_menu_con(mw, _bon_lenh(mw, _the_dang_on, lambda: mw.col.decks.get_current_id() if mw.col else None,
                                      "Bộ đang học (màn ôn / màn hình bộ; ở danh sách deck: bộ chọn gần nhất)")))
    a.setToolTip("Mỗi file một track, nối đuôi nhau theo thứ tự thẻ")
    chung.them_browser(CHON, lambda b: mo(b.selected_cards(), b), thu_tu=10, phim_tat=_phim("phim_bo"),
                       nhom="kiem_tra")
    chung.them_browser(CHON + THEO_TRUONG, lambda b: mo(b.selected_cards(), b, True), thu_tu=11,
                       phim_tat=_phim("phim_bo_truong"), nhom="kiem_tra")


_them_menu()
gui_hooks.reviewer_will_show_context_menu.append(_chuot_phai)
gui_hooks.previewer_did_init.append(_preview)
gui_hooks.overview_will_render_bottom.append(_nut_duoi)
gui_hooks.deck_browser_will_show_options_menu.append(_menu_bo)
