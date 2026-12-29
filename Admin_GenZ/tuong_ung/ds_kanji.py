"""Danh sách đã lưu của "Bộ JP_KJ từ danh sách" (dan_kanji, tab Tạo thẻ mới).

- Lưu: nội dung ô dán thành một danh sách có tên (nút "Lưu…", hoặc trong hộp "Đã lưu…").
- Lịch sử: mỗi lần bấm Tạo bộ JP_KJ… tự lưu các mục đã dùng (tên = giờ, giữ LICH_SU mục mới nhất); trùng các mục của
  một danh sách đã có thì chỉ đưa danh sách đó lên đầu. Đặt tên cho một mục lịch sử thì nó thành danh sách đã lưu.
- Hộp "Đã lưu…" (HopDanhSach): sửa tên / nội dung, xoá; đưa cả danh sách vào ô, hoặc bốc ngẫu nhiên N mục (mỗi dòng
  một mục, chọn nhiều danh sách thì bốc trong các mục chung, không trùng; giữ thứ tự trong danh sách).

Lưu: config bộ sưu tập KHOA (đồng bộ AnkiWeb cùng thẻ: máy khác đăng nhập cùng tài khoản cũng có)
{"ds": [{id, ten, noi_dung, ghim, tao, dung}], "boc": N}; ghim = danh sách người dùng đặt tên (False: lịch sử).
Bản cũ lưu ở file Admin_GenZ/user_files/tuong_ung/danh_sach_kanji.json (chỉ máy đó): mở profile (trước lượt sync lúc
mở) thì tự gộp vào KHOA theo id rồi đổi tên file thành ….da_chuyen (giữ làm bản sao), xem chuyen_tep."""

import json
import os
import random
import time
import uuid

from aqt import gui_hooks, mw
from aqt.qt import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QPushButton,
    QSpinBox,
    Qt,
    QVBoxLayout,
    qconnect,
)
from aqt.utils import askUser, tooltip

from .. import chung

KHOA = "admin_genz_ds_kanji"  # config bộ sưu tập (đồng bộ)
TEP = "danh_sach_kanji.json"  # bản cũ, chỉ máy này (user_files/tuong_ung): chuyen_tep
DA_CHUYEN = ".da_chuyen"  # đuôi thêm vào file cũ sau khi chuyển
LICH_SU = 50  # số mục lịch sử giữ lại
BOC = 10  # mặc định số mục bốc ngẫu nhiên


def _tep():
    return os.path.join(chung.thu_muc_rieng("tuong_ung"), TEP)


def doc(col=None):
    """{"ds": [...], "boc": N} từ config bộ sưu tập (chưa có / hỏng / chưa mở bộ sưu tập: rỗng)."""
    col = col or mw.col
    return _chuan(col.get_config(KHOA, None) if col is not None else None)


def _chuan(d):
    d = d if isinstance(d, dict) else {}
    ds = [x for x in d.get("ds") or [] if isinstance(x, dict) and isinstance(x.get("noi_dung"), str)]
    for x in ds:
        x.setdefault("id", uuid.uuid4().hex)
        x["ten"] = str(x.get("ten") or _ten_gio(x.get("tao") or 0))
        x["ghim"] = bool(x.get("ghim"))
        x["tao"] = float(x.get("tao") or 0)
        x["dung"] = float(x.get("dung") or x["tao"])
    try:
        boc = max(1, int(d.get("boc") or BOC))
    except (TypeError, ValueError):
        boc = BOC
    return {"ds": ds, "boc": boc}


def ghi(d, col=None):
    """Ghi vào config bộ sưu tập (sync lần sau mang lên AnkiWeb). Chưa mở bộ sưu tập: OSError."""
    col = col or mw.col
    if col is None:
        raise OSError("chưa mở bộ sưu tập")
    col.set_config(KHOA, d)


def chuyen_tep(col=None):
    """File cũ (user_files, chỉ máy này) -> gộp vào config bộ sưu tập: thêm các danh sách chưa có (theo id), giữ
    LICH_SU mục lịch sử mới nhất; config chưa có thì lấy cả số bốc. Ghi xong mới đổi tên file thành TEP + DA_CHUYEN
    (đổi tên lỗi: lần sau gộp lại, không trùng). Không có file / file hỏng: để yên. Trả về số danh sách đã thêm."""
    col = col or mw.col
    p = _tep()
    if col is None or not os.path.isfile(p):
        return 0
    try:
        with open(p, encoding="utf-8") as f:
            cu = _chuan(json.load(f))
    except (OSError, ValueError):
        return 0
    co_cu = col.get_config(KHOA, None) is not None
    d = doc(col)
    co = {x["id"] for x in d["ds"]}
    them = [x for x in cu["ds"] if x["id"] not in co]
    d["ds"] = _cat_lich_su(d["ds"] + them)
    if not co_cu:
        d["boc"] = cu["boc"]
    ghi(d, col)
    os.replace(p, p + DA_CHUYEN)
    return len(them)


