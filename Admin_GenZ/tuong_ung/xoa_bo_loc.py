"""Hộp "Xoá bộ thẻ lọc": liệt kê các bộ thẻ lọc add-on đã tạo, tích chọn rồi xoá (nút ở mọi tab).

Xoá bộ thẻ lọc không mất thẻ nào: thẻ về lại deck gốc với hạn ôn cũ (như nút Delete của Anki), hoàn tác được
bằng Edit > Undo. Bộ thẻ lọc add-on đã tạo = mọi bộ thẻ lọc trong deck_bo_loc (deck_cha, kể cả trong deck chứa
nhóm câu / kanji), và bộ thẻ lọc ở nơi khác có tên kiểu add-on đặt (hop_thoai_chung.doc_ten_bo_loc: "JP_08:30",
bản trước "JP_Mới_08:30", "Mới JP N2-5 08:30"), vd tạo trước khi có deck_bo_loc. Cột Tab: tab đã tạo bộ, add-on ghi nhớ
lúc tạo (hop_thoai_chung.ghi_tab; tên bản trước: nhiệm vụ trong tên). Deck thường không bao giờ được liệt kê. Nút "Cập nhật
nhóm câu…": đưa các bộ về đúng quy tắc hiện tại, vd chuyển thẻ đang nằm sai nhóm sau khi gắn tag, đổi tên kiểu cũ
(nhom_cau.cap_nhat)."""

import html
import time

import aqt
from anki.decks import DeckId
from aqt import colors, mw
from aqt.operations import CollectionOp
from aqt.qt import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    Qt,
    qconnect,
)
from aqt.theme import theme_manager
from aqt.utils import restoreGeom, saveGeom, tooltip

from .. import chung
from .hop_thoai_chung import cot_keo_duoc, deck_cha, doc_ten_bo_loc, du_ba_nut, gom_trong, luu_cot, tab_cua
from .nhom_cau import DON, GHEP, KANJI, NhomCau, cap_nhat

# nhiệm vụ (tab đã tạo bộ, hop_thoai_chung.VIEC) -> tên tab
# "Điểm": bộ do tab Tìm theo điểm (đã gộp vào Tìm tương ứng) tạo, có thể còn
TAB_CUA = {"Mới": "Tạo thẻ mới", "Tìm": "Tìm tương ứng", "Điểm": "Tìm theo điểm", "Nghe": "Tìm + Tạo (Nghe)",
           "GM": "Ngữ pháp", "Chia": "Chia thể", "Câu": "Câu"}
_COT_TICH, _COT_TEN, _COT_TAB, _COT_SO, _COT_TAO = range(5)
_TEN_KICH_THUOC = "tim_vn_jp_tuong_ung_xoa_bo_loc"


def bo_loc_da_tao():
    """[(did, tên đầy đủ, tên hiện, nhiệm vụ: Mới / Tìm / Điểm / Nghe…, "" = không rõ)] các bộ thẻ lọc add-on đã tạo,
    mới tạo trước; tên hiện bỏ phần deck_cha. Nhiệm vụ: trong tên bản trước, không có thì tab đã ghi nhớ (tab_cua)."""
    cha = deck_cha()
    tien_to = f"{cha}::" if cha else ""
    tabs = tab_cua(mw.col)
    kq = []
    for d in mw.col.decks.all_names_and_ids(include_filtered=True):
        if not mw.col.decks.is_filtered(d.id):
            continue
        la = d.name.rsplit("::", 1)[-1]
        trong_cha = bool(tien_to) and d.name[: len(tien_to)].casefold() == tien_to.casefold()
        doc = doc_ten_bo_loc(la)
        if trong_cha or doc:
            kq.append((d.id, d.name, d.name[len(tien_to):] if trong_cha else d.name,
                       (doc[1] if doc else "") or tabs.get(d.id, "")))
    return sorted(kq, key=lambda x: -x[0])  # id của deck = thời điểm tạo


def mo_xoa_bo_loc(parent, dau_ten):
    """Mở hộp xoá. dau_ten: nhiệm vụ của tab đang mở (Mới / Tìm / Điểm / Nghe…): các bộ tab đó đã tạo được tích sẵn."""
    if mw.col is not None:
        HopThoaiXoaBoLoc(parent, dau_ten).exec()


def _nut(chu, ham):
    nut = QPushButton(chu)
    nut.setAutoDefault(False)  # Enter không bấm nhầm nút Xoá
    qconnect(nut.clicked, ham)
    return nut


