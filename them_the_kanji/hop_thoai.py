"""Cửa sổ "Thẻ kanji" (JP_KJ / VN_KJ): mỗi chữ kanji một dòng. Xem, chọn Expression (furigana 漢[かん], như "Python
Fill > Furigana" của dự án TextToImageWebAPI) rồi ghi vào mọi note của chữ đó, kèm đủ âm On / Kun và bộ thủ (KANJIDIC2)
vào ô Onyomi / Kunyomi / Radical đang trống. Chữ có trong collection.media mà thiếu note thì Ghi thêm note; note thiếu tag JP_KJ / VN_KJ
thì Ghi gắn tag. Ô "Ghi": Expression + âm On/Kun, bộ | chỉ Expression | chỉ âm On/Kun, bộ. Chỉ ghi khi bấm Ghi.

Trái: bảng ✓ | Chữ | Note | Expression hiện tại | Expression mới | Âm On / Kun · Bộ | Trạng thái.
Phải: chữ đang chọn: furigana xem trước, GIF nét (nếu có), âm On / Kun, bộ thủ, các cách đọc để bấm chọn, ô gõ tay.
Phím trong bảng: 1–9 chọn cách đọc thứ n, Space tích / bỏ tích các dòng đang chọn, Delete về đề xuất.
"""

import html
import os
import re

import aqt
from aqt import gui_hooks, mw
from aqt.operations import CollectionOp, QueryOp
from aqt.qt import (
    QAbstractItemView,
    QApplication,
    QBuffer,
    QColor,
    QComboBox,
    QDialog,
    QEvent,
    QFont,
    QFontMetrics,
    QGridLayout,
    QHBoxLayout,
    QIODevice,
    QLabel,
    QLineEdit,
    QMovie,
    QPushButton,
    QScrollArea,
    QSize,
    QSplitter,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    Qt,
    qconnect,
)
from aqt.utils import restoreGeom, restoreSplitter, saveGeom, saveSplitter, tooltip

from . import furigana, them

_TEN = "them_the_kanji"  # khoá lưu cỡ cửa sổ, vị trí thanh chia
_MAU_LOI = "#e53935"
_MAU_MOI = "#43a047"
_MAU_CHO = "#fb8c00"
_MAU_NHAT = "#9e9e9e"
_COT_CHON, _COT_CHU, _COT_NOTE, _COT_CU, _COT_MOI, _COT_AM, _COT_TT = range(7)
_CAN_LAM = ("them", "dien", "sua", "am")  # trạng thái được tích sẵn
_O_GIF = 120
_CHUOT = (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease, QEvent.Type.MouseButtonDblClick)
_PHIM_PHU = Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier | Qt.KeyboardModifier.MetaModifier

# ô "Hiện": (khoá, nhãn, chú thích); None = vạch ngăn
_LOC = (
    ("can", "Cần làm", "Mọi dòng còn việc theo ô Ghi: thiếu note / tag, sẽ điền, sẽ sửa, ＋ âm On/Kun / bộ, "
                       "không có cách đọc"),
    ("tat_ca", "Mọi chữ", "Mọi chữ kanji có file trong collection.media hoặc đã có note"),
    None,
    ("them", "＋ Thiếu note / tag",
     "Chưa có note JP_KJ / VN_KJ, hoặc note thiếu tag: Ghi sẽ thêm note (Japan = chữ, Expression mới, âm On/Kun, bộ, "
     "tag, bộ) / gắn tag"),
    ("dien", "Sẽ điền", "Expression đang trống"),
    ("sua", "Sẽ sửa", "Expression đã có nhưng khác Expression mới"),
    ("khong_doc", "Không có cách đọc",
     "pykakasi không biết cách đọc chữ này: gõ tay Expression ở khung bên phải"),
    ("am", "＋ Âm On/Kun, bộ",
     "Ô Onyomi / Kunyomi / Radical đang trống, KANJIDIC2 có dữ liệu: Ghi điền đủ mọi âm, bộ thủ (chỉ ô trống)"),
    ("khong_am", "Không có âm On/Kun",
     "KANJIDIC2 không có chữ này (bộ thủ, chữ giản thể…) và note chưa có âm: gõ tay trong Browser"),
    ("dung", "✓ Đã đúng", "Không còn việc theo ô Ghi: đủ note, đủ tag, Expression đúng, âm On/Kun, bộ đã có"),
    None,
    ("tay", "✎ Chọn tay", "Các dòng có Expression mới do bạn chọn / gõ"),
    ("tich", "Đang tích", "Các dòng sẽ ghi khi bấm Ghi"),
)
_QUY_TAC = (
    ("giu", "Đã có 漢[かん]: giữ, chỉ sửa dấu cách",
     "Như code cũ (Python Fill > Furigana): Expression đã có dạng 漢[かん] thì giữ cách đọc, chỉ thêm dấu cách trước "
     "cụm kanji[…] đứng sau chữ khác. Chưa có thì điền furigana pykakasi từ Japan.\n"
     "Thẻ kanji (Japan một chữ): luôn âm Kun đứng một mình, vd 海[うみ], 上[うえ・かみ]; không có thì đủ âm On, vd "
     "降[こう・ご]"),
    ("lai", "Đã có 漢[かん]: điền lại từ Japan",
     "Bỏ Expression cũ, điền lại từ trường Japan cho mọi chữ: thẻ kanji -> âm Kun đứng một mình (海[うみ]), không có "
     "thì đủ âm On (降[こう・ご]); còn lại furigana pykakasi"),
)
# ô "Ghi" (them.PHAM_VI)
_PHAM_VI = (
    ("ca", "Ghi: Expression + âm On/Kun, bộ",
     "Thêm note / tag còn thiếu, ghi Expression mới, điền đủ âm On / Kun và bộ thủ (KANJIDIC2) vào ô Onyomi / Kunyomi "
     "/ Radical đang trống. Mẫu thẻ JP-KJ / VN-KJ hiện mọi âm, đánh số"),
    ("expr", "Ghi: chỉ Expression",
     "Thêm note / tag còn thiếu, ghi Expression mới; không đụng Onyomi / Kunyomi / Radical"),
    ("am", "Ghi: chỉ âm On/Kun, bộ",
     "Chỉ điền âm On / Kun và bộ thủ (KANJIDIC2) vào ô Onyomi / Kunyomi / Radical đang trống của note đã có; không đổi "
     "Expression, "
     "không thêm note / tag"),
)
_RE_FURI = re.compile(r" ?([^ >\[\]]+?)\[([^\]]*)\]")
tach_am = them.tach_am


