"""Hộp "Làm trống trường": bảng các trường của note đã chọn (số note có nội dung, ví dụ); chọn một dòng rồi bấm nút.
Trường đang trống ở mọi note thì mờ, không chọn được. Cảnh báo khi trường là trường sắp xếp, hoặc xoá thì có thẻ trống
mặt trước. Enter / bấm đúp không làm gì: xoá phải bấm nút."""

import html

from aqt.qt import (
    QAbstractItemView,
    QDialog,
    QDialogButtonBox,
    QHeaderView,
    QLabel,
    QTableWidget,
    QTableWidgetItem,
    Qt,
    QVBoxLayout,
    qconnect,
)
from aqt.utils import restoreGeom, saveGeom

_TEN_KICH_THUOC = "lam_trong_truong"
_lan_truoc = ""  # trường chọn lần trước (trong phiên này): chọn sẵn


class HopLamTrong(QDialog):
    def __init__(self, parent, so_note, cac):
        """cac: [core.Truong]."""
        super().__init__(parent)
        self.setWindowTitle("Làm trống trường")
        self.cac = cac
        bo_cuc = QVBoxLayout(self)
        bo_cuc.addWidget(QLabel(f"<b>{so_note}</b> note đã chọn. Xoá nội dung của trường nào?"))
        self.bang = QTableWidget(len(cac), 3)
        self.bang.setHorizontalHeaderLabels(["Trường", "Note có nội dung", "Ví dụ"])
        self.bang.verticalHeader().hide()
        self.bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.bang.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.bang.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        for hang, t in enumerate(cac):
            for cot, chu in enumerate((t.ten, str(t.so_note), t.vi_du)):
                o = QTableWidgetItem(chu)
                if cot == 1:
                    o.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                if not t.so_note:
                    o.setFlags(Qt.ItemFlag.NoItemFlags)
                self.bang.setItem(hang, cot, o)
        self.bang.resizeColumnsToContents()
        self.bang.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Stretch)
        bo_cuc.addWidget(self.bang, 1)
        self.canh = QLabel()
        self.canh.setWordWrap(True)
        bo_cuc.addWidget(self.canh)
        nut = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        # không dùng AcceptRole: Qt tự lấy nút đó làm nút mặc định, Enter trong bảng là xoá luôn
        self.nut_xoa = nut.addButton("", QDialogButtonBox.ButtonRole.DestructiveRole)
        for n in nut.buttons():
            n.setAutoDefault(False)
        qconnect(self.nut_xoa.clicked, self.accept)
        qconnect(nut.rejected, self.reject)
        bo_cuc.addWidget(nut)
        qconnect(self.bang.itemSelectionChanged, self._doi_chon)
        self._doi_chon()
        self.resize(620, 460)
        restoreGeom(self, _TEN_KICH_THUOC)
        hang = next((i for i, t in enumerate(cac) if t.ten == _lan_truoc and t.so_note), None)
        if hang is not None:
            self.bang.selectRow(hang)

    def chon(self):
        """core.Truong đang chọn, None nếu chưa chọn."""
        hang = self.bang.selectionModel().selectedRows()
        return self.cac[hang[0].row()] if hang else None

    def _doi_chon(self):
        t = self.chon()
        self.nut_xoa.setEnabled(t is not None)
        # "&" trong chữ của nút là dấu phím tắt: viết đôi để hiện đúng tên
        self.nut_xoa.setText(f"Làm trống {t.ten.replace('&', '&&')} ({t.so_note} note)" if t else "Làm trống")
        canh = []
        if t and t.sap_xep:
            canh.append(f"{html.escape(t.ten)} là trường chính (chữ hiện trong Browser) của "
                        f"{html.escape(', '.join(t.sap_xep))}.")
        if t and t.the_trong:
            canh.append(f"{t.the_trong} thẻ sẽ trống mặt trước. Anki chưa xoá các thẻ đó, trừ khi chạy "
                        "Tools › Empty Cards.")
        self.canh.setText("<br>".join(f"<span style='color:#e53935'><b>⚠</b> {c}</span>" for c in canh))

    def done(self, r):
        global _lan_truoc
        saveGeom(self, _TEN_KICH_THUOC)
        if r and self.chon():
            _lan_truoc = self.chon().ten
        super().done(r)
