"""Hộp "Mở âm thanh theo trường": các trường có âm thanh ([sound:]) trong note của các thẻ đã chọn, kèm số file; tích
trường muốn lấy rồi "Mở bằng Audacity". Lựa chọn lưu ở config audacity.truong, lần sau tích sẵn."""

from aqt.qt import (QDialog, QDialogButtonBox, QLabel, QListWidget, QListWidgetItem, Qt, QVBoxLayout, qconnect)


class HopTruong(QDialog):
    def __init__(self, parent, so_the, cac_truong, da_chon):
        """cac_truong: [(tên trường, số file)]; da_chon: tên trường lần trước (không có trường nào trong đó: tích hết)."""
        super().__init__(parent)
        self.setWindowTitle("Mở âm thanh theo trường")
        bo_cuc = QVBoxLayout(self)
        bo_cuc.addWidget(QLabel(f"{so_the} thẻ. Lấy âm thanh của các trường:"))
        self.ds = QListWidget()
        tich = {t for t, _ in cac_truong} & set(da_chon) or {t for t, _ in cac_truong}
        for ten, so in cac_truong:
            o = QListWidgetItem(f"{ten}  ({so} file)")
            o.setData(Qt.ItemDataRole.UserRole, ten)
            o.setFlags(o.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            o.setCheckState(Qt.CheckState.Checked if ten in tich else Qt.CheckState.Unchecked)
            self.ds.addItem(o)
        self.ds.setMinimumWidth(320)
        # cao vừa đủ các trường (tối đa 12 dòng, nhiều hơn thì cuộn)
        self.ds.setFixedHeight(self.ds.sizeHintForRow(0) * min(self.ds.count(), 12) + 2 * self.ds.frameWidth() + 2)
        bo_cuc.addWidget(self.ds)
        nut = QDialogButtonBox(QDialogButtonBox.StandardButton.Cancel)
        self.nut_mo = nut.addButton("Mở bằng Audacity", QDialogButtonBox.ButtonRole.AcceptRole)
        self.nut_mo.setDefault(True)
        qconnect(nut.accepted, self.accept)
        qconnect(nut.rejected, self.reject)
        qconnect(self.ds.itemChanged, lambda _o: self.nut_mo.setEnabled(bool(self.chon())))
        qconnect(self.ds.itemDoubleClicked, self._chi_mot)
        bo_cuc.addWidget(nut)
        self.ds.setToolTip("Bấm đúp một trường: chỉ lấy trường đó, mở luôn")
        self.nut_mo.setEnabled(bool(self.chon()))

    def chon(self):
        """Tên các trường đang tích, theo thứ tự trong danh sách."""
        return [self.ds.item(i).data(Qt.ItemDataRole.UserRole) for i in range(self.ds.count())
                if self.ds.item(i).checkState() == Qt.CheckState.Checked]

    def _chi_mot(self, o):
        for i in range(self.ds.count()):
            self.ds.item(i).setCheckState(Qt.CheckState.Checked if self.ds.item(i) is o else Qt.CheckState.Unchecked)
        self.accept()
