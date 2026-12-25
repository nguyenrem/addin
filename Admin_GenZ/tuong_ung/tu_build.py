"""Tự build lại các bộ thẻ lọc mỗi ngày mới (menu Admin_GenZ > Ôn tập > "Tự build bộ thẻ lọc mỗi ngày").

Ngày mới = ngày của Anki (col.sched.today; Preferences > Next day starts at, 0:00 thì đúng nửa đêm): đồng hồ kiểm tra
mỗi phút (_GIAY), Anki tắt lúc sang ngày thì mở lên là build bù. Chỉ chạy khi rảnh (_ban: đang ở danh sách deck / màn
hình một deck, không ôn, không hộp nào đang mở, không việc nền, cửa sổ Tạo bộ thẻ lọc đóng); bận thì phút sau thử lại.
Build: các tab tạo bộ theo điều kiện đã lưu (TAB_TU_DONG: Tạo thẻ mới, Câu, Ngữ pháp, Chia thể) đang có bộ thẻ lọc
(xoa_bo_loc.bo_loc_da_tao, tab add-on đã ghi nhớ): xoá các bộ cũ của các tab đó (thẻ về deck gốc), rồi từng tab tạo lại
như bấm nút tạo với cài đặt đã lưu, không mở hộp Build của Anki (hop_thoai_chung.bat_tu_dong); tên bộ theo giờ build,
vd JP_00:00. Bộ của tab Tìm tương ứng / Nghe (theo lần ôn), bộ tự làm: để yên. Xong, hết việc nền thì Sync (lệnh Sync
của Anki, cần đã đăng nhập AnkiWeb). Ngày đã build ghi ở config bộ sưu tập KHOA_NGAY (đồng bộ: máy khác không build
lại hôm đó); lần đầu (chưa có): ghi hôm nay, chưa build. "Build lại ngay": hỏi rồi build luôn, kể cả hôm nay đã build.
Nút "Build toàn bộ" (CHU_HET, thanh dưới màn hình danh sách deck): không hỏi, xoá mọi bộ add-on đã tạo (bo_loc_da_tao,
cả tab Tìm tương ứng / Nghe: không tạo lại) rồi tạo lại cả 4 tab TAB_TU_DONG, kể cả tab đang không có bộ.
Config phần tuong_ung: tu_build (bật / tắt), tu_build_sync (Sync sau khi build)."""

import sys

from aqt import gui_hooks, mw
from aqt.deckbrowser import DeckBrowserBottomBar
from aqt.operations import CollectionOp
from aqt.qt import QApplication, QMenu, qconnect
from aqt.utils import askUser, tooltip

from .hop_thoai_chung import VIEC_CAU, VIEC_CHIA, VIEC_GM, bat_tu_dong, da_nhan_tu_dong, gom_trong, tat_tu_dong
from .xoa_bo_loc import TAB_CUA, bo_loc_da_tao

MENU = "Tự build bộ thẻ lọc mỗi ngày"
KHOA_NGAY = "admin_genz_tu_build_ngay"  # col.sched.today của lần tự build gần nhất
# tab -> tên tab trong cửa sổ Tạo bộ thẻ lọc (hop_thoai.HopThoaiTimThe), theo thứ tự tạo
TAB_TU_DONG = {"Mới": "tab_moi", VIEC_CAU: "tab_cau", VIEC_GM: "tab_gm", VIEC_CHIA: "tab_chia"}
_GIAY = 60  # kiểm tra sang ngày mỗi _GIAY giây
_DONG_HO = []  # [QTimer]
_DANG = []  # đang build: [cửa sổ Tạo bộ thẻ lọc ẩn] (hoặc [True] lúc xoá bộ cũ)
_CH = {}  # "doc": hàm đọc config tuong_ung, "luu": hàm lưu
CHU_HET = "Build toàn bộ"  # nút ở thanh dưới màn hình danh sách deck
LENH_HET = "admin_genz:build_het"  # pycmd của nút
GOI_Y_HET = ("Xoá mọi bộ thẻ lọc add-on đã tạo (thẻ về deck gốc), rồi tạo lại các tab Tạo thẻ mới, Câu, Ngữ pháp, "
             "Chia thể theo cài đặt đã lưu")


