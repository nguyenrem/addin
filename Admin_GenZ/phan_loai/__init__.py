"""Phân loại tag note từ vựng: 漢字 (từ đơn) / 単文 (câu đơn) / 長文 (câu dài); xoá tag chữ Nhật khác, giữ 聴解
(cách xét: core.py, tu_don.py, cau.py; config: phần "phan_loai").

Tự động:
- thêm note (hộp Add, add-on khác, AnkiConnect): gắn tag ngay lúc thêm (hook note_will_be_added, chạy cả ở luồng nền);
- sau mỗi lần đồng bộ: note chưa có tag phân loại nào (vd thêm trên điện thoại) thì gắn; nhiều hơn tu_dong_toi_da
  note thì chỉ báo, chạy tay.
Tay (hỏi trước, Edit > Undo được): menu Admin_GenZ > Tạo thẻ > "Phân loại tag từ vựng..." (mọi note), Browser >
Admin_GenZ > "Phân loại tag note đã chọn" (cả note đã có tag: sửa chữ xong muốn xét lại). Note nhập từ file
(.apkg / .csv) không qua hook: dùng menu.
Tách câu (tach_cau.py, hỏi trước, Edit > Undo được): Admin_GenZ > Tạo thẻ > "Tách câu (単文 / 長文) sang kiểu note câu..."
chuyển note câu của kiểu note từ sang kieu_note_cau (chưa có thì tạo bằng bản sao), thêm kiểu đó vào config."""

import traceback

from anki import hooks
from aqt import gui_hooks, mw
from aqt.operations import CollectionOp, QueryOp
from aqt.utils import askUser, showInfo, showWarning, tooltip

from .. import chung
from . import core, tach_cau

PHAN = "phan_loai"
TIEU_DE = "Phân loại tag từ vựng"
_ch = None  # core.CauHinh, đọc ở luồng chính (hook thêm note có thể chạy ở luồng nền)
_da_bao = False  # đã báo thiếu thư viện / lỗi trong phiên này
_dang_dong = False  # hồ sơ đang đóng: đồng bộ lúc đóng thì không chạy


def _cau_hinh():
    global _ch
    if _ch is None:
        _ch = core.CauHinh(chung.cau_hinh(PHAN))
    return _ch


def _doi_config(c):
    global _ch
    _ch = core.CauHinh(c)


def _chu_thieu(e):
    return (f"{e}\n\nCần bộ tách từ fugashi + unidic-lite và bảng jmdict.tsv trong Admin_GenZ/phan_loai/thu_vien/ "
            "(cách cài: config.md, phần phan_loai).")


def _bao(chu):
    """Báo lỗi của phần tự động một lần mỗi phiên (gọi được từ luồng nền)."""
    global _da_bao
    if _da_bao:
        return
    _da_bao = True
    mw.taskman.run_on_main(lambda: tooltip(f"{TIEU_DE}: {chu}", period=10000))


def _khi_them(col, note, _deck_id):
    ch = _ch
    if ch is None or not ch.bat:
        return
    try:
        nt = note.note_type()
        if not nt or nt["name"] not in ch.cac_kieu or "Expression" not in note:
            return
        tag = core.tag_cua(core.chu_cua(note["Expression"], note["Japan"] if "Japan" in note else ""), ch,
                           nt["name"] in ch.kieu_cau)
    except core.ThieuThuVien as e:
        _bao(_chu_thieu(e))
        return
    except Exception:
        traceback.print_exc()
        _bao("lỗi khi thêm note, note vẫn được thêm nhưng chưa gắn tag:\n" + traceback.format_exc(limit=3))
        return
    if tag:
        note.tags = core.tags_moi(note.tags, tag, ch)


def _tom_tat(kh, ch):
    them = ", ".join(f"+{t} {kh.them[t]}" for t in ch.ba() if kh.them[t])
    go = ", ".join(f"{t} ({n})" for t, n in kh.go.most_common())
    return them, go


