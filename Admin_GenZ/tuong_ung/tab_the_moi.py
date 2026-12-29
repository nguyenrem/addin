"""Tab "Tạo thẻ mới": chọn số thẻ lấy theo nhóm (tag N2..N5, hoặc thẻ không tag cấp độ trong deck
N2-N3 / N4-N5; xem config moi_dong), lấy thẻ theo ô "Từ thẻ": một loại thì theo thứ tự đã chọn (ô "Chọn thẻ nào
trước"), Mọi loại thì bốc ngẫu nhiên trong thẻ của mọi loại; rồi gom vào MỘT bộ thẻ lọc mới, hoặc tách theo loại thành nhiều bộ
(vd JP_VN | VN_JP + JP_LS: thẻ đã chọn chia theo loại, mỗi phần một bộ; config moi_tach). Ô tách có cả lựa chọn
kèm thẻ kanji, vd JP_VN | VN_JP + JP_LS | JP_KJ: thẻ JP_KJ của mọi chữ kanji trong các thẻ đã chọn thành một bộ
riêng (kanji.KanjiKem); thẻ kanji cũng phải thoả ô Điều kiện của lần đếm (vd Mới hoặc đến hạn), như thẻ từ. Chia nhóm câu (nhom_cau): thẻ từ chia trước theo nhóm (đơn / ghép, mỗi nhóm một deck chứa),
trong mỗi nhóm mới tách theo ô tách; thẻ kanji không chia nhóm.
Thẻ suspend/bury không tính. Loại của thẻ: loại thẻ của kiểu note từ (loai.py). Thẻ JP_LS nằm chung một deck: nhóm
của nó xét cả theo thẻ JP_VN cùng note (NhomTheoCap).
Hàng "Từ thẻ [loại ▾] → kèm thẻ tương ứng: ☑ …" như tab Tìm tương ứng (ChonGoc, config moi_goc, moi_kem): bảng chọn
thẻ của loại gốc, mỗi thẻ đã chọn kèm thẻ cùng câu (cùng note) của các loại đang tích (TheTuongUng), vd từ thẻ JP_VN,
kèm VN_JP + JP_LS: bảng chọn thẻ JP_VN (số Lấy như cũ), rồi thêm thẻ VN_JP, JP_LS của chính các note đó; thẻ kanji lấy
chữ từ mọi thẻ đó. Mọi loại: bốc ngẫu nhiên trong thẻ của mọi loại cho đủ số Lấy, không kèm.

Dưới bảng: "Bộ JP_KJ từ danh sách" (dan_kanji.DanKanji): dán từ vựng / chữ kanji -> bộ thẻ kanji riêng.

Thẻ đang bị bộ thẻ lọc khác giữ được đưa về deck gốc trước (mo_tao_bo_loc), nên không sót."""

import html
import random
import re
from collections import Counter
from typing import NamedTuple

import aqt
from anki.errors import SearchError
from anki.utils import ids2str
from aqt import colors, gui_hooks, mw
from aqt.qt import (
    QAbstractItemView,
    QActionGroup,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMenu,
    QPoint,
    QPushButton,
    QRect,
    QSpinBox,
    QStyle,
    QStyleOptionButton,
    QStyleOptionHeader,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QWidgetAction,
    Qt,
    pyqtSignal,
    qconnect,
)
from aqt.theme import theme_manager
from aqt.utils import showWarning

from .hop_thoai_chung import (
    DOI_VN,
    TEN_KJ_2,
    MOI_LOAI,
    cac_loai,
    canh_bao,
    cot_keo_duoc,
    deck_gom,
    la_bo_vn,
    luu_cot,
    nhan_bo,
    noi_canh_bao,
    so_the_doi,
    tao_nhieu_bo_loc,
    ten_bo_loc,
    ten_gom,
    ten_loai,
)
from .dan_kanji import DanKanji
from .kanji import DIEN_KJ, bo_kj_kem, cac_kanji, goi_y, ham_dien, ke_hoach, kem, kieu_dien, so_hoc_nhieu, theo_tu
from .kanji import tom_tat
from .kanji import LIEN_QUAN, cach_lien_quan, cau_hinh_tab, co_uu_tien, ten_co, the_chua_co, uu_tien_he_thong
from .kanji import xem_truoc
from .loai import the_cung_cau, thoat, tim_cac_loai, tim_loai
from .ngu_canh import NutNguCanh, ap_so
from .nhom_cau import KANJI, NhomCau
from .tu_lien_quan import NutSo
from .xoa_bo_loc import mo_xoa_bo_loc

# (chữ hiện, điều kiện)
DIEU_KIEN_SAN = [
    ("Thẻ mới (is:new)", "is:new"),
    ("Đến hạn hôm nay (is:due)", "is:due"),
    ("Mới hoặc đến hạn", "(is:new or is:due)"),
    ("Tất cả thẻ", ""),
]
_TU_GO = "Tự gõ"

# (chữ hiện, khoá config)
THU_TU = [
    ("Theo thứ tự trong deck", "due"),
    ("Thẻ thêm vào trước lấy trước", "cu"),
    ("Ngẫu nhiên", "ngau_nhien"),
]

# cột Nhóm, ô số Lấy (chung mọi loại đang hiện), ô tích lấy hết; rồi các cột loại, cuối là cột Tổng
_COT_TAG, _COT_LAY, _COT_HET = 0, 1, 2


def _cot_co(j):
    """Cột số thẻ có sẵn của loại thứ j (theo cac_loai: 0 = JP_VN, 1 = VN_JP, 2 = JP_LS); sau các cột
    loại là cột Tổng."""
    return 3 + j


def _browser(tim):
    aqt.dialogs.open("Browser", mw).search_for(tim)


def _nut(chu, ham):
    nut = QPushButton(chu)
    nut.setAutoDefault(False)
    qconnect(nut.clicked, ham)
    return nut


def _ds_loai(loai):
    """Một loại (tag) hoặc list loại -> list loại."""
    return [loai] if isinstance(loai, str) else list(loai)


def loc_loai(loai, c=None):
    """Câu tìm thẻ của một loại, hoặc một trong các loại (list) (loai.tim_loai)."""
    return tim_cac_loai(_ds_loai(loai), c)


def cach_tach(loai, tags_kanji=()):
    """Các lựa chọn của ô tách, mỗi cái là [[tag của bộ 1], [tag của bộ 2], …]: mỗi cách chia các loại từ (gộp một
    bộ; một loại riêng, các loại còn lại chung một bộ; mỗi loại một bộ) đủ các tổ hợp loại thẻ kanji kèm theo (không
    kèm, từng loại, mọi loại). Mỗi loại thẻ kanji (tags_kanji, vd ["JP_KJ"]) luôn là một bộ riêng, sau các bộ thẻ
    từ, vd JP_VN | VN_JP + JP_LS | JP_KJ."""
    loai = list(loai)
    chia = [[loai]]
    if len(loai) == 2:
        chia.append([[l] for l in loai])
    elif len(loai) > 2:
        chia += [[[l], [x for x in loai if x != l]] for l in loai]
        chia.append([[l] for l in loai])
    tags_kanji = [kj for kj in tags_kanji if kj not in loai]
    kq = []
    for cach in chia:
        for n in range(2 ** len(tags_kanji)):  # bit i bật = kèm loại kanji thứ i (một bộ riêng)
            kq.append([*(list(p) for p in cach), *([kj] for i, kj in enumerate(tags_kanji) if n >> i & 1)])
    return kq


def ten_tach(tach):
    """Chữ hiện của một lựa chọn, vd "JP_VN | VN_JP + JP_LS | JP_KJ"; không có | = gộp một bộ."""
    return " | ".join(" + ".join(p) for p in tach)


def _chu_thich_tach(tach, tags_kanji, nguon):
    """Chú thích khi rê chuột lên một lựa chọn: các bộ sẽ tạo, thẻ kanji lấy chữ từ đâu."""
    if len(tach) > 1:
        dong = [f"{len(tach)} bộ thẻ lọc:", *(f"{i}. {' + '.join(p)}" for i, p in enumerate(tach, 1))]
    else:
        dong = [f"1 bộ thẻ lọc: {' + '.join(tach[0])}"]
    kj = [l for p in tach for l in p if l in tags_kanji]
    if kj:
        dong.append(f"{' / '.join(kj)}: bộ riêng, thẻ kanji của mọi chữ kanji trong {nguon}")
    return "\n".join(dong)


def _vi_tri_tach(da_luu, cac):
    """Vị trí lựa chọn đã lưu (moi_tach…) trong `cac`; [] hoặc không khớp (vd đã đổi tag loại) thì gộp, không kèm
    kanji (lựa chọn đầu)."""
    if isinstance(da_luu, list):
        khoa = {frozenset(p) for p in da_luu if isinstance(p, list)}
        for i, tach in enumerate(cac):
            if {frozenset(p) for p in tach} == khoa:
                return i
    return 0


class ChonGoc(QWidget):
    """Hàng "Từ thẻ [loại ▾]  → kèm thẻ tương ứng: ☑ … ☑ …" của tab Tạo thẻ mới, như tab Tìm tương ứng. Bảng chọn thẻ
    của loại gốc; mỗi thẻ đã chọn kèm thẻ cùng câu (TheTuongUng) của các loại tích ở đây. Ô của loại gốc bị ẩn; đổi
    loại gốc thì tích mọi ô đang hiện (như tab Tìm tương ứng); không tích ô nào = không kèm. Mọi loại: bảng bốc ngẫu
    nhiên trong thẻ của mọi loại (TabTheMoi._xep), không kèm: ẩn phần kèm. Phát doi_goc khi đổi loại gốc, doi_kem khi
    đổi ô tích.
    cac: các loại; goc: loại gốc đã lưu (moi_goc; MOI_LOAI = Mọi loại); kem: các loại kèm đã lưu (moi_kem)."""

    doi_goc = pyqtSignal()
    doi_kem = pyqtSignal()

    def __init__(self, cac, goc, kem):
        super().__init__()
        self.cac = cac
        self.o_goc = QComboBox()
        for l in cac:
            self.o_goc.addItem(l, l)
        self.o_goc.addItem("Mọi loại", MOI_LOAI)
        self.o_goc.setItemData(
            len(cac),
            "Bốc ngẫu nhiên trong thẻ của mọi loại cho đủ số Lấy (thẻ mang tag ưu tiên trước), không kèm thẻ tương ứng",
            Qt.ItemDataRole.ToolTipRole,
        )
        self.o_goc.setCurrentIndex(max(0, self.o_goc.findData(goc if goc in cac else MOI_LOAI)))
        qconnect(self.o_goc.activated, self._doi_goc)
        hang = QHBoxLayout(self)
        hang.setContentsMargins(0, 0, 0, 0)
        hang.addWidget(QLabel("Từ thẻ"))
        hang.addWidget(self.o_goc)
        self.nhan = QLabel("  →  kèm thẻ tương ứng:")
        hang.addWidget(self.nhan)
        kem = kem if isinstance(kem, list) else []
        self.o = {}  # loại -> ô tích "kèm loại này"
        for l in cac:
            o = QCheckBox(l)
            o.setChecked(l in kem)
            qconnect(o.toggled, lambda _bat: self.doi_kem.emit())
            hang.addWidget(o)
            self.o[l] = o
        goi_y = (
            "Mỗi thẻ chọn trong bảng kèm thẻ cùng câu (cùng note) của các loại tích ở đây, như tab Tìm tương ứng, mới "
            "hay đã học, trừ suspend/bury; cột Lấy chỉ đếm thẻ của loại gốc.\n"
            "Vd từ thẻ JP_VN, kèm VN_JP + JP_LS: bảng chọn thẻ JP_VN, rồi thêm thẻ VN_JP, JP_LS của chính các câu đó; ô "
            "tách chia chúng vào các bộ như thường. Không tích ô nào = không kèm."
        )
        for w in (self.nhan, *self.o.values()):
            w.setToolTip(goi_y)
        self._an_o()

    def goc(self):
        """Loại gốc đang chọn, hoặc MOI_LOAI."""
        return self.o_goc.currentData()

    def hien(self):
        """Các loại bảng chọn thẻ: loại gốc; Mọi loại: mọi loại."""
        goc = self.goc()
        return list(self.cac) if goc == MOI_LOAI else [goc]

    def _an_o(self):
        goc = self.goc()
        moi = goc == MOI_LOAI  # Mọi loại: không kèm
        for l, o in self.o.items():
            o.setVisible(not moi and l != goc)
        self.nhan.setVisible(not moi and any(l != goc for l in self.cac))

    def _doi_goc(self, _i):
        goc = self.goc()
        for l, o in self.o.items():  # như tab Tìm tương ứng: tích mọi loại còn lại
            o.blockSignals(True)
            o.setChecked(l != goc)
            o.blockSignals(False)
        self._an_o()
        self.doi_goc.emit()

    def kem(self):
        """Các loại kèm thẻ tương ứng: tích, khác loại gốc; Mọi loại: không kèm."""
        goc = self.goc()
        if goc == MOI_LOAI:
            return []
        return [l for l in self.cac if l != goc and self.o[l].isChecked()]


