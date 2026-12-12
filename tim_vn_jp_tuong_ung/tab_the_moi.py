"""Tab "Tạo thẻ mới": chọn số thẻ lấy theo nhóm (tag N2..N5, hoặc thẻ không tag cấp độ trong deck
N2-N3 / N4-N5; xem config moi_dong), lấy chung trong các loại đang tích (JP_VN / VN_JP / JP_LS) theo
thứ tự đã chọn (vd ngẫu nhiên), rồi gom vào MỘT bộ thẻ lọc mới, hoặc tách theo loại thành nhiều bộ
(vd JP_VN | VN_JP + JP_LS: thẻ đã chọn chia theo loại, mỗi phần một bộ; config moi_tach). Ô tách có cả lựa chọn
kèm thẻ kanji, vd JP_VN | VN_JP + JP_LS | JP_KJ: thẻ JP_KJ của mọi chữ kanji trong các thẻ đã chọn thành một bộ
riêng (kanji.KanjiKem). Chia nhóm câu (nhom_cau): thẻ từ chia trước theo nhóm (đơn / ghép, mỗi nhóm một deck chứa),
trong mỗi nhóm mới tách theo ô tách; thẻ kanji không chia nhóm.
Thẻ suspend/bury không tính. Thẻ JP_LS nằm chung một deck: nhóm của nó xét cả theo thẻ JP_VN tương ứng
(NhomTheoCap).

Thẻ đang bị bộ thẻ lọc khác giữ được đưa về deck gốc trước (mo_tao_bo_loc), nên không sót."""

import html
import random
from collections import Counter

import aqt
from anki.errors import SearchError
from anki.utils import ids2str
from aqt import colors, gui_hooks, mw
from aqt.qt import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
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
    Qt,
    pyqtSignal,
    qconnect,
)
from aqt.theme import theme_manager
from aqt.utils import showWarning, tooltip

from .core import tim_ghi_chu_doi
from .hop_thoai_chung import (
    cac_loai,
    cot_keo_duoc,
    loai_da_luu,
    luu_cot,
    tao_nhieu_bo_loc,
    ten_bo_loc,
    ten_cap,
    ten_loai,
)
from .kanji import DIEN_KJ, cac_kanji, goi_y, ham_dien, ke_hoach, kem, kieu_dien, so_hoc_nhieu, theo_tu, tom_tat
from .kanji import xem_truoc
from .nhom_cau import TEN_NGAN, NhomCau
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


def loc_loai(loai):
    """Điều kiện tag của một loại (tag), hoặc một trong các loại (list tag)."""
    cac = _ds_loai(loai)
    return f'"tag:{cac[0]}"' if len(cac) == 1 else "(" + " or ".join(f'"tag:{l}"' for l in cac) + ")"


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


class ChonLoai(QWidget):
    """Hàng ô tích chọn các loại hiện trong bảng; luôn chọn ít nhất một loại. Phát doi khi đổi."""

    doi = pyqtSignal()

    def __init__(self, cac, da_luu):
        super().__init__()
        self.cac = cac
        dang_chon = loai_da_luu(da_luu, cac)
        hang = QHBoxLayout(self)
        hang.setContentsMargins(0, 0, 0, 0)
        self.o = {}
        for l in cac:
            o = QCheckBox(l)
            o.setChecked(l in dang_chon)
            qconnect(o.toggled, lambda bat, l=l: self._doi(l, bat))
            hang.addWidget(o)
            self.o[l] = o

    def _doi(self, l, bat):
        if not bat and not self.chon():  # bỏ nốt loại cuối cùng: không cho, tích lại
            self.o[l].blockSignals(True)
            self.o[l].setChecked(True)
            self.o[l].blockSignals(False)
            return
        self.doi.emit()

    def chon(self):
        return [l for l in self.cac if self.o[l].isChecked()]

    def luu(self):
        """Giá trị lưu config: [] = mọi loại (sau này thêm loại mới cũng hiện), hoặc list loại đang chọn."""
        chon = self.chon()
        return [] if len(chon) == len(self.cac) else chon


