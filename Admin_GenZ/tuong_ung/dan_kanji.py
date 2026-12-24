"""Tab "Tạo thẻ mới", phần "Bộ JP_KJ từ danh sách": dán từ vựng / chữ kanji vào ô (hoặc chọn note trong Browser,
chuột phải > "Tạo bộ JP_KJ từ note đã chọn") -> một bộ thẻ lọc riêng gồm thẻ kanji (JP_KJ) của mọi chữ kanji trong đó.
- Chữ: các chữ của note chọn trong Browser (note kanji: chữ của nó; note khác: chữ kanji trong trường từ), rồi mọi chữ
  kanji trong ô dán; theo thứ tự, không trùng.
- Từ đang ôn (khối đầu Note_ của thẻ kanji, ✎ KJ): note chọn trong Browser không phải note kanji, và note từ (note
  trong hệ thống: thẻ JP_VN / VN_JP / JP_LS, loai.py) khớp một dòng dán: so trường truong_tu / truong_doc_tu với dòng, bỏ thẻ HTML, furigana [..], dấu cách;
  cả dòng không khớp thì thử từng đoạn có chữ kanji (ngăn bởi 、・, ; / và dấu cách). Chữ không có từ đang ôn: Note_
  chỉ có nhóm liên quan, âm thanh lấy của nhóm đó (kanji.ke_hoach).
- Thẻ kanji: chỉ thẻ thoả ô Điều kiện của tab (lần Đếm lại gần nhất, như bảng; vd Mới hoặc đến hạn), trừ suspend/bury.
- Tạo bộ: như bộ thẻ kanji của các tab khác (tên "JP_1_08:30", Build xong tự thêm bộ đôi "JP_2_08:30")
  nhưng nằm riêng trong deck kanji_pick_deck (NhomCau.trong_pick, vd "1. JP_KJ::JP_KJ-Pick::JP_1_08:30"); thẻ đang ở bộ thẻ lọc
  khác được đưa về deck gốc trước (mo_tao_bo_loc). ✎ KJ: theo ô ✎ KJ của tab (kể cả khi ô đó tắt vì ô tách không kèm
  thẻ kanji); nhóm liên quan: theo nút ★ của tab.
- Danh sách đã lưu (ds_kanji): nút "Lưu…" lưu nội dung ô thành danh sách có tên; "Đã lưu…" mở các danh sách đã lưu +
  lịch sử (mỗi lần Tạo bộ JP_KJ… tự lưu các mục đã dùng): sửa, xoá, đưa vào ô, bốc ngẫu nhiên N mục."""

import html
import re
import unicodedata

import aqt
from anki.errors import SearchError
from anki.utils import ids2str
from aqt import mw
from aqt.qt import QHBoxLayout, QLabel, QPlainTextEdit, QPushButton, QTimer, QVBoxLayout, QWidget, qconnect

from . import ds_kanji

from .hop_thoai_chung import KJ_1, KJ_2, MAU_CANH_NHAT, cac_loai, canh_bao, noi_canh_bao, so_the_doi
from .hop_thoai_chung import tao_nhieu_bo_loc, ten_bo_loc
from .kanji import _RE_KANJI, _vi_tri, chu_kanji, ham_dien, ke_hoach, loc_dieu_kien, xem_truoc
from .loai import dk_tu
from ..chung.truong import vi_tri_nguon

_RE_THE = re.compile(r"<[^>]*>")
_RE_FURI = re.compile(r"\[[^\]]*\]")
_RE_DONG = re.compile(r"[\r\n\t]+")
_RE_DOAN = re.compile(r"[、・,，;；/／\s]+")


def khoa_dan(chu):
    """Khoá so một dòng dán với trường từ: bỏ thẻ HTML, furigana [..], mọi dấu cách; NFKC (chữ toàn / nửa bề rộng)."""
    chu = _RE_FURI.sub("", html.unescape(_RE_THE.sub("", chu or "")))
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", chu))


def chi_muc(c):
    """{khoá (khoa_dan): [nid]} của mọi note từ (loai.dk_tu), theo trường truong_tu và
    truong_doc_tu."""
    nids = mw.col.find_notes(dk_tu(c)) if cac_loai(c) else []
    ten = [t for t in (c.get("truong_tu") or "Japan", c.get("truong_doc_tu") or "Expression") if t]
    kq, vi_tri = {}, {}
    if not nids:
        return kq
    for nid, mid, flds in mw.col.db.all(f"select id, mid, flds from notes where id in {ids2str(nids)}"):
        if mid not in vi_tri:
            vi_tri[mid] = [i for i in (_vi_tri(mid, t) for t in ten) if i is not None]
        cac = flds.split("\x1f")
        for khoa in dict.fromkeys(khoa_dan(cac[i]) for i in vi_tri[mid] if i < len(cac)):
            if khoa:
                kq.setdefault(khoa, []).append(nid)
    return kq