def am_html(chuoi):
    """Âm -> HTML như trên thẻ: đánh số khi có từ 2 âm, okurigana sau "." chữ nhạt."""
    ds = tach_am(chuoi)
    ra = []
    for j, x in enumerate(ds):
        goc, cham, duoi = x.partition(".")
        chu = html.escape(goc) + (f"<span style='color:{_MAU_NHAT}'>.{html.escape(duoi)}</span>" if cham else "")
        so = f"<span style='color:{_MAU_NHAT}'>{j + 1}</span>&nbsp;" if len(ds) > 1 else ""
        ra.append(so + chu)
    return "&nbsp;&nbsp; ".join(ra)

_HOP = None


def mo(cau_hinh, luu_cau_hinh):
    """Mở cửa sổ (chỉ một cửa sổ mỗi lúc). cau_hinh(): config hiện tại; luu_cau_hinh(**khoá): ghi config."""
    global _HOP
    if _HOP is not None:
        _HOP.show()
        _HOP.raise_()
        _HOP.activateWindow()
        return
    _HOP = HopThoaiKanji(mw, cau_hinh, luu_cau_hinh)
    _HOP.show()


def dong():
    """Đóng ngay (khi đóng hồ sơ)."""
    if _HOP is not None:
        _HOP.reject()


def ruby(expr, co=56):
    """Expression -> HTML xem trước furigana. Qt không vẽ <ruby>: bảng 2 hàng, cách đọc ở hàng trên."""
    phan, i = [], 0
    for m in _RE_FURI.finditer(expr):
        if m.start() > i:
            phan.append((expr[i:m.start()], ""))
        phan.append((m.group(1), m.group(2)))
        i = m.end()
    if i < len(expr):
        phan.append((expr[i:], ""))
    tren = "".join(
        f"<td align='center' style='font-size:{co // 3}px; color:{_MAU_NHAT}'>{html.escape(r) or '&nbsp;'}</td>"
        for _, r in phan
    )
    duoi = "".join(f"<td align='center' style='font-size:{co}px'>{html.escape(g)}</td>" for g, _ in phan)
    return f"<table cellspacing='0' cellpadding='0' align='center'><tr>{tren}</tr><tr>{duoi}</tr></table>"


class _CanGiua(QStyledItemDelegate):
    """Vẽ và bấm ô tích ở giữa ô (Qt mặc định vẽ sát trái)."""

    def _o_tich(self, option, index):
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        if opt.text or not opt.features & QStyleOptionViewItem.ViewItemFeature.HasCheckIndicator:
            return opt, None
        kieu = opt.widget.style() if opt.widget else QApplication.style()
        khung = kieu.subElementRect(QStyle.SubElement.SE_ItemViewItemCheckIndicator, opt, opt.widget)
        khung.moveCenter(opt.rect.center())
        return opt, khung

    def paint(self, painter, option, index):
        opt, khung = self._o_tich(option, index)
        if khung is None:
            super().paint(painter, option, index)
            return
        kieu = opt.widget.style() if opt.widget else QApplication.style()
        opt.features &= ~QStyleOptionViewItem.ViewItemFeature.HasCheckIndicator
        kieu.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, opt.widget)
        opt.rect = khung
        opt.state &= ~QStyle.StateFlag.State_HasFocus
        opt.state |= {
            Qt.CheckState.Checked: QStyle.StateFlag.State_On,
            Qt.CheckState.PartiallyChecked: QStyle.StateFlag.State_NoChange,
        }.get(opt.checkState, QStyle.StateFlag.State_Off)
        kieu.drawPrimitive(QStyle.PrimitiveElement.PE_IndicatorItemViewItemCheck, opt, painter, opt.widget)

    def editorEvent(self, event, model, option, index):
        opt, khung = self._o_tich(option, index)
        if khung is None or event.type() not in _CHUOT:
            return super().editorEvent(event, model, option, index)
        co = model.flags(index)
        if not (co & Qt.ItemFlag.ItemIsUserCheckable and co & Qt.ItemFlag.ItemIsEnabled):
            return False
        if event.button() != Qt.MouseButton.LeftButton or not khung.contains(event.position().toPoint()):
            return False
        if event.type() != QEvent.Type.MouseButtonRelease:
            return True
        moi = Qt.CheckState.Unchecked if opt.checkState == Qt.CheckState.Checked else Qt.CheckState.Checked
        return model.setData(index, moi.value, Qt.ItemDataRole.CheckStateRole)