class ChonTach(QComboBox):
    """Ô chọn cách tạo bộ thẻ lọc (cach_tach), đặt cạnh nút tạo: gộp mọi thẻ từ vào một bộ hay tách theo loại thành
    nhiều bộ (mỗi phần ngăn bởi | là một bộ), có kèm thẻ kanji không (JP_KJ: luôn một bộ riêng).
    loai: các loại từ; da_luu: giá trị config (moi_tach / diem_tach / tim_tach); kanji: [kanji.KanjiKem];
    nguon: thẻ kanji lấy chữ từ đâu (để chú thích); nhom_cau: nhom_cau.NhomCau (chú thích chia nhóm câu), None = không."""

    def __init__(self, loai, da_luu, kanji=(), nguon="các thẻ đã chọn", nhom_cau=None):
        super().__init__()
        tags_kanji = [k.kj for k in kanji if k.co()]
        self.tags_kanji = set(tags_kanji)
        self.cac = cach_tach(loai, tags_kanji)
        moi_cach = 2 ** len(tags_kanji)  # số lựa chọn của mỗi cách chia loại từ; giữa hai cách chia có vạch ngăn
        nguon_chu = f"{nguon} (trường {kanji[0].truong_tu or 'sắp xếp'}, mọi loại)" if tags_kanji else nguon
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
                f"{nguon_chu}; lấy mọi thẻ kanji, mới hay đã học, trừ thẻ suspend/bury."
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


class SoHocNhieu(QSpinBox):
    """Ô "★ học nhiều" cạnh ô ✎ KJ (config kj_hoc_nhieu): Note_ thẻ kanji thêm nhóm "Đã học nhiều" = n từ có chữ đó
    học nhiều lần nhất từ trước tới giờ (kanji._hoc_nhieu); 0 = tắt. Một số chung cho 3 tab: đổi ở một tab thì ô của
    các tab khác trong cùng cửa sổ theo, rồi lưu config (luu: hàm lưu config của cửa sổ). khi_doi(hàm): gọi sau mỗi
    lần đổi (tab làm mới dòng tổng)."""

    def __init__(self, c, luu):
        super().__init__()
        self.c, self._luu, self._doi = c, luu, []
        self.setRange(0, 50)
        self.setPrefix("★ học nhiều: ")
        self.setSuffix(" từ")
        self.setSpecialValueText("★ học nhiều: tắt")
        self.setValue(so_hoc_nhieu(c))
        self.setToolTip(
            "Note_ của thẻ kanji thêm nhóm \"Đã học nhiều\": các từ có chữ đó bạn đã học nhiều lần nhất từ trước tới "
            "giờ (cả bộ sưu tập), ngoài các từ của bộ thẻ lọc (nhóm \"Đang ôn\").\n"
            "Số lần học = mọi lần bấm trả lời, cộng các thẻ JP_VN / VN_JP / JP_LS của cùng một từ. Không lấy từ mới "
            "hoàn toàn (chưa học lần nào), từ mọi thẻ đều suspend. Câu dài chỉ lấy vế có chữ.\n"
            "Số = tối đa mỗi chữ kanji; 0 = tắt. Chung cho cả 3 tab."
        )
        qconnect(self.valueChanged, self._doi_so)

    def khi_doi(self, ham):
        self._doi.append(ham)

    def _doi_so(self, so):
        self.c["kj_hoc_nhieu"] = so
        for o in self.window().findChildren(SoHocNhieu):
            if o is not self and o.value() != so:
                o.blockSignals(True)
                o.setValue(so)
                o.blockSignals(False)
                for ham in o._doi:
                    ham()
        for ham in self._doi:
            ham()
        self._luu(self.c)


class ChonDienKJ(QComboBox):
    """Ô "✎ KJ" cạnh ô tách (kanji.DIEN_KJ): khi bộ thẻ lọc có thẻ kanji đã tạo (bấm Build), điền Expression / Note_
    của thẻ kanji theo các từ đã chọn (kanji.ham_dien). da_luu: giá trị config (moi_dien_kj / tim_dien_kj /
    diem_dien_kj). Tắt khi ô tách không kèm thẻ kanji, hoặc add-on Thẻ kanji (dữ liệu âm KANJIDIC2) không bật.
    hoc_nhieu: ô SoHocNhieu đặt ngay sau ô này (tab tự thêm vào hàng nút); chỉ bật khi ô này bật và có ghi Note_."""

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
            goi_y = ("Cần add-on Thẻ kanji (them_the_kanji) đang bật: nó có dữ liệu âm KANJIDIC2 để tách âm từng chữ "
                     "(独学[どくがく] → 独[どく] 学[がく]).")
        elif not co_kanji:
            goi_y = "Ô tách đang không kèm thẻ kanji (chọn lựa chọn có JP_KJ) nên không điền."
        else:
            goi_y = DIEN_KJ[max(0, self.currentIndex())][2]
        self.setToolTip(goi_y)