def _loi(e, cha=None):
    if isinstance(e, core.ThieuThuVien):
        showWarning(_chu_thieu(e), parent=cha, title=TIEU_DE)
    else:
        showWarning(f"{TIEU_DE}: lỗi, chưa đổi gì:\n{e!r}", parent=cha, title=TIEU_DE)


def _ghi(cha, kh, ch, xong):
    CollectionOp(cha, lambda col: core.ap_dung(col, kh.doi, ch)).success(lambda _: xong()).failure(
        lambda e: _loi(e, cha)).run_in_background()


# ---- sau đồng bộ ----

def _sau_dong_bo():
    ch = _cau_hinh()
    if _dang_dong or not ch.bat or mw.col is None or not core.cac_kieu(mw.col, ch):
        return

    def op(col):
        nids = core.chua_tag(col, ch)
        return len(nids) if len(nids) > ch.toi_da else core.ke_hoach(col, ch, nids)

    QueryOp(parent=mw, op=op, success=lambda kq: _tu_dong(kq, ch)).failure(
        lambda e: _bao(_chu_thieu(e) if isinstance(e, core.ThieuThuVien) else repr(e))).run_in_background()


def _tu_dong(kq, ch):
    if isinstance(kq, int):
        tooltip(f"{TIEU_DE}: {kq} note {ch.ten_kieu()} chưa có tag {' / '.join(ch.ba())} (nhiều hơn {ch.toi_da}, không tự "
                "gắn): Admin_GenZ > Tạo thẻ > \"Phân loại tag từ vựng...\".", period=10000)
        return
    if not kq.doi:
        return
    them, _ = _tom_tat(kq, ch)
    _ghi(mw, kq, ch, lambda: tooltip(f"{TIEU_DE}: {len(kq.doi)} note mới ({them}).", period=5000))


# ---- chạy tay ----

def _chay(cha, nids):
    ch = _cau_hinh()
    if not core.cac_kieu(mw.col, ch):
        showWarning(f"Không có kiểu note {ch.ten_kieu()} có trường Expression (config phan_loai > kieu_note).",
                    parent=cha, title=TIEU_DE)
        return
    QueryOp(parent=cha, op=lambda col: core.ke_hoach(col, ch, nids), success=lambda kh: _hoi(cha, kh, ch)).failure(
        lambda e: _loi(e, cha)).with_progress("Đang phân loại…").run_in_background()


def _hoi(cha, kh, ch):
    loai = ", ".join(f"{t} {kh.theo_loai[t]}" for t in ch.ba())
    bo = f" ({kh.khong_chu} note không có chữ Nhật: để yên)" if kh.khong_chu else ""
    if not kh.doi:
        tooltip(f"{kh.so_note} note: {loai}{bo}. Tag đã đúng, không đổi gì.", parent=cha, period=6000)
        return
    them, go = _tom_tat(kh, ch)
    giu = ", ".join(ch.giu)
    chu = (f"Xét {kh.so_note} note <b>{ch.ten_kieu()}</b>: {loai}{bo}.<br><br>"
           f"Đổi tag ở <b>{len(kh.doi)}</b> note:<br>- thêm: {them or 'không'}<br>- gỡ / xoá: {go or 'không'}<br>"
           + (f"- giữ: {giu}<br>" if giu else "") + "<br>Edit > Undo được. Ghi ngay?")
    if askUser(chu, parent=cha, title=TIEU_DE, defaultno=True):
        _ghi(cha, kh, ch, lambda: tooltip(f"{TIEU_DE}: đã đổi tag {len(kh.doi)} note.", parent=cha, period=5000))


def _tat_ca():
    _chay(mw, None)


def _da_chon(browser):
    nids = list(browser.selected_notes())
    if not nids:
        tooltip("Chưa chọn note nào.", parent=browser)
        return
    _chay(browser, nids)


# ---- tách câu ----

