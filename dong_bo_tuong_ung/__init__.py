"""Add-on: đồng bộ nội dung các thẻ tương ứng.

JP_VN, VN_JP, JP_LS là một nhóm (config "nhom"): nội dung các note trong nhóm giống nhau,
chỉ khác kiểu note. Sửa một note ở đâu cũng được (editor, Browser > Find and Replace, import CSV, add-on khác...):
các trường vừa sửa và tag được chép sang các note cùng nhóm, gộp vào cùng bước hoàn tác (Ctrl+Z hoàn tác cả nhóm).
Menu JP_VN > "Đồng bộ thẻ tương ứng": xem / sửa các chỗ lệch từ trước, bật tắt tự đồng bộ.
Ảnh chụp nội dung lưu ở user_files/<tên hồ sơ>.json (xem dong_bo.py).
"""

import json
import os
import traceback

from aqt import gui_hooks, mw
from aqt.operations import CollectionOp, QueryOp
from aqt.qt import QAction, QMenu, QTimer, qconnect
from aqt.utils import tooltip

from . import dong_bo

_MAC_DINH = {
    "tu_dong": True,
    "nhom": [
        {"tags": ["JP_VN", "VN_JP", "JP_LS"], "truong_ghep": ["Audio_EN", "Audio_JP", "Audio_VN", "MP4"]},
    ],
    "dong_bo_tag": True,
    "tag_rieng": ["leech", "marked"],
    "truong_bo_qua": [],
}


def cau_hinh():
    conf = dict(_MAC_DINH)
    conf.update(mw.addonManager.getConfig(__name__) or {})
    # thẻ VN_KJ đã bỏ: config cũ còn nhóm JP_KJ + VN_KJ thì bỏ tag VN_KJ (nhóm còn một tag: doc_loai bỏ qua)
    conf["nhom"] = [
        dict(m, tags=[t for t in m.get("tags") or [] if t != "VN_KJ"]) if isinstance(m, dict) else m
        for m in conf.get("nhom") or []
    ]
    return conf


def _la_editor(x):
    return x is not None and type(x).__module__.startswith("aqt.editor")