class ChonTach(QComboBox):
    """Ô chọn cách tạo bộ thẻ lọc (cach_tach), đặt cạnh nút tạo: gộp mọi thẻ từ vào một bộ hay tách theo loại thành
    nhiều bộ (mỗi phần ngăn bởi | là một bộ), có kèm thẻ kanji không (JP_KJ: luôn một bộ riêng).
    loai: các loại từ; da_luu: giá trị config (moi_tach / tim_tach); kanji: [kanji.KanjiKem];
    nguon: thẻ kanji lấy chữ từ đâu (để chú thích); nhom_cau: nhom_cau.NhomCau (chú thích chia nhóm câu), None = không."""

    def __init__(self, loai, da_luu, kanji=(), nguon="các thẻ đã chọn", nhom_cau=None, kj_theo_dk=False):
        super().__init__()
        tags_kanji = [k.kj for k in kanji if k.co()]
        self.tags_kanji = set(tags_kanji)
        self.cac = cach_tach(loai, tags_kanji)
        moi_cach = 2 ** len(tags_kanji)  # số lựa chọn của mỗi cách chia loại từ; giữa hai cách chia có vạch ngăn
        nguon_chu = (f"các từ đơn của {nguon} (trường {kanji[0].truong_tu or 'sắp xếp'}, mọi loại; câu không lấy)"
                     if tags_kanji else nguon)
        if isinstance(da_luu, list):  # phần chỉ có tag kanji mà ô này không kèm (vd tab Câu): bỏ, giữ cách chia loại
            da_luu = [p for p in da_luu if not isinstance(p, list) or set(p) & set(loai) or set(p) <= self.tags_kanji]
        for i, t in enumerate(self.cac):
            if i and i % moi_cach == 0:
                self.insertSeparator(self.count())
            self.addItem(ten_tach(t), i)
            self.setItemData(
                self.count() - 1, _chu_thich_tach(t, self.tags_kanji, nguon_chu), Qt.ItemDataRole.ToolTipRole
            )
        # luôn hiện đủ chữ, không rút gọn thành "…"; danh sách mở ra hiện đủ mọi lựa chọn, không phải cuộn
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.view().setTextElideMode(Qt.TextElideMode.ElideNone)
        self.setMaxVisibleItems(self.count())
        self.chon(_vi_tri_tach(da_luu, self.cac))
        goi_y = (
            "Mỗi phần ngăn bởi | là một bộ thẻ lọc, không có | = gộp 1 bộ (vd JP_VN | VN_JP + JP_LS: thẻ JP_VN một "
            "bộ, thẻ VN_JP và JP_LS một bộ)."
        )
        if tags_kanji:
            goi_y += (
                f"\n{', '.join(tags_kanji)}: luôn một bộ riêng, thẻ kanji của mọi chữ kanji (không trùng) trong "
                f"{nguon_chu}; "
                + ("chỉ lấy thẻ kanji thoả ô Điều kiện (vd Mới hoặc đến hạn), trừ thẻ suspend/bury." if kj_theo_dk
                   else "lấy mọi thẻ kanji, mới hay đã học, trừ thẻ suspend/bury.")
            )
        if nhom_cau is not None and nhom_cau.goi_y():
            goi_y += "\n" + nhom_cau.goi_y()
        self.setToolTip(goi_y)
        self.setEnabled(len(self.cac) > 1)

    def chon(self, i):
        """Chọn lựa chọn thứ i của self.cac (vị trí trong ô khác i vì có vạch ngăn)."""
        self.setCurrentIndex(self.findData(i))

    def _dang_chon(self):
        i = self.currentData()
        return self.cac[i if isinstance(i, int) else 0]

    def tach(self):
        """Cách tách các thẻ từ đang chọn ([[loại từ]], bỏ bộ thẻ kanji), None = thẻ từ gộp một bộ."""
        tu = [p for p in self._dang_chon() if not set(p) & self.tags_kanji]
        return tu if len(tu) > 1 else None

    def kanji(self):
        """Các tag kanji kèm theo lựa chọn đang chọn, vd {"JP_KJ"}."""
        return {l for p in self._dang_chon() for l in p if l in self.tags_kanji}

    def luu(self):
        """Giá trị lưu config: [] = gộp một bộ, không kèm kanji; không thì [[tag]] (bộ kanji là phần [tag kanji])."""
        tach = self._dang_chon()
        return [] if len(tach) < 2 and not self.kanji() else [list(p) for p in tach]


def _bieu_tuong_co(i):
    """Biểu tượng cờ i của Anki (màu như ở Browser); None nếu bản Anki không có."""
    try:
        return theme_manager.icon_from_resources(mw.flags.get_flag(i).icon)
    except Exception:
        return None


class LienQuan(QPushButton):
    """Nút "★" cạnh ô ✎ KJ: nhóm liên quan trong Note_ thẻ kanji (kanji._lien_quan). Bấm: menu chỉnh số từ mỗi chữ
    (config kj_hoc_nhieu; 0 = tắt), cách chọn (kj_lien_quan, kanji.LIEN_QUAN), phủ âm (kj_phu_am), ưu tiên từ trong
    hệ thống: VN_JP / JP_LS = 1 (kj_uu_tien_he_thong), menu con ưu tiên từ có cờ (kj_uu_tien_co, chọn được nhiều cờ). Chung cho 2 tab
    (Tạo thẻ mới, Tìm): đổi ở một tab thì nút của tab kia trong cùng cửa sổ theo, rồi lưu config (luu: hàm lưu config
    của cửa sổ). tien_to (vd "cau_", tab Câu): bộ ★ riêng của tab, khoá <tien_to><khoá> (kanji.cau_hinh_tab), chỉ nút
    cùng tiền tố theo nhau. co_so False: không có ô số từ (tab không kèm thẻ kanji: ★ chỉ là cách chọn từ gợi ý ◇).
    khi_doi(hàm): gọi sau mỗi lần đổi (tab làm mới dòng tổng)."""

    def __init__(self, c, luu, tien_to="", co_so=True):
        super().__init__()
        self.goc, self._luu, self._doi, self.tien_to, self.co_so = c, luu, [], tien_to, co_so
        self.setAutoDefault(False)
        menu = QMenu(self)
        self.o_so = QSpinBox()
        self.o_so.setRange(0, 50)
        self.o_so.setPrefix("Số từ mỗi chữ: ")
        self.o_so.setSpecialValueText("Số từ mỗi chữ: tắt")
        if co_so:
            o = QWidgetAction(menu)
            o.setDefaultWidget(self.o_so)
            menu.addAction(o)
            menu.addSeparator()
        nhom = QActionGroup(menu)
        self.o_cach = {}
        for khoa, _, chu in LIEN_QUAN:
            a = menu.addAction(chu)
            a.setCheckable(True)
            nhom.addAction(a)
            qconnect(a.triggered, lambda _b=False, k=khoa: self._dat("kj_lien_quan", k))
            self.o_cach[khoa] = a
        menu.addSeparator()
        self.o_phu_am = menu.addAction("Phủ âm: mỗi âm của chữ có ít nhất một từ (rồi mới theo cách trên)")
        self.o_phu_am.setCheckable(True)
        qconnect(self.o_phu_am.triggered, lambda b: self._dat("kj_phu_am", b))
        menu.addSeparator()
        self.o_he = menu.addAction("Ưu tiên từ có VN_JP / JP_LS = 1 (có thêm cờ đã chọn: trước nhất)")
        self.o_he.setCheckable(True)
        self.o_he.setToolTip("Note kiểu từ có trường VN_JP hoặc JP_LS = 1 (Sinh thẻ điền), học hay chưa. Thứ tự: có "
                             "VN_JP / JP_LS và mang cờ đã chọn (thẻ nào của note mang cờ cũng được) > có VN_JP / JP_LS "
                             "> còn lại (từ có cờ mà không có VN_JP / JP_LS cũng ở đây); trong mỗi hạng: phủ âm, rồi "
                             "theo cách chọn. Từ chưa học (chỉ lấy thêm cho đủ) vẫn sau mọi từ đã học. Tắt ô này: "
                             "chỉ theo cờ (có cờ > còn lại)")
        qconnect(self.o_he.triggered, lambda b: self._dat("kj_uu_tien_he_thong", b))
        self.menu_co = menu.addMenu("Ưu tiên từ có cờ")
        self.menu_co.setToolTipsVisible(True)
        self.o_co = {}
        for i in range(1, 8):
            a = self.menu_co.addAction("")
            a.setCheckable(True)
            a.setToolTip(f"Từ có VN_JP / JP_LS = 1 mà có thẻ mang cờ này (flag:{i}) lấy trước nhất (tắt ô VN_JP / "
                         "JP_LS: mọi từ có cờ lấy trước)")
            bieu_tuong = _bieu_tuong_co(i)
            if bieu_tuong is not None:
                a.setIcon(bieu_tuong)
            qconnect(a.triggered, lambda _b=False: self._dat(
                "kj_uu_tien_co", [i for i, x in self.o_co.items() if x.isChecked()]))
            self.o_co[i] = a
        self.menu_co.addSeparator()
        qconnect(self.menu_co.addAction("Không ưu tiên cờ").triggered, lambda _b=False: self._dat("kj_uu_tien_co", []))
        qconnect(self.o_so.valueChanged, lambda so: self._dat("kj_hoc_nhieu", so))
        menu.setToolTipsVisible(True)
        self.setMenu(menu)
        if not co_so:
            self.setToolTip(
                "Cách chọn từ gợi ý ◇ trên thẻ của tab này (riêng, không theo tab Tạo thẻ mới): từ đơn đã học có chữ "
                "đó, theo ôn nhiều nhất / ngẫu nhiên / xoay vòng / quên nhiều nhất; phủ âm: mỗi âm của chữ một từ "
                "trước; ưu tiên từ có VN_JP / JP_LS = 1 (và cờ đã chọn). Thiếu từ đã học thì thêm từ chưa học.")
            self._hien()
            return
        self.setToolTip(
            "Note_ của thẻ kanji thêm nhóm liên quan: các từ khác có chữ đó bạn đã học (cả bộ sưu tập), ngoài các từ "
            "của bộ thẻ lọc (nhóm \"Đang ôn\"). Bấm để chỉnh:\n"
            "• Số từ mỗi chữ (0 = tắt)\n"
            "• Cách chọn: ôn nhiều nhất (mọi lần bấm trả lời, cộng các thẻ JP_VN / VN_JP / JP_LS của một từ); ngẫu "
            "nhiên (đổi mỗi lần điền); xoay vòng (các từ tiếp sau lần trước, theo số lần ôn, hết thì quay lại); quên "
            "nhiều nhất (bấm Again nhiều nhất)\n"
            "• Phủ âm: mỗi âm của chữ (âm trong từ đang ôn đã có thì thôi) lấy một từ trước\n"
            "• Ưu tiên (điều kiện phụ: trong các từ lọc được như trên): từ có VN_JP / JP_LS = 1 mang cờ đã chọn (vd "
            "flag:7) > từ có VN_JP / JP_LS = 1 > còn lại (tắt ô VN_JP / JP_LS: có cờ > còn lại). Lấy hết "
            "hạng trước rồi mới tới hạng sau; trong mỗi hạng: phủ âm, rồi theo cách chọn\n"
            "Không lấy từ chưa học lần nào, trừ chữ không có từ đang ôn (bộ JP_KJ từ danh sách): thiếu thì thêm, và "
            "nhóm này luôn có (tắt: 5 từ). Câu dài chỉ lấy vế có chữ. Chung cho cả 2 tab."
        )
        self._hien()

    def khi_doi(self, ham):
        self._doi.append(ham)

    @property
    def c(self):
        """Config như tab của nút thấy (kanji.cau_hinh_tab theo tien_to)."""
        return cau_hinh_tab(self.goc, self.tien_to)

    def value(self):
        return so_hoc_nhieu(self.c)

    def _hien(self):
        """Đưa các ô trong menu và chữ trên nút về theo config."""
        self.o_so.blockSignals(True)
        self.o_so.setValue(so_hoc_nhieu(self.c))
        self.o_so.blockSignals(False)
        cach = cach_lien_quan(self.c)
        self.o_cach[cach].setChecked(True)
        self.o_phu_am.setChecked(bool(self.c.get("kj_phu_am")))
        he = uu_tien_he_thong(self.c)
        self.o_he.setChecked(he)
        cac_co = co_uu_tien(self.c)
        for i, a in self.o_co.items():
            a.setText(f"{ten_co(i)}  (flag:{i})")
            a.setChecked(i in cac_co)
        ten = "+".join(map(ten_co, cac_co))
        self.menu_co.setTitle(f"Ưu tiên từ có cờ: {ten or 'tắt'}")
        so = so_hoc_nhieu(self.c)
        ngan = ", ".join([next(n for k, n, _ in LIEN_QUAN if k == cach)] + ["VN_JP/JP_LS"] * he
                         + [f"cờ {ten}"] * bool(ten) + ["phủ âm"] * bool(self.c.get("kj_phu_am")))
        if not self.co_so:
            self.setText(f"★ {ngan}")
            return
        self.setText(f"★ {so} từ: {ngan}" if so else "★ liên quan: tắt")

    def _dat(self, khoa, gia_tri):
        self.goc[self.tien_to + khoa] = gia_tri
        for o in self.window().findChildren(LienQuan):
            if o.tien_to != self.tien_to:
                continue
            o._hien()
            if o is not self:
                for ham in o._doi:
                    ham()
        for ham in self._doi:
            ham()
        self._luu(self.goc)