def _mo_profile():
    try:
        so = chuyen_tep()
    except Exception as e:  # không chuyển được: lần mở sau thử lại, file cũ vẫn còn
        tooltip(f"Danh sách kanji đã lưu: chưa chuyển được vào bộ sưu tập ({e}).", period=8000)
        return
    if so:
        tooltip(f"Đã chuyển {so} danh sách kanji đã lưu / lịch sử vào bộ sưu tập (đồng bộ AnkiWeb).", period=6000)


def cai():
    """Gọi một lần khi nạp: mở profile thì chuyển file cũ (chuyen_tep), trước lượt sync lúc mở."""
    gui_hooks.profile_did_open.append(_mo_profile)


def muc(noi_dung):
    """Các mục của một danh sách: mỗi dòng không trống (bỏ khoảng trắng hai đầu), không trùng, theo thứ tự."""
    return list(dict.fromkeys(d.strip() for d in (noi_dung or "").splitlines() if d.strip()))


def boc(cac_noi_dung, so, rng=random):
    """Bốc ngẫu nhiên tối đa `so` mục trong các mục chung của các danh sách (không trùng), giữ thứ tự."""
    tat_ca = list(dict.fromkeys(m for nd in cac_noi_dung for m in muc(nd)))
    chon = rng.sample(range(len(tat_ca)), min(max(0, so), len(tat_ca)))
    return [tat_ca[i] for i in sorted(chon)]


def _ten_gio(t):
    return time.strftime("%d/%m/%Y %H:%M", time.localtime(t))


def sap_xep(ds):
    """Danh sách đã lưu (ghim) trước, rồi lịch sử; trong mỗi nhóm dùng gần nhất trước."""
    return sorted(ds, key=lambda x: (not x["ghim"], -x["dung"]))


def _cat_lich_su(ds):
    ls = sorted((x for x in ds if not x["ghim"]), key=lambda x: -x["dung"])
    bo = {x["id"] for x in ls[LICH_SU:]}
    return [x for x in ds if x["id"] not in bo]


def them_lich_su(noi_dung, bay_gio=None):
    """Lưu các mục `noi_dung` (lúc Tạo bộ JP_KJ…) vào lịch sử; trùng các mục của một danh sách đã có thì chỉ cập nhật
    giờ dùng của nó. Trả về id danh sách (None: không có mục nào)."""
    m = muc(noi_dung)
    if not m:
        return None
    d, bay_gio = doc(), bay_gio or time.time()
    x = next((x for x in d["ds"] if muc(x["noi_dung"]) == m), None)
    if x is None:
        x = {"id": uuid.uuid4().hex, "ten": _ten_gio(bay_gio), "noi_dung": "\n".join(m), "ghim": False,
             "tao": bay_gio, "dung": bay_gio}
        d["ds"].append(x)
    x["dung"] = bay_gio
    d["ds"] = _cat_lich_su(d["ds"])
    ghi(d)
    return x["id"]


def luu_moi(ten, noi_dung, bay_gio=None):
    """Lưu `noi_dung` thành danh sách tên `ten` (ghim). Trả về id."""
    d, bay_gio = doc(), bay_gio or time.time()
    x = {"id": uuid.uuid4().hex, "ten": ten.strip() or _ten_gio(bay_gio), "noi_dung": "\n".join(muc(noi_dung)),
         "ghim": True, "tao": bay_gio, "dung": bay_gio}
    d["ds"].append(x)
    ghi(d)
    return x["id"]


def hoi_luu(parent, noi_dung):
    """Nút "Lưu…": hỏi tên rồi lưu nội dung ô thành danh sách mới."""
    so = len(muc(noi_dung))
    if not so:
        tooltip("Ô danh sách đang trống.", parent=parent)
        return None
    ten, ok = QInputDialog.getText(parent, "Lưu danh sách kanji", f"Tên danh sách ({so} mục):",
                                   text=_ten_gio(time.time()))
    if not ok:
        return None
    i = luu_moi(ten, noi_dung)
    tooltip(f"Đã lưu danh sách <b>{ten.strip() or '(theo giờ)'}</b> ({so} mục).", parent=parent)
    return i


