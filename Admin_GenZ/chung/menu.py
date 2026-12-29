"""Menu của Admin_GenZ.

- Thanh menu chính: menu "Admin_GenZ" (trước Help) gồm các menu con NHOM, cuối cùng "Cài đặt…" (Config của add-on).
  Mỗi phần thêm mục bằng them_menu(nhóm, chữ, hàm, thứ tự, phím tắt); trong một nhóm xếp theo thứ tự.
- Browser: menu "Admin_GenZ" trên thanh menu (trước Help) và menu con "Admin_GenZ" khi chuột phải, cùng các mục
  them_browser(chữ, hàm(browser), thứ tự, phím tắt); hai nhóm (tạo thẻ / ôn tập) ngăn bằng một vạch.
  them_nut_browser(chữ, hàm(browser)): nút bấm thẳng trên thanh menu. voi_note_da_chon: lấy các note đang chọn."""

from aqt import gui_hooks, mw
from aqt.qt import QAction, QKeySequence, QMenu, QWidget, qconnect
from aqt.utils import tooltip

from .cau_hinh import ADDON

TEN = "Admin_GenZ"
NHOM = (("tao_the", "Tạo thẻ"), ("on_tap", "Ôn tập"), ("kiem_tra", "Kiểm tra"), ("don_dep", "Dọn dẹp"))
_THU_TU = "admin_genz_thu_tu"  # thuộc tính của QAction: thứ tự trong nhóm
_BROWSER = []  # [(nhóm, thứ tự, chữ, hàm(browser), phím tắt: chuỗi | list | hàm trả chuỗi / list)]


def menu_chinh():
    """Menu "Admin_GenZ" trên thanh menu chính (tạo lần đầu, cùng các menu con và "Cài đặt…")."""
    m = getattr(mw, "_menu_admin_genz", None)
    if m is None:
        m = QMenu(f"&{TEN}", mw)
        mw.form.menubar.insertMenu(mw.form.menuHelp.menuAction(), m)
        mw._menu_admin_genz = m
        m.nhom = {khoa: m.addMenu(chu) for khoa, chu in NHOM}
        for con in m.nhom.values():
            con.setToolTipsVisible(True)
        m.addSeparator()
        qconnect(m.addAction("Cài đặt…").triggered, mo_cai_dat)
    return m


def them_menu(nhom, chu, ham, thu_tu=50, tich=None, phim_tat=None):
    """Thêm mục `chu` vào menu con `nhom` (khoá trong NHOM), đứng theo `thu_tu`. tich: True / False = mục có dấu
    tích (ham nhận trạng thái mới). phim_tat: như them_browser (đọc một lần lúc thêm). Trả QAction."""
    con = menu_chinh().nhom[nhom]
    a = QAction(chu, mw)
    a.setProperty(_THU_TU, thu_tu)
    if tich is not None:
        a.setCheckable(True)
        a.setChecked(bool(tich))
    phim = cac_phim(phim_tat)
    if phim:
        a.setShortcuts(phim)
    qconnect(a.triggered, ham)
    sau = next((x for x in con.actions() if (x.property(_THU_TU) or 0) > thu_tu), None)
    con.insertAction(sau, a)
    return a


def them_browser(chu, ham, thu_tu=50, phim_tat=None, nhom="tao_the"):
    """Mục `chu` của menu Admin_GenZ trong Browser (và chuột phải): ham(browser). phim_tat: chuỗi, list chuỗi, hoặc
    hàm trả chuỗi / list (đọc config lúc mở Browser); "" = không có."""
    _BROWSER.append((nhom, thu_tu, chu, ham, phim_tat))
    _BROWSER.sort(key=lambda x: ([k for k, _ in NHOM].index(x[0]), x[1]))


def them_nut_browser(chu, ham):
    """Nút `chu` bấm thẳng trên thanh menu của Browser (trước Help, sau các nút thêm trước đó): ham(browser)."""
    def dung(browser):
        nut = QAction(chu, browser)
        qconnect(nut.triggered, lambda: ham(browser))
        tro_giup = getattr(browser.form, "menu_Help", None)
        browser.form.menubar.insertAction(tro_giup.menuAction() if tro_giup is not None else None, nut)

    gui_hooks.browser_menus_did_init.append(dung)


def voi_note_da_chon(browser, ham):
    """ham([nid]) với các note đang chọn trong Browser, sau khi lưu ô đang sửa của trình sửa; chưa chọn note nào thì
    nhắc."""
    nids = list(browser.selected_notes())
    if not nids:
        tooltip("Chưa chọn note nào (Ctrl+A: chọn hết).", parent=browser)
        return
    editor = getattr(browser, "editor", None)
    if editor is not None and editor.note is not None:
        editor.call_after_note_saved(lambda: ham(nids))
    else:
        ham(nids)


def cac_phim(phim_tat):
    """phim_tat (chuỗi, list chuỗi, hàm trả chuỗi / list, None) -> các QKeySequence; chuỗi trống bỏ."""
    p = phim_tat() if callable(phim_tat) else phim_tat
    ds = p if isinstance(p, (list, tuple)) else [p]
    return [QKeySequence(str(x).strip()) for x in ds if x and str(x).strip()]


def _dung_browser(browser):
    m = QMenu(f"&{TEN}", browser)
    tro_giup = getattr(browser.form, "menu_Help", None)
    browser.form.menubar.insertMenu(tro_giup.menuAction() if tro_giup is not None else None, m)
    cac, truoc = [], None
    for nhom, _tt, chu, ham, phim_tat in _BROWSER:
        if truoc is not None and nhom != truoc:
            m.addSeparator()
            cac.append(None)
        truoc = nhom
        a = QAction(chu, browser)
        phim = cac_phim(phim_tat)
        if phim:
            a.setShortcuts(phim)
        qconnect(a.triggered, lambda _b=False, h=ham, b=browser: h(b))
        m.addAction(a)
        cac.append(a)
    browser._admin_genz = cac


def _chuot_phai(browser, menu):
    cac = getattr(browser, "_admin_genz", None)
    if not cac:
        return
    menu.addSeparator()
    con = menu.addMenu(TEN)
    for a in cac:
        if a is None:
            con.addSeparator()
        else:
            con.addAction(a)


def mo_cai_dat():
    """Hộp Config của Anki cho Admin_GenZ (như Tools > Add-ons > Admin_GenZ > Config)."""
    try:
        from aqt.addons import ConfigEditor

        cha = getattr(mw, "_admin_genz_cha_config", None)
        if cha is None:  # ConfigEditor cần cửa sổ cha có .mgr (như hộp Add-ons)
            cha = mw._admin_genz_cha_config = QWidget(mw)
            cha.hide()
        cha.mgr = mw.addonManager
        ConfigEditor(cha, ADDON, mw.addonManager.getConfig(ADDON) or {})
    except Exception as e:
        tooltip(f"Không mở được Config ({e}): vào Tools > Add-ons > {TEN} > Config.", period=6000)
        if hasattr(mw, "onAddons"):
            mw.onAddons()


gui_hooks.browser_menus_did_init.append(_dung_browser)
gui_hooks.browser_will_show_context_menu.append(_chuot_phai)