class HopThoaiKanji(QDialog):
    def __init__(self, parent, cau_hinh, luu_cau_hinh):
        super().__init__(parent)
        self.cau_hinh, self.luu_cau_hinh = cau_hinh, luu_cau_hinh
        self.cfg = cau_hinh()
        self.quy_tac = self.cfg.get("quy_tac") if self.cfg.get("quy_tac") in [q[0] for q in _QUY_TAC] else "giu"
        self.pham_vi = self.cfg.get("ghi") if self.cfg.get("ghi") in them.PHAM_VI else "ca"
        self.cac_loai, self.dong, self.so_media, self.bo_qua = [], [], 0, set()
        # mỗi dòng, theo ô Ghi: Dong.trang_thai, Dong.trang_thai_expr ("dung" khi chỉ ghi âm), Dong.trang_thai_am
        # ("dung" khi chỉ ghi Expression)
        self.tt, self.te, self.ta = [], [], []
        self.tay = {}  # chữ -> Expression chọn tay, giữ qua lần đọc lại
        self.dang_doc = self.dang_ghi = self.da_dong = False
        self.p_i = -1  # dòng khung phải đang hiện
        self.so_hien = 0
        self.thu_muc = mw.col.media.dir()
        self.setWindowTitle("Thẻ kanji — JP_KJ / VN_KJ")
        self._dung_giao_dien()
        self.resize(1200, 720)
        self.chia.setSizes([800, 400])
        restoreGeom(self, _TEN)
        restoreSplitter(self.chia, _TEN)
        gui_hooks.operation_did_execute.append(self._khi_op)
        self._doc()

    # ---------- giao diện ----------

    def _dung_giao_dien(self):
        self.o_loc = QComboBox()
        for x in _LOC:
            if x is None:
                self.o_loc.insertSeparator(self.o_loc.count())
                continue
            self.o_loc.addItem(x[1], x[0])
            self.o_loc.setItemData(self.o_loc.count() - 1, x[2], Qt.ItemDataRole.ToolTipRole)
        self.o_loc.setToolTip("Lọc các dòng của bảng; số trong ngoặc: số chữ")
        self.o_loc.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.o_tim = QLineEdit()
        self.o_tim.setPlaceholderText("Tìm chữ / cách đọc")
        self.o_tim.setClearButtonEnabled(True)
        self.o_tim.setToolTip("Chỉ hiện dòng có chữ, Expression hoặc cách đọc chứa chuỗi này")
        self.o_quy_tac = QComboBox()
        for khoa, nhan, goi_y in _QUY_TAC:
            self.o_quy_tac.addItem(nhan, khoa)
            self.o_quy_tac.setItemData(self.o_quy_tac.count() - 1, goi_y, Qt.ItemDataRole.ToolTipRole)
        self.o_quy_tac.setCurrentIndex([q[0] for q in _QUY_TAC].index(self.quy_tac))
        self.o_quy_tac.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.o_quy_tac.setToolTip("Expression mới khi note đã có Expression dạng 漢[かん]")
        self.o_quy_tac.setEnabled(self.pham_vi != "am")
        self.o_pham_vi = QComboBox()
        for khoa, nhan, goi_y in _PHAM_VI:
            self.o_pham_vi.addItem(nhan, khoa)
            self.o_pham_vi.setItemData(self.o_pham_vi.count() - 1, goi_y, Qt.ItemDataRole.ToolTipRole)
        self.o_pham_vi.setCurrentIndex([q[0] for q in _PHAM_VI].index(self.pham_vi))
        self.o_pham_vi.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.o_pham_vi.setToolTip("Nút Ghi ghi những gì (tự lưu)")
        self.nut_quet = QPushButton("↻ Quét lại")
        self.nut_quet.setToolTip("Đọc lại note và collection.media (giữ các Expression đã chọn tay)")
        tren = QHBoxLayout()
        tren.addWidget(QLabel("Hiện"))
        tren.addWidget(self.o_loc)
        tren.addWidget(self.o_tim, 1)
        tren.addWidget(self.o_pham_vi)
        tren.addWidget(self.o_quy_tac)
        tren.addWidget(self.nut_quet)

        self.thong_tin = QLabel()
        self.thong_tin.setWordWrap(True)

        self.bang = QTableWidget(0, 7)
        tieu_de = (
            ("✓", "Bấm: tích / bỏ tích mọi dòng đang hiện. Space: tích / bỏ tích các dòng đang chọn"),
            ("Chữ", "Chữ kanji: từ tên file trong collection.media và từ trường Japan của note đã có"),
            ("Note", "✓ có note (×n: n note) · ＋ chưa có, Ghi sẽ thêm · ＋tag: note thiếu tag, Ghi sẽ gắn · "
                     "– chữ trong bo_qua: không thêm"),
            ("Expression hiện tại", "Expression của các note; khác nhau thì ghi từng note"),
            ("Expression mới", "Expression sẽ ghi. ✎ = chọn tay. Phím 1–9: chọn cách đọc; Delete: về đề xuất"),
            ("Âm On / Kun · Bộ", "Số âm On / Kun thẻ sẽ hiện, bộ thủ (KANJIDIC2, hoặc đã có trong note). ＋ = Ghi điền vào ô "
                            "Onyomi / Kunyomi đang trống · – = không có dữ liệu. Rê chuột / khung phải: đủ các âm"),
            ("Trạng thái", "Việc Ghi sẽ làm với chữ này (theo ô Ghi)"),
        )
        for cot, (chu, goi_y) in enumerate(tieu_de):
            o = QTableWidgetItem(chu)
            o.setToolTip(goi_y)
            self.bang.setHorizontalHeaderItem(cot, o)
        self.bang.setItemDelegateForColumn(_COT_CHON, _CanGiua(self.bang))
        self.bang.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.bang.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bang.setWordWrap(False)
        self.bang.verticalHeader().hide()
        self.bang.horizontalHeader().setStretchLastSection(True)
        self.bang.horizontalHeader().setSectionsClickable(True)
        for cot, rong in enumerate((34, 52, 150, 150, 150, 130)):
            self.bang.setColumnWidth(cot, rong)
        self.font_chu = QFont(self.bang.font())
        self.font_chu.setPointSize(max(14, self.font_chu.pointSize() + 5))
        self.font_dam = QFont(self.bang.font())
        self.font_dam.setBold(True)
        self.bang.verticalHeader().setDefaultSectionSize(QFontMetrics(self.font_chu).height() + 8)
        self.bang.installEventFilter(self)

        # khung phải: chữ đang chọn
        self.p_ruby = QLabel()
        self.p_ruby.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.p_ruby.setTextFormat(Qt.TextFormat.RichText)
        self.p_gif = QLabel()
        self.p_gif.setFixedSize(_O_GIF, _O_GIF)
        self.p_gif.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.p_gif.setToolTip("GIF thứ tự nét (tao_gif_kanji) trong collection.media")
        self.p_thong_tin = QLabel()
        self.p_thong_tin.setWordWrap(True)
        self.p_thong_tin.setTextFormat(Qt.TextFormat.RichText)
        self.p_thong_tin.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.p_am = QLabel()
        self.p_am.setWordWrap(True)
        self.p_am.setTextFormat(Qt.TextFormat.RichText)
        self.p_am.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.p_am.setToolTip("Âm On / Kun thẻ sẽ hiện (khối Âm On / Kun của mẫu thẻ): đủ mọi âm, đánh số; phần sau "
                             "dấu \".\" là okurigana, \"-\" là tiền / hậu tố")
        self.p_doc_nhan = QLabel()
        khung_doc = QWidget()
        self.p_doc = QGridLayout(khung_doc)
        self.p_doc.setContentsMargins(0, 0, 0, 0)
        self.p_doc.setSpacing(4)
        self.p_sua = QLineEdit()
        self.p_sua.setPlaceholderText("vd 漢[かん]")
        self.p_sua.setToolTip("Gõ Expression mới rồi Enter (hoặc bấm ra ngoài). Dạng furigana Anki: 漢字[かんじ]\n"
                              "Dấu cách tự sửa như code cũ: お茶[ちゃ] ⇒ お 茶[ちゃ]")
        self.p_ve = QPushButton("↺ Đề xuất")
        self.p_ve.setToolTip("Bỏ lựa chọn tay, về Expression đề xuất (phím Delete trong bảng)")
        sua = QHBoxLayout()
        sua.addWidget(self.p_sua, 1)
        sua.addWidget(self.p_ve)
        khung = QWidget()
        p = QVBoxLayout(khung)
        p.addWidget(self.p_ruby)
        p.addWidget(self.p_gif, 0, Qt.AlignmentFlag.AlignHCenter)
        p.addWidget(self.p_thong_tin)
        p.addWidget(self.p_am)
        p.addWidget(self.p_doc_nhan)
        p.addWidget(khung_doc)
        p.addWidget(QLabel("<b>Expression mới</b>"))
        p.addLayout(sua)
        p.addStretch()
        self.p_vung = QScrollArea()
        self.p_vung.setWidgetResizable(True)
        self.p_vung.setWidget(khung)
        self.chia = QSplitter(Qt.Orientation.Horizontal)
        self.chia.addWidget(self.bang)
        self.chia.addWidget(self.p_vung)
        self.chia.setStretchFactor(0, 2)
        self.chia.setStretchFactor(1, 1)

        self.trang_thai = QLabel()
        self.trang_thai.setWordWrap(True)
        self.nut_browser = QPushButton("Mở trong Browser")
        self.nut_browser.setToolTip("Mở các note của các dòng đang chọn trong Browser")
        self.nut_ghi = QPushButton("Ghi")
        self.nut_ghi.setToolTip(
            "Ghi các dòng đã tích theo ô Ghi: Expression mới vào mọi note, âm On / Kun, bộ thủ vào ô đang trống, thêm note "
            "còn thiếu, gắn tag còn thiếu. Một bước hoàn tác: Edit > Undo"
        )
        nut_dong = QPushButton("Đóng")
        duoi = QHBoxLayout()
        duoi.addWidget(self.trang_thai, 1)
        for nut in (self.nut_browser, self.nut_ghi, nut_dong):
            nut.setAutoDefault(False)
            duoi.addWidget(nut)

        bo_cuc = QVBoxLayout(self)
        bo_cuc.addLayout(tren)
        bo_cuc.addWidget(self.thong_tin)
        bo_cuc.addWidget(self.chia, 1)
        bo_cuc.addLayout(duoi)

        qconnect(self.o_loc.currentIndexChanged, lambda _i: self._loc())
        qconnect(self.o_tim.textChanged, lambda _t: self._loc())
        qconnect(self.o_quy_tac.currentIndexChanged, self._doi_quy_tac)
        qconnect(self.o_pham_vi.currentIndexChanged, self._doi_pham_vi)
        qconnect(self.nut_quet.clicked, lambda: self._doc())
        qconnect(self.bang.currentCellChanged, lambda *_a: self._hien_chi_tiet())
        qconnect(self.bang.itemChanged, self._doi_o)
        qconnect(self.bang.cellDoubleClicked, lambda *_a: self._sua_tay())
        qconnect(self.bang.horizontalHeader().sectionClicked, self._bam_tieu_de)
        qconnect(self.p_sua.editingFinished, self._go_tay)
        qconnect(self.p_ve.clicked, lambda: self._dat_tay([self.p_i], None))
        qconnect(self.nut_browser.clicked, self._mo_browser)
        qconnect(self.nut_ghi.clicked, self._ghi)
        qconnect(nut_dong.clicked, self.reject)

    # ---------- đọc ----------

    def _ban(self, ban):
        for o in (self.nut_ghi, self.nut_quet, self.o_pham_vi):
            o.setEnabled(not ban)
        self.o_quy_tac.setEnabled(not ban and self.pham_vi != "am")
        if not ban:
            self._cap_nhat_nut()

    def _doc(self, bao=None):
        if self.dang_doc or self.dang_ghi or mw.col is None:
            return
        self.dang_doc = True
        self._ban(True)
        self.trang_thai.setText("Đang đọc note và collection.media")
        self.cfg = self.cau_hinh()
        cfg = dict(self.cfg)

        def xong(kq):
            self.dang_doc = False
            if self.da_dong:
                self.deleteLater()
                return
            self._nap(kq)
            self._ban(False)
            self.trang_thai.setText(
                bao or "Chọn cách đọc ở khung bên phải hoặc phím 1–9, tích dòng cần ghi rồi bấm Ghi."
            )

        def loi(e):
            self.dang_doc = False
            if self.da_dong:
                self.deleteLater()
                return
            self._ban(False)
            self.trang_thai.setText(f"Lỗi đọc: {e}")

        QueryOp(parent=self, op=lambda col: them.doc(col, cfg), success=xong).failure(loi).run_in_background()

    def _nap(self, kq):
        dang_xem = self.dong[self.p_i].k if 0 <= self.p_i < len(self.dong) else None
        self.cac_loai, self.dong, self.so_media = kq
        self.bo_qua = them.chu_bo_qua(self.cfg)
        co = {d.k for d in self.dong}
        self.tay = {k: v for k, v in self.tay.items() if k in co}
        for d in self.dong:
            d.tay = self.tay.get(d.k)
        self.tt, self.te, self.ta = [""] * len(self.dong), [""] * len(self.dong), [""] * len(self.dong)
        b = self.bang
        b.blockSignals(True)
        b.setUpdatesEnabled(False)
        b.clearContents()
        b.setRowCount(len(self.dong))
        for i in range(len(self.dong)):
            self._ve_hang(i, dat_tich=True)
        b.setUpdatesEnabled(True)
        b.blockSignals(False)
        self._cap_nhat_dem()
        self._loc(chon=dang_xem)

    # ---------- bảng ----------

    def _o(self, i, cot, chu, goi_y="", mau=None, font=None):
        o = self.bang.item(i, cot)
        if o is None:
            o = QTableWidgetItem()
            o.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
            self.bang.setItem(i, cot, o)
        o.setText(chu)
        o.setToolTip(goi_y)
        o.setData(Qt.ItemDataRole.ForegroundRole, QColor(mau) if mau else None)
        o.setData(Qt.ItemDataRole.FontRole, font)

    def _chu_note(self, d):
        thieu = set(d.thieu(self.cac_loai, self.bo_qua))
        phan = []
        for j, l in enumerate(self.cac_loai):
            if l.loi:
                continue
            n = len(d.notes[j])
            if n:
                phan.append(f"{l.nhan} ✓" + (f"×{n}" if n > 1 else "") + (" ＋tag" if j in d.thieu_tag else ""))
            elif j in thieu:
                phan.append(f"{l.nhan} ＋")
            else:
                phan.append(f"{l.nhan} –")
        return "  ".join(phan)

    def _chu_cu(self, d):
        cu = [(l.nhan, e) for j, l in enumerate(self.cac_loai) for _, e in d.notes[j]]
        if not cu:
            return "(chưa có note)"
        if len({e for _, e in cu}) == 1:
            return cu[0][1] or "(trống)"
        return " · ".join(f"{n}: {e or '(trống)'}" for n, e in cu)

    def _goi_y_moi(self, d):
        dong = [f"Đề xuất: {d.de_xuat(self.quy_tac) or '(trống)'}"]
        if d.tay is not None:
            dong.append(f"✎ Chọn tay: {d.tay or '(trống)'}")
        if d.doc:
            dong.append("Cách đọc: " + "  ".join(f"{j + 1} {x}" for j, x in enumerate(d.doc)))
        dong.append("Phím 1–9: chọn cách đọc · Delete: về đề xuất")
        return "\n".join(dong)

    def _chu_tt(self, d, tt, te, ta):
        phan = []
        if self.pham_vi != "am":
            thieu = d.thieu(self.cac_loai, self.bo_qua)
            if thieu:
                phan.append("＋ Thêm " + ", ".join(self.cac_loai[j].nhan for j in thieu))
            if d.thieu_tag:
                phan.append("＋ tag " + ", ".join(self.cac_loai[j].nhan for j in d.thieu_tag))
            if te == "sua" and self._chi_dau_cach(d):
                phan.append("Sẽ sửa dấu cách")
            elif te != "dung":
                phan.append({"dien": "Sẽ điền", "sua": "Sẽ sửa", "khong_doc": "Không có cách đọc: gõ tay"}[te])
            elif thieu and self._khong_doc(d):
                phan.append("không có cách đọc")
        if ta == "dien":
            phan.append("＋ âm On/Kun, bộ")
        elif ta == "khong_co":
            phan.append("không có âm On/Kun")
        if not phan:
            return "✓ Đã đúng", _MAU_NHAT
        mau = _MAU_LOI if te == "khong_doc" else {"them": _MAU_MOI, "sua": _MAU_CHO, "am": _MAU_MOI,
                                                   "dung": _MAU_NHAT}.get(tt)
        return " · ".join(phan), mau

    def _chu_am(self, d, ta):
        """Ô Âm On / Kun · Bộ: (chữ, chú thích)."""
        on, kun = d.am_moi()
        bo = d.bo_moi()
        if not on and not kun and not bo:
            return "–", "KANJIDIC2 không có chữ này (bộ thủ, chữ giản thể…) và note chưa có âm: gõ tay trong Browser"
        chu = " · ".join([f"{ten} {len(tach_am(x))}" for ten, x in (("On", on), ("Kun", kun)) if tach_am(x)]
                         + ([bo.split()[0]] if bo else []))
        goi_y = f"On: {on or '–'}\nKun: {kun or '–'}\nBộ: {bo or '–'}\n"
        if ta == "dien":
            return "＋ " + chu, goi_y + f"＋ Ghi điền vào ô trống của {len(d.can_am())} note"
        if d.can_am():
            return chu, goi_y + "Ô Ghi đang là chỉ Expression: không điền"
        return chu, goi_y + "Đã có trong note"

    def _khong_doc(self, d):
        return d.tay is None and not furigana.co_furigana(d.moi(self.quy_tac))

    def _chi_dau_cach(self, d):
        """Every Expression that will change differs from the new one only by spaces."""
        moi = d.moi(self.quy_tac)
        return all(e.replace(" ", "") == moi.replace(" ", "") for e in d.cu() if e != moi)

    def _ve_hang(self, i, dat_tich=False):
        d = self.dong[i]
        tt = self.tt[i] = d.trang_thai(self.cac_loai, self.bo_qua, self.quy_tac, self.pham_vi)
        te = self.te[i] = d.trang_thai_expr(self.quy_tac) if self.pham_vi != "am" else "dung"
        ta = self.ta[i] = d.trang_thai_am() if self.pham_vi != "expr" else "dung"
        moi = d.moi(self.quy_tac)
        o = self.bang.item(i, _COT_CHON)
        if o is None:
            o = QTableWidgetItem()
            o.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable | Qt.ItemFlag.ItemIsUserCheckable)
            o.setCheckState(Qt.CheckState.Unchecked)
            self.bang.setItem(i, _COT_CHON, o)
        if dat_tich:
            o.setCheckState(Qt.CheckState.Checked if tt in _CAN_LAM else Qt.CheckState.Unchecked)
        media = "có" if d.media else "không có"
        self._o(i, _COT_CHU, d.k, f"{d.k} U+{ord(d.k):04X} · {media} file trong collection.media", font=self.font_chu)
        chu = self._chu_note(d)
        self._o(i, _COT_NOTE, chu, chu + "\n" + self.bang.horizontalHeaderItem(_COT_NOTE).toolTip())
        chu = self._chu_cu(d)
        self._o(i, _COT_CU, chu, chu)
        self._o(i, _COT_MOI, ("✎ " if d.tay is not None else "") + (moi or "(trống)"), self._goi_y_moi(d),
                font=self.font_dam if d.tay is not None else None)
        chu, goi_y = self._chu_am(d, ta)
        self._o(i, _COT_AM, chu, goi_y, _MAU_MOI if ta == "dien" else (_MAU_NHAT if chu == "–" else None))
        chu, mau = self._chu_tt(d, tt, te, ta)
        self._o(i, _COT_TT, chu, chu, mau)

    def _tich(self, i):
        o = self.bang.item(i, _COT_CHON)
        return o is not None and o.checkState() == Qt.CheckState.Checked

    def _dat_loc(self, i, khoa, tim):
        d, tt, te = self.dong[i], self.tt[i], self.te[i]
        if khoa == "can":
            ok = tt != "dung"
        elif khoa == "tat_ca":
            ok = True
        elif khoa == "tay":
            ok = d.tay is not None
        elif khoa == "tich":
            ok = self._tich(i)
        elif khoa in ("dien", "sua"):
            ok = te == khoa
        elif khoa == "khong_doc":
            ok = self.pham_vi != "am" and tt != "dung" and self._khong_doc(d)
        elif khoa == "am":
            ok = self.ta[i] == "dien"
        elif khoa == "khong_am":
            ok = self.ta[i] == "khong_co"
        else:
            ok = tt == khoa
        if ok and tim:
            moi = d.moi(self.quy_tac)
            ok = (tim in d.k or tim in moi or any(tim in e for e in d.cu()) or any(tim in x for x in d.doc)
                  or any(tim in x for x in d.am_moi()))
        return ok

    def _loc(self, chon=None):
        """Ẩn / hiện dòng theo ô Hiện và ô Tìm. chon: chữ muốn chọn sau khi lọc (mặc định giữ dòng đang chọn)."""
        khoa, tim = self.o_loc.currentData(), self.o_tim.text().strip()
        b = self.bang
        dang = b.currentRow()
        b.setUpdatesEnabled(False)
        self.so_hien = 0
        for i in range(len(self.dong)):
            ok = self._dat_loc(i, khoa, tim)
            b.setRowHidden(i, not ok)
            self.so_hien += ok
        b.setUpdatesEnabled(True)
        if chon is not None:
            dang = next((i for i, d in enumerate(self.dong) if d.k == chon), dang)
        if not (0 <= dang < len(self.dong)) or b.isRowHidden(dang):
            dang = next((i for i in range(len(self.dong)) if not b.isRowHidden(i)), -1)
        if dang >= 0:
            b.setCurrentCell(dang, _COT_CHU)
            b.scrollToItem(b.item(dang, _COT_CHU), QAbstractItemView.ScrollHint.EnsureVisible)
        else:
            b.clearSelection()
        self._hien_chi_tiet()
        self._cap_nhat_thong_tin()

    def _cap_nhat_dem(self):
        dem = dict.fromkeys([x[0] for x in _LOC if x], 0)
        dem["tat_ca"] = len(self.dong)
        for i, d in enumerate(self.dong):
            tt, te = self.tt[i], self.te[i]
            dem["can"] += tt != "dung"
            dem["them"] += tt == "them"
            dem["dung"] += tt == "dung"
            if te in ("dien", "sua"):
                dem[te] += 1
            dem["khong_doc"] += self.pham_vi != "am" and tt != "dung" and self._khong_doc(d)
            dem["am"] += self.ta[i] == "dien"
            dem["khong_am"] += self.ta[i] == "khong_co"
            dem["tay"] += d.tay is not None
            dem["tich"] += self._tich(i)
        nhan = {x[0]: x[1] for x in _LOC if x}
        for idx in range(self.o_loc.count()):
            khoa = self.o_loc.itemData(idx)
            if khoa:
                self.o_loc.setItemText(idx, f"{nhan[khoa]} ({dem[khoa]})")
        self._cap_nhat_nut()

    def _cap_nhat_thong_tin(self):
        phan = [f"{len(self.dong)} chữ kanji ({self.so_media} có file trong collection.media)"]
        for j, l in enumerate(self.cac_loai):
            if l.loi:
                phan.append(f"<span style='color:{_MAU_LOI}'>{html.escape(l.ten)}: {html.escape(l.loi)}</span>")
            else:
                phan.append(f"{html.escape(l.nhan)}: {sum(len(d.notes[j]) for d in self.dong)} note")
        thieu_css = [l.nhan for l in self.cac_loai if not l.loi and (l.i_on >= 0 or l.i_kun >= 0) and not l.co_css]
        if thieu_css and self.pham_vi != "expr":
            phan.append(f"<span style='color:{_MAU_CHO}'>mẫu thẻ {html.escape(', '.join(thieu_css))} chưa có CSS khối "
                        "Âm On / Kun: Ghi sẽ thêm</span>")
        phan.append(f"đang hiện {self.so_hien}")
        self.thong_tin.setText(" · ".join(phan))

    def _ghi_expr(self, i):
        """Ghi có đổi Expression của note đã có của dòng i không: không khi chỉ ghi âm, hoặc chưa có cách đọc."""
        return self.pham_vi != "am" and self.te[i] != "khong_doc"

    def _so_note(self, i):
        """Số note Ghi sẽ đụng tới cho dòng i (đổi Expression, điền âm On / Kun, thêm note)."""
        d = self.dong[i]
        doi = set()
        if self._ghi_expr(i):
            moi = d.moi(self.quy_tac)
            doi = {n for ds in d.notes for n, e in ds if e != moi}
        if self.pham_vi != "expr":
            doi.update(d.can_am())
        return len(doi) + (len(d.thieu(self.cac_loai, self.bo_qua)) if self.pham_vi != "am" else 0)

    def _cap_nhat_nut(self):
        chon = [i for i in range(len(self.dong)) if self._tich(i)]
        so_note = sum(self._so_note(i) for i in chon)
        self.nut_ghi.setText(f"Ghi {len(chon)} dòng" + (f" → {so_note} note" if so_note else ""))
        self.nut_ghi.setEnabled(bool(chon) and not (self.dang_doc or self.dang_ghi))

    def _doi_o(self, o):
        if o.column() == _COT_CHON:
            self._cap_nhat_dem()

    def _dat_tich_nhieu(self, hang, tich):
        self.bang.blockSignals(True)
        for i in hang:
            self.bang.item(i, _COT_CHON).setCheckState(Qt.CheckState.Checked if tich else Qt.CheckState.Unchecked)
        self.bang.blockSignals(False)
        self.bang.viewport().update()
        self._cap_nhat_dem()

    def _bam_tieu_de(self, cot):
        if cot != _COT_CHON:
            return
        hang = [i for i in range(len(self.dong)) if not self.bang.isRowHidden(i)]
        self._dat_tich_nhieu(hang, not all(self._tich(i) for i in hang))

    def _hang_chon(self):
        b = self.bang
        return sorted({ix.row() for ix in b.selectionModel().selectedRows() if not b.isRowHidden(ix.row())})

    def eventFilter(self, doi_tuong, su_kien):
        if doi_tuong is self.bang and su_kien.type() == QEvent.Type.KeyPress and not su_kien.modifiers() & _PHIM_PHU:
            phim = su_kien.key()
            if Qt.Key.Key_1.value <= phim <= Qt.Key.Key_9.value:
                self._chon_doc(self.bang.currentRow(), phim - Qt.Key.Key_1.value)
                return True
            if phim == Qt.Key.Key_Space.value:
                hang = self._hang_chon()
                self._dat_tich_nhieu(hang, not all(self._tich(i) for i in hang))
                return True
            if phim in (Qt.Key.Key_Delete.value, Qt.Key.Key_Backspace.value):
                self._dat_tay(self._hang_chon(), None)
                return True
        return super().eventFilter(doi_tuong, su_kien)

    # ---------- chọn Expression ----------

    def _dat_tay(self, hang, gia_tri):
        """Đặt Expression mới của các dòng (None: về đề xuất); dòng còn việc thì tích, hết việc thì bỏ tích."""
        hang = [i for i in hang if 0 <= i < len(self.dong)]
        if not hang:
            return
        self.bang.blockSignals(True)
        for i in hang:
            d = self.dong[i]
            d.tay = None if gia_tri is None or gia_tri == d.de_xuat(self.quy_tac) else gia_tri
            if d.tay is None:
                self.tay.pop(d.k, None)
            else:
                self.tay[d.k] = d.tay
            self._ve_hang(i, dat_tich=True)
        self.bang.blockSignals(False)
        self._cap_nhat_dem()
        if self.p_i in hang:
            self._hien_chi_tiet()

    def _chon_doc(self, i, j):
        if 0 <= i < len(self.dong) and 0 <= j < len(self.dong[i].doc):
            d = self.dong[i]
            self._dat_tay([i], f"{d.k}[{d.doc[j]}]")

    def _go_tay(self):
        i = self.p_i
        if not 0 <= i < len(self.dong):
            return
        gia_tri = furigana.fix_furigana_spaces(self.p_sua.text().strip())  # same spacing rule as the old code
        if gia_tri != self.dong[i].moi(self.quy_tac):
            self._dat_tay([i], gia_tri)
        elif gia_tri != self.p_sua.text():
            self._hien_chi_tiet()  # value unchanged but spacing was fixed: show the fixed text

    def _sua_tay(self):
        self.p_sua.setFocus()
        self.p_sua.selectAll()

    def _doi_quy_tac(self, idx):
        self.quy_tac = self.o_quy_tac.itemData(idx)
        self.cfg["quy_tac"] = self.quy_tac
        self.luu_cau_hinh(quy_tac=self.quy_tac)
        self._ve_lai()

    def _doi_pham_vi(self, idx):
        self.pham_vi = self.o_pham_vi.itemData(idx)
        self.cfg["ghi"] = self.pham_vi
        self.luu_cau_hinh(ghi=self.pham_vi)
        self.o_quy_tac.setEnabled(self.pham_vi != "am" and not (self.dang_doc or self.dang_ghi))
        self._ve_lai()

    def _ve_lai(self):
        """Vẽ lại mọi dòng, tích lại các dòng còn việc (sau khi đổi quy tắc / ô Ghi)."""
        b = self.bang
        b.blockSignals(True)
        b.setUpdatesEnabled(False)
        for i in range(len(self.dong)):
            self._ve_hang(i, dat_tich=True)
        b.setUpdatesEnabled(True)
        b.blockSignals(False)
        self._cap_nhat_dem()
        self._loc()

    # ---------- khung phải ----------

    def _phim(self, k, cha):
        try:
            with open(os.path.join(self.thu_muc, f"{k}.gif"), "rb") as f:
                du_lieu = f.read()
        except OSError:
            return None
        bo_dem = QBuffer(cha)  # đọc vào bộ nhớ: không giữ file
        bo_dem.setData(du_lieu)
        bo_dem.open(QIODevice.OpenModeFlag.ReadOnly)
        phim = QMovie(bo_dem, b"gif", cha)
        if not phim.isValid():
            return None
        phim.setScaledSize(QSize(_O_GIF, _O_GIF))
        return phim

    def _am_chi_tiet(self, i):
        """Khung phải: âm On / Kun thẻ sẽ hiện, nguồn, việc Ghi sẽ làm."""
        d = self.dong[i]
        on, kun = d.am_moi()
        if not on and not kun and not d.bo_moi():
            return (f"<b>Âm On / Kun</b>: <span style='color:{_MAU_NHAT}'>KANJIDIC2 không có chữ này (bộ thủ, chữ giản "
                    "thể…): gõ tay trong Browser</span>")
        tu_note = any(them.chu_thuan(o) or them.chu_thuan(k) for o, k in d.am_cu.values())
        n = len(d.can_am())
        if self.ta[i] == "dien":
            viec = f"<span style='color:{_MAU_MOI}'>＋ Ghi điền vào ô trống của {n} note</span>"
        elif n:
            viec = f"<span style='color:{_MAU_NHAT}'>Ô Ghi đang là chỉ Expression: không điền</span>"
        else:
            viec = f"<span style='color:{_MAU_NHAT}'>✓ Đã có trong note</span>"
        nguon = "theo note đã có" if tu_note else "KANJIDIC2"
        bo = html.escape(d.bo_moi()) or "–"
        return (f"<b>On</b>&nbsp; {am_html(on) or '–'}<br><b>Kun</b>&nbsp; {am_html(kun) or '–'}<br>"
                f"<b>Bộ</b>&nbsp; {bo}<br>"
                f"<span style='color:{_MAU_NHAT}'>{nguon}</span> · {viec}")

    def _hien_chi_tiet(self):
        i = self.bang.currentRow()
        if not 0 <= i < len(self.dong) or self.bang.isRowHidden(i):
            i = -1
        cu = self.p_i
        self.p_i = i
        while self.p_doc.count():
            w = self.p_doc.takeAt(0).widget()
            if w is not None:
                w.setParent(None)
                w.deleteLater()
        if i < 0:
            for o in (self.p_ruby, self.p_thong_tin, self.p_am, self.p_doc_nhan):
                o.setText("")
            self.p_gif.clear()
            self.p_sua.setText("")
            self.p_sua.setEnabled(False)
            self.p_ve.setEnabled(False)
            return
        d = self.dong[i]
        moi = d.moi(self.quy_tac)
        self.p_ruby.setText(ruby(moi or d.k))
        if cu != i or self.p_gif.movie() is None:
            phim = self._phim(d.k, self.p_gif)
            self.p_gif.clear()
            if phim is not None:
                self.p_gif.setMovie(phim)
                phim.start()
            else:
                self.p_gif.setText(f"<span style='color:{_MAU_NHAT}'>chưa có GIF</span>")
        self.p_am.setText(self._am_chi_tiet(i))
        chu_tt, mau = self._chu_tt(d, self.tt[i], self.te[i], self.ta[i])
        dong = [
            f"Japan: <b>{html.escape(d.nguon)}</b> · U+{ord(d.k):04X}",
            f"Note: {html.escape(self._chu_note(d))}",
            f"Hiện tại: {html.escape(self._chu_cu(d))}",
            f"Đề xuất: {html.escape(d.de_xuat(self.quy_tac) or '(trống)')}",
            f"<span style='color:{mau}'>{html.escape(chu_tt)}</span>" if mau else html.escape(chu_tt),
        ]
        self.p_thong_tin.setText("<br>".join(dong))
        sao_chu = {"kun": "âm Kun đứng một mình", "on": "đủ âm On (chữ không có âm Kun đứng một mình)"}.get(
            d.theo_am, "cách pykakasi chọn, như code cũ")
        if d.doc:
            self.p_doc_nhan.setText(f"<b>Cách đọc</b> (phím 1–9; ★ = đề xuất: {sao_chu})")
        elif d.nguon != d.k:
            self.p_doc_nhan.setText(f"<b>Cách đọc</b>: Japan có nhiều chữ ({html.escape(d.nguon)}), gõ tay bên dưới")
        else:
            self.p_doc_nhan.setText("<b>Cách đọc</b>: pykakasi không biết chữ này, gõ tay bên dưới")
        for j, yomi in enumerate(d.doc):
            gia_tri = f"{d.k}[{yomi}]"
            sao = gia_tri == d.furi
            nut = QPushButton(f"{j + 1}  {yomi}" + ("  ★" if sao else ""))
            nut.setCheckable(True)
            nut.setChecked(gia_tri == moi)
            nut.setAutoDefault(False)
            nut.setToolTip(gia_tri + (f"\n★ đề xuất: {sao_chu}" if sao else "") + (
                f"\nPhím {j + 1}" if j < 9 else ""))
            qconnect(nut.clicked, lambda _c=False, j=j: self._chon_doc(self.p_i, j))
            self.p_doc.addWidget(nut, j // 3, j % 3)
        self.p_sua.blockSignals(True)
        self.p_sua.setText(moi)
        self.p_sua.blockSignals(False)
        self.p_sua.setEnabled(True)
        self.p_ve.setEnabled(d.tay is not None)

    # ---------- ghi ----------

    def _mo_browser(self):
        nids = [n for i in self._hang_chon() for n in self.dong[i].nids()]
        if not nids:
            tooltip("Dòng đang chọn chưa có note.", parent=self)
            return
        browser = aqt.dialogs.open("Browser", mw)
        browser.search_for("nid:" + ",".join(str(n) for n in nids))

    def _ghi(self):
        if self.dang_ghi or self.dang_doc or mw.col is None:
            return
        viec = [(d.k, d.moi(self.quy_tac), self._ghi_expr(i)) for i, d in enumerate(self.dong) if self._tich(i)]
        if not viec:
            tooltip("Chưa tích dòng nào.", parent=self)
            return
        self.dang_ghi = True
        self._ban(True)
        self.trang_thai.setText(f"Đang ghi {len(viec)} chữ")
        cfg = dict(self.cfg)
        pham_vi = self.pham_vi
        kq = {}

        def op(col):
            kq["r"] = them.ghi(col, cfg, viec, pham_vi)
            return kq["r"].changes

        def xong(_changes):
            self.dang_ghi = False
            r = kq["r"]
            if pham_vi != "am":
                for k, _moi, ghi_expr in viec:  # đã ghi: Expression chọn tay thành Expression hiện tại
                    if ghi_expr:
                        self.tay.pop(k, None)
            phan = []
            if pham_vi != "am":
                phan.append(f"Expression {r.so_expr} note")
            if pham_vi != "expr":
                phan.append(f"âm On/Kun, bộ {r.so_am} note")
            if r.so_them:
                phan.append(f"thêm {r.so_them} note")
            if r.so_tag:
                phan.append(f"gắn tag {r.so_tag} note")
            if r.css:
                phan.append("thêm CSS khối Âm On / Kun vào mẫu thẻ " + ", ".join(r.css))
            bao = "✓ Đã ghi: " + ", ".join(phan) + "."
            if r.loi:
                bao += " ⚠ " + "; ".join(r.loi) + "."
            if r.so_expr or r.so_them or r.so_tag or r.so_am or r.css:
                bao += " Hoàn tác: Edit > Undo."
            if self.da_dong:
                tooltip(bao, parent=mw)
                self.deleteLater()
                return
            self._ban(False)
            self._doc(bao)

        def loi(e):
            self.dang_ghi = False
            if self.da_dong:
                self.deleteLater()
                return
            self._ban(False)
            self.trang_thai.setText(f"Lỗi ghi: {e}")

        CollectionOp(parent=self, op=op).success(xong).failure(loi).run_in_background(initiator=self)

    def _khi_op(self, changes, handler):
        """Note đổi từ nơi khác (Browser, sync…) khi cửa sổ đang mở: nhắc quét lại."""
        if self.da_dong or handler is self or self.dang_doc or self.dang_ghi:
            return
        if changes.note_text or changes.notetype:
            self.trang_thai.setText("Collection vừa đổi ở nơi khác: bấm ↻ Quét lại để cập nhật bảng.")

    # ---------- đóng ----------

    def done(self, r):
        global _HOP
        if not self.da_dong:
            self.da_dong = True
            saveGeom(self, _TEN)
            saveSplitter(self.chia, _TEN)
            gui_hooks.operation_did_execute.remove(self._khi_op)
            if _HOP is self:
                _HOP = None
        super().done(r)
        if not (self.dang_doc or self.dang_ghi):
            self.deleteLater()
