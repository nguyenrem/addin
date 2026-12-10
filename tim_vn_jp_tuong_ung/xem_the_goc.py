"""Thẻ JP_KJ: bấm một dòng Note_ -> cửa sổ Preview của Anki hiện thẻ gốc (mẫu thẻ thật, mặt trước / sau), thay cho
mở Browser. Một cửa sổ dùng chung: bấm dòng khác thì đổi thẻ. Nút < >: lật mặt, rồi sang thẻ trước / sau (dòng gộp
nhiều note: "nid:1,2", mỗi note có thể nhiều thẻ)."""

from anki.utils import ids2str
from aqt import mw

_xem = None  # cửa sổ đang mở
_LOP = None


def _lop():
    """Lớp cửa sổ (con của MultiCardPreviewer, như Preview của Browser); tạo lần đầu dùng."""
    global _LOP
    if _LOP is not None:
        return _LOP
    from aqt.browser.previewer import MultiCardPreviewer

    class XemTheGoc(MultiCardPreviewer):
        def __init__(self, cids):
            self._cids, self._i, self._cu = list(cids), 0, 0
            super().__init__(parent=mw, mw=mw, on_close=self._da_dong)

        def doi(self, cids):
            """Đổi sang các thẻ khác (bấm một dòng khác khi cửa sổ đang mở)."""
            self._cids, self._i = list(cids), 0
            self.render_card()

        def card(self):
            if not self._cids or self.mw.col is None:
                return None
            try:
                return self.mw.col.get_card(self._cids[self._i])
            except Exception:  # thẻ đã bị xoá
                return None

        def card_changed(self):
            cid = self._cids[self._i] if self._cids else 0
            doi, self._cu = cid != self._cu, cid
            return doi

        def _on_prev_card(self):
            if self._i > 0:
                self._i -= 1
                self.render_card()

        def _on_next_card(self):
            if self._i < len(self._cids) - 1:
                self._i += 1
                self.render_card()

        def _should_enable_prev(self):
            return super()._should_enable_prev() or self._i > 0

        def _should_enable_next(self):
            return super()._should_enable_next() or self._i < len(self._cids) - 1

        def _render_scheduled(self):
            super()._render_scheduled()
            self._updateButtons()
            c = self.card()
            if c is not None:
                so = f" {self._i + 1}/{len(self._cids)}" if len(self._cids) > 1 else ""
                self.setWindowTitle(f"Thẻ gốc{so} · {c.note_type()['name']}")

        def _da_dong(self):
            global _xem
            if _xem is self:
                _xem = None

    _LOP = XemTheGoc
    return _LOP


def cac_the(nids):
    """cid các thẻ của note `nids`, theo thứ tự nids rồi thứ tự thẻ trong note."""
    thu_tu = {n: i for i, n in enumerate(nids)}
    hang = mw.col.db.all(f"select id, nid, ord from cards where nid in {ids2str(nids)}")
    return [cid for cid, nid, ord_ in sorted(hang, key=lambda h: (thu_tu.get(h[1], len(thu_tu)), h[2]))]


def xem(nids):
    """Mở cửa sổ xem thẻ gốc của note `nids` (đang mở thì đổi thẻ, đưa lên trước); False nếu không có thẻ nào."""
    global _xem
    cids = cac_the(nids)
    if not cids:
        return False
    if _xem is not None and getattr(_xem, "_open", False):
        _xem.doi(cids)
    else:
        _xem = _lop()(cids)
        _xem.open()
    _xem.raise_()
    _xem.activateWindow()
    return True