class HopThoaiXoaBoLoc(QDialog):
    """Bảng: ô tích (ô tích trên tiêu đề = chọn / bỏ cả, như cột lấy hết của tab Tạo thẻ mới), tên bộ thẻ lọc,
    tab đã tạo, số thẻ còn trong bộ, lúc tạo; bộ mới tạo ở trên."""

    def __init__(self, parent, dau_ten):
        super().__init__(parent)
        du_ba_nut(self)
        from .tab_the_moi import _DauCot, _o_giua  # nạp ở đây: tab_the_moi cũng nạp module này

        self._o_giua = _o_giua
        self.dau_ten = dau_ten
        self.dids = []  # did theo từng dòng
        self.o_tich = {}  # did -> QCheckBox
        self.da_tich = None  # did đang tích trước lần nạp lại; None = lần đầu: tích các bộ của tab đang mở
        self.setWindowTitle("Xoá bộ thẻ lọc")
        cha = deck_cha()
        gioi_thieu = QLabel(
            "Các bộ thẻ lọc add-on đã tạo"
            + (f" (trong <b>{html.escape(cha)}</b>)" if cha else "")
            + f", đã tích sẵn các bộ của tab <b>{html.escape(TAB_CUA.get(dau_ten, ''))}</b>. "
            "Xoá bộ thẻ lọc không mất thẻ: thẻ về lại deck gốc với hạn ôn cũ; hoàn tác được bằng Edit > Undo. "
            "Nháy đúp một dòng để xem thẻ trong Browser."
        )
        gioi_thieu.setWordWrap(True)

        self.bang = QTableWidget(0, 5)
        self.dau = _DauCot(self.bang)
        self.bang.setHorizontalHeader(self.dau)
        self.bang.setHorizontalHeaderLabels(["", "Bộ thẻ lọc", "Tab", "Số thẻ", "Tạo lúc"])
        self.bang.horizontalHeaderItem(_COT_TICH).setToolTip("Chọn / bỏ chọn mọi bộ")
        self.bang.horizontalHeaderItem(_COT_SO).setToolTip("Số thẻ còn trong bộ thẻ lọc; 0 = trống (đã học hết)")
        qconnect(self.dau.bam_tich, self._bam_dau_cot)
        self.bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bang.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.bang.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # không vẽ khung ô đang chọn
        self.bang.verticalHeader().hide()
        cot_keo_duoc(self.bang, "xoa_bo_loc", [34, 300, 140, 70, 130], gian_cot_cuoi=True)
        if theme_manager.night_mode:  # như BangChon._vien_o_tich: nền tối thì viền ô tích đậm cho rõ
            vien = theme_manager.var(colors.BORDER_STRONG)
            self.bang.setStyleSheet(f"QCheckBox::indicator {{ border-color: {vien}; }}")
        qconnect(self.bang.cellDoubleClicked, self._xem)

        self.trong = QLabel("Không có bộ thẻ lọc nào add-on đã tạo.")
        self.nut_xoa = _nut("Xoá", self._xoa)
        nut_dong = _nut("Đóng", self.reject)
        hang_nut = QHBoxLayout()
        nc = NhomCau()
        # gắn tag sau khi tạo bộ, bộ tên kiểu cũ: đưa về đúng quy tắc hiện tại, không phải xoá rồi tạo lại
        nut_nhom = _nut("Cập nhật nhóm câu…", lambda: cap_nhat(self, xong=lambda: chung.con_song(self) and self._nap()))
        nut_nhom.setToolTip(
            "Đưa các bộ đã tạo về đúng quy tắc hiện tại, không phải xoá rồi tạo lại bộ:\n"
            + (f"• sau khi gắn tag {', '.join(nc.tag_don) or '-'} (từ đơn) hoặc {', '.join(nc.tag_ghep) or '-'} "
               f"(câu đơn, câu dài): thẻ nằm sai nhóm chuyển sang bộ cùng tên trong {nc.ten_deck(DON)} / "
               f"{nc.ten_deck(GHEP)};\n" if nc.bat else "")
            + "• bộ tên kiểu cũ (Mới JP N2-5 08:30, JP_Mới_08:30) đổi tên: JP_08:30"
            + (f";\n• bộ thẻ kanji vào {nc.ten_deck(KANJI)}." if nc.ten_deck(KANJI) else ".")
        )
        hang_nut.addWidget(nut_nhom)
        hang_nut.addStretch()
        hang_nut.addWidget(self.nut_xoa)
        hang_nut.addWidget(nut_dong)

        bo_cuc = QVBoxLayout(self)
        bo_cuc.addWidget(gioi_thieu)
        bo_cuc.addWidget(self.bang, 1)
        bo_cuc.addWidget(self.trong)
        bo_cuc.addLayout(hang_nut)
        self.resize(740, 420)
        restoreGeom(self, _TEN_KICH_THUOC)
        self._nap()
        nut_dong.setFocus()  # không để nút Xoá nhận phím Space ngay khi mở

    def _nap(self):
        """Đọc lại các bộ thẻ lọc; giữ dấu tích của các bộ còn lại."""
        ds = bo_loc_da_tao()
        bay_gio = time.time() * 1000
        self.dids = [did for did, *_ in ds]
        self.o_tich = {}
        self.bang.setRowCount(0)  # bỏ cả các ô tích cũ
        self.bang.setRowCount(len(ds))
        for hang, (did, ten_du, ten, dau) in enumerate(ds):
            o = QCheckBox()
            o.setChecked(did in self.da_tich if self.da_tich is not None else dau == self.dau_ten)
            qconnect(o.toggled, self._dem_tich)
            self.o_tich[did] = o
            self.bang.setCellWidget(hang, _COT_TICH, self._o_giua(o))
            o_ten = QTableWidgetItem(ten)
            o_ten.setToolTip(ten_du)
            o_so = QTableWidgetItem()
            o_so.setData(Qt.ItemDataRole.DisplayRole, mw.col.decks.card_count(DeckId(did), include_subdecks=False))
            # id của deck mới tạo là thời điểm tạo (ms)
            tao = time.strftime("%Y-%m-%d %H:%M", time.localtime(did / 1000)) if 10**12 < did <= bay_gio else ""
            for cot, o_bang in (
                (_COT_TEN, o_ten),
                (_COT_TAB, QTableWidgetItem(TAB_CUA.get(dau, ""))),
                (_COT_SO, o_so),
                (_COT_TAO, QTableWidgetItem(tao)),
            ):
                self.bang.setItem(hang, cot, o_bang)
        self.trong.setVisible(not ds)
        self._dem_tich()

    def _dids_tich(self):
        return [did for did, o in self.o_tich.items() if o.isChecked()]

    def _dem_tich(self, *_):
        n, tat_ca = len(self._dids_tich()), len(self.o_tich)
        self.nut_xoa.setText(f"Xoá {n} bộ thẻ lọc" if n else "Xoá")
        self.nut_xoa.setEnabled(bool(n))
        if tat_ca and n == tat_ca:
            trang_thai = Qt.CheckState.Checked
        elif n:
            trang_thai = Qt.CheckState.PartiallyChecked
        else:
            trang_thai = Qt.CheckState.Unchecked
        self.dau.dat_tich(_COT_TICH, trang_thai)

    def _bam_dau_cot(self, cot):
        """Ô tích trên tiêu đề: chưa tích hết thì tích cả, đã tích hết thì bỏ cả."""
        if cot != _COT_TICH:
            return
        bat = not all(o.isChecked() for o in self.o_tich.values())
        for o in self.o_tich.values():
            o.blockSignals(True)
            o.setChecked(bat)
            o.blockSignals(False)
        self._dem_tich()

    def _xem(self, hang, _cot):
        did = self.dids[hang]
        if not mw.col.decks.card_count(DeckId(did), include_subdecks=False):
            tooltip("Bộ thẻ lọc này trống.", parent=self)
            return
        aqt.dialogs.open("Browser", mw).search_for(f"did:{did}")

    def _xoa(self):
        dids = [DeckId(did) for did in self._dids_tich()]
        if not dids:
            return
        self.da_tich = set(dids)

        def xong(_):
            tooltip(
                f"Đã xoá {len(dids)} bộ thẻ lọc, thẻ về lại deck gốc.<br>Hoàn tác: Edit > Undo.",
                period=5000,
                parent=chung.song(self),
            )
            if chung.con_song(self):
                self._nap()

        # bộ thẻ lọc: Anki trả thẻ về deck gốc rồi xoá bộ (không xoá thẻ); deck gom (VN+LS) không còn bộ nào: xoá luôn
        CollectionOp(self, lambda col: col.decks.remove(dids + gom_trong(col, dids))).success(xong).run_in_background()

    def done(self, r):
        luu_cot(self.bang, "xoa_bo_loc")
        saveGeom(self, _TEN_KICH_THUOC)
        super().done(r)