class DongBo:
    """Theo dõi thay đổi và đồng bộ ở luồng phụ; mỗi lúc chỉ một lần quét, yêu cầu đến giữa chừng thì quét tiếp."""

    def __init__(self):
        self.tt = None  # TrangThai của hồ sơ đang mở; None = chưa mở
        self.dang_chay = False
        self.cho = None  # lần quét đang chờ: "thuong" (chép phần vừa sửa) / "moc" (chỉ chụp lại)
        self.moc_lan_toi = False  # collection vừa được thay (full sync, khôi phục backup): lần tới chỉ chụp lại
        self.buoc = None  # bước hoàn tác của lần sửa gây ra lần quét (để gộp)
        self.nguon, self.co_nguon = None, False  # nơi sửa (vd editor của Browser), None nếu nhiều nơi
        self.cua_minh = set()  # id OpChanges do add-on ghi: hook bỏ qua
        self.thay_doi = False
        self.hen = QTimer(mw)
        self.hen.setSingleShot(True)
        qconnect(self.hen.timeout, lambda: self.quet("thuong"))
        self.hen_luu = QTimer(mw)
        self.hen_luu.setSingleShot(True)
        qconnect(self.hen_luu.timeout, self.luu)

    # ---------- ảnh chụp trên đĩa ----------

    def _duong_dan(self):
        return os.path.join(mw.addonManager.addonsFolder(__name__), "user_files", f"{mw.pm.name}.json")

    def _doc(self):
        try:
            with open(self._duong_dan(), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def luu(self):
        if self.tt is None or not self.thay_doi:
            return
        duong = self._duong_dan()
        try:
            os.makedirs(os.path.dirname(duong), exist_ok=True)
            with open(duong + ".tmp", "w", encoding="utf-8") as f:
                json.dump(self.tt.ra_dict(), f, ensure_ascii=False, separators=(",", ":"))
            os.replace(duong + ".tmp", duong)
            self.thay_doi = False
        except OSError:
            traceback.print_exc()

    # ---------- hook ----------

    def mo_ho_so(self):
        self.tt = dong_bo.TrangThai(self._doc())
        self.dang_chay, self.cho, self.moc_lan_toi = False, None, False
        self.quet("thuong")

    def dong_ho_so(self):
        self.hen.stop()
        self.hen_luu.stop()
        self.luu()
        self.tt = None

    def khi_op(self, changes, handler):
        if id(changes) in self.cua_minh:
            self.cua_minh.discard(id(changes))
            return
        if self.tt is None or mw.col is None or handler is self:
            return
        if not (changes.note_text or changes.note or changes.tag or changes.notetype):
            return
        if not cau_hinh().get("tu_dong", True):
            return
        st = mw.col.undo_status()
        self.buoc = st.last_step if st.undo else None
        if not self.co_nguon:
            self.nguon, self.co_nguon = handler, True
        elif self.nguon is not handler:
            self.nguon = None
        self.hen.start(300)

    def khi_thay_collection(self, *_args):
        if self.tt is not None:
            self.moc_lan_toi = True

    def khi_nap_collection(self, _col):
        if self.tt is not None:  # nạp lại khi hồ sơ đang mở (khôi phục backup, nhập .colpkg)
            self.moc_lan_toi = True
            self.quet("moc")

    # ---------- quét ----------

    def quet(self, che_do="thuong"):
        if self.tt is None or mw.col is None:
            return
        if self.dang_chay:
            self.cho = "moc" if "moc" in (self.cho, che_do) else che_do
            return
        self.hen.stop()
        self.dang_chay = True
        cfg, tt = cau_hinh(), self.tt
        buoc, nguon = self.buoc, (self.nguon if self.co_nguon else None)
        self.buoc, self.nguon, self.co_nguon = None, None, False
        moc = che_do == "moc" or self.moc_lan_toi
        self.moc_lan_toi = False
        lan = not moc and cfg.get("tu_dong", True)
        loi = []

        def tinh(col):
            try:
                return dong_bo.quet(col, cfg, tt, lan)
            except Exception as e:  # báo ở luồng chính rồi chạy tiếp được
                loi.append(e)
                return None

        def tinh_xong(kq):
            if loi or kq is None:
                return self._loi(loi[0] if loi else None)
            if self.tt is not tt:
                return self._xong()
            if not kq.ghi:
                self._nhan(tt, kq, nguon)
                return self._xong()

            def ghi(col):
                try:
                    changes = dong_bo.ap_dung(col, cfg, kq, buoc)
                except Exception as e:
                    loi.append(e)
                    changes = dong_bo.OpChanges()
                self.cua_minh.add(id(changes))
                return changes

            # editor vừa sửa note nguồn: không bắt nó nạp lại note (đang gõ) nếu không ghi vào chính note nguồn
            nguoi = nguon if nguon is not None and not (set(kq.ghi) & kq.nguon) else self

            def ghi_xong(_changes):
                if loi:
                    return self._loi(loi[0])
                if self.tt is tt:
                    self._nhan(tt, kq, nguon)
                if nguoi is nguon and _la_editor(nguon):
                    # trong lúc chờ ghi, editor đó đã chuyển sang một note vừa ghi (vd bấm sang dòng VN_JP): nạp lại
                    note = getattr(nguon, "note", None)
                    if note is not None and note.id in kq.ghi:
                        try:
                            note.load()
                            nguon.loadNoteKeepingFocus()
                        except Exception:
                            traceback.print_exc()
                self._xong()

            CollectionOp(parent=mw, op=ghi).success(ghi_xong).run_in_background(initiator=nguoi)

        QueryOp(parent=mw, op=tinh, success=tinh_xong).run_in_background()

    def _xong(self):
        self.dang_chay = False
        if self.cho:
            che_do, self.cho = self.cho, None
            self.quet(che_do)

    def _loi(self, e):
        self.dang_chay, self.cho = False, None
        if e is not None:
            traceback.print_exception(e)
        tooltip(f"Đồng bộ thẻ tương ứng: lỗi {e!r}", period=8000)

    def _nhan(self, tt, kq, nguon):
        tt.nhan(kq)
        if kq.lam_lai or kq.anh or kq.anh_sau or kq.bo or kq.so_moi:
            self.thay_doi = True
            self.hen_luu.start(3000)
        self._bao(kq, nguon)

    def _bao(self, kq, nguon):
        dong = []
        if kq.lam_lai:
            phan = [
                f"{' + '.join(tags)} {du} nhóm" + (f" (+{thieu} thiếu)" if thieu else "")
                for tags, du, thieu in kq.thong_ke
            ]
            dong.append(
                "Đồng bộ thẻ tương ứng: " + ", ".join(phan) + "<br>Chỗ lệch từ trước: JP_VN > Đồng bộ thẻ tương ứng"
            )
        if kq.so_ghi and (not _la_editor(nguon) or kq.xung_dot):
            dem = {}
            for n in kq.ghi:
                t = kq.loai_cua.get(n, "?")
                dem[t] = dem.get(t, 0) + 1
            theo_tag = ", ".join(f"{t} {s}" for t, s in dem.items())
            dong.append(f"Đồng bộ: {kq.so_nhom_lan} nhóm → {kq.so_ghi} note ({theo_tag})")
        if kq.xung_dot:
            vd = ", ".join(f"{nhan}: {truong}" for nhan, truong in kq.xung_dot[:3])
            dong.append(f"⚠ {len(kq.xung_dot)} trường bị sửa khác nhau ở nhiều note → lấy note sửa sau cùng (vd {vd})")
        if kq.trung:
            dong.append(
                f"⚠ {len(kq.trung)} note mới trùng note có sẵn (cùng tag, cùng trường ghép) → không ghép."
                "<br>Import CSV để sửa: chọn Existing notes = Update"
            )
        if dong:
            tooltip("<br>".join(dong), period=8000 if (kq.xung_dot or kq.trung or kq.lam_lai) else 4000)


bo = DongBo()


def mo_hop_thoai():
    from .hop_thoai import mo

    mo(bo, cau_hinh, _bat_tat)


def _bat_tat(bat):
    conf = mw.addonManager.getConfig(__name__) or {}
    if bool(conf.get("tu_dong", True)) == bool(bat):
        return
    conf["tu_dong"] = bool(bat)
    mw.addonManager.writeConfig(__name__, conf)
    if bat:
        bo.quet("moc")  # sửa lúc tắt không lan; chỗ lệch xem ở hộp thoại
    tooltip("Tự đồng bộ thẻ tương ứng: " + ("bật" if bat else "tắt"))


def _menu_rieng():
    """Menu "JP_VN" trên thanh menu chính, dùng chung với các add-on JP_VN khác."""
    menu = getattr(mw, "_menu_jp_vn", None)
    if menu is None:
        menu = QMenu("&JP_VN", mw)
        mw.form.menubar.insertMenu(mw.form.menuHelp.menuAction(), menu)
        mw._menu_jp_vn = menu
    return menu


def _them_menu():
    menu = _menu_rieng()
    menu.setToolTipsVisible(True)
    if menu.actions():
        menu.addSeparator()
    a = QAction("Đồng bộ thẻ tương ứng", mw)
    a.setToolTip(
        "JP_VN = VN_JP = JP_LS: xem và sửa các chỗ nội dung đang lệch giữa các note tương ứng"
    )
    qconnect(a.triggered, mo_hop_thoai)
    menu.addAction(a)
    b = QAction("Tự đồng bộ khi sửa", mw)
    b.setCheckable(True)
    b.setChecked(bool(cau_hinh().get("tu_dong", True)))
    b.setToolTip(
        "Bật: sửa một note (editor, Find and Replace, import CSV...) thì trường vừa sửa và tag được chép sang các "
        "note cùng nhóm.\nTắt: không chép; bật lại thì sửa lúc tắt không lan (xem ở Đồng bộ thẻ tương ứng)."
    )
    qconnect(b.toggled, _bat_tat)
    menu.addAction(b)
    mw._dong_bo_tu_dong = b


def _khi_doi_config(conf):
    b = getattr(mw, "_dong_bo_tu_dong", None)
    if b is not None:
        b.blockSignals(True)
        b.setChecked(bool(conf.get("tu_dong", True)))
        b.blockSignals(False)
    bo.quet("moc")


_them_menu()
mw.addonManager.setConfigUpdatedAction(__name__, _khi_doi_config)
gui_hooks.profile_did_open.append(bo.mo_ho_so)
gui_hooks.profile_will_close.append(bo.dong_ho_so)
gui_hooks.operation_did_execute.append(bo.khi_op)
gui_hooks.collection_did_temporarily_close.append(bo.khi_thay_collection)
gui_hooks.collection_did_load.append(bo.khi_nap_collection)
gui_hooks.sync_did_finish.append(lambda: bo.quet("thuong"))