def cai(doc, luu):
    """Gọi một lần khi nạp: doc() -> config phần tuong_ung, luu(c) lưu nó."""
    _CH.update(doc=doc, luu=luu)
    gui_hooks.profile_did_open.append(_mo)
    gui_hooks.profile_will_close.append(_dong)
    gui_hooks.webview_will_set_content.append(_ve_nut)
    gui_hooks.webview_did_receive_js_message.append(_bam_nut)


def _ve_nut(web_content, context):
    """Thêm nút CHU_HET cuối thanh dưới màn hình danh sách deck (sau Create Deck / Import File)."""
    if not isinstance(context, DeckBrowserBottomBar):
        return
    nut = f"<button title='{GOI_Y_HET}' onclick='pycmd(\"{LENH_HET}\");'>{CHU_HET}</button>"
    body = web_content.body
    i = body.rfind("</td>")
    web_content.body = body[:i] + nut + body[i:] if i >= 0 else body + nut


def _bam_nut(handled, message, context):
    if message != LENH_HET or not isinstance(context, DeckBrowserBottomBar):
        return handled
    _kiem(het=True)
    return True, None


def _mo():
    _dong()
    _DONG_HO.append(mw.progress.timer(_GIAY * 1000, _kiem, True, parent=mw))
    mw.progress.single_shot(15000, _kiem)  # vừa mở: đợi Anki tự sync xong


def _dong():
    for t in _DONG_HO:
        t.stop()
    _DONG_HO.clear()


def _ban():
    """Đang bận (không build lúc này): đang ôn / sửa, hộp đang mở, việc nền, cửa sổ Tạo bộ thẻ lọc mở."""
    ht = sys.modules.get(__package__ + ".hop_thoai")
    return bool(
        mw.col is None or _DANG or mw.state not in ("deckBrowser", "overview")
        or QApplication.activeModalWidget() is not None or mw.progress.busy()
        or getattr(mw, "_background_op_count", 0) or getattr(ht, "_dang_mo", None) is not None
    )


def _cac_tab(het=False):
    """(các tab TAB_TU_DONG sẽ tạo lại, theo thứ tự tạo; [did bộ sẽ xoá]): tab đang có bộ thẻ lọc và bộ của các tab đó;
    het (Build toàn bộ): cả 4 tab, mọi bộ add-on đã tạo (bo_loc_da_tao, cả tab Tìm tương ứng / Nghe)."""
    bo = bo_loc_da_tao()
    if het:
        return list(TAB_TU_DONG), [x[0] for x in bo]
    tabs = [v for v in TAB_TU_DONG if any(x[3] == v for x in bo)]
    return tabs, [x[0] for x in bo if x[3] in tabs]


def _kiem(ep=False, het=False):
    """Sang ngày mới (KHOA_NGAY khác hôm nay) thì build; ep: build luôn (Build lại ngay); het: build luôn kiểu Build
    toàn bộ (_cac_tab)."""
    if mw.col is None or not _CH:
        return
    ep = ep or het
    c = _CH["doc"]()
    if not ep and not c.get("tu_build", True):
        return
    hom_nay = mw.col.sched.today
    ngay = mw.col.get_config(KHOA_NGAY, None)
    if not ep and ngay is None:  # lần đầu: bộ đang có là của hôm nay
        mw.col.set_config(KHOA_NGAY, hom_nay)
        return
    if not ep and ngay == hom_nay:
        return
    if _ban():
        if ep:
            tooltip("Đang bận (đang ôn, có hộp đang mở hoặc việc đang chạy): thử lại sau.")
        return
    tabs, dids = _cac_tab(het)
    if not tabs:
        mw.col.set_config(KHOA_NGAY, hom_nay)
        if ep:
            tooltip("Không tab nào (Tạo thẻ mới, Câu, Ngữ pháp, Chia thể) đang có bộ thẻ lọc để build lại.")
        return
    if mw.state == "overview":  # màn hình của bộ sắp xoá
        mw.moveToState("deckBrowser")
    _DANG.append(True)

    def xoa(col):
        col.set_config(KHOA_NGAY, hom_nay)
        return col.decks.remove(dids + gom_trong(col, dids))  # thẻ về deck gốc; deck gom (VN+LS) trống: xoá

    def loi(e):
        _DANG.clear()
        tooltip(f"{CHU_HET if het else 'Tự build bộ thẻ lọc'}: lỗi {e}", period=8000)

    dau = f"{CHU_HET}: xoá {len(dids)} bộ cũ, tạo" if het else "Tự build bộ thẻ lọc ngày mới:"
    CollectionOp(mw, xoa).success(lambda _kq: _tao(c, tabs, dau)).failure(loi).run_in_background()