class NhomTheoCap:
    """Thẻ JP_LS nằm chung một deck, không chia deck theo cấp như JP_VN / VN_JP, nên dòng lọc theo deck
    (vd "N4-N5 khác") không thấy chúng. Thẻ JP_LS thuộc một dòng khi chính nó khớp câu tìm của dòng, hoặc
    ghi chú JP_VN tương ứng của nó khớp (ghép theo truong_ghep, như tab Tìm tương ứng)."""

    def __init__(self, c):
        self.muon, self.nguon = c.get("tag_jp_ls") or "", c.get("tag_jp_vn") or ""
        self.truong = c["truong_ghep"]
        self.lam_moi()

    def lam_moi(self):
        """Gọi trước mỗi lần đếm: ghép lại từ đầu."""
        self._cap = None  # {nid JP_VN: [nid JP_LS tương ứng]}
        self._dong = {}  # câu tìm của dòng -> điều kiện dòng khi có JP_LS

    def dieu_kien(self, tim_dong, loai):
        """Điều kiện dòng cho thẻ thuộc `loai` (một tag hoặc list tag)."""
        if not (self.muon and self.nguon and self.muon != self.nguon) or self.muon not in _ds_loai(loai):
            return f"({tim_dong})"
        if tim_dong not in self._dong:
            self._dong[tim_dong] = self._tinh(tim_dong)
        return self._dong[tim_dong]

    def _tinh(self, tim_dong):
        try:
            nguon = mw.col.find_notes(f'({tim_dong}) "tag:{self.nguon}"')
        except SearchError:
            return f"({tim_dong})"  # câu tìm của dòng lỗi: để lần tìm chính báo lỗi
        if self._cap is None:
            self._cap = tim_ghi_chu_doi(mw.col, self.nguon, self.muon, "", self.truong).cap
        nids = sorted({m for n in nguon for m in self._cap.get(n, ())})
        return f"(({tim_dong}) or nid:{','.join(map(str, nids))})" if nids else f"({tim_dong})"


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


