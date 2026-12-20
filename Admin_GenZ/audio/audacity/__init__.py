"""Mở âm thanh của thẻ bằng Audacity: mỗi file một track trong cùng một cửa sổ, nối đuôi nhau theo thứ tự thẻ.

Cách mở: ghi file LOF của Audacity (mỗi dòng `file "đường dẫn" offset <giây bắt đầu>`; giây = tổng độ dài các file
trước, do_dai) rồi chạy Audacity với file đó. Chỉ đọc file trong collection.media, không ghi gì vào đó.

Âm thanh lấy như Anki phát: các [sound:] đã render của mặt trước rồi mặt sau từng thẻ, bỏ trùng, bỏ file "_…" (của
mẫu thẻ, vd âm im lặng). Video và định dạng không đo được độ dài (chỉ đo mp3 / wav): bỏ, báo số file.

Lệnh (phím tắt: config phần "audacity"):
- Thẻ đang hiện (phim_the): màn ôn (Admin_GenZ > Kiểm tra, chuột phải), cửa sổ Preview (nút "Audacity").
- Cả bộ (phim_bo): bộ đang học (màn ôn, màn hình bộ: nút NUT ở hàng nút dưới; danh sách deck: bánh răng); cửa sổ
  Preview: bộ của thẻ đang xem. Thứ tự theo due (bộ thẻ lọc: thứ tự trong bộ).
- Thẻ đã chọn trong Browser: Browser > Admin_GenZ (phim_bo).
"""

import os
import shutil
import subprocess
import tempfile
from collections import Counter

from anki.sound import SoundOrVideoTag
from anki.utils import ids2str
from aqt import gui_hooks, mw, sip
from aqt.operations import QueryOp
from aqt.qt import QAction, QDialogButtonBox, QMenu, QPushButton, QTimer, qconnect
from aqt.utils import askUser, showWarning, tooltip

from ... import chung
from .do_dai import DUOI, do_dai

PHAN = "audacity"
THE = "Mở âm thanh thẻ đang hiện bằng Audacity"
BO = "Mở âm thanh cả bộ bằng Audacity"
CHON = "Mở âm thanh thẻ đã chọn bằng Audacity"
NUT = "Âm thanh (Audacity)"  # nút ở hàng nút dưới màn hình của bộ
LENH_NUT = "admin_genz_audacity"
NHIEU = 300  # quá số file này thì hỏi lại (mỗi file một track: Audacity mở rất lâu)
LOF = os.path.join(tempfile.gettempdir(), "admin_genz_audacity.lof")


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


def gom(col, cids):
    """Âm thanh của các thẻ `cids` theo thứ tự thẻ. Trả ([(đường dẫn, giây)], [tên file thiếu trong collection.media],
    [tên file không đo được độ dài])."""
    thu_muc = col.media.dir()
    da, co, thieu, khac = set(), [], [], []
    for cid in cids:
        card = col.get_card(cid)
        for tag in card.question_av_tags() + card.answer_av_tags():
            if not isinstance(tag, SoundOrVideoTag) or tag.filename.startswith("_") or tag.filename in da:
                continue
            da.add(tag.filename)
            p = os.path.join(thu_muc, tag.filename)
            if not os.path.isfile(p):
                thieu.append(tag.filename)
                continue
            giay = do_dai(p)
            if giay is None:
                khac.append(tag.filename)
            else:
                co.append((p, giay))
    return co, thieu, khac


def viet_lof(co, duong_dan):
    """Ghi file LOF `duong_dan` (UTF-8 có BOM: tên file tiếng Nhật): file sau bắt đầu ở chỗ file trước hết. Trả tổng giây."""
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


def _mo(exe, kq, cha):
    co, thieu, khac = kq
    bo = []
    if khac:
        duoi = Counter(os.path.splitext(t)[1].lower() or "không đuôi" for t in khac)
        bo.append("bỏ " + ", ".join(f"{n} file {d}" for d, n in duoi.most_common()))
    if thieu:
        bo.append(f"{len(thieu)} file không có trong collection.media")
    them = f" ({'; '.join(bo)})" if bo else ""
    if not co:
        tooltip(f"Không có file âm thanh {' / '.join(d.lstrip('.') for d in DUOI)} nào{them}.", parent=cha)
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
    tooltip(f"Audacity: {len(co)} file, {_thoi_gian(tong)}{them}.", period=5000, parent=cha)


