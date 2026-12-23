"""Admin_GenZ > Tạo thẻ > "Sinh thẻ...": thêm thẻ JP_VN / VN_JP / JP_LS còn thiếu của mỗi note từ, kèm note thẻ
kanji (JP_KJ) cho chữ kanji chưa có thẻ.
Browser: nút "Sinh thẻ" trên thanh menu (trước Help) và chuột phải > "Sinh thẻ cho note đã chọn": như trên nhưng chỉ
các note đang chọn, chữ kanji của mọi note đó, kiểu note nào cũng được (vd Japanese_VB; chưa chọn gì: cả bộ sưu
tập, chữ kanji chỉ của note từ).

Một note từ (các kiểu kieu_note_tu, mặc định Japanese_JP-VN + Japanese_Sentence; loai.py) là một câu, ba loại thẻ. Note cần sinh:
- note trong hệ thống (trường VN_JP / JP_LS có dữ liệu) còn thiếu thẻ loại nào;
- note của kiểu đó mang tag loại (vd JP_VN: import mới gắn tag JP_VN), chưa vào hệ thống.
Sinh = điền "1" vào trường điều khiển của loại thiếu (VN_JP, JP_LS; thẻ JP_VN luôn có), Anki tự sinh thẻ; bỏ tag loại
(JP_VN, VN_JP, JP_LS và tag con) của note. Thẻ mới vào deck: sinh_the_deck {loại: deck} nếu có; không thì theo cách
các note đủ loại đang xếp: thẻ có sẵn của note ở deck nào thì thẻ mới vào deck mà loại đó hay ở nhất trong các note đủ
loại có thẻ cùng loại, cùng deck với nó (vd JP_VN ở N2-N3 -> VN_JP vào N2-N3, JP_LS vào Japanese_LS); không có note
nào như thế thì deck nhiều thẻ nhất của loại đó.
Không sinh, chỉ báo (bấm để xem trong Browser): note kiểu khác mang tag loại (import vào kiểu note từ thì sinh được).
Chữ kanji trong trường từ (truong_tu; kiểu note không có thì trường sắp xếp, chung.truong, vd V-辞 của
Japanese_VB) của các note đó chưa có note thẻ kanji: thêm bằng add-on Thẻ kanji
(kanji.them.ghi: Japan = chữ, Expression, tag, deck theo config của add-on đó), Expression đề xuất theo âm
KANJIDIC2, sửa được trong bảng. Tất cả một bước hoàn tác "Sinh thẻ". Không có gì để làm thì chỉ báo, không mở hộp.
Import: import vào kiểu note từ, gắn tag JP_VN, rồi bấm Sinh thẻ.
"""

import html
import re
from collections import Counter
from typing import NamedTuple