class ChonDienKJ(QComboBox):
    """Ô "✎ KJ" cạnh ô tách (kanji.DIEN_KJ): khi bộ thẻ lọc có thẻ kanji đã tạo (bấm Build), điền Expression / Note_
    của thẻ kanji theo các từ đã chọn (kanji.ham_dien). da_luu: giá trị config (moi_dien_kj / tim_dien_kj). Tắt khi ô tách không kèm thẻ kanji, hoặc add-on Thẻ kanji (dữ liệu âm KANJIDIC2) không bật.
    hoc_nhieu: nút LienQuan đặt ngay sau ô này (tab tự thêm vào hàng nút); chỉ bật khi ô này bật và có ghi Note_."""

    def __init__(self, da_luu, hoc_nhieu=None):
        super().__init__()
        self.hoc_nhieu = hoc_nhieu
        for khoa, nhan, goi_y in DIEN_KJ:
            self.addItem(nhan, khoa)
            self.setItemData(self.count() - 1, goi_y, Qt.ItemDataRole.ToolTipRole)
        self.setCurrentIndex(max(0, self.findData(kieu_dien(da_luu))))
        self.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.view().setTextElideMode(Qt.TextElideMode.ElideNone)
        self.co_tach = theo_tu() is not None
        self.co_kanji = True
        qconnect(self.currentIndexChanged, lambda _i: self.cap_nhat(self.co_kanji))
        self.cap_nhat(True)

    def kieu(self):
        """Khoá đang chọn; "khong" khi ô đang tắt."""
        return self.currentData() if self.isEnabled() else "khong"

    def luu(self):
        return self.currentData()

    def cap_nhat(self, co_kanji):
        """Bật / tắt theo ô tách (co_kanji: lựa chọn đang kèm thẻ kanji), cập nhật chú thích."""
        self.co_kanji = co_kanji
        self.setEnabled(co_kanji and self.co_tach)
        if self.hoc_nhieu is not None:
            self.hoc_nhieu.setEnabled(self.kieu() in ("ca", "note"))
        if not self.co_tach:
            goi_y = ("Phần Thẻ kanji (Admin_GenZ/kanji) không nạp được: nó có dữ liệu âm KANJIDIC2 để tách âm từng chữ "
                     "(独学[どくがく] → 独[どく] 学[がく]).")
        elif not co_kanji:
            goi_y = "Ô tách đang không kèm thẻ kanji (chọn lựa chọn có JP_KJ) nên không điền."
        else:
            goi_y = DIEN_KJ[max(0, self.currentIndex())][2]
        self.setToolTip(goi_y)


class TheTuongUng:
    """Thẻ tương ứng (cùng câu = cùng note, loai.the_cung_cau) giữa các loại, cho ô kèm thẻ tương ứng (ban_do)."""

    def __init__(self, c):
        self.c = c

    def ban_do(self, cids, loai_cua, dich):
        """{cid: [(cid tương ứng, loại)]} của các thẻ `cids` (loại theo loai_cua) ở các loại `dich` khác loại của thẻ, theo
        thứ tự dich: thẻ cùng note không suspend/bury, mới hay đã học."""
        cung = the_cung_cau(cids, dich, self.c)
        return {c: [(cung[c][l], l) for l in dich if l != loai_cua[c] and l in cung.get(c, {})]
                for c in cids if loai_cua.get(c) is not None}


class NhomTheoCap:
    """Thẻ JP_LS nằm chung một deck, không chia deck theo cấp như JP_VN / VN_JP, nên dòng lọc theo deck
    (vd "N4-N5 khác") không thấy chúng. Thẻ JP_LS thuộc một dòng khi chính nó khớp câu tìm của dòng, hoặc
    thẻ JP_VN cùng note khớp."""

    def __init__(self, c):
        self.c = c
        self.muon, self.nguon = c.get("tag_jp_ls") or "", c.get("tag_jp_vn") or ""
        self.lam_moi()

    def lam_moi(self):
        """Gọi trước mỗi lần đếm: tìm lại từ đầu."""
        self._dong = {}  # câu tìm của dòng -> điều kiện dòng khi có JP_LS

    def dieu_kien(self, tim_dong, loai):
        """Điều kiện dòng cho thẻ thuộc `loai` (một loại hoặc list loại)."""
        if not (self.muon and self.nguon and self.muon != self.nguon) or self.muon not in _ds_loai(loai):
            return f"({tim_dong})"
        if tim_dong not in self._dong:
            self._dong[tim_dong] = self._tinh(tim_dong)
        return self._dong[tim_dong]

    def _tinh(self, tim_dong):
        try:
            nids = sorted(mw.col.find_notes(f"({tim_dong}) {tim_loai(self.nguon, self.c)}"))
        except SearchError:
            return f"({tim_dong})"  # câu tìm của dòng lỗi: để lần tìm chính báo lỗi
        if not nids:
            return f"({tim_dong})"
        return f"(({tim_dong}) or (nid:{','.join(map(str, nids))} {tim_loai(self.muon, self.c)}))"


def xep_the(cids, thu_tu):
    """Xếp cids theo khoá của THU_TU."""
    if thu_tu == "ngau_nhien":
        cids = list(cids)
        random.shuffle(cids)
        return cids
    if thu_tu == "cu":
        return sorted(cids)
    # thứ tự trong deck: thẻ mới theo vị trí, thẻ ôn theo hạn
    return mw.col.db.list(f"select id from cards where id in {ids2str(cids)} order by type, due, ord, id")


UU_TIEN_TAG = ["聴解", "Video"]  # mặc định <TIEN_TO>_uu_tien_tag (tab Câu: cau_uu_tien_tag)


def tach_tag(chu):
    """Các tag người dùng gõ (cách nhau bởi dấu cách, phẩy, chấm phẩy, 、), không trùng, giữ thứ tự."""
    return list(dict.fromkeys(t for t in re.split(r"[\s,;，、；]+", chu or "") if t))


def tag_khong_co(tags):
    """Các tag trong `tags` không có trong bộ sưu tập (kể cả dạng tag cha của tag con có thật)."""
    co = {t.casefold() for t in mw.col.tags.all()}
    return [t for t in tags if t.casefold() not in co and not any(x.startswith(t.casefold() + "::") for x in co)]


def uu_tien(cids, tags):
    """Thẻ của note mang tag trong `tags` (vd 聴解, Video: câu nghe / câu có video; cả tag con) lên trước, tag đứng
    trước ưu tiên hơn, giữ thứ tự trong mỗi phần: lấy n thẻ thì lấy các thẻ đó trước, thiếu mới tới thẻ khác."""
    tags = [t.strip() for t in tags or [] if t and t.strip()]
    if not tags or not cids:
        return list(cids)
    ds = ",".join(map(str, cids))
    hang = {}
    for i, t in enumerate(tags):
        for c in mw.col.find_cards(f'cid:{ds} "tag:{thoat(t)}"'):
            hang.setdefault(c, i)
    return sorted(cids, key=lambda c: hang.get(c, len(tags)))