def mo(cids, parent=None):
    """Mở âm thanh của các thẻ `cids` bằng Audacity (gom ở luồng nền: nhiều thẻ thì render lâu)."""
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
    QueryOp(parent=cha, op=lambda col: gom(col, cids), success=lambda kq: _mo(exe, kq, cha)).with_progress(
        "Đang gom âm thanh…").run_in_background()


def mo_the(card, parent=None):
    if card is None:
        tooltip("Không có thẻ đang hiện (dùng khi đang ôn hoặc xem Preview).", parent=parent or mw)
        return
    mo([card.id], parent)


def mo_bo(did, parent=None):
    """Mọi thẻ của bộ `did` (cả bộ con) theo thứ tự due."""
    if mw.col is None:
        return
    dids = mw.col.decks.deck_and_child_ids(did)
    mo(mw.col.db.list(f"select id from cards where did in {ids2str(dids)} order by due, ord, id"), parent)


def _the_dang_on():
    return mw.reviewer.card if mw.state == "review" else None


def _bo_dang_hoc():
    if mw.col is not None:
        mo_bo(mw.col.decks.get_current_id())


def _hanh_dong(cha, chu, ham, khoa, goi_y=""):
    a = QAction(chu, cha)
    a.setShortcuts(chung.cac_phim(_phim(khoa)))
    a.setToolTip(goi_y or chu)
    qconnect(a.triggered, ham)
    return a


def _chuot_phai(reviewer, menu):
    """Màn ôn > chuột phải: hai lệnh như ở Admin_GenZ > Kiểm tra."""
    menu.addSeparator()
    menu.addAction(_hanh_dong(menu, THE, lambda: mo_the(reviewer.card), "phim_the"))
    menu.addAction(_hanh_dong(menu, BO, _bo_dang_hoc, "phim_bo"))


def _preview(p):
    """Cửa sổ Preview: hai lệnh (phím tắt chạy ngay), nút "Audacity" mở menu của chúng ở hàng nút dưới (hàng nút dựng
    lúc open(), sau hook này)."""

    def bo():
        card = p.card()
        if card is None:
            mo_the(None, p)
        else:
            mo_bo(card.did, p)

    cac = [_hanh_dong(p, THE, lambda: mo_the(p.card(), p), "phim_the"),
           _hanh_dong(p, BO, bo, "phim_bo", "Bộ của thẻ đang xem (thẻ trong bộ thẻ lọc: bộ thẻ lọc đó)")]
    p.addActions(cac)

    def them_nut():
        hop = getattr(p, "bbox", None)
        if sip.isdeleted(p) or hop is None:
            return
        nut = QPushButton("Audacity")
        nut.setAutoDefault(False)
        menu = QMenu(nut)
        menu.setToolTipsVisible(True)
        menu.addActions(cac)
        nut.setMenu(menu)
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


chung.them_menu("kiem_tra", THE, lambda: mo_the(_the_dang_on()), thu_tu=40, phim_tat=_phim("phim_the")).setToolTip(
    "Thẻ đang ôn: âm thanh mặt trước + mặt sau, mỗi file một track nối đuôi nhau")
chung.them_menu("kiem_tra", BO, _bo_dang_hoc, thu_tu=41, phim_tat=_phim("phim_bo")).setToolTip(
    "Bộ đang học (màn ôn / màn hình bộ; ở danh sách deck: bộ chọn gần nhất), theo thứ tự trong bộ")
chung.them_browser(CHON, lambda b: mo(b.selected_cards(), b), thu_tu=10, phim_tat=_phim("phim_bo"), nhom="kiem_tra")
gui_hooks.reviewer_will_show_context_menu.append(_chuot_phai)
gui_hooks.previewer_did_init.append(_preview)
gui_hooks.overview_will_render_bottom.append(_nut_duoi)
gui_hooks.deck_browser_will_show_options_menu.append(_menu_bo)