from anki.collection import OpChanges
from anki.decks import DeckId
from anki.utils import ids2str
from aqt import colors, mw
from aqt.operations import CollectionOp, QueryOp
from aqt.qt import (
    QAbstractItemView,
    QCheckBox,
    QColor,
    QDialog,
    QFont,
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
from ..chung.truong import vi_tri_nguon
from .hop_thoai_chung import cac_loai, chu_thuan, cot_keo_duoc, du_ba_nut, luu_cot, mo_browser
from .kanji import KanjiKem, addon_the_kanji
from .loai import TRUONG_DK, cac_kieu, cac_kieu_tu, dk_he_thong, kieu_tu, mid_tu, ord_theo_kieu

TEN_HOAN_TAC = "Sinh thẻ"
_TEN_KICH_THUOC = "tim_vn_jp_tuong_ung_sinh_the"
_LOI_ADDON_KJ = "Phần Thẻ kanji (Admin_GenZ/kanji) không nạp được: không thêm được note thẻ kanji."
_DO = QColor("#e53935")  # chữ đỏ như tab Nghe
_RE_FURI = re.compile(r"\[[^\]]*\]")  # furigana 会[あ]う


class Them(NamedTuple):
    """Một loại thẻ sẽ thêm cho một note."""

    tag: str  # loại, vd VN_JP
    did: int  # deck; 0 = deck tên `deck` chưa có, tạo lúc ghi
    deck: str  # tên deck
    loi: str  # "" hoặc lý do không thêm được


class Cau(NamedTuple):
    nid: int  # note từ
    co: list  # các loại đã có thẻ, theo thứ tự loại
    them: list  # [Them] mỗi loại còn thiếu
    chu: str  # trường từ của note (chữ thuần)
    tag: list  # tag loại của note sẽ bỏ


class ChuKanji(NamedTuple):
    chu: str
    expr: str  # Expression đề xuất (kanji.them.expression_chu)
    cau: list  # [nid] các note câu có chữ này, mới trước
    vi_du: str  # trường từ của note câu đầu tiên


class KeHoach(NamedTuple):
    loai: list  # các loại theo thứ tự config
    so_cau: int  # số note từ đã xét (trong hệ thống + mang tag loại)
    cau: list  # [Cau] các note cần sinh, note mới thêm trước
    kanji: list  # [ChuKanji] chữ chưa có note thẻ kanji
    kanji_loi: str  # "" hoặc lý do không có bước thêm thẻ kanji
    khac_kieu: list  # [nid] note kiểu khác mang tag loại
    loi: str = ""  # lỗi chung (vd chưa có kiểu note từ): không sinh được gì
    chon: int = 0  # số note đã chọn trong Browser; 0 = cả bộ sưu tập
    so_chu: int = 0  # số chữ kanji khác nhau trong các note đã xét (có thẻ hay chưa)

    def co_viec(self):
        """Có gì để sinh hoặc để báo (mở hộp) không."""
        return bool(self.cau or self.kanji or self.khac_kieu)


def _chu(col, c, nid):
    """Trường từ của note (truong_tu; kiểu note không có thì trường sắp xếp, chung.truong), chữ thuần, bỏ furigana
    (vd V-辞 của Japanese_VB: 会[あ]う -> 会う)."""
    note = col.get_note(nid)
    i = (vi_tri_nguon(note.note_type(), c.get("truong_tu") or "") or [0])[0]
    return chu_thuan(_RE_FURI.sub("", note.fields[i]))


def la_tag_loai(tag, loai):
    """Tag `tag` là tag loại (một trong `loai`, hoặc tag con của nó, vd JP_VN::N2), không phân biệt hoa thường."""
    t = tag.casefold()
    return any(t == l.casefold() or t.startswith(l.casefold() + "::") for l in loai)


def _the_cua(col, c, nids, loai):
    """{nid: {loại: (cid, did deck gốc)}} các thẻ thuộc `loai` của các note `nids` (thẻ đang trong bộ thẻ lọc: deck
    trước khi vào bộ). ord của loại thẻ theo kiểu note của từng note."""
    ord_ = {mid: {o: l for l, o in m.items() if l in loai} for mid, m in ord_theo_kieu(c, col).items()}
    kq = {n: {} for n in nids}
    if nids:
        for cid, nid, mid, o, did in col.db.all(
            "select c.id, c.nid, n.mid, c.ord, case when c.odid != 0 then c.odid else c.did end from cards c"
            f" join notes n on n.id = c.nid where c.nid in {ids2str(nids)} order by c.nid, c.ord, c.id"
        ):
            l = ord_.get(mid, {}).get(o)
            if l:
                kq[nid].setdefault(l, (cid, did))
    return kq


def _deck_cau_du(the, loai):
    """{(loại có, deck của nó, loại khác): Counter(deck của loại khác)} trong các note đủ loại, vd note có JP_VN ở
    N2-N3 thì VN_JP hay ở N2-N3, JP_LS ở Japanese_LS."""
    kq = {}
    for x in the.values():
        if len(x) < len(loai):
            continue
        for s, (_, ds) in x.items():
            for t, (_, dt) in x.items():
                if s != t:
                    kq.setdefault((s, ds, t), Counter())[dt] += 1
    return kq


def _kanji_moi(col, c, nids):
    """([ChuKanji], lỗi, số chữ kanji khác nhau trong các note): chữ kanji trong trường từ của các note `nids`
    (KanjiKem: truong_tu, kiểu note không có thì trường sắp xếp; bỏ note kanji; chỉ từ đơn, câu không lấy) chưa có
    note thẻ kanji (trừ chữ bo_qua của add-on Thẻ kanji), theo thứ tự xuất hiện."""
    goi, them = addon_the_kanji(), addon_the_kanji("them")
    if goi is None or them is None:
        return [], _LOI_ADDON_KJ, 0
    k = KanjiKem(c)
    if not k.co():  # config tag_jp_kj trống: không dùng thẻ kanji
        return [], "", 0
    cfg = goi.cau_hinh()
    cac = them.doc_loai(col, cfg)
    if not any(not l.loi for l in cac):
        chi_tiet = "; ".join(f"{l.ten}: {l.loi}" for l in cac) or "chưa có kiểu note nào (loai)"
        return [], f"Config add-on Thẻ kanji: {chi_tiet}: không thêm được note thẻ kanji.", 0
    # note kanji (chọn trong Browser): chữ của nó đã có note; JP-KJ chỉ lấy từ đơn (KanjiKem.tu_don)
    nids = k.tu_don(n for n in nids if k.la_note_kanji(n) is None)
    chu, _the, thieu = k.kem_note(nids)
    bo = them.chu_bo_qua(cfg)
    cau = {ch: [] for ch in thieu if ch not in bo}
    if not cau:
        return [], "", len(chu)
    for n in nids:
        for ch in k.chu_cua(n):
            if ch in cau:
                cau[ch].append(n)
    return [ChuKanji(ch, them.expression_chu(ch), ns, _chu(col, c, ns[0])) for ch, ns in cau.items()], "", len(chu)


def _doc(col, c, loai):
    """(note trong hệ thống, {nid note kiểu từ mang tag loại: [tag loại]}, [nid note kiểu khác mang tag loại])."""
    mids = set(mid_tu(c, col))
    he = set(col.find_notes(dk_he_thong(c, col)))
    tag, khac = {}, []
    if loai:
        tim = " or ".join(f'"tag:{l}"' for l in loai)
        for nid, mid, tags in col.db.all(f"select id, mid, tags from notes where id in {ids2str(col.find_notes(tim))}"):
            ds = [t for t in tags.split() if la_tag_loai(t, loai)]
            if not ds:
                continue
            if mid in mids:
                tag[nid] = ds
            else:
                khac.append(nid)
    return he, tag, sorted(khac)


def ke_hoach(col, c, chon=None):
    """Đọc (luồng phụ): các note thiếu thẻ, chữ kanji chưa có thẻ, các note không sinh được. Không ghi gì.
    chon: nid các note đã chọn trong Browser (None = cả bộ sưu tập): chỉ các note đã chọn, chữ kanji của các note đó.
    Deck vẫn học theo cả bộ sưu tập."""
    loai = cac_loai(c)
    ord_ = ord_theo_kieu(c, col)  # {mid: {loại: ord}}
    if not ord_:
        return KeHoach(loai, 0, [], [], "", [], f"Chưa có kiểu note {' / '.join(cac_kieu_tu(c))} (kieu_note_tu).",
                       len(chon) if chon else 0)
    loi_loai = {}  # mid -> {loại: lý do không thêm được thẻ loại đó cho note kiểu này}
    for kieu in cac_kieu(c, col):
        o, truong = ord_[kieu["id"]], {f["name"] for f in kieu["flds"]}
        loi_loai[kieu["id"]] = {l: (f"kiểu note {kieu['name']} không có loại thẻ {l}" if l not in o else
                                    f"kiểu note {kieu['name']} không có trường {l}" if o[l] and l not in truong else "")
                                for l in loai}
    he, tag, khac = _doc(col, c, loai)
    xet = he | tag.keys()
    if chon is not None:
        chon = set(chon)
        xet &= chon
        khac = [n for n in khac if n in chon]
    the = _the_cua(col, c, sorted(he | tag.keys()), loai)
    mid_cua = dict(col.db.all(f"select id, mid from notes where id in {ids2str(xet)}")) if xet else {}
    dat = {str(t): str(d).strip() for t, d in (c.get("sinh_the_deck") or {}).items() if str(d or "").strip()}
    ten = {}

    def ten_deck(did):
        if did not in ten:
            d = col.decks.get(DeckId(did), default=False)
            ten[did] = (did, d["name"]) if d else ()
        return ten[did]

    hoc = _deck_cau_du(the, loai)
    chinh = {}  # loại -> (did, tên) deck nhiều thẻ nhất của loại
    for l in loai:
        dem = Counter(x[l][1] for x in the.values() if l in x)
        chinh[l] = ten_deck(dem.most_common(1)[0][0]) if dem else ()
    co_dinh = {}
    for l, ten_d in dat.items():
        did = col.decks.id_for_name(ten_d)
        co_dinh[l] = ((did or 0, ten_d), f"deck {ten_d} (sinh_the_deck) là bộ thẻ lọc"
                      if did and col.decks.is_filtered(did) else "")
    cau = []
    for n in sorted(xet, reverse=True):
        x, mid = the.get(n, {}), mid_cua.get(n)
        co = [l for l in loai if l in x]
        them = []
        for l in loai:
            if l in x:
                continue
            deck, loi = co_dinh.get(l, ((), ""))
            if not deck:
                # như các note đủ loại (theo thẻ có sẵn, loại đứng trước), không có note nào như thế thì deck chính
                dem = next((hoc[k] for s in co if (k := (s, x[s][1], l)) in hoc), None)
                deck = (ten_deck(dem.most_common(1)[0][0]) if dem else ()) or chinh[l]
            loi = loi_loai[mid][l] or loi or ("" if deck else "không biết deck")
            them.append(Them(l, deck[0] if deck else 0, deck[1] if deck else "", loi))
        # bỏ tag loại chỉ khi note (đã / sẽ) trong hệ thống: không thì mất dấu note cần sinh
        bo_t = tag.get(n, []) if n in he or any(not th.loi and ord_[mid][th.tag] for th in them) else []
        if them or bo_t:
            cau.append(Cau(n, co, them, _chu(col, c, n), bo_t))
    # chữ kanji: của các note từ đã xét; chọn trong Browser: của mọi note đã chọn, kiểu nào cũng được (vd Japanese_VB)
    nids_kj = sorted(xet if chon is None else chon, reverse=True)
    kanji, kanji_loi, so_chu = _kanji_moi(col, c, nids_kj) if nids_kj else ([], "", 0)
    return KeHoach(loai, len(xet), cau, kanji, kanji_loi, khac, "", len(chon) if chon is not None else 0, so_chu)


class KetQua(NamedTuple):
    changes: OpChanges
    them: dict  # {loại: số thẻ đã thêm}, theo thứ tự loại
    so_kanji: int  # số note thẻ kanji đã thêm
    bo: int  # số thẻ không thêm vì lúc ghi note đã có loại đó / note đã xoá
    loi: list
    bo_tag: int = 0  # số note đã bỏ tag loại


def ghi(col, c, viec, kanji):
    """viec: [(nid, [Them], [tag loại sẽ bỏ])]; kanji: [(chữ, Expression)]. Đọc lại thẻ lúc ghi: note đã có loại đó (vd
    vừa thêm tay) hoặc đã xoá thì bỏ. Thẻ mới Anki tự sinh khi trường điều khiển có dữ liệu, rồi chuyển vào deck đã
    chọn. Một bước hoàn tác TEN_HOAN_TAC, gồm cả bước thêm thẻ kanji của add-on Thẻ kanji."""
    loai = cac_loai(c)
    ord_ = ord_theo_kieu(c, col)  # {mid: {loại: ord}}
    con = set(col.db.list(f"select id from notes where id in {ids2str(n for n, _, _ in viec)}")) if viec else set()
    the = _the_cua(col, c, sorted(con), loai)
    notes, dat, dem, bo, so_tag = [], {}, Counter(), 0, 0  # dat: (nid, ord) -> Them
    for nid, them, tags in viec:
        if nid not in con:
            bo += len(them)
            continue
        note, doi = col.get_note(nid), False
        o = ord_.get(note.mid, {})
        for th in them:
            if th.tag in the[nid] or th.tag not in o:
                bo += 1
                continue
            if o[th.tag]:  # thẻ JP_VN (ord 0) luôn có: cập nhật note là Anki sinh lại
                note[th.tag] = "1"
            dat[(nid, o[th.tag])] = th
            dem[th.tag] += 1
            doi = True
        trong_he = any(note[f] for f in TRUONG_DK if f in note)
        bo_t = [t for t in note.tags if la_tag_loai(t, loai)] if tags and trong_he else []
        if bo_t:
            note.tags = [t for t in note.tags if t not in bo_t]
            so_tag += 1
            doi = True
        if doi:
            notes.append(note)
    if not notes and not kanji:
        return KetQua(OpChanges(), {}, 0, bo, [])
    pos = col.add_custom_undo_entry(TEN_HOAN_TAC)
    if notes:
        cu = set(col.db.list(f"select id from cards where nid in {ids2str(n.id for n in notes)}"))
        col.update_notes(notes)
        theo_deck = {}  # (did, tên deck) -> [cid thẻ mới]
        for cid, nid, o in col.db.all(f"select id, nid, ord from cards where nid in {ids2str(n.id for n in notes)}"):
            th = dat.get((nid, o))
            if cid not in cu and th is not None:
                theo_deck.setdefault((th.did, th.deck), []).append(cid)
        for (did, ten), cids in theo_deck.items():
            # deck chưa có (hoặc vừa bị xoá) thì tạo, trong bước hoàn tác này
            co = did and col.decks.get(DeckId(did), default=False)
            col.set_deck(cids, DeckId(did if co else col.decks.id(ten)))
    so_kanji, loi = 0, []
    if kanji:
        goi, them = addon_the_kanji(), addon_the_kanji("them")
        if goi is None or them is None:
            loi.append(_LOI_ADDON_KJ)
        else:
            kq = them.ghi(col, goi.cau_hinh(), [(ch, e, False) for ch, e in kanji])
            so_kanji, loi = kq.so_them, list(kq.loi)
    return KetQua(col.merge_undo_entries(pos), {t: dem[t] for t in loai if dem[t]}, so_kanji, bo, loi, so_tag)


def mo(c, parent=None, chon=None):
    """Bấm nút Sinh thẻ: đọc ở luồng phụ rồi mở hộp; không có gì để làm thì chỉ báo. parent: cửa sổ mở hộp (Browser
    hoặc cửa sổ chính); chon: nid các note đã chọn trong Browser (None, rỗng = cả bộ sưu tập)."""
    if mw.col is None:
        return
    parent, chon = parent or mw, list(chon) if chon else None
    QueryOp(parent=parent, op=lambda col: ke_hoach(col, c, chon), success=lambda kh: _hien(c, kh, parent)).with_progress(
        "Sinh thẻ: đang tìm câu thiếu thẻ…"
    ).run_in_background()


def _hien(c, kh, parent=None):
    if mw.col is None:
        return
    parent = chung.song(parent)  # Browser có thể đã đóng trong lúc tìm
    if kh.loi:
        tooltip(html.escape(kh.loi), period=6000, parent=parent)
        return
    if not kh.co_viec():
        if kh.so_cau:
            chu = f"Đủ cả: {kh.so_cau} note từ{' đã chọn' if kh.chon else ''} đều có thẻ {', '.join(kh.loai)}"
        else:  # note mang tag loại nào cũng là note cần sinh hoặc một cảnh báo (có việc)
            chu = (f"{kh.chon} note đã chọn không có" if kh.chon else "Không có") + \
                f" note từ nào (trong hệ thống, hay mang tag {', '.join(kh.loai)})"
        kj = kh.kanji_loi or (f"{kh.so_chu} chữ kanji đều có thẻ." if kh.so_chu else "Không có chữ kanji nào.")
        tooltip(f"{html.escape(chu)}.<br>{html.escape(kj)}", period=4000, parent=parent)
        return
    HopThoaiSinhThe(parent, c, kh).exec()


def _bao(kq):
    phan = []
    if kq.them:
        phan.append(f"thêm {sum(kq.them.values())} thẻ (" + ", ".join(f"{t} {n}" for t, n in kq.them.items()) + ")")
    if kq.bo_tag:
        phan.append(f"bỏ tag loại của {kq.bo_tag} note")
    if kq.so_kanji:
        phan.append(f"{kq.so_kanji} note thẻ kanji")
    if kq.bo:
        phan.append(f"bỏ {kq.bo} thẻ: note đã có loại đó hoặc đã xoá")
    chu = "Sinh thẻ: " + ("; ".join(phan) or "không thêm gì") + "."
    if kq.loi:
        chu += "<br>" + "<br>".join(html.escape(l) for l in kq.loi)
    if kq.them or kq.so_kanji or kq.bo_tag:
        chu += "<br>Hoàn tác: Edit > Undo."
    tooltip(chu, period=6000)


def _la(ten):
    """Tên ngắn của deck: phần cuối sau ::."""
    return ten.rsplit("::", 1)[-1]


class HopThoaiSinhThe(QDialog):
    """Bảng note thiếu thẻ (ô tích, câu, đã có, sẽ thêm → deck) và bảng chữ kanji chưa có thẻ (ô tích, chữ,
    Expression sửa được, câu có chữ); dòng báo các note không sinh được; nút Sinh."""

    def __init__(self, parent, c, kh):
        super().__init__(parent)
        du_ba_nut(self)
        from .tab_the_moi import _DauCot, _o_giua  # nạp ở đây như xoa_bo_loc

        self._DauCot, self._o_giua = _DauCot, _o_giua
        self.c, self.kh = c, kh
        self.o_cau, self.o_kj = [], []  # QCheckBox từng dòng
        self.bang = self.bang_kj = None
        self.setWindowTitle("Sinh thẻ")
        loai = " / ".join(kh.loai)
        bo_cuc = QVBoxLayout(self)

        gioi_thieu = QLabel(
            (f"<b>{kh.chon}</b> note đã chọn: " if kh.chon else "")
            + f"<b>{kh.so_cau}</b> note từ ({html.escape(loai)}), <b>{len(kh.cau)}</b> note thiếu thẻ. Thẻ mới là thẻ"
            " của chính note đó (chung trường, tag); bỏ tag loại của note. Nháy đúp một dòng: xem trong Browser."
            " Hoàn tác: Edit > Undo."
        )
        gioi_thieu.setWordWrap(True)
        bo_cuc.addWidget(gioi_thieu)
        if kh.cau:
            self.bang = self._bang(len(kh.cau), ["", "Câu", "Đã có", "Sẽ thêm → deck"], "sinh_the", [34, 360, 110, 300])
            for hang, x in enumerate(kh.cau):
                o = self._o_tich(self.bang, hang, self.o_cau, any(not th.loi for th in x.them) or bool(x.tag))
                o.setToolTip("" if o.isEnabled() else "Không thêm được loại nào của note này")
                bo_t = [f"bỏ tag {' '.join(x.tag)}"] if x.tag else []
                them = QTableWidgetItem(
                    "  ·  ".join([f"{th.tag}: {th.loi}" if th.loi else f"{th.tag} → {_la(th.deck)}" for th in x.them]
                                 + bo_t)
                )
                them.setToolTip("\n".join([f"{th.tag}: {th.loi}" if th.loi else f"{th.tag} → {th.deck}" for th in x.them]
                                          + bo_t))
                if any(th.loi for th in x.them):
                    them.setForeground(_DO)
                o_chu = QTableWidgetItem(x.chu)
                o_chu.setToolTip(x.chu)
                for cot, o_bang in ((1, o_chu), (2, QTableWidgetItem(" + ".join(x.co))), (3, them)):
                    self.bang.setItem(hang, cot, o_bang)
            self.bang.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # không vẽ khung ô đang chọn
            qconnect(self.bang.cellDoubleClicked, lambda hang, _cot: mo_browser([kh.cau[hang].nid]))
            bo_cuc.addWidget(self.bang, 3)
        if kh.kanji:
            kj = (c.get("tag_jp_kj") or "").strip()
            nhan = QLabel(
                f"<b>{len(kh.kanji)}</b> chữ kanji chưa có thẻ {html.escape(kj)}"
                + (" (của mọi note đã chọn, kiểu note nào cũng được)" if kh.chon else "")
                + ": thêm note bằng add-on Thẻ kanji"
                " (deck, tag theo config của add-on đó). Nháy đúp ô Expression để sửa."
            )
            nhan.setWordWrap(True)
            bo_cuc.addWidget(nhan)
            self.bang_kj = self._bang(len(kh.kanji), ["", "Chữ", "Expression", "Câu có chữ"], "sinh_the_kj",
                                      [34, 60, 200, 400])
            self.bang_kj.setEditTriggers(
                QAbstractItemView.EditTrigger.DoubleClicked | QAbstractItemView.EditTrigger.EditKeyPressed
            )
            to = QFont(self.bang_kj.font())
            to.setPointSizeF(to.pointSizeF() * 1.5)
            for hang, k in enumerate(kh.kanji):
                self._o_tich(self.bang_kj, hang, self.o_kj, True)
                o_chu = QTableWidgetItem(k.chu)
                o_chu.setFont(to)
                o_cau = QTableWidgetItem(f"{len(k.cau)} câu: {k.vi_du}" if len(k.cau) > 1 else k.vi_du)
                o_cau.setToolTip(k.vi_du)
                for cot, o_bang in ((1, o_chu), (2, QTableWidgetItem(k.expr)), (3, o_cau)):
                    if cot != 2:
                        o_bang.setFlags(o_bang.flags() & ~Qt.ItemFlag.ItemIsEditable)
                    self.bang_kj.setItem(hang, cot, o_bang)
            qconnect(self.bang_kj.cellDoubleClicked,
                     lambda hang, cot: cot != 2 and mo_browser(kh.kanji[hang].cau))
            bo_cuc.addWidget(self.bang_kj, 2)
        canh = []
        if kh.khac_kieu:
            canh.append(f'<a href="khac_kieu">{len(kh.khac_kieu)} note kiểu khác mang tag loại</a>: import lại vào kiểu'
                        f" {html.escape(kieu_tu(c))} để sinh thẻ")
        if not kh.cau:
            canh.insert(0, f"Mọi note từ đã đủ {html.escape(loai)}" if kh.so_cau else "Không có note từ nào")
        for chu in (("Không sinh thẻ cho: " if kh.cau else "") + "; ".join(canh) + "." if canh else "",
                    html.escape(kh.kanji_loi)):
            if chu:
                nhan = QLabel(chu)
                nhan.setWordWrap(True)
                qconnect(nhan.linkActivated, self._xem_canh)
                bo_cuc.addWidget(nhan)

        self.nut = QPushButton("Sinh thẻ")
        self.nut.setDefault(True)
        qconnect(self.nut.clicked, self._sinh)
        nut_dong = QPushButton("Đóng")
        nut_dong.setAutoDefault(False)
        qconnect(nut_dong.clicked, self.reject)
        hang_nut = QHBoxLayout()
        hang_nut.addStretch()
        hang_nut.addWidget(self.nut)
        hang_nut.addWidget(nut_dong)
        bo_cuc.addLayout(hang_nut)
        self.resize(860, 560 if kh.cau and kh.kanji else 380)
        restoreGeom(self, _TEN_KICH_THUOC)
        self._dem()
        self.nut.setFocus()  # ô tích đầu bảng không nhận phím Space ngay khi mở

    def _bang(self, so_dong, tieu_de, khoa, rong):
        bang = QTableWidget(so_dong, len(tieu_de))
        dau = self._DauCot(bang)
        bang.setHorizontalHeader(dau)
        bang.setHorizontalHeaderLabels(tieu_de)
        bang.horizontalHeaderItem(0).setToolTip("Chọn / bỏ chọn tất cả")
        qconnect(dau.bam_tich, lambda cot: cot == 0 and self._tich_ca(bang))
        bang.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        bang.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        bang.verticalHeader().hide()
        cot_keo_duoc(bang, khoa, rong, gian_cot_cuoi=True)
        if theme_manager.night_mode:  # như xoa_bo_loc: nền tối thì viền ô tích đậm cho rõ
            bang.setStyleSheet(f"QCheckBox::indicator {{ border-color: {theme_manager.var(colors.BORDER_STRONG)}; }}")
        return bang

    def _o_tich(self, bang, hang, ds, bat):
        o = QCheckBox()
        o.setChecked(bat)
        o.setEnabled(bat)
        qconnect(o.toggled, self._dem)
        ds.append(o)
        bang.setCellWidget(hang, 0, self._o_giua(o))
        return o

    def _tich_ca(self, bang):
        """Ô tích trên tiêu đề: chưa tích hết thì tích cả, đã tích hết thì bỏ cả (dòng không thêm được bỏ qua)."""
        ds = [o for o in (self.o_cau if bang is self.bang else self.o_kj) if o.isEnabled()]
        bat = not all(o.isChecked() for o in ds)
        for o in ds:
            o.blockSignals(True)
            o.setChecked(bat)
            o.blockSignals(False)
        self._dem()

    def _viec(self):
        return [(x.nid, [th for th in x.them if not th.loi], x.tag)
                for o, x in zip(self.o_cau, self.kh.cau) if o.isChecked()]

    def _kanji(self):
        return [
            (k.chu, self.bang_kj.item(hang, 2).text().strip() or k.expr)
            for hang, (o, k) in enumerate(zip(self.o_kj, self.kh.kanji))
            if o.isChecked()
        ]

    def _dem(self, *_):
        viec = self._viec()
        so_the, so_tag = sum(len(th) for _, th, _ in viec), sum(bool(t) and not th for _, th, t in viec)
        so_kj = sum(o.isChecked() for o in self.o_kj)
        phan = ([f"{so_the} thẻ"] if so_the else []) + ([f"bỏ tag {so_tag} note"] if so_tag else []) \
            + ([f"{so_kj} thẻ kanji"] if so_kj else [])
        self.nut.setText("Sinh " + " + ".join(phan) if phan else "Sinh thẻ")
        self.nut.setEnabled(bool(phan))
        for bang, ds in ((self.bang, self.o_cau), (self.bang_kj, self.o_kj)):
            if bang is None:
                continue
            bat = [o.isChecked() for o in ds if o.isEnabled()]
            if bat and all(bat):
                trang_thai = Qt.CheckState.Checked
            elif any(bat):
                trang_thai = Qt.CheckState.PartiallyChecked
            else:
                trang_thai = Qt.CheckState.Unchecked
            bang.horizontalHeader().dat_tich(0, trang_thai)

    def _xem_canh(self, loai):
        kh = self.kh
        nids = {"khac_kieu": kh.khac_kieu}.get(loai)
        if nids:
            mo_browser(nids)

    def _sinh(self):
        viec, kanji, c = self._viec(), self._kanji(), self.c
        if not viec and not kanji:
            return
        parent = self.parentWidget() or mw
        self.accept()
        CollectionOp(parent=parent, op=lambda col: ghi(col, c, viec, kanji)).success(_bao).run_in_background()

    def done(self, r):
        for bang, khoa in ((self.bang, "sinh_the"), (self.bang_kj, "sinh_the_kj")):
            if bang is not None:
                luu_cot(bang, khoa)
        saveGeom(self, _TEN_KICH_THUOC)
        super().done(r)
