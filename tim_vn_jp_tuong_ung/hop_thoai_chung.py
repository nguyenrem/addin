"""Hàm dùng chung cho các tab."""

import html
import re
from collections import Counter, defaultdict

import aqt
from anki.decks import DeckId
from anki.utils import ids2str
from aqt import mw
from aqt.operations import CollectionOp
from aqt.qt import QHeaderView
from aqt.utils import tooltip

_RE_THE = re.compile(r"<[^>]*>")
_KHOA_COT = "jp_vn_cot_{}"  # khoá lưu độ rộng cột trong profile
_RE_KHOANG_TRANG = re.compile(r"\s+")


def chu_thuan(noi_dung):
    text = html.unescape(_RE_THE.sub(" ", noi_dung or "").replace("&nbsp;", " "))
    return _RE_KHOANG_TRANG.sub(" ", text).strip()


def cot_keo_duoc(bang, khoa, rong, gian_cot_cuoi=False):
    """Mọi cột của bảng kéo giãn được. rong: độ rộng mặc định từng cột; độ rộng đã kéo lần
    trước (lưu bằng luu_cot) được nạp lại. gian_cot_cuoi: cột cuối tự lấp chỗ trống."""
    dau = bang.horizontalHeader()
    dau.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    dau.setMinimumSectionSize(30)
    for cot, w in enumerate(rong):
        bang.setColumnWidth(cot, w)
    trang_thai = mw.pm.profile.get(_KHOA_COT.format(khoa))
    if trang_thai:
        dau.restoreState(trang_thai)
        dau.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    dau.setStretchLastSection(gian_cot_cuoi)


def luu_cot(bang, khoa):
    """Lưu độ rộng cột (và cột đang sắp xếp) vào profile; gọi khi đóng cửa sổ."""
    mw.pm.profile[_KHOA_COT.format(khoa)] = bang.horizontalHeader().saveState()


def mo_browser(nids):
    browser = aqt.dialogs.open("Browser", mw)
    browser.search_for("nid:" + ",".join(str(n) for n in nids))
    return browser


def mo_tao_bo_loc(tim, ten_goi_y, parent=None):
    """Tạo bộ thẻ lọc từ câu tìm kiếm `tim`.

    Thẻ đang nằm trong bộ thẻ lọc khác sẽ bị Anki bỏ qua, nên LUÔN đưa chúng về deck
    gốc trước (một bước Edit > Undo), rồi mới mở hộp tạo bộ thẻ lọc của Anki, điền sẵn
    tìm kiếm, tên gợi ý và giới hạn đủ lấy hết thẻ.
    """
    parent = parent or mw
    cids = mw.col.find_cards(tim)
    if not cids:
        tooltip("Không có thẻ nào.", parent=parent)
        return
    # thẻ đang bị bộ thẻ lọc khác giữ: did = bộ lọc, odid = deck gốc
    bi_giu = mw.col.db.all(f"select id, did, odid from cards where odid != 0 and id in {ids2str(cids)}")
    bi_khoa = mw.col.db.scalar(f"select count() from cards where odid = 0 and queue < 0 and id in {ids2str(cids)}")
    ghi_chu_khoa = f"<br>{bi_khoa} thẻ đang bị suspend/bury sẽ không vào bộ lọc." if bi_khoa else ""

    if not bi_giu:
        if ghi_chu_khoa:
            tooltip(ghi_chu_khoa[4:], period=5000, parent=parent)
        _mo_hop_loc(tim, ten_goi_y, len(cids))
        return

    theo_bo_loc = Counter(did for _, did, _ in bi_giu)
    ds = "<br>".join(
        f"• {html.escape(mw.col.decks.name_if_exists(DeckId(did)) or str(did))}: {n} thẻ"
        for did, n in theo_bo_loc.most_common()
    )
    theo_deck_goc = defaultdict(list)
    for cid, _, odid in bi_giu:
        theo_deck_goc[odid].append(cid)

    def dua_ve(col):
        pos = col.add_custom_undo_entry("Đưa thẻ về deck gốc")
        for odid, ids in theo_deck_goc.items():
            col.set_deck(ids, DeckId(odid))  # set_deck tự gỡ thẻ khỏi bộ lọc, trả lại hạn ôn cũ
        return col.merge_undo_entries(pos)

    def xong(_):
        tooltip(
            f"Đã đưa <b>{len(bi_giu)} thẻ</b> từ bộ thẻ lọc khác về deck gốc:<br>{ds}{ghi_chu_khoa}",
            period=8000,
            parent=parent,
        )
        _mo_hop_loc(tim, ten_goi_y, len(cids))

    CollectionOp(parent, dua_ve).success(xong).run_in_background()


def _mo_hop_loc(tim, ten_goi_y, so_the):
    from aqt import gui_hooks

    def da_nap(hop, deck):
        gui_hooks.filtered_deck_dialog_did_load_deck.remove(da_nap)
        if deck.id:  # đang sửa bộ có sẵn thì không đụng
            return
        hop.form.name.setText(ten_goi_y)
        hop.form.limit.setValue(max(hop.form.limit.value(), so_the))
        hop.form.name.selectAll()
        hop.form.name.setFocus()

    gui_hooks.filtered_deck_dialog_did_load_deck.append(da_nap)
    try:
        aqt.dialogs.open("FilteredDeckConfigDialog", mw, search=tim)
    except Exception:
        try:
            gui_hooks.filtered_deck_dialog_did_load_deck.remove(da_nap)
        except ValueError:
            pass
        raise