def doc_dan(van_ban, muc):
    """Các dòng có chữ kanji của ô dán: ([(dòng, [nid note từ khớp])], [dòng không khớp]). muc: chi_muc."""
    khop, khong = [], []
    for dong in _RE_DONG.split(van_ban or ""):
        dong = dong.strip()
        if not _RE_KANJI.search(dong):
            continue
        ns = muc.get(khoa_dan(dong))
        if not ns:
            ns = [n for doan in _RE_DOAN.split(dong) if _RE_KANJI.search(doan) for n in muc.get(khoa_dan(doan), ())]
        if ns:
            khop.append((dong, list(dict.fromkeys(ns))))
        else:
            khong.append(dong)
    return khop, khong


class DanKanji(QWidget):
    """Ô dán + nút tạo bộ JP_KJ (xem đầu module). kanji: các KanjiKem của tab; kieu(): khoá ✎ KJ; nhom_cau: NhomCau;
    dieu_kien() -> câu tìm thẻ kanji phải thoả ("" = mọi thẻ)."""

    def __init__(self, c, kanji, kieu, nhom_cau, dieu_kien=None):
        super().__init__()
        self.c, self.kanji, self.kieu, self.nhom_cau = c, kanji, kieu, nhom_cau
        self.dieu_kien = dieu_kien or (lambda: "")
        self.muc = None  # chi_muc, đọc khi cần; lam_moi() đọc lại
        self.tu_browser, self.chu_browser = [], []  # note chọn trong Browser: nid note từ, chữ của note kanji
        self.o = QPlainTextEdit()
        self.o.setPlaceholderText(
            "Dán từ vựng / câu (mỗi dòng một từ) hoặc chữ kanji, vd: 食べる ⏎ 日本語 ⏎ 一二三四. Từ khớp note từ thì "
            "vào nhóm Đang ôn của thẻ kanji. Trong Browser: chuột phải > Tạo bộ JP_KJ từ note đã chọn."
        )
        self.o.setFixedHeight(self.o.fontMetrics().lineSpacing() * 3 + 12)
        self.cho = QTimer(self)
        self.cho.setSingleShot(True)
        self.cho.setInterval(400)
        qconnect(self.cho.timeout, self.cap_nhat)
        qconnect(self.o.textChanged, self.cho.start)
        self.nhan_browser = QLabel()
        self.nut_bo_browser = QPushButton("Bỏ")
        self.nut_bo_browser.setToolTip("Bỏ các note đã chọn trong Browser khỏi danh sách")
        self.nut_tao = QPushButton("Tạo bộ JP_KJ…")
        self.nut_xem = QPushButton("Xem")
        self.nut_xem.setToolTip("Mở trong Browser các thẻ kanji sẽ vào bộ thẻ lọc")
        self.nut_luu = QPushButton("Lưu…")
        self.nut_luu.setToolTip("Lưu nội dung ô thành một danh sách có tên")
        self.nut_da_luu = QPushButton("Đã lưu…")
        self.nut_da_luu.setToolTip("Danh sách đã lưu + lịch sử (tự lưu mỗi lần Tạo bộ JP_KJ…): sửa, xoá, đưa vào ô, "
                                   "bốc ngẫu nhiên N mục")
        for nut, ham in ((self.nut_bo_browser, self._bo_browser), (self.nut_tao, self._tao), (self.nut_xem, self._xem),
                         (self.nut_luu, lambda: ds_kanji.hoi_luu(self.window(), self.o.toPlainText())),
                         (self.nut_da_luu, self._da_luu)):
            nut.setAutoDefault(False)
            qconnect(nut.clicked, ham)
        self.tom = QLabel()
        self.tom.setWordWrap(True)
        self._canh = {}  # khoá câu báo -> hàm trả [cid] (noi_canh_bao)
        noi_canh_bao(self.tom, lambda: self._canh)

        hang_browser = QHBoxLayout()
        hang_browser.addWidget(self.nhan_browser)
        hang_browser.addWidget(self.nut_bo_browser)
        hang_browser.addStretch()
        cot_nut = QVBoxLayout()
        cot_nut.addWidget(self.nut_tao)
        cot_nut.addWidget(self.nut_xem)
        hang_luu = QHBoxLayout()
        hang_luu.addWidget(self.nut_luu)
        hang_luu.addWidget(self.nut_da_luu)
        cot_nut.addLayout(hang_luu)
        cot_nut.addStretch()
        hang = QHBoxLayout()
        hang.addWidget(self.o, 1)
        hang.addLayout(cot_nut)
        bo_cuc = QVBoxLayout(self)
        bo_cuc.setContentsMargins(0, 6, 0, 0)
        bo_cuc.addWidget(QLabel("<b>Bộ JP_KJ từ danh sách</b> (thẻ kanji của mọi chữ kanji dưới đây, thoả ô Điều kiện, "
                                "một bộ riêng):"))
        bo_cuc.addLayout(hang_browser)
        bo_cuc.addLayout(hang)
        bo_cuc.addWidget(self.tom)
        self.cap_nhat()

    def _cac_k(self):
        return [k for k in self.kanji if k.co()]

    def lam_moi(self):
        """Đọc lại note (note mới thêm, sửa) ở lần tính sau."""
        self.muc = None

    def dat_note(self, nids):
        """Thêm các note chọn trong Browser (xem đầu module)."""
        cac = self._cac_k()
        for n in nids:
            chu = next((ch for ch in (k.la_note_kanji(n) for k in cac) if ch), None)
            if chu:
                if chu not in self.chu_browser:
                    self.chu_browser.append(chu)
            elif n not in self.tu_browser:
                self.tu_browser.append(n)
        self.cap_nhat()

    def _bo_browser(self):
        self.tu_browser, self.chu_browser = [], []
        self.cap_nhat()

    def tinh(self):
        """(các chữ, [nid từ đang ôn], [(dòng, [nid])] khớp, [dòng không khớp], [(KanjiKem, [cid thẻ kanji thoả điều
        kiện], [chữ chưa có note kanji], [chữ có thẻ mà không thẻ nào thoả điều kiện])]). Điều kiện lỗi: SearchError."""
        if self.muc is None:
            self.muc = chi_muc(self.c) if mw.col is not None else {}
        van_ban = self.o.toPlainText()
        khop, khong = doc_dan(van_ban, self.muc)
        cac = self._cac_k()
        don = cac[0].tu_don if cac else list  # JP-KJ chỉ lấy từ đơn (KanjiKem.tu_don)
        tu = don([*self.tu_browser, *(n for _, ns in khop for n in ns)])
        chu_tu = [ch for n in (don(self.tu_browser) if cac else ()) for ch in cac[0].chu_cua(n)]
        chu = list(dict.fromkeys([*self.chu_browser, *chu_tu, *chu_kanji(van_ban)]))
        the, dk = [], self.dieu_kien()
        for k in cac:
            _, cids, thieu = k.kem_chu(chu)
            thoa = loc_dieu_kien(cids, dk)
            co = set(thoa)
            bo = [ch for ch in chu if (t := k.kem_chu([ch])[1]) and not co.intersection(t)]
            the.append((k, thoa, thieu, bo))
        return chu, tu, khop, khong, the

    def cap_nhat(self):
        self.cho.stop()
        co_browser = bool(self.tu_browser or self.chu_browser)
        self.nhan_browser.setText(f"Từ Browser: <b>{len(self.tu_browser)}</b> note từ, "
                                  f"<b>{len(self.chu_browser)}</b> note kanji")
        self.nhan_browser.setVisible(co_browser)
        self.nut_bo_browser.setVisible(co_browser)
        if mw.col is None:
            return
        if not self._cac_k():
            self.tom.setText("Chưa có loại thẻ kanji: đặt tag_jp_kj trong config.")
            self.nut_tao.setEnabled(False)
            self.nut_xem.setEnabled(False)
            return
        try:
            chu, tu, khop, khong, the = self.tinh()
        except SearchError as e:
            self.tom.setText(f"<span style='color:#e53935'>Điều kiện bị lỗi: {html.escape(str(e))}</span>")
            self.tom.setToolTip("")
            self.nut_tao.setEnabled(False)
            self.nut_xem.setEnabled(False)
            return
        so_the = sum(len(t) for _, t, _, _ in the)
        self.nut_tao.setEnabled(so_the > 0)
        self.nut_xem.setEnabled(so_the > 0)
        if not chu:
            self.tom.setText("<small>Chưa có chữ kanji nào.</small>")
            self.tom.setToolTip("")
            return
        phan = [f"<b>{len(chu)}</b> chữ kanji → " + ", ".join(
            f"<b>{len(t)} thẻ {KJ_1}</b> + <b>{so_the_doi(t)} thẻ {KJ_2}</b>" for _, t, _, _ in the)]
        thieu = list(dict.fromkeys(ch for _, _, th, _ in the for ch in th))
        bo = list(dict.fromkeys(ch for _, _, _, b in the for ch in b))
        if bo:  # bấm: thẻ kanji của các chữ đó
            phan.append(canh_bao(f"không thoả điều kiện: {html.escape(' '.join(bo[:20]))}{' …' if len(bo) > 20 else ''}",
                                 "bo", MAU_CANH_NHAT))
        if thieu:  # bấm: thẻ của các note từ (Browser, dòng dán) có các chữ đó
            phan.append(canh_bao(f"chưa có thẻ: {html.escape(' '.join(thieu[:20]))}{' …' if len(thieu) > 20 else ''}",
                                 "thieu"))
        nids_tu = [*self.tu_browser, *(n for _, ns in khop for n in ns)]
        self._canh = {"bo": lambda: [c for k, *_ in the for c in k.kem_chu(bo)[1]],
                      "thieu": lambda: self._the_co_chu(nids_tu, thieu)}
        so_dong = len(khop) + len(khong)
        phan.append(f"Đang ôn: <b>{len(tu)}</b> từ đơn" + (f" (khớp {len(khop)}/{so_dong} dòng)" if so_dong else ""))
        dong_goi = []
        kieu = self.kieu()
        for k, t, _, _ in the:
            chu_kh, dong = xem_truoc(ke_hoach(k, tu, t, kieu) if t else None)
            if chu_kh:
                phan[-1] += chu_kh
            dong_goi += dong
        if khong:
            dong_goi = [f"Dòng không khớp note từ nào ({len(khong)}): chỉ lấy chữ kanji", *khong[:30],
                        *(["…"] if len(khong) > 30 else []), *dong_goi]
        if bo:
            dong_goi = [f"Chữ có thẻ kanji mà không thẻ nào thoả ô Điều kiện ({len(bo)}; không vào bộ): {' '.join(bo)}",
                        *dong_goi]
        if thieu:
            dong_goi = [f"Chữ chưa có thẻ kanji ({len(thieu)}): {' '.join(thieu)}", *dong_goi]
        self.tom.setText(" · ".join(phan))
        self.tom.setToolTip("\n".join(dong_goi))

    def _the_co_chu(self, nids, chu):
        """Thẻ của các note từ `nids` có chữ kanji trong `chu` (câu "chưa có thẻ")."""
        cac, chu = self._cac_k(), set(chu)
        if not cac or not nids:
            return []
        k = cac[0]
        k._doc_tu(list(dict.fromkeys(nids)))
        co = [n for n in dict.fromkeys(nids) if chu.intersection(k.chu_cua(n))]
        return mw.col.db.list(f"select id from cards where nid in {ids2str(co)} order by nid, ord") if co else []

    def noi_dung(self):
        """Các mục đang dùng, mỗi dòng một mục (lưu lịch sử): chữ của note kanji, từ của note từ chọn trong Browser
        (trường truong_tu, kiểu note không có thì trường sắp xếp; bỏ HTML / furigana), rồi các dòng của ô."""
        dong = list(self.chu_browser)
        for n in self.tu_browser:
            try:
                note = mw.col.get_note(n)
            except Exception:  # note đã bị xoá
                continue
            i = vi_tri_nguon(note.note_type(), self.c.get("truong_tu") or "Japan")
            if i:
                dong.append(khoa_dan(note.fields[i[0]]))
        return "\n".join([*dong, self.o.toPlainText()])

    def _dat(self, noi_dung, them):
        """Đặt danh sách vào ô (them: thêm vào cuối, giữ chữ đang có)."""
        cu = self.o.toPlainText().rstrip()
        self.o.setPlainText(f"{cu}\n{noi_dung}" if them and cu else noi_dung)

    def _da_luu(self):
        ds_kanji.HopDanhSach(self.window(), self.o.toPlainText, self._dat).exec()

    def _xem(self):
        cids = [c for _, t, _, _ in self.tinh()[4] for c in t]
        if cids:
            aqt.dialogs.open("Browser", mw).search_for(f"cid:{','.join(map(str, cids))}")

    def _tao(self):
        if mw.col is None:
            return
        for k in self._cac_k():
            k.lam_moi()
        self.lam_moi()
        _, tu, _, _, the = self.tinh()
        try:
            ds_kanji.them_lich_su(self.noi_dung())
        except OSError:
            pass  # không ghi được lịch sử: vẫn tạo bộ
        kieu, cac_bo = self.kieu(), []
        for k, t, _, _ in the:
            if t:
                ten = self.nhom_cau.trong_pick(ten_bo_loc(k.ngan))
                cac_bo.append((f"cid:{','.join(map(str, t))}", ten, ham_dien([k], tu, t, kieu, self.window(),
                                                                             theo_the=False)))
        tao_nhieu_bo_loc(cac_bo, parent=self.window(), viec="Mới")
        self.cap_nhat()