class HopDanhSach(QDialog):
    """Hộp "Đã lưu…": các danh sách đã lưu + lịch sử (xem đầu module). lay_o(): nội dung ô dán hiện tại;
    dat(noi_dung, them): đặt vào ô (them: thêm vào cuối, giữ chữ đang có)."""

    def __init__(self, parent, lay_o, dat):
        super().__init__(parent)
        self.lay_o, self.dat = lay_o, dat
        self.d = doc()
        self.doi = False
        self.setWindowTitle("Danh sách kanji đã lưu")
        self.ds = QListWidget()
        self.ds.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.ten = QLineEdit()
        self.ten.setPlaceholderText("Tên danh sách")
        self.nd = QPlainTextEdit()
        self.nd.setPlaceholderText("Mỗi dòng một mục: từ vựng / câu hoặc chữ kanji")
        self.dem = QLabel()
        nut_luu = QPushButton("Lưu ô hiện tại…")
        nut_luu.setToolTip("Lưu nội dung ô Bộ JP_KJ từ danh sách thành danh sách mới")
        self.nut_xoa = QPushButton("Xoá")
        self.so = QSpinBox()
        self.so.setRange(1, 9999)
        self.so.setValue(self.d["boc"])
        self.so.setSuffix(" mục")
        self.nut_boc = QPushButton("Bốc ngẫu nhiên vào ô")
        self.nut_boc.setToolTip("Bốc ngẫu nhiên số mục bên cạnh trong các danh sách đang chọn (mỗi dòng một mục)")
        self.nut_ca = QPushButton("Đưa cả danh sách vào ô")
        self.them = QCheckBox("Thêm vào cuối ô (giữ chữ đang có)")
        for nut, ham in ((nut_luu, self._luu_o), (self.nut_xoa, self._xoa), (self.nut_boc, self._boc),
                         (self.nut_ca, self._ca)):
            nut.setAutoDefault(False)
            qconnect(nut.clicked, ham)
        qconnect(self.ds.itemSelectionChanged, self._chon)
        qconnect(self.ten.textEdited, self._sua_ten)
        qconnect(self.nd.textChanged, self._sua_nd)
        qconnect(self.finished, lambda *_: self._ghi())

        trai = QVBoxLayout()
        trai.addWidget(self.ds, 1)
        hang = QHBoxLayout()
        hang.addWidget(nut_luu)
        hang.addWidget(self.nut_xoa)
        trai.addLayout(hang)
        phai = QVBoxLayout()
        phai.addWidget(self.ten)
        phai.addWidget(self.nd, 1)
        phai.addWidget(self.dem)
        giua = QHBoxLayout()
        giua.addLayout(trai, 2)
        giua.addLayout(phai, 3)
        duoi = QHBoxLayout()
        duoi.addWidget(QLabel("Bốc"))
        duoi.addWidget(self.so)
        duoi.addWidget(self.nut_boc)
        duoi.addWidget(self.nut_ca)
        duoi.addWidget(self.them)
        duoi.addStretch()
        dong = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        qconnect(dong.rejected, self.reject)
        bo_cuc = QVBoxLayout(self)
        bo_cuc.addWidget(QLabel("★ danh sách đã lưu (đặt tên), 🕘 lịch sử (tự lưu mỗi lần Tạo bộ JP_KJ…; đặt tên thì "
                                "thành danh sách đã lưu). Sửa tên / nội dung: tự lưu."))
        bo_cuc.addLayout(giua, 1)
        bo_cuc.addLayout(duoi)
        bo_cuc.addWidget(dong)
        self.resize(820, 480)
        self._ve()

    # ----- danh sách -----
    def _theo_id(self, i):
        return next((x for x in self.d["ds"] if x["id"] == i), None)

    def _chu(self, x):
        m = muc(x["noi_dung"])
        dau = "、".join(m[:4])
        dau = dau[:28] + "…" if len(dau) > 28 or len(m) > 4 else dau
        return f"{'★' if x['ghim'] else '🕘'} {x['ten']}  ({len(m)} mục)" + (f"  {dau}" if dau else "")

    def _ve(self, chon=None):
        self.ds.blockSignals(True)
        self.ds.clear()
        for x in sap_xep(self.d["ds"]):
            o = QListWidgetItem(self._chu(x))
            o.setData(Qt.ItemDataRole.UserRole, x["id"])
            o.setToolTip(f"Tạo: {_ten_gio(x['tao'])} · dùng: {_ten_gio(x['dung'])}")
            self.ds.addItem(o)
            if x["id"] == chon:
                o.setSelected(True)
                self.ds.setCurrentItem(o)
        if chon is None and self.ds.count():
            self.ds.item(0).setSelected(True)
            self.ds.setCurrentItem(self.ds.item(0))
        self.ds.blockSignals(False)
        self._chon()

    def _dang_chon(self):
        return [x for x in (self._theo_id(o.data(Qt.ItemDataRole.UserRole)) for o in self.ds.selectedItems()) if x]

    def _chon(self):
        cac = self._dang_chon()
        mot = cac[0] if len(cac) == 1 else None
        for w in (self.ten, self.nd):
            w.blockSignals(True)
        self.ten.setText(mot["ten"] if mot else "")
        self.nd.setPlainText(mot["noi_dung"] if mot else "")
        for w in (self.ten, self.nd):
            w.blockSignals(False)
        self.ten.setEnabled(bool(mot))
        self.nd.setEnabled(bool(mot))
        self.nd.setPlaceholderText("Mỗi dòng một mục: từ vựng / câu hoặc chữ kanji" if mot or not cac
                                   else f"Đang chọn {len(cac)} danh sách: bốc / đưa vào ô dùng các mục chung")
        so = len(list(dict.fromkeys(m for x in cac for m in muc(x["noi_dung"]))))
        self.dem.setText(f"{so} mục" + (f" (chung {len(cac)} danh sách)" if len(cac) > 1 else ""))
        for w in (self.nut_xoa, self.nut_boc, self.nut_ca):
            w.setEnabled(bool(cac))
        self.nut_boc.setEnabled(so > 0)
        self.nut_ca.setEnabled(so > 0)

    def _lam_moi_dong(self, x):
        for i in range(self.ds.count()):
            o = self.ds.item(i)
            if o.data(Qt.ItemDataRole.UserRole) == x["id"]:
                o.setText(self._chu(x))

    def _sua_ten(self, ten):
        cac = self._dang_chon()
        if len(cac) == 1:
            cac[0]["ten"] = ten
            cac[0]["ghim"] = True  # đặt tên: thành danh sách đã lưu
            self.doi = True
            self._lam_moi_dong(cac[0])

    def _sua_nd(self):
        cac = self._dang_chon()
        if len(cac) == 1:
            cac[0]["noi_dung"] = self.nd.toPlainText()
            self.doi = True
            self._lam_moi_dong(cac[0])
            self.dem.setText(f"{len(muc(cac[0]['noi_dung']))} mục")
            self.nut_boc.setEnabled(bool(muc(cac[0]["noi_dung"])))
            self.nut_ca.setEnabled(self.nut_boc.isEnabled())

    def _ghi(self):
        try:
            boc_cu = self.d["boc"]
            self.d["boc"] = self.so.value()
            if self.doi or boc_cu != self.d["boc"]:
                for x in self.d["ds"]:
                    x["ten"] = x["ten"].strip() or _ten_gio(x["tao"])
                ghi(self.d)
                self.doi = False
        except OSError as e:
            tooltip(f"Không ghi được danh sách đã lưu: {e}", parent=self.parentWidget())

    # ----- nút -----
    def _luu_o(self):
        self._ghi()
        i = hoi_luu(self, self.lay_o())
        if i:
            self.d = doc()
            self._ve(i)

    def _xoa(self):
        cac = self._dang_chon()
        if not cac:
            return
        ten = ", ".join(x["ten"] for x in cac[:5]) + (" …" if len(cac) > 5 else "")
        if not askUser(f"Xoá {len(cac)} danh sách: {ten}?", parent=self, defaultno=True):
            return
        bo = {x["id"] for x in cac}
        self.d["ds"] = [x for x in self.d["ds"] if x["id"] not in bo]
        self.doi = True
        self._ghi()
        self._ve()

    def _dua(self, cac_muc, cac):
        bay_gio = time.time()
        for x in cac:
            x["dung"] = bay_gio
        self.doi = True
        self._ghi()
        self.dat("\n".join(cac_muc), self.them.isChecked())
        self.accept()

    def _boc(self):
        cac = self._dang_chon()
        self._dua(boc([x["noi_dung"] for x in cac], self.so.value()), cac)

    def _ca(self):
        cac = self._dang_chon()
        self._dua(list(dict.fromkeys(m for x in cac for m in muc(x["noi_dung"]))), cac)