class BangChon(QWidget):
    """Bảng nhóm × loại. Mỗi nhóm một ô số "Lấy" (và ô tích lấy hết) dùng chung cho mọi loại đang hiện:
    thẻ của nhóm được chọn trong chung các loại đó theo thứ tự xep (vd ngẫu nhiên), nên số thẻ mỗi loại
    tuỳ lần chọn (dòng tổng ghi rõ). Các cột loại chỉ ghi số thẻ có sẵn, cột Tổng = cộng các loại đang
    hiện. Thẻ đã thuộc nhóm trên thì nhóm dưới không lấy lại; tất cả gom vào một bộ thẻ lọc, hoặc chia
    theo loại thành nhiều bộ (tach).

    so_luong: {nhóm: số thẻ lấy}; dong: [(nhóm, câu tìm)]; loai: mọi loại theo thứ tự config;
    tim(câu tìm của dòng, loại hoặc list loại) -> câu tìm của ô; xep(cids) -> cids theo thứ tự chọn;
    luu() lưu config; ten_bo: tác vụ ở đầu tên bộ lọc (chuỗi hoặc hàm trả chuỗi); lay_het: [nhóm] đang
    tích lấy hết (mọi thẻ của nhóm, bỏ qua số); khoa_cot: khoá lưu độ rộng cột; mo_theo_cid: nháy đúp mở
    đúng các thẻ đã đếm (khi số đếm đã qua lọc mà câu tìm không có, vd lọc theo điểm) thay vì câu tìm;
    tach() -> [[loại]] hoặc None: tách thẻ đã chọn thành nhiều bộ thẻ lọc theo loại (cach_tach), None = một bộ;
    kanji() -> [kanji.KanjiKem] các loại thẻ kanji đang kèm: thẻ kanji của các chữ kanji trong thẻ đã chọn, mỗi
    loại một bộ riêng; dien_kj() -> khoá ô ✎ KJ (kanji.DIEN_KJ): điền thẻ kanji theo từ khi bộ thẻ kanji đã tạo,
    dòng tổng ghi trước số note sẽ đổi; nhom_cau: nhom_cau.NhomCau: mỗi bộ thẻ từ chia tiếp theo nhóm câu (đơn / ghép),
    mỗi nhóm trong deck chứa của nó; None = không chia.
    Config cũ lưu theo từng ô nhóm × loại: số = cộng các ô của nhóm, lấy hết khi nhóm tích đủ mọi loại."""

    def __init__(self, so_luong, dong, loai, tim, xep, luu, ten_bo, lay_het=None,
                 khoa_cot="chon_moi_gop", mo_theo_cid=False, tach=None, kanji=None, dien_kj=None, nhom_cau=None):
        super().__init__()
        self.dien_kj = dien_kj
        self.nhom_cau = nhom_cau
        self.nc_cua = {}  # cid -> nhóm câu (nhom_cau.DON / GHEP) của thẻ có sẵn
        self.luu = luu
        self.tags = [khoa for khoa, _ in dong]  # khoá dòng (vd N2), cũng là khoá config
        self.tim_dong = dict(dong)  # khoá -> câu tìm của dòng
        self.loai = loai
        self.hien = list(loai)  # loại đang hiện; chỉ lấy thẻ của các loại này
        self.tim, self.xep, self.ten_bo, self.tach, self.kanji = tim, xep, ten_bo, tach, kanji
        self.khoa_cot, self.mo_theo_cid = khoa_cot, mo_theo_cid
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
            'Số thẻ lấy của nhóm, chọn chung trong mọi loại đang tích theo ô "Chọn thẻ nào trước"'
        )
        tieu_de(_COT_HET).setToolTip("Lấy hết mọi nhóm (bỏ qua số)")
        for j, l in enumerate(loai):
            tieu_de(_cot_co(j)).setToolTip(f"Số thẻ {l} có trong nhóm")
        tieu_de(self.cot_tong).setToolTip("Số thẻ có trong nhóm, cộng các loại đang tích")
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

    def _kanji(self, chon):
        """Thẻ kanji kèm thẻ đã chọn ([(nhóm, [cid])], như _chon): kanji.kem của các loại kanji đang kèm, vd
        [(JP_KJ, các chữ kanji trong mọi thẻ đã chọn, [cid thẻ JP_KJ], các chữ chưa có thẻ)]."""
        cac = self.kanji() if self.kanji else []
        return kem(cac, [cid for _, ds in chon for cid in ds]) if cac else []

    def _cac_k(self):
        """Các loại thẻ kanji đang kèm (KanjiKem có tag thẻ kanji)."""
        return [k for k in (self.kanji() if self.kanji else []) if k.co()]

    def _bo(self, chon, loai_cua, kj=()):
        """Chia thẻ đã chọn ([(nhóm, [cid])], như _chon) thành các bộ thẻ lọc theo nhóm câu (nhom_cau: đơn trước, rồi
        ghép; tắt = một nhóm None) rồi theo cách tách (tach): mỗi bộ (nhóm câu, [(nhóm, [cid])] chỉ gồm thẻ thuộc nhóm
        câu và các loại của bộ, [(KanjiKem, [cid thẻ kanji])]); bỏ nhóm, bỏ bộ không có thẻ. Không tách: mỗi nhóm câu
        một bộ gồm mọi thẻ từ. Thẻ kanji (kj, như _kanji): mỗi loại kanji một bộ riêng, sau các bộ thẻ từ (nhóm câu
        None, phần nhóm rỗng)."""
        bo = []
        for nc in self.nhom_cau.cac_nhom() if self.nhom_cau is not None else [None]:
            for cac in (self.tach() if self.tach else None) or [self.loai]:
                phan = [
                    (tag, [cid for cid in ds if loai_cua.get(cid) in cac and self.nc_cua.get(cid) == nc])
                    for tag, ds in chon
                ]
                phan = [(tag, ds) for tag, ds in phan if ds]
                if phan:
                    bo.append((nc, phan, []))
        return bo + [(None, [], [(k, t)]) for k, _, t, _ in kj if t]

    def _chu_bo(self, bo, loai_cua):
        """Số thẻ từng bộ (_bo), gom theo nhóm câu: "đơn: <b>JP 50</b>, <b>VN+LS 80</b> · ghép: <b>JP 20</b> ·
        <b>KJ 75</b>" (bộ thẻ kanji: phần nhóm rỗng)."""
        gom = []  # [(nhóm câu, [chữ từng bộ])], các bộ liền nhau cùng nhóm câu
        for nc, p, kj_bo in bo:
            chu = (f"{self._ten_loai_bo(p, loai_cua)} {sum(len(ds) for _, ds in p)}" if p
                   else " + ".join(f"{k.ngan} {len(t)}" for k, t in kj_bo))
            if gom and gom[-1][0] == nc:
                gom[-1][1].append(chu)
            else:
                gom.append((nc, [chu]))
        return " · ".join(
            (f"{TEN_NGAN[nc]}: " if nc else "") + ", ".join(f"<b>{html.escape(c)}</b>" for c in ds) for nc, ds in gom
        )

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
        loai_cua = self._loai_cua()
        chon = self._chon()
        tong = sum(len(ds) for _, ds in chon)
        kj = self._kanji(chon)
        bo = self._bo(chon, loai_cua, kj)
        kieu = self.dien_kj() if self.dien_kj else "khong"
        xem, dong_xem = "", []
        if kieu != "khong":  # xem trước điền thẻ kanji theo từ: số note sẽ đổi, các chữ
            cids_tu = [cid for _, ds in chon for cid in ds]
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
        if len(bo) > 1 or any(nc for nc, _, _ in bo):
            # số thẻ từng bộ, vd "vào 5 bộ: đơn: JP 50, VN+LS 80 · ghép: JP 20, VN+LS 30 · KJ 75"
            chia = f" vào {len(bo)} bộ: " + self._chu_bo(bo, loai_cua)
        self.tong.setText(
            f"Sẽ lấy <b>{tong} thẻ</b>{tom_tat(kj)}{xem}{chia} — {'; '.join(phan) or 'chưa chọn số lượng'}"
        )
        self.tong.setToolTip("\n".join(x for x in [goi_y(kj), *dong_xem] if x))
        self.nut_tao.setText(f"Tạo {len(bo)} bộ thẻ lọc…" if len(bo) > 1 else "Tạo bộ thẻ lọc…")
        self.nut_tao.setEnabled(tong > 0)

    def _tao(self):
        chon = [(tag, ds) for tag, ds in self._chon() if ds]
        if not chon:
            return
        self.luu()
        loai_cua = self._loai_cua()
        kj = self._kanji(chon)
        # mỗi bộ một tên: tác vụ + loại có thẻ trong bộ (JP / VN+LS / JP+VN+LS; bộ thẻ kanji: KJ)
        # + cấp các nhóm có thẻ trong bộ (bộ kanji: mọi nhóm đã chọn) (+ "hết" khi các nhóm đó đều tích lấy hết) + giờ,
        # vd "Mới JP+VN+LS N2-3 08:30", "Mới JP N2-5 hết 08:31"; JP_VN | VN_JP + JP_LS | JP_KJ: "Mới JP N2-5 08:30",
        # "Mới VN+LS N2-5 08:30" và "Mới KJ N2-5 08:30"; bộ thẻ từ nằm trong deck chứa nhóm câu của nó, vd
        # "1 Từ, câu đơn::Mới JP N2-5 08:30"
        kieu = self.dien_kj() if self.dien_kj else "khong"
        cids_tu = [cid for _, ds in chon for cid in ds]  # âm / Note_ của thẻ kanji: mọi thẻ từ đã chọn
        cac_bo = []
        for nc, phan, kj_bo in self._bo(chon, loai_cua, kj):
            nhom = phan or chon  # bộ thẻ kanji: theo mọi nhóm có thẻ từ đã chọn
            ten = ten_bo_loc(
                self._ten_bo(),
                self._ten_loai_bo(phan, loai_cua) if phan else "+".join(k.ngan for k, _ in kj_bo),
                ten_cap([tag for tag, _ in nhom]),
                "hết" if all(self.o_het[tag].isChecked() for tag, _ in nhom) else "",
            )
            if nc:
                ten = self.nhom_cau.trong_nhom(nc, ten)
            cids = [cid for _, ds in phan for cid in ds] + [c for _, t in kj_bo for c in t]
            # bộ thẻ kanji: điền mọi thẻ kanji trong bộ theo mọi thẻ từ đã chọn (ke_hoach chỉ lấy note kanji)
            dien = ham_dien(self._cac_k(), cids_tu, cids, kieu, self.window()) if kj_bo else None
            cac_bo.append((f"cid:{','.join(map(str, cids))}", ten, dien))
        tao_nhieu_bo_loc(cac_bo, parent=self.window())

    def _ten_bo(self):
        return self.ten_bo() if callable(self.ten_bo) else self.ten_bo

    def _xoa_bo_loc(self):
        # đầu tên bộ lọc của tab (Mới / Điểm): các bộ của tab này được tích sẵn
        mo_xoa_bo_loc(self.window(), self._ten_bo().split(" ", 1)[0])

    def _xem(self):
        """Mở trong Browser mọi thẻ sẽ vào bộ thẻ lọc, kể cả thẻ kanji kèm theo."""
        chon = self._chon()
        cids = [cid for _, ds in chon for cid in ds]
        cids += [c for _, _, t, _ in self._kanji(chon) for c in t]
        if cids:
            _browser(f"cid:{','.join(map(str, cids))}")

    def _mo_o(self, hang, cot):
        tag = self.tags[hang]
        j = cot - _cot_co(0)
        if 0 <= j < len(self.loai):  # cột một loại
            l = self.loai[j]
        else:  # cột Nhóm, Tổng: mọi loại đang hiện
            l = self.hien[0] if len(self.hien) == 1 else list(self.hien)
        if not (self.mo_theo_cid and self.cids):
            _browser(self.tim(self.tim_dong[tag], l))
            return
        cids = list(dict.fromkeys(cid for x in _ds_loai(l) for cid in self.cids.get((tag, x), [])))
        if cids:
            _browser(f"cid:{','.join(map(str, cids))}")
        else:
            tooltip("Không có thẻ nào.", parent=self)