def _o_giua(het):
    """Đặt ô tích (QCheckBox không chữ) vào giữa một ô bảng. QCheckBox vẫn chừa chỗ cho chữ bên phải
    ô vuông dù không có chữ (spacing 8px trong stylesheet của Anki), nên bó bề rộng về đúng ô vuông
    thì ô vuông mới nằm đúng giữa ô."""
    het.ensurePolished()
    opt = QStyleOptionButton()
    opt.initFrom(het)
    opt.rect = QRect(QPoint(0, 0), het.sizeHint())
    vuong = het.style().subElementRect(QStyle.SubElement.SE_CheckBoxIndicator, opt, het)
    het.setFixedWidth(2 * vuong.x() + vuong.width())
    khung = QWidget()
    hang = QHBoxLayout(khung)
    hang.setContentsMargins(0, 0, 0, 0)
    hang.addWidget(het, 0, Qt.AlignmentFlag.AlignCenter)
    return khung


class _DauCot(QHeaderView):
    """Tiêu đề ngang của bảng. Cột có trong `tich` hiện một ô tích (không chữ) theo trạng thái cả cột.

    Bấm vào tiêu đề cột đó thì phát bam_tich(cột), xử lý như một ô tích thật: đổi khi thả chuột, bấm
    nhanh lần hai vẫn tính (QHeaderView mặc định coi lần hai là nháy đúp rồi bỏ qua, nên thấy khựng),
    không nháy nền "đang bấm", không kéo ô hiện hành của bảng về dòng đầu. Hai mép cột vẫn kéo giãn."""

    bam_tich = pyqtSignal(int)

    def __init__(self, bang):
        super().__init__(Qt.Orientation.Horizontal, bang)
        self.tich = {}  # cột -> Qt.CheckState
        self._bang = bang
        self._dang_bam = None  # cột ô tích đang được giữ chuột
        self._mau = QCheckBox(self)  # chỉ để vẽ ô tích giống hệt QCheckBox (theo stylesheet của Anki)
        self._mau.hide()
        self.setSectionsClickable(True)
        self.setHighlightSections(False)

    def dat_tich(self, cot, trang_thai):
        if self.tich.get(cot) != trang_thai:
            self.tich[cot] = trang_thai
            self.updateSection(cot)

    def _cot_tich(self, e):
        """Cột có ô tích dưới chuột trái, trừ hai mép dùng để kéo giãn cột; None nếu không phải."""
        if e.button() != Qt.MouseButton.LeftButton:
            return None
        x = e.position().toPoint().x()
        cot = self.logicalIndexAt(x)
        if cot not in self.tich:
            return None
        trai = self.sectionViewportPosition(cot)
        mep = self.style().pixelMetric(QStyle.PixelMetric.PM_HeaderGripMargin, None, self)
        return cot if trai + mep <= x <= trai + self.sectionSize(cot) - mep else None

    def mousePressEvent(self, e):
        self._dang_bam = self._cot_tich(e)
        if self._dang_bam is None:
            super().mousePressEvent(e)

    def mouseDoubleClickEvent(self, e):
        if self._cot_tich(e) is None:
            super().mouseDoubleClickEvent(e)
        else:  # lần bấm thứ hai tới dưới dạng nháy đúp: vẫn là một lần bấm
            self.mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        cot, self._dang_bam = self._dang_bam, None
        if cot is None:
            super().mouseReleaseEvent(e)
        elif e.button() == Qt.MouseButton.LeftButton and self.logicalIndexAt(e.position().toPoint()) == cot:
            self.bam_tich.emit(cot)

    def paintSection(self, painter, rect, cot):
        painter.save()
        super().paintSection(painter, rect, cot)
        painter.restore()
        trang_thai = self.tich.get(cot)
        if trang_thai is None or not rect.isValid():
            return
        self._mau.ensurePolished()  # ô mẫu bị ẩn: vẫn phải nhận stylesheet
        kieu = self._mau.style()
        opt = QStyleOptionButton()
        opt.initFrom(self._mau)
        rong = kieu.pixelMetric(QStyle.PixelMetric.PM_IndicatorWidth, opt, self._mau)
        cao = kieu.pixelMetric(QStyle.PixelMetric.PM_IndicatorHeight, opt, self._mau)
        # căn như ô tích trong bảng: ô bảng chừa 1px bên phải cho đường lưới, nên tính trên bề rộng đó
        # (tính trên cả mục tiêu đề thì lệch 1px so với các dòng)
        luoi = 1 if self._bang.showGrid() else 0
        opt.rect = QRect(rect.x() + (rect.width() - luoi - rong) // 2, rect.y() + (rect.height() - cao) // 2, rong, cao)
        dau = QStyleOptionHeader()
        self.initStyleOptionForIndex(dau, cot)
        if dau.state & QStyle.StateFlag.State_MouseOver:  # rê chuột lên cột: viền đậm như QCheckBox
            opt.state |= QStyle.StateFlag.State_MouseOver
        if trang_thai == Qt.CheckState.Checked:
            opt.state |= QStyle.StateFlag.State_On
        elif trang_thai == Qt.CheckState.PartiallyChecked:
            opt.state |= QStyle.StateFlag.State_NoChange
        else:
            opt.state |= QStyle.StateFlag.State_Off
        kieu.drawPrimitive(QStyle.PrimitiveElement.PE_IndicatorCheckBox, opt, painter, self._mau)


def _so_da_luu(gia_tri):
    """Số thẻ lấy đã lưu của một nhóm; config cũ lưu {loại: số} thì cộng lại."""
    if isinstance(gia_tri, dict):
        gia_tri = sum(v for v in gia_tri.values() if isinstance(v, (int, float)))
    return max(0, int(gia_tri)) if isinstance(gia_tri, (int, float)) else 0


def _het_da_luu(gia_tri, loai):
    """Các nhóm đang tích lấy hết; config cũ lưu {nhóm: [loại]} thì nhóm nào tích đủ mọi loại."""
    if isinstance(gia_tri, dict):
        return {tag for tag, ds in gia_tri.items() if isinstance(ds, list) and set(loai) <= set(ds)}
    return set(gia_tri) if isinstance(gia_tri, list) else set()


class _Lay(NamedTuple):
    """Các thẻ sẽ lấy của bảng (BangChon._lay_the)."""

    chon: list  # [(nhóm, [cid])] thẻ chọn trong bảng (_chon)
    lay: list  # như chon, mỗi nhóm thêm thẻ tương ứng (ô kèm) của các thẻ của nhóm; không kèm: = chon
    loai_cua: dict  # cid -> loại, cả thẻ tương ứng
    kem: dict  # cid thẻ tương ứng đã thêm -> loại
    thieu: dict  # loại kèm -> [cid thẻ đã chọn không có thẻ loại đó tương ứng]


class BangChon(QWidget):
    """Bảng nhóm × loại. Mỗi nhóm một ô số "Lấy" (và ô tích lấy hết) dùng chung cho mọi loại đang hiện:
    thẻ của nhóm được chọn trong chung các loại đó theo thứ tự xep (vd ngẫu nhiên), nên số thẻ mỗi loại
    tuỳ lần chọn (dòng tổng ghi rõ). Các cột loại chỉ ghi số thẻ có sẵn, cột Tổng = cộng các loại đang
    hiện. Thẻ đã thuộc nhóm trên thì nhóm dưới không lấy lại; tất cả gom vào một bộ thẻ lọc, hoặc chia
    theo loại thành nhiều bộ (tach).

    so_luong: {nhóm: số thẻ lấy}; dong: [(nhóm, câu tìm)]; loai: mọi loại theo thứ tự config;
    tim(câu tìm của dòng, loại hoặc list loại) -> câu tìm của ô; xep(cids) -> cids theo thứ tự chọn;
    luu() lưu config; ten_bo: tab tạo bộ (hop_thoai_chung.VIEC, vd "Mới"; ghi nhớ cho hộp Xoá: ghi_tab); lay_het: [nhóm] đang
    tích lấy hết (mọi thẻ của nhóm, bỏ qua số); khoa_cot: khoá lưu độ rộng cột;
    tach() -> [[loại]] hoặc None: tách thẻ đã chọn thành nhiều bộ thẻ lọc theo loại (cach_tach), None = một bộ;
    kanji() -> [kanji.KanjiKem] các loại thẻ kanji đang kèm: thẻ kanji của các chữ kanji trong thẻ đã chọn, mỗi
    loại một bộ riêng; dien_kj() -> khoá ô ✎ KJ (kanji.DIEN_KJ): điền thẻ kanji theo từ khi bộ thẻ kanji đã tạo,
    dòng tổng ghi trước số note sẽ đổi; nhom_cau: nhom_cau.NhomCau: mỗi bộ thẻ từ chia tiếp theo nhóm câu (đơn / ghép),
    mỗi nhóm trong deck chứa của nó, bộ thẻ kanji trong deck chứa kanji; None = không chia, mọi bộ ngoài cùng;
    kem: TheTuongUng, loai_kem() -> [loại]: mỗi thẻ đã chọn kèm thẻ cùng câu của các loại đó khác loại của nó, cùng
    vào các bộ như thẻ đã chọn; None = không kèm. dk_kanji() -> câu tìm thẻ kanji phải thoả (vd ô Điều kiện lúc đếm);
    None / "" = mọi thẻ kanji. kanji_chung: config của tab không có ô kanji (Câu, Ngữ pháp, Chia thể): tạo xong thì
    thẻ kanji của các từ đơn trong các bộ vào cặp JP_1 / JP_2 chung (_kem_kj, kanji.bo_kj_kem); None = không.
    Config cũ lưu theo từng ô nhóm × loại: số = cộng các ô của nhóm, lấy hết khi nhóm tích đủ mọi loại."""

    def __init__(self, so_luong, dong, loai, tim, xep, luu, ten_bo, lay_het=None,
                 khoa_cot="chon_moi_gop", tach=None, kanji=None, dien_kj=None, nhom_cau=None,
                 kem=None, loai_kem=None, dk_kanji=None, kanji_chung=None):
        super().__init__()
        self.dk_kanji = dk_kanji
        self.kanji_chung = kanji_chung
        self.dien_kj = dien_kj
        self.nhom_cau = nhom_cau
        self.nc_cua = {}  # cid -> nhóm câu (nhom_cau.DON / GHEP) của thẻ có sẵn, thẻ tương ứng (_kem_san)
        self.kem, self.loai_kem = kem, loai_kem
        self._kem_nho = {}  # (loại đang hiện, loại kèm) -> _kem_san của lần đếm này
        self.luu = luu
        self.truoc_tao = None  # tab đặt: gọi ngay trước khi tạo các bộ (tab Câu: ngu_canh.ap_so)
        self.tags = [khoa for khoa, _ in dong]  # khoá dòng (vd N2), cũng là khoá config
        self.tim_dong = dict(dong)  # khoá -> câu tìm của dòng
        self.loai = loai
        self.hien = list(loai)  # loại đang hiện; chỉ lấy thẻ của các loại này
        self.tim, self.xep, self.ten_bo, self.tach, self.kanji = tim, xep, ten_bo, tach, kanji
        self.khoa_cot = khoa_cot
        self.cids = {}  # (nhóm, loại) -> [cid] có sẵn; {} = chưa đếm
        self.thu_hang = {}  # cid -> thứ hạng khi chọn (theo xep, chung mọi nhóm và loại)
        self.o_so = {}  # nhóm -> QSpinBox số thẻ lấy
        self.o_het = {}  # nhóm -> QCheckBox lấy hết: mọi thẻ của nhóm
        self.so_tay = {}  # nhóm -> số đã gõ, giữ lại trong lúc tích lấy hết
        so_luong = so_luong if isinstance(so_luong, dict) else {}
        het_luu = _het_da_luu(lay_het, loai)

        self.cot_tong = _cot_co(len(loai))
        self.bang = QTableWidget(len(dong), self.cot_tong + 1)
        self.dau = _DauCot(self.bang)
        self.bang.setHorizontalHeader(self.dau)
        self.bang.setHorizontalHeaderLabels(["Nhóm", "Lấy", "", *loai, "Tổng"])
        tieu_de = self.bang.horizontalHeaderItem
        tieu_de(_COT_LAY).setToolTip(
            'Số thẻ lấy của nhóm, chọn chung trong mọi loại đang hiện theo ô "Chọn thẻ nào trước"'
            + ("; thẻ kèm tương ứng không tính vào số này" if kem is not None else "")
        )
        tieu_de(_COT_HET).setToolTip("Lấy hết mọi nhóm (bỏ qua số)")
        for j, l in enumerate(loai):
            tieu_de(_cot_co(j)).setToolTip(f"Số thẻ {l} có trong nhóm")
        tieu_de(self.cot_tong).setToolTip("Số thẻ có trong nhóm, cộng các loại đang hiện")
        qconnect(self.dau.bam_tich, self._bam_dau_cot)
        self.bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bang.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.bang.verticalHeader().hide()
        # mọi cột kéo giãn được; cột Nhóm vừa đủ chữ, cột số hẹp
        chu = max(
            [self.dau.fontMetrics().horizontalAdvance("Nhóm")]
            + [self.bang.fontMetrics().horizontalAdvance(t) for t in self.tags]
        )
        cot_keo_duoc(self.bang, khoa_cot, [chu + 24, 80, 34] + [75] * (len(loai) + 1))
        qconnect(self.bang.cellDoubleClicked, self._mo_o)
        for hang, tag in enumerate(self.tags):
            o_ten = QTableWidgetItem(tag)
            o_ten.setToolTip(self.tim_dong[tag])
            self.bang.setItem(hang, _COT_TAG, o_ten)
            for cot in range(_cot_co(0), self.cot_tong + 1):
                self.bang.setItem(hang, cot, QTableWidgetItem("…"))
            o = QSpinBox()
            o.setRange(0, 99999)
            o.setValue(_so_da_luu(so_luong.get(tag)))
            o.setAlignment(Qt.AlignmentFlag.AlignCenter)
            het = QCheckBox()
            het.setToolTip("Lấy hết thẻ của nhóm này (bỏ qua số)")
            if tag in het_luu:
                het.setChecked(True)
                self.so_tay[tag] = o.value()
                o.setEnabled(False)
            qconnect(o.valueChanged, self._cap_nhat_tong)
            qconnect(het.toggled, lambda bat, t=tag: self._doi_het(t, bat))
            self.o_so[tag], self.o_het[tag] = o, het
            self.bang.setCellWidget(hang, _COT_LAY, o)
            self.bang.setCellWidget(hang, _COT_HET, _o_giua(het))
        if self.tags:  # cột Lấy đủ rộng cho ô số (kể cả độ rộng đã lưu từ trước)
            can = next(iter(self.o_so.values())).sizeHint().width()
            self.bang.setColumnWidth(_COT_LAY, max(self.bang.columnWidth(_COT_LAY), can))

        self._vien_o_tich()
        gui_hooks.theme_did_change.append(self._vien_o_tich)
        qconnect(self.destroyed, lambda *_: gui_hooks.theme_did_change.remove(self._vien_o_tich))

        self.tong = QLabel()
        self.tong.setWordWrap(True)
        self._canh = {}  # khoá câu cảnh báo của dòng tổng -> [cid] / hàm trả [cid] (noi_canh_bao)
        noi_canh_bao(self.tong, lambda: self._canh)
        self.nut_tao = _nut("Tạo bộ thẻ lọc…", self._tao)
        self.hang_nut = QHBoxLayout()  # tab chèn thêm ô của mình ngay sau nút tạo (vd ô chọn cách tách)
        self.hang_nut.addWidget(self.nut_tao)
        self.hang_nut.addWidget(_nut("Xoá bộ thẻ lọc…", self._xoa_bo_loc))
        self.hang_nut.addWidget(_nut("Xem trong Browser", self._xem))
        self.hang_nut.addWidget(_nut("Đặt tất cả về 0", self._ve_0))
        self.hang_nut.addStretch()

        bo_cuc = QVBoxLayout(self)
        bo_cuc.addWidget(self.bang, 1)
        bo_cuc.addWidget(self.tong)
        bo_cuc.addLayout(self.hang_nut)
        self._cap_nhat_tong()

    def _vien_o_tich(self):
        """Nền tối: viền ô tích của Anki (BORDER, #202020) gần trùng nền bảng (#252525), nên ô tích trong
        bảng chỉ lộ phần ruột, trông nhỏ hơn và lệch so với ô trên tiêu đề (nền sáng hơn, lộ rõ viền).
        Mọi ô tích của bảng, kể cả ô trên tiêu đề, dùng viền đậm của Anki (BORDER_STRONG) thì cùng một
        cỡ. Nền sáng viền đã rõ trên cả hai nền: để nguyên."""
        vien = theme_manager.var(colors.BORDER_STRONG)
        self.bang.setStyleSheet(
            f"QCheckBox::indicator {{ border-color: {vien}; }}" if theme_manager.night_mode else ""
        )

    def _doi_het(self, tag, bat):
        o = self.o_so[tag]
        if bat:
            self.so_tay[tag] = o.value()
        else:  # trả lại số đã gõ
            o.blockSignals(True)
            o.setValue(self.so_tay.pop(tag, 0))
            o.blockSignals(False)
        o.setEnabled(not bat)
        self._cap_nhat_tong()

    def _bam_dau_cot(self, cot):
        """Bấm ô tích trên tiêu đề: chưa tích hết mọi nhóm thì tích cả, đã tích hết thì bỏ cả."""
        if cot != _COT_HET:
            return
        bat = not all(o.isChecked() for o in self.o_het.values())
        for o in self.o_het.values():
            o.setChecked(bat)

    def _hien_dau_cot(self):
        """Ô tích trên tiêu đề: tích khi mọi nhóm tích, tích dở khi một phần."""
        n = sum(o.isChecked() for o in self.o_het.values())
        if self.tags and n == len(self.tags):
            trang_thai = Qt.CheckState.Checked
        elif n:
            trang_thai = Qt.CheckState.PartiallyChecked
        else:
            trang_thai = Qt.CheckState.Unchecked
        self.dau.dat_tich(_COT_HET, trang_thai)

    def _ve_0(self):
        for het in self.o_het.values():
            het.setChecked(False)
        for o in self.o_so.values():
            o.setValue(0)

    def tim_tho(self):
        """{(nhóm, loại): [cid]} theo câu tìm từng ô, chưa xếp; None nếu điều kiện lỗi (đã báo)."""
        tho = {}
        for tag in self.tags:
            for l in self.loai:
                try:
                    tho[(tag, l)] = list(mw.col.find_cards(self.tim(self.tim_dong[tag], l)))
                except SearchError as e:
                    showWarning(f"Điều kiện không hợp lệ:\n{e}", parent=self)
                    self.dat({})
                    return None
        return tho

    def dat(self, cids):
        """cids: {(nhóm, loại): [cid]}, {} = chưa đếm. Xếp thứ tự chọn chung cho mọi thẻ (xep, vd xáo
        ngẫu nhiên một lần), hiện số thẻ có sẵn và dòng tổng."""
        self.cids = cids
        tat_ca = list(dict.fromkeys(cid for ds in cids.values() for cid in ds))
        self.thu_hang = {cid: i for i, cid in enumerate(self.xep(tat_ca))} if tat_ca else {}
        self.nc_cua = self.nhom_cau.cua_the(tat_ca) if self.nhom_cau is not None and tat_ca else {}
        self._kem_nho = {}
        self._hien_so()
        self._cap_nhat_tong()

    def _kho(self, tag):
        """Thẻ có sẵn của nhóm thuộc các loại đang hiện, theo thứ tự chọn."""
        cids = {cid for l in self.hien for cid in self.cids.get((tag, l), [])}
        return sorted(cids, key=lambda cid: self.thu_hang.get(cid, 0))

    def _hien_so(self):
        """Số thẻ có sẵn từng loại, và cột Tổng (các loại đang hiện)."""
        for hang, tag in enumerate(self.tags):
            for j, l in enumerate(self.loai):
                ds = self.cids.get((tag, l))
                self.bang.item(hang, _cot_co(j)).setText("…" if ds is None else str(len(ds)))
            self.bang.item(hang, self.cot_tong).setText(str(len(self._kho(tag))) if self.cids else "…")

    def dem(self):
        """Tìm rồi xếp thứ tự chọn. False nếu điều kiện lỗi."""
        tho = self.tim_tho()
        if tho is None:
            return False
        self.dat(tho)
        return True

    def luu_cot(self):
        luu_cot(self.bang, self.khoa_cot)

    def dat_loai(self, hien):
        """Chỉ hiện (và chỉ lấy thẻ) các loại trong `hien`: cột loại khác bị ẩn, cột Tổng ẩn khi chỉ còn
        một loại."""
        self.hien = [l for l in self.loai if l in hien]
        for j, l in enumerate(self.loai):
            self.bang.setColumnHidden(_cot_co(j), l not in self.hien)
        self.bang.setColumnHidden(self.cot_tong, len(self.hien) < 2)
        self._hien_so()
        self._cap_nhat_tong()

    def so_luong(self):
        """{nhóm: số đã gõ} (nhóm đang tích lấy hết: số giữ lại), để lưu config."""
        return {tag: self.so_tay.get(tag, self.o_so[tag].value()) for tag in self.tags}

    def lay_het_luu(self):
        """[nhóm] đang tích lấy hết, để lưu config."""
        return [tag for tag in self.tags if self.o_het[tag].isChecked()]

    def _loai_cua(self):
        """{cid: loại} của thẻ có sẵn."""
        return {cid: l for (_, l), ds in self.cids.items() for cid in ds}

    def _chon(self):
        """[(nhóm, [cid đã chọn])]: mỗi nhóm lấy theo thứ tự chọn trong chung các loại đang hiện, thẻ đã
        thuộc nhóm trên thì không lấy lại; tích lấy hết thì lấy mọi thẻ còn lại của nhóm."""
        da_lay, kq = set(), []
        for tag in self.tags:
            ds = [cid for cid in self._kho(tag) if cid not in da_lay]
            if not self.o_het[tag].isChecked():
                ds = ds[: self.o_so[tag].value()]
            da_lay.update(ds)
            kq.append((tag, ds))
        return kq

    def _dich_kem(self):
        """Các loại kèm thẻ tương ứng (loai_kem); [] = không kèm. Mỗi thẻ chỉ kèm các loại khác loại của nó."""
        if self.kem is None or self.loai_kem is None:
            return []
        return [l for l in self.loai_kem() if l in self.loai]

    def _kem_san(self, dich):
        """Thẻ tương ứng (TheTuongUng.ban_do) của mọi thẻ có sẵn thuộc các loại đang hiện, ở các loại kèm `dich`: ({cid:
        [(cid tương ứng, loại)]}, {cid tương ứng: loại}). Đọc một lần mỗi lần đếm và mỗi lựa chọn loại / loại kèm, để đổi
        số Lấy không phải đọc lại; nhóm câu của các thẻ tương ứng ghi thêm vào nc_cua."""
        khoa = (tuple(self.hien), tuple(dich))
        if khoa not in self._kem_nho:
            loai_cua = self._loai_cua()
            san = list(dict.fromkeys(cid for (_, l), ds in self.cids.items() if l in self.hien for cid in ds))
            ban_do = self.kem.ban_do(san, loai_cua, dich)
            loai_kem = {k: l for ds in ban_do.values() for k, l in ds}
            moi = [k for k in loai_kem if k not in self.nc_cua]
            if self.nhom_cau is not None and moi:
                self.nc_cua.update(self.nhom_cau.cua_the(moi))
            self._kem_nho[khoa] = (ban_do, loai_kem)
        return self._kem_nho[khoa]

    def _lay_the(self):
        """Các thẻ sẽ lấy (_Lay): thẻ chọn trong bảng (_chon), mỗi nhóm thêm thẻ tương ứng của các loại kèm (_kem_san)
        của các thẻ của nhóm, không lặp thẻ đã có (thẻ đã chọn, thẻ tương ứng của nhóm trên)."""
        chon, loai_cua = self._chon(), self._loai_cua()
        dich = self._dich_kem()
        if not dich:
            return _Lay(chon, chon, loai_cua, {}, {})
        ban_do, loai_kem = self._kem_san(dich)
        da_co = {cid for _, ds in chon for cid in ds}
        lay, kem, thieu = [], {}, {}
        for tag, ds in chon:
            them = []
            for cid in ds:
                co = set()
                for k, l in ban_do.get(cid, ()):
                    co.add(l)
                    if k not in da_co:
                        da_co.add(k)
                        them.append(k)
                        kem[k] = l
                for l in dich:
                    if l != loai_cua.get(cid) and l not in co:
                        thieu.setdefault(l, []).append(cid)
            lay.append((tag, ds + them))
        return _Lay(chon, lay, {**loai_cua, **loai_kem}, kem, thieu)

    def _chu_kem(self, ket_qua):
        """Phần thẻ tương ứng trong dòng tổng (ket_qua: _Lay), vd " + <b>38 thẻ tương ứng</b> (VN_JP 20, JP_LS 18, 2 thẻ
        không có cặp JP_LS)"; không kèm: ""."""
        dich = self._dich_kem()
        if not dich:
            return ""
        dem = Counter(ket_qua.kem.values())
        phan = [f"{html.escape(l)} {dem[l]}" for l in dich]
        phan += [canh_bao(f"{len(ket_qua.thieu[l])} thẻ không có cặp {html.escape(l)}", f"cap:{l}")
                 for l in dich if ket_qua.thieu.get(l)]  # bấm: mở Browser các thẻ đó (_canh)
        return f" + <b>{len(ket_qua.kem)} thẻ tương ứng</b> ({', '.join(phan)})"

    def _kanji(self, chon):
        """Thẻ kanji kèm thẻ đã chọn ([(nhóm, [cid])], như _chon): kanji.kem của các loại kanji đang kèm, vd
        [(JP_KJ, các chữ kanji trong mọi thẻ đã chọn, [cid thẻ JP_KJ], các chữ chưa có thẻ)]."""
        cac = self.kanji() if self.kanji else []
        dk = self.dk_kanji() if self.dk_kanji else ""
        return kem(cac, [cid for _, ds in chon for cid in ds], dieu_kien=dk) if cac else []

    def _cac_k(self):
        """Các loại thẻ kanji đang kèm (KanjiKem có tag thẻ kanji)."""
        return [k for k in (self.kanji() if self.kanji else []) if k.co()]

    def _bo(self, chon, loai_cua, kj=()):
        """Chia thẻ đã chọn ([(nhóm, [cid])], như _chon) thành các bộ thẻ lọc theo nhóm câu (nhom_cau: đơn trước, rồi
        ghép; tắt = một nhóm None) rồi theo cách tách (tach): mỗi bộ (nhóm câu, [(nhóm, [cid])] chỉ gồm thẻ thuộc nhóm
        câu và các loại của bộ, [(KanjiKem, [cid thẻ kanji])], tên loại); bỏ nhóm, bỏ bộ không có thẻ. Không tách: mỗi
        nhóm câu một bộ gồm mọi thẻ từ. Thẻ kanji (kj, như _kanji): mỗi loại kanji một bộ riêng, sau các bộ thẻ từ (nhóm
        nhom_cau.KANJI, phần nhóm rỗng). Tên loại (đầu tên bộ thẻ lọc): các loại sẽ lấy (đang hiện + loại kèm) của ô
        tách, vd "VN+LS" cả khi bộ chỉ có thẻ VN_JP, để các nhóm câu của một lần tạo cùng tên (nhom_cau.cap_nhat ghép
        thành một họ), kèm deck gom ở đầu (deck_gom, vd "VN+LS::VN"); bộ thẻ kanji: JP-KJ_1 (KanjiKem.ngan; Build xong
        tự thêm bộ đôi JP-KJ_2); bộ có loại JP: vào deck cặp JP_1+JP_2, Build xong tự thêm bộ đôi JP_2 (thẻ JP-VN_2,
        _so_doi_vn)."""
        bo, lay = [], set(self.hien) | set(self._dich_kem())
        tach = self.tach() if self.tach else None
        gom = deck_gom(tach, self.loai)
        for nc in self.nhom_cau.cac_nhom() if self.nhom_cau is not None else [None]:
            for cac in tach or [self.loai]:
                phan = [
                    (tag, [cid for cid in ds if loai_cua.get(cid) in cac and self.nc_cua.get(cid) == nc])
                    for tag, ds in chon
                ]
                phan = [(tag, ds) for tag, ds in phan if ds]
                if phan:
                    ten = ten_loai(set(cac) & lay, self.loai) or self._ten_loai_bo(phan, loai_cua)
                    bo.append((nc, phan, [], ten_gom(gom, cac, ten)))
        return bo + [(KANJI, [], [(k, t)], k.ngan) for k, _, t, _ in kj if t]

    @staticmethod
    def _so_doi_vn(b):
        """Số thẻ JP-VN_2 sẽ vào bộ đôi của bộ thẻ từ `b` (_bo): bộ có loại JP (la_bo_vn); khác: 0."""
        nc, p, kj_bo, ten = b
        return 0 if kj_bo or not la_bo_vn(ten) else so_the_doi([c for _, ds in p for c in ds], DOI_VN)

    def _chu_bo(self, bo):
        """Số thẻ từng bộ (_bo), gom theo nhóm câu: "từ: <b>JP_1 50</b>, <b>JP_2 50</b>, <b>VN+LS 80</b> · câu:
        <b>JP_1 20</b>, <b>JP_2 20</b> · <b>JP_1 75</b>, <b>JP_2 75</b>" (bộ JP: JP_1 rồi bộ đôi JP_2 của nó, thẻ
        JP-VN_2; bộ thẻ kanji: phần nhóm rỗng, rồi bộ đôi của nó; bỏ deck gom ở đầu: nhan_bo)."""
        gom = []  # [(nhóm câu, [chữ từng bộ])], các bộ liền nhau cùng nhóm câu
        for b in bo:
            nc, p, kj_bo, ten = b
            chu = f"{nhan_bo(ten)} {sum(len(ds) for _, ds in p) + sum(len(t) for _, t in kj_bo)}"
            if kj_bo:
                chu = [chu, f"{TEN_KJ_2} {so_the_doi([c for _, t in kj_bo for c in t])}"]
            elif self._so_doi_vn(b):
                chu = [chu, f"{TEN_KJ_2} {self._so_doi_vn(b)}"]
            chu = chu if isinstance(chu, list) else [chu]
            if gom and gom[-1][0] == nc:
                gom[-1][1].extend(chu)
            else:
                gom.append((nc, chu))
        return " · ".join(
            (f"{self._ten_nhom(nc)}: " if self._ten_nhom(nc) else "") + ", ".join(f"<b>{html.escape(c)}</b>" for c in ds)
            for nc, ds in gom
        )

    def _ten_nhom(self, nc):
        """Tên nhóm câu trong dòng tổng (nhom_cau.ten_ngan), vd "câu", "単文"; "" = không ghi."""
        return self.nhom_cau.ten_ngan(nc) if self.nhom_cau is not None and nc is not None else ""

    def _ten_loai_bo(self, phan, loai_cua):
        """Tên ngắn các loại có thẻ trong một bộ, vd "VN+LS"."""
        return ten_loai({loai_cua.get(cid) for _, ds in phan for cid in ds}, self.loai)

    def _cap_nhat_tong(self, *_):
        self._hien_dau_cot()
        if not self.cids:
            self.tong.setText("Bấm <b>Đếm lại</b> để đếm thẻ.")
            self.tong.setToolTip("")
            self.nut_tao.setText("Tạo bộ thẻ lọc…")
            self.nut_tao.setEnabled(False)
            return
        kq = self._lay_the()
        chon, loai_cua = kq.chon, kq.loai_cua
        tong = sum(len(ds) for _, ds in chon)
        kj = self._kanji(kq.lay)  # chữ kanji của mọi thẻ sẽ lấy, cả thẻ tương ứng
        cids_tu = [cid for _, ds in kq.lay for cid in ds]
        self._canh = {**{f"cap:{l}": ds for l, ds in kq.thieu.items()},
                      "kj_thieu": lambda: the_chua_co(kj, cids_tu)}
        bo = self._bo(kq.lay, loai_cua, kj)
        so_bo = len(bo) + sum(1 for b in bo if b[2] or self._so_doi_vn(b))  # thêm bộ đôi JP-KJ_2 / JP-VN_2
        kieu = self.dien_kj() if self.dien_kj else "khong"
        xem, dong_xem = "", []
        if kieu != "khong":  # xem trước điền thẻ kanji theo từ: số note sẽ đổi, các chữ
            for k in self._cac_k():  # thẻ kanji: kèm theo chữ + thẻ kanji tự chọn (ke_hoach chỉ lấy note kanji)
                the = cids_tu + [c for kk, _, t, _ in kj if kk is k for c in t]
                xem, dong_xem = xem_truoc(ke_hoach(k, k.nids_tu(cids_tu), the, kieu))
        phan = []
        for tag, ds in chon:
            o, het = self.o_so[tag], self.o_het[tag].isChecked()
            if het:  # ô số của nhóm tích lấy hết hiện số thẻ sẽ lấy
                o.blockSignals(True)
                o.setValue(len(ds))
                o.blockSignals(False)
            muon = len(ds) if het else o.value()
            if not muon:
                continue
            chu = f"{html.escape(tag)}: {len(ds)}"
            if len(self.hien) > 1 and ds:  # số thẻ mỗi loại trong lần chọn này
                dem = Counter(loai_cua.get(cid) for cid in ds)
                chu += " (" + ", ".join(f"{ten_loai([l], self.loai)} {dem[l]}" for l in self.hien if dem[l]) + ")"
            if muon > len(ds):
                chu += f" <span style='color:red'>(thiếu {muon - len(ds)})</span>"
            phan.append(chu)
        chia = ""
        if so_bo > 1 or any(self._ten_nhom(b[0]) for b in bo):
            # số thẻ từng bộ, vd "vào 8 bộ: từ: JP_1 50, JP_2 50, VN+LS 80 · câu: JP_1 20, JP_2 20, VN+LS 30 ·
            # JP_1 75, JP_2 75"
            chia = f" vào {so_bo} bộ: " + self._chu_bo(bo)
        dich = self._dich_kem()
        # kèm thẻ tương ứng từ một loại gốc: ghi loại đó, vd "20 thẻ JP_VN + 38 thẻ tương ứng (VN_JP 20, JP_LS 18)"
        the = f"{tong} thẻ {html.escape(self.hien[0])}" if dich and len(self.hien) == 1 else f"{tong} thẻ"
        self.tong.setText(
            f"Sẽ lấy <b>{the}</b>{self._chu_kem(kq)}{tom_tat(kj, 'kj_thieu')}{xem}{chia} — "
            f"{'; '.join(phan) or 'chưa chọn số lượng'}"
        )
        kem_goi_y = (
            f"Thẻ tương ứng: thẻ cùng note với thẻ đã chọn, thuộc {' / '.join(dich)} (khác loại của thẻ đó), mới hay đã "
            "học, trừ suspend/bury; không có cặp = note không có thẻ loại đó, hoặc thẻ đó bị suspend/bury."
            if dich else ""
        )
        self.tong.setToolTip("\n".join(x for x in [kem_goi_y, goi_y(kj), *dong_xem] if x))
        self.nut_tao.setText(f"Tạo {so_bo} bộ thẻ lọc…" if so_bo > 1 else "Tạo bộ thẻ lọc…")
        self.nut_tao.setEnabled(tong > 0)

    def _tao(self):
        kq = self._lay_the()
        lay = [(tag, ds) for tag, ds in kq.lay if ds]
        if not any(ds for _, ds in kq.chon):
            return
        self.luu()
        kj = self._kanji(lay)
        # mỗi bộ một tên: <loại của bộ (_bo)>_<giờ>, vd JP_VN | VN_JP + JP_LS | JP_KJ: "JP_08:30", "VN+LS_08:30",
        # "JP_1_08:30" (Build xong tự thêm bộ đôi "JP_2_08:30"); JP_VN | VN_JP | JP_LS: "JP_08:30", "VN+LS::VN_08:30",
        # "VN+LS::LS_08:30" (deck_gom); bộ thẻ từ nằm trong deck chứa nhóm câu của nó, bộ thẻ kanji trong deck chứa
        # kanji, vd "2. 漢字_語彙::JP_08:30", "5. 単文_長文::JP_08:30", "1. JP_KJ::JP_1_08:30"; tab: ghi nhớ (ten_bo)
        kieu = self.dien_kj() if self.dien_kj else "khong"
        cids_tu = [cid for _, ds in lay for cid in ds]  # âm / Note_ của thẻ kanji: mọi thẻ từ sẽ lấy
        cac_bo = []
        for nc, phan, kj_bo, loai in self._bo(lay, kq.loai_cua, kj):
            ten = ten_bo_loc(loai)
            if nc and self.nhom_cau is not None:
                ten = self.nhom_cau.trong_nhom(nc, ten)
            cids = [cid for _, ds in phan for cid in ds] + [c for _, t in kj_bo for c in t]
            # bộ thẻ kanji: điền mọi thẻ kanji trong bộ theo mọi thẻ từ đã chọn (ke_hoach chỉ lấy note kanji)
            dien = ham_dien(self._cac_k(), cids_tu, cids, kieu, self.window()) if kj_bo else None
            cac_bo.append((f"cid:{','.join(map(str, cids))}", ten, dien))
        if self.truoc_tao:
            self.truoc_tao()
        tao_nhieu_bo_loc(self._kem_kj(cac_bo), parent=self.window(), viec=self.ten_bo)

    def _kem_kj(self, cac_bo):
        """cac_bo [(câu tìm, tên, khi_tao)] của tao_nhieu_bo_loc, thêm bộ JP_1 chung ở cuối (kanji_chung;
        kanji.bo_kj_kem, thẻ kanji thoả dk_kanji) khi có thẻ kanji."""
        if self.kanji_chung is None:
            return cac_bo
        dk = self.dk_kanji() if self.dk_kanji else ""
        return cac_bo + bo_kj_kem(self.kanji_chung, cac_bo, dk, self.window())

    def _xoa_bo_loc(self):
        mo_xoa_bo_loc(self.window(), self.ten_bo)  # các bộ của tab này (Mới / Điểm) được tích sẵn

    def _xem(self):
        """Mở trong Browser mọi thẻ sẽ vào bộ thẻ lọc, kể cả thẻ tương ứng, thẻ kanji kèm theo."""
        lay = self._lay_the().lay
        cids = [cid for _, ds in lay for cid in ds]
        cids += [c for _, _, t, _ in self._kanji(lay) for c in t]
        if cids:
            _browser(f"cid:{','.join(map(str, cids))}")

    def _mo_o(self, hang, cot):
        tag = self.tags[hang]
        j = cot - _cot_co(0)
        if 0 <= j < len(self.loai):  # cột một loại
            l = self.loai[j]
        else:  # cột Nhóm, Tổng: mọi loại đang hiện
            l = self.hien[0] if len(self.hien) == 1 else list(self.hien)
        _browser(self.tim(self.tim_dong[tag], l))


class TabTheMoi(QWidget):
    """Tab Tạo thẻ mới: thẻ của note từ (không mang tag câu tag_cau_ghep, vd 単文 / 長文; câu: tab Câu, tab_cau).
    Lớp con đổi các thuộc tính lớp: TIEN_TO (đầu khoá config, vd moi_so_luong), VIEC (tab tạo bộ, ghi nhớ cho hộp Xoá),
    UU_TIEN (ô "Ưu tiên tag:" người dùng gõ, khoá <TIEN_TO>_uu_tien_tag), CO_DAN (khung Bộ JP_KJ từ danh sách), CO_KANJI,
    GOI_Y_RIENG (★ / ◇ riêng của tab: tien_to_goi_y), NGU_CANH (nút Ngữ cảnh), _nhom_cau, _loc."""

    TIEN_TO = "moi"
    VIEC = "Mới"
    UU_TIEN = False
    CO_DAN = True
    CO_KANJI = True  # kèm thẻ kanji (ô tách có JP_KJ, ✎ KJ, ★); JP-KJ chỉ lấy từ đơn nên tab Câu tắt
    GOI_Y_RIENG = False  # ★ / ◇ riêng của tab (khoá <TIEN_TO>_kj_* / <TIEN_TO>_vn_lq_so); False: chung với tab Tìm
    NGU_CANH = False  # nút Ngữ cảnh ±n câu (ngu_canh.NutNguCanh, khoá <TIEN_TO>_ngc_so): Build ghi số vào mẫu thẻ

    def __init__(self, cau_hinh, luu_cau_hinh, parent=None):
        super().__init__(parent)
        self.c = cau_hinh
        self.luu_cau_hinh = luu_cau_hinh
        self.loai = cac_loai(cau_hinh)
        self.dong = [(khoa, tim) for khoa, tim in cau_hinh["moi_dong"]]  # các dòng (cấp) chung mọi lớp con
        self.ghep = TheTuongUng(cau_hinh)  # ô kèm thẻ tương ứng
        self.nhom = NhomTheoCap(cau_hinh)  # dòng của thẻ JP_LS
        self.kanji = cac_kanji(cau_hinh) if self.CO_KANJI else []
        self.nhom_cau = self._nhom_cau(cau_hinh)
        self._dung_giao_dien()

    def _k(self, ten):
        """Khoá config của tab, vd _k("so_luong") = "moi_so_luong"."""
        return f"{self.TIEN_TO}_{ten}"

    def _nhom_cau(self, c):
        return NhomCau(c)

    def tien_to_goi_y(self):
        """Tiền tố khoá ★ / ◇ của tab (kanji.cau_hinh_tab): "" = chung (tab Tạo thẻ mới, tab Tìm)."""
        return self._k("") if self.GOI_Y_RIENG else ""

    def _loc(self):
        """Câu tìm thêm cho mọi ô: tab này không lấy thẻ của note mang tag câu (tag_cau_ghep)."""
        tags = self.nhom_cau.tag_ghep
        return "-(" + " OR ".join(f'"tag:{thoat(t)}"' for t in tags) + ")" if tags else ""

    # ---------- giao diện ----------

    def _dung_giao_dien(self):
        c = self.c
        dk = c.get(self._k("dieu_kien"), "is:new")
        self.chon_dk = QComboBox()
        self.chon_dk.addItems([ten for ten, _ in DIEU_KIEN_SAN] + [_TU_GO])
        san = [d for _, d in DIEU_KIEN_SAN]
        self.chon_dk.setCurrentIndex(san.index(dk) if dk in san else len(san))
        self.o_dk = QLineEdit(dk)
        self._dk_dem = dk.strip()  # điều kiện của lần đếm gần nhất (thẻ kanji kèm theo cũng phải thoả)
        self.o_dk.setPlaceholderText("Cú pháp tìm kiếm của Anki (để trống = mọi thẻ của tag)")
        qconnect(self.chon_dk.activated, self._doi_dieu_kien)
        qconnect(self.o_dk.textEdited, self._go_dieu_kien)
        qconnect(self.o_dk.returnPressed, self.dem)

        self.chon_thu_tu = QComboBox()
        self.chon_thu_tu.addItems([ten for ten, _ in THU_TU])
        khoa = [k for _, k in THU_TU]
        thu_tu = c.get(self._k("thu_tu"), "due")
        self.chon_thu_tu.setCurrentIndex(khoa.index(thu_tu) if thu_tu in khoa else 0)
        qconnect(self.chon_thu_tu.activated, lambda _i: self.dem())
        # tag ưu tiên do người dùng gõ (UU_TIEN; <TIEN_TO>_uu_tien_tag): thẻ của note mang tag lên trước, tag đứng trước
        # ưu tiên hơn; trống: không ưu tiên. Config cũ tắt ô "… lên trước" (<TIEN_TO>_uu_tien = false): trống.
        tags = c.get(self._k("uu_tien_tag"), UU_TIEN_TAG) or []
        tags = [] if c.get(self._k("uu_tien")) is False else tach_tag(" ".join(str(t) for t in tags))
        self._uu_tien_cu = tags
        self.nhan_uu_tien = QLabel("Ưu tiên tag:")
        self.o_uu_tien = QLineEdit(" ".join(tags))
        self.o_uu_tien.setPlaceholderText("vd 聴解 Video (trống: không ưu tiên)")
        self.o_uu_tien.setMinimumWidth(200)
        self.o_uu_tien.setToolTip(
            "Gõ các tag, cách nhau bởi dấu cách hoặc dấu phẩy (cả tag con: 聴解 gồm 聴解::…). Thẻ của câu mang tag đứng "
            "trước được chọn trước, rồi tới tag sau (trong mỗi phần theo ô Chọn thẻ nào trước), chưa đủ số thẻ mới lấy "
            "câu khác. Để trống: không ưu tiên. Enter / rời ô: đếm lại."
        )
        self.bao_uu_tien = QLabel()  # tag gõ vào mà bộ sưu tập không có
        self.bao_uu_tien.setStyleSheet("color: red")
        qconnect(self.o_uu_tien.editingFinished, self._doi_uu_tien)
        if not self.UU_TIEN:
            for w in (self.nhan_uu_tien, self.o_uu_tien, self.bao_uu_tien):
                w.hide()  # chưa có cha: setVisible(True) sẽ mở thành cửa sổ riêng
        else:
            self._bao_uu_tien(tags)

        # "Từ thẻ [loại ▾] → kèm thẻ tương ứng: ☑ …", như tab Tìm tương ứng
        self.chon_goc = ChonGoc(self.loai, c.get(self._k("goc")), c.get(self._k("kem")))
        qconnect(self.chon_goc.doi_goc, self._doi_goc)
        qconnect(self.chon_goc.doi_kem, self._doi_kem)
        self._khoa_thu_tu()

        # tách thẻ đã chọn thành nhiều bộ thẻ lọc theo loại, kèm thẻ kanji (một bộ riêng); nằm ngay sau nút tạo
        self.chon_tach = ChonTach(self.loai, c.get(self._k("tach")), self.kanji, nhom_cau=self.nhom_cau, kj_theo_dk=True)
        qconnect(self.chon_tach.activated, self._doi_tach)
        # điền Expression / Note_ của thẻ kanji theo từ khi tạo bộ; cạnh ô tách. ★: nhóm liên quan của thẻ kanji và
        # cách chọn từ gợi ý ◇; tab không kèm thẻ kanji (tab Câu): chỉ cách chọn, không theo ô ✎ KJ
        self.lien_quan = LienQuan(c, self.luu_cau_hinh, self.tien_to_goi_y(), co_so=self.CO_KANJI)
        self.chon_dien = ChonDienKJ(c.get(self._k("dien_kj")), self.lien_quan if self.CO_KANJI else None)
        self.chon_dien.cap_nhat(bool(self.chon_tach.kanji()))
        qconnect(self.chon_dien.activated, self._doi_dien)
        if not self.CO_KANJI:
            self.chon_dien.hide()  # chưa có cha: setVisible(True) sẽ mở thành cửa sổ riêng
            if not self.GOI_Y_RIENG:
                self.lien_quan.hide()

        hang_dk = QHBoxLayout()
        hang_dk.addWidget(QLabel("Điều kiện:"))
        hang_dk.addWidget(self.chon_dk)
        hang_dk.addWidget(self.o_dk, 1)
        hang_dk.addWidget(_nut("Đếm lại", self.dem))

        hang_thu_tu = QHBoxLayout()
        hang_thu_tu.addWidget(self.chon_goc)
        hang_thu_tu.addSpacing(20)
        hang_thu_tu.addWidget(QLabel("Chọn thẻ nào trước:"))
        hang_thu_tu.addWidget(self.chon_thu_tu)
        hang_thu_tu.addSpacing(12)
        hang_thu_tu.addWidget(self.nhan_uu_tien)
        hang_thu_tu.addWidget(self.o_uu_tien)
        hang_thu_tu.addWidget(self.bao_uu_tien)
        hang_thu_tu.addStretch()

        self.bang_thuong = BangChon(
            c.get(self._k("so_luong"), {}), self.dong, self.loai, self._tim_thuong, self._xep, self.luu, self.VIEC,
            lay_het=c.get(self._k("lay_het")), khoa_cot=f"chon_{self.TIEN_TO}_gop", tach=self.chon_tach.tach,
            kanji=self._kanji, dien_kj=self.chon_dien.kieu, nhom_cau=self.nhom_cau, kem=self.ghep,
            loai_kem=self.chon_goc.kem, dk_kanji=lambda: self._dk_dem, kanji_chung=None if self.CO_KANJI else c,
        )
        self.bang_thuong.hang_nut.insertWidget(1, self.chon_tach)
        self.bang_thuong.hang_nut.insertWidget(2, self.chon_dien)
        self.bang_thuong.hang_nut.insertWidget(3, self.lien_quan)
        # từ gợi ý trên thẻ (từ đơn; tab Câu: thẻ câu của bộ tab Câu, số riêng)
        self.nut_so = NutSo(c, self.luu_cau_hinh, self.tien_to_goi_y())
        if not self.CO_KANJI and not self.GOI_Y_RIENG:
            self.nut_so.hide()  # chưa có cha: setVisible(True) sẽ mở thành cửa sổ riêng
        self.bang_thuong.hang_nut.insertWidget(4, self.nut_so)
        if self.NGU_CANH:  # số câu ngữ cảnh của thẻ câu nghe: Build ghi vào mẫu thẻ (ngu_canh.ap_so)
            khoa = self._k("ngc_so")
            self.nut_ngc = NutNguCanh(c, self.luu_cau_hinh, khoa)
            self.bang_thuong.hang_nut.insertWidget(5, self.nut_ngc)
            self.bang_thuong.truoc_tao = lambda: ap_so(c, khoa, self.window())
        self.bang_thuong.dat_loai(self.chon_goc.hien())
        # bộ JP_KJ từ danh sách dán vào: ✎ KJ theo ô của tab (kể cả khi ô đó tắt vì ô tách không kèm thẻ kanji)
        self.dan = DanKanji(c, self.kanji, lambda: self.chon_dien.currentData() if self.chon_dien.co_tach else "khong",
                            self.nhom_cau, dieu_kien=lambda: self._dk_dem) if self.CO_DAN else None
        for ham in (self.bang_thuong._cap_nhat_tong, *([self.dan.cap_nhat] if self.dan else [])):
            self.lien_quan.khi_doi(ham)

        bo_cuc = QVBoxLayout(self)
        bo_cuc.addLayout(hang_dk)
        bo_cuc.addLayout(hang_thu_tu)
        bo_cuc.addWidget(self.bang_thuong, 1)
        if self.dan:
            bo_cuc.addWidget(self.dan)

    def _doi_dieu_kien(self, i):
        if i < len(DIEU_KIEN_SAN):
            self.o_dk.setText(DIEU_KIEN_SAN[i][1])
            self.dem()
        else:
            self.o_dk.setFocus()

    def _khoa_thu_tu(self):
        """Ô "Chọn thẻ nào trước" chỉ dùng khi chọn một loại: Mọi loại luôn bốc ngẫu nhiên (_xep)."""
        moi = self.chon_goc.goc() == MOI_LOAI
        self.chon_thu_tu.setEnabled(not moi)
        self.chon_thu_tu.setToolTip("Mọi loại: bốc ngẫu nhiên trong thẻ của mọi loại" if moi else "")

    def _doi_goc(self):
        self._khoa_thu_tu()
        self.bang_thuong.dat_loai(self.chon_goc.hien())
        self.bang_thuong.dat(self.bang_thuong.cids)  # xếp lại thứ tự chọn (Mọi loại: ngẫu nhiên), không tìm lại
        self.luu()

    def _doi_kem(self):
        self.bang_thuong._cap_nhat_tong()
        self.luu()

    def _doi_tach(self, _i):
        self.chon_dien.cap_nhat(bool(self.chon_tach.kanji()))
        self.bang_thuong._cap_nhat_tong()
        self.luu()

    def _doi_dien(self, _i):
        self.bang_thuong._cap_nhat_tong()
        if self.dan:
            self.dan.cap_nhat()
        self.luu()

    def _kanji(self):
        """Các loại thẻ kanji đang kèm (theo lựa chọn của ô tách)."""
        kem_ = self.chon_tach.kanji()
        return [k for k in self.kanji if k.co() and k.kj in kem_]

    def _go_dieu_kien(self, chu):
        san = [d for _, d in DIEU_KIEN_SAN]
        self.chon_dk.setCurrentIndex(san.index(chu) if chu in san else len(san))

    # ---------- xử lý ----------

    def _tim_thuong(self, tim_dong, loai):
        dk = self.o_dk.text().strip()
        return (
            f"{self.nhom.dieu_kien(tim_dong, loai)} {loc_loai(loai, self.c)} {self._loc()} -is:suspended -is:buried"
            + (f" ({dk})" if dk else "")
        )

    def _xep(self, cids):
        """Thứ tự chọn: một loại theo ô "Chọn thẻ nào trước", Mọi loại bốc ngẫu nhiên; thẻ mang tag ưu tiên trước."""
        thu_tu = "ngau_nhien" if self.chon_goc.goc() == MOI_LOAI else THU_TU[self.chon_thu_tu.currentIndex()][1]
        return uu_tien(xep_the(cids, thu_tu), self.tag_uu_tien())

    def tag_uu_tien(self):
        """Các tag ưu tiên đang gõ trong ô (tab không có ô: không có)."""
        return tach_tag(self.o_uu_tien.text()) if self.UU_TIEN else []

    def _bao_uu_tien(self, tags):
        thieu = tag_khong_co(tags) if mw.col is not None and tags else []
        self.bao_uu_tien.setText("không có tag: " + ", ".join(thieu) if thieu else "")

    def _doi_uu_tien(self):
        tags = self.tag_uu_tien()
        if self.o_uu_tien.text() != " ".join(tags):
            self.o_uu_tien.setText(" ".join(tags))  # bỏ dấu phẩy / tag trùng
        if tags == self._uu_tien_cu:
            return
        self._uu_tien_cu = tags
        self._bao_uu_tien(tags)
        self.luu()
        self.dem()

    def luu_cot(self):
        self.bang_thuong.luu_cot()

    def dem(self):
        if mw.col is None:
            return
        self.nhom.lam_moi()
        for k in self.kanji:
            k.lam_moi()
        self._dk_dem = self.o_dk.text().strip()  # thẻ kanji kèm theo cũng phải thoả điều kiện lúc đếm, như thẻ từ
        if self.dan:
            self.dan.lam_moi()
            self.dan.cap_nhat()
        if self.bang_thuong.dem():
            self.luu()

    def luu(self):
        k = self._k
        self.c[k("dieu_kien")] = self.o_dk.text().strip()
        self.c[k("thu_tu")] = THU_TU[self.chon_thu_tu.currentIndex()][1]
        if self.UU_TIEN:
            self.c[k("uu_tien_tag")] = self.tag_uu_tien()
            self.c.pop(k("uu_tien"), None)  # ô tích cũ: trống = không ưu tiên
        self.c[k("goc")] = self.chon_goc.goc()
        self.c[k("kem")] = self.chon_goc.kem()
        self.c[k("so_luong")] = self.bang_thuong.so_luong()
        self.c[k("lay_het")] = self.bang_thuong.lay_het_luu()
        self.c[k("tach")] = self.chon_tach.luu()
        self.c[k("dien_kj")] = self.chon_dien.luu()
        self.luu_cau_hinh(self.c)