def _tach():
    ch = _cau_hinh()
    QueryOp(parent=mw, op=lambda col: tach_cau.ke_hoach(col, ch), success=lambda kh: _hoi_tach(kh, ch)).failure(
        _loi).run_in_background()


def _hoi_tach(kh, ch):
    if kh is None:
        showWarning(f"Không có kiểu note từ nào ({' / '.join(tach_cau.nguon(ch)) or 'trống'}; config phan_loai > "
                    "kieu_note, trừ kieu_note_cau).", title=TIEU_DE)
        return
    moi, doi = tach_cau.sua_config(mw.addonManager.getConfig(chung.ADDON) or {}, tach_cau.nguon(ch), kh.dich)
    nguon = " / ".join(tach_cau.nguon(ch))
    if not kh.co_viec() and not doi:
        tooltip(f"Không còn câu ({ch.cau_don} / {ch.cau_dai}) nào trong {nguon}; config đã có {kh.dich}.", period=6000)
        return
    dong = []
    if kh.mau:
        dong.append(f"Tạo kiểu note <b>{kh.dich}</b>: bản sao của {kh.mau} (cùng trường, loại thẻ, mẫu thẻ).")
    for _, ten, nids in kh.theo_kieu:
        dong.append(f"Chuyển <b>{len(nids)}</b> note {ch.cau_don} / {ch.cau_dai} từ {ten} sang {kh.dich}.")
    if kh.theo_kieu:
        dong.append(f"{kh.so_the} thẻ giữ nguyên lịch ôn, deck, tag.")
    if doi:
        dong.append("Config Admin_GenZ:<br>" + "<br>".join(f"&nbsp;&nbsp;{d}" for d in doi))
    chu = "<br>".join(dong)
    if kh.theo_kieu:
        chu += ("<br><br><b>Đổi kiểu note = đổi cấu trúc bộ sưu tập.</b> Đồng bộ điện thoại lên trước khi chạy. Lần đồng "
                "bộ sau, máy tính chọn <b>Upload to AnkiWeb</b> (tải lên), điện thoại chọn tải xuống.")
    if not askUser(chu + ("<br><br>Edit > Undo được (trừ config). " if kh.co_viec() else "<br><br>") + "Làm ngay?",
                   title=TIEU_DE, defaultno=True):
        return

    def xong(_=None):
        if doi:
            chung.ghi_ca_config(moi)
        if kh.co_viec():
            showInfo(f"Xong: {kh.so_note} note câu ở {kh.dich}" + (f" ({kh.so_the} thẻ)" if kh.so_the else "")
                     + (". Nhớ đồng bộ một chiều: máy tính tải lên, điện thoại tải xuống." if kh.theo_kieu else "."),
                     title=TIEU_DE)
        else:
            tooltip(f"Đã thêm {kh.dich} vào config.", period=5000)

    if kh.co_viec():
        CollectionOp(mw, lambda col: tach_cau.ap_dung(col, kh)).success(xong).failure(_loi).run_in_background()
    else:
        xong()


def _mo_ho_so():
    global _dang_dong, _ch
    _dang_dong, _ch = False, None
    _cau_hinh()


def _dong_ho_so():
    global _dang_dong
    _dang_dong = True


hooks.note_will_be_added.append(_khi_them)
gui_hooks.sync_did_finish.append(_sau_dong_bo)
gui_hooks.profile_did_open.append(_mo_ho_so)
gui_hooks.profile_will_close.append(_dong_ho_so)
chung.khi_doi_config(PHAN, _doi_config)
chung.them_menu("tao_the", "Phân loại tag từ vựng (漢字 / 単文 / 長文)...", _tat_ca, thu_tu=15)
chung.them_menu("tao_the", "Tách câu (単文 / 長文) sang kiểu note câu...", _tach, thu_tu=16)
chung.them_browser("Phân loại tag note đã chọn (漢字 / 単文 / 長文)", _da_chon, thu_tu=15)