def _tao(c, tabs, dau):
    """Từng tab tạo lại bộ như bấm nút tạo (trong cửa sổ Tạo bộ thẻ lọc ẩn), bộ nọ xong mới tới tab sau."""
    from .hop_thoai import HopThoaiTimThe

    hop = HopThoaiTimThe(c, _CH["luu"])
    _DANG[:] = [hop]
    cac = [t for t in (getattr(hop, TAB_TU_DONG[v], None) for v in tabs) if t is not None]
    loi = []

    def tiep():
        if not cac:
            tat_tu_dong()
            _cho_ranh(lambda: _het(c, tabs, hop, loi, dau))
            return
        tab = cac.pop(0)
        bang = getattr(tab, "bang_thuong", None) or tab.bang  # bảng có nút tạo (tab_the_moi.BangChon)
        bat_tu_dong(lambda: mw.progress.single_shot(0, tiep))
        try:
            tab.dem()
            bang._tao()
        except Exception as e:  # tab lỗi: làm tab sau
            loi.append(f"{type(tab).__name__}: {e}")
            tat_tu_dong()
            mw.progress.single_shot(0, tiep)
            return
        if not da_nhan_tu_dong():  # tab không có thẻ nào để tạo
            mw.progress.single_shot(0, tiep)

    tiep()


def _cho_ranh(ham, lan=0, ranh=0):
    """Gọi ham() khi hết việc nền (ghi thể hỏi, xếp thẻ, từ liên quan… chạy sau Build) hai lần kiểm liền, tối đa ~1 phút."""
    ranh = 0 if getattr(mw, "_background_op_count", 0) or mw.progress.busy() else ranh + 1
    if ranh >= 2 or lan >= 60:
        ham()
    else:
        mw.progress.single_shot(1000, lambda: _cho_ranh(ham, lan + 1, ranh), False)


def _het(c, tabs, hop, loi, dau):
    _DANG.clear()
    hop.deleteLater()
    if mw.col is None:
        return
    so = sum(1 for x in bo_loc_da_tao() if x[3] in tabs)
    chu = f"{dau} {so} bộ ({', '.join(TAB_CUA.get(v, v) for v in tabs)})."
    if loi:
        chu += "<br>Lỗi: " + "; ".join(loi)
    tooltip(chu, period=8000)
    if c.get("tu_build_sync", True) and mw.pm.sync_auth():
        mw.on_sync_button_clicked()


def _build_ngay():
    if mw.col is None:
        return
    tabs, _ = _cac_tab()
    ten = ", ".join(TAB_CUA.get(v, v) for v in tabs) or "không tab nào"
    if askUser(f"Xoá các bộ thẻ lọc của tab {ten} rồi tạo lại ngay theo cài đặt đã lưu?\n"
               "(Thẻ về deck gốc, không mất gì; Edit > Undo được bước xoá.)", parent=mw):
        _kiem(ep=True)


def menu(doc, luu):
    """Menu con: Bật, Sync sau khi build (ô tích, lưu config tuong_ung), Build lại ngay. doc() -> config đang dùng."""
    m = QMenu(MENU, mw)
    bat = m.addAction("Bật: build lại lúc Anki sang ngày mới")
    sync = m.addAction("Sync sau khi build")
    for a in (bat, sync):
        a.setCheckable(True)
    m.addSeparator()
    ngay = m.addAction("Build lại ngay...")

    def hien():
        if mw.col is not None:
            c = doc()
            bat.setChecked(bool(c.get("tu_build", True)))
            sync.setChecked(bool(c.get("tu_build_sync", True)))

    def dat(khoa, gia_tri):
        if mw.col is not None:
            c = doc()
            c[khoa] = gia_tri
            luu(c)

    qconnect(m.aboutToShow, hien)
    qconnect(bat.triggered, lambda b: dat("tu_build", b))
    qconnect(sync.triggered, lambda b: dat("tu_build_sync", b))
    qconnect(ngay.triggered, _build_ngay)
    return m