class TabTheMoi(QWidget):
    def __init__(self, cau_hinh, luu_cau_hinh, parent=None):
        super().__init__(parent)
        self.c = cau_hinh
        self.luu_cau_hinh = luu_cau_hinh
        self.loai = cac_loai(cau_hinh)
        self.dong = [(khoa, tim) for khoa, tim in cau_hinh["moi_dong"]]
        self.nhom = NhomTheoCap(cau_hinh)
        self.kanji = cac_kanji(cau_hinh)
        self.nhom_cau = NhomCau(cau_hinh)
        self._dung_giao_dien()

    # ---------- giao diện ----------

    def _dung_giao_dien(self):
        c = self.c
        dk = c["moi_dieu_kien"]
        self.chon_dk = QComboBox()
        self.chon_dk.addItems([ten for ten, _ in DIEU_KIEN_SAN] + [_TU_GO])
        san = [d for _, d in DIEU_KIEN_SAN]
        self.chon_dk.setCurrentIndex(san.index(dk) if dk in san else len(san))
        self.o_dk = QLineEdit(dk)
        self.o_dk.setPlaceholderText("Cú pháp tìm kiếm của Anki (để trống = mọi thẻ của tag)")
        qconnect(self.chon_dk.activated, self._doi_dieu_kien)
        qconnect(self.o_dk.textEdited, self._go_dieu_kien)
        qconnect(self.o_dk.returnPressed, self.dem)

        self.chon_thu_tu = QComboBox()
        self.chon_thu_tu.addItems([ten for ten, _ in THU_TU])
        khoa = [k for _, k in THU_TU]
        self.chon_thu_tu.setCurrentIndex(khoa.index(c["moi_thu_tu"]) if c["moi_thu_tu"] in khoa else 0)
        qconnect(self.chon_thu_tu.activated, lambda _i: self.dem())

        self.chon_loai = ChonLoai(self.loai, c.get("moi_loai"))
        qconnect(self.chon_loai.doi, self._doi_loai)

        # tách thẻ đã chọn thành nhiều bộ thẻ lọc theo loại, kèm thẻ kanji (một bộ riêng); nằm ngay sau nút tạo
        self.chon_tach = ChonTach(self.loai, c.get("moi_tach"), self.kanji, nhom_cau=self.nhom_cau)
        qconnect(self.chon_tach.activated, self._doi_tach)
        # điền Expression / Note_ của thẻ kanji theo từ khi tạo bộ; cạnh ô tách
        self.chon_dien = ChonDienKJ(c.get("moi_dien_kj"), SoHocNhieu(c, self.luu_cau_hinh))
        self.chon_dien.cap_nhat(bool(self.chon_tach.kanji()))
        qconnect(self.chon_dien.activated, self._doi_dien)

        hang_dk = QHBoxLayout()
        hang_dk.addWidget(QLabel("Điều kiện:"))
        hang_dk.addWidget(self.chon_dk)
        hang_dk.addWidget(self.o_dk, 1)
        hang_dk.addWidget(_nut("Đếm lại", self.dem))

        hang_thu_tu = QHBoxLayout()
        hang_thu_tu.addWidget(QLabel("Loại:"))
        hang_thu_tu.addWidget(self.chon_loai)
        hang_thu_tu.addSpacing(20)
        hang_thu_tu.addWidget(QLabel("Chọn thẻ nào trước:"))
        hang_thu_tu.addWidget(self.chon_thu_tu)
        hang_thu_tu.addStretch()

        self.bang_thuong = BangChon(
            c["moi_so_luong"], self.dong, self.loai, self._tim_thuong, self._xep, self.luu, "Mới",
            lay_het=c.get("moi_lay_het"), tach=self.chon_tach.tach, kanji=self._kanji, dien_kj=self.chon_dien.kieu,
            nhom_cau=self.nhom_cau,
        )
        self.bang_thuong.hang_nut.insertWidget(1, self.chon_tach)
        self.bang_thuong.hang_nut.insertWidget(2, self.chon_dien)
        self.bang_thuong.hang_nut.insertWidget(3, self.chon_dien.hoc_nhieu)
        self.chon_dien.hoc_nhieu.khi_doi(self.bang_thuong._cap_nhat_tong)
        self.bang_thuong.dat_loai(self._loai_hien())

        bo_cuc = QVBoxLayout(self)
        bo_cuc.addLayout(hang_dk)
        bo_cuc.addLayout(hang_thu_tu)
        bo_cuc.addWidget(self.bang_thuong, 1)

    def _doi_dieu_kien(self, i):
        if i < len(DIEU_KIEN_SAN):
            self.o_dk.setText(DIEU_KIEN_SAN[i][1])
            self.dem()
        else:
            self.o_dk.setFocus()

    def _loai_hien(self):
        return self.chon_loai.chon()

    def _doi_loai(self):
        self.bang_thuong.dat_loai(self._loai_hien())
        self.luu()

    def _doi_tach(self, _i):
        self.chon_dien.cap_nhat(bool(self.chon_tach.kanji()))
        self.bang_thuong._cap_nhat_tong()
        self.luu()

    def _doi_dien(self, _i):
        self.bang_thuong._cap_nhat_tong()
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
            f"{self.nhom.dieu_kien(tim_dong, loai)} {loc_loai(loai)} -is:suspended -is:buried"
            + (f" ({dk})" if dk else "")
        )

    def _xep(self, cids):
        return xep_the(cids, THU_TU[self.chon_thu_tu.currentIndex()][1])

    def luu_cot(self):
        self.bang_thuong.luu_cot()

    def dem(self):
        if mw.col is None:
            return
        self.nhom.lam_moi()
        for k in self.kanji:
            k.lam_moi()
        if self.bang_thuong.dem():
            self.luu()

    def luu(self):
        self.c["moi_dieu_kien"] = self.o_dk.text().strip()
        self.c["moi_thu_tu"] = THU_TU[self.chon_thu_tu.currentIndex()][1]
        self.c["moi_loai"] = self.chon_loai.luu()
        self.c["moi_so_luong"] = self.bang_thuong.so_luong()
        self.c["moi_lay_het"] = self.bang_thuong.lay_het_luu()
        self.c["moi_tach"] = self.chon_tach.luu()
        self.c["moi_dien_kj"] = self.chon_dien.luu()
        self.luu_cau_hinh(self.c)
