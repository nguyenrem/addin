"""Nút "Sinh thẻ" trên thanh menu chính (ngay sau menu Admin_GenZ): thêm note JP_VN / VN_JP / JP_LS còn thiếu của mỗi
câu, kèm note thẻ kanji (JP_KJ) cho chữ kanji chưa có thẻ.
Browser: nút "Sinh thẻ" trên thanh menu (trước Help) và chuột phải > "Sinh thẻ cho note đã chọn": như trên nhưng chỉ
các câu có note đang chọn, chữ kanji của các câu đó (chưa chọn gì: cả bộ sưu tập).

Câu = các note ghép cặp được với nhau (core.chia_cau: chung trường ghép, không trường ghép nào lệch), mỗi loại một
note. Câu thiếu loại nào thì thêm note loại đó, chép từ note có sẵn của câu (loại đứng trước: JP_VN > VN_JP > JP_LS):
- trường: mọi trường cùng tên, nên note mới ghép cặp được với câu (add-on Đồng bộ tự nhận vào nhóm);
- tag: tag của note đó trừ tag loại và sinh_the_bo_tag (mặc định leech, marked), thêm tag loại mới;
- kiểu note: kiểu note dùng nhiều nhất của các note mang tag loại mới;
- deck: sinh_the_deck {tag: deck} nếu có; không thì theo cách các câu đủ loại đang xếp: note có sẵn ở deck nào thì
  note mới vào deck mà loại đó hay ở nhất trong các câu đủ loại có note cùng loại, cùng deck với nó (vd JP_VN ở
  N2-N3 -> VN_JP vào N2-N3, JP_LS vào Japanese_LS); không có câu nào như thế thì deck nhiều thẻ nhất của loại đó.
  Vài note lạc deck không làm đổi kết quả.
Không sinh, chỉ báo (bấm để xem trong Browser): note trống mọi trường ghép (note mới cũng không ghép được, lần sau lại
sinh thêm), note trùng câu với note cùng loại, note khớp nhiều câu.
Chữ kanji trong trường từ (truong_tu) của mọi câu chưa có note thẻ kanji: thêm bằng add-on Thẻ kanji
(kanji.them.ghi: Japan = chữ, Expression, tag, deck theo config của add-on đó), Expression đề xuất theo âm
KANJIDIC2, sửa được trong bảng. Tất cả một bước hoàn tác "Sinh thẻ". Không có gì để làm thì chỉ báo, không mở hộp.
Import: chỉ cần import một loại (vd JP_VN) rồi bấm Sinh thẻ.
"""

import html
from collections import Counter
from typing import NamedTuple

from anki.collection import AddNoteRequest, OpChanges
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
from .core import chia_cau
from .hop_thoai_chung import cac_loai, chu_thuan, cot_keo_duoc, du_ba_nut, luu_cot, mo_browser
from .kanji import KanjiKem, addon_the_kanji

TEN_HOAN_TAC = "Sinh thẻ"
_TEN_KICH_THUOC = "tim_vn_jp_tuong_ung_sinh_the"
_LOI_ADDON_KJ = "Phần Thẻ kanji (Admin_GenZ/kanji) không nạp được: không thêm được note thẻ kanji."
_DO = QColor("#e53935")  # chữ đỏ như tab Nghe


class Them(NamedTuple):
    """Một note sẽ thêm cho một câu."""

    tag: str  # loại, vd VN_JP
    mid: int  # kiểu note
    did: int  # deck; 0 = deck tên `deck` chưa có, tạo lúc ghi
    deck: str  # tên deck
    loi: str  # "" hoặc lý do không thêm được


class Cau(NamedTuple):
    goc: int  # nid note chép nội dung
    co: dict  # {tag: nid} các note đã có của câu, theo thứ tự loại
    them: list  # [Them] mỗi loại còn thiếu
    chu: str  # trường từ của note gốc (chữ thuần)


class ChuKanji(NamedTuple):
    chu: str
    expr: str  # Expression đề xuất (kanji.them.expression_chu)
    cau: list  # [nid] các note câu có chữ này, mới trước
    vi_du: str  # trường từ của note câu đầu tiên


class KeHoach(NamedTuple):
    loai: list  # tag các loại theo thứ tự config
    so_cau: int
    cau: list  # [Cau] các câu thiếu loại, câu mới thêm trước
    kanji: list  # [ChuKanji] chữ chưa có note thẻ kanji
    kanji_loi: str  # "" hoặc lý do không có bước thêm thẻ kanji
    khong_khoa: list  # [nid] note trống mọi trường ghép
    trung: list  # [(nid, nid đã có)] note trùng câu với note cùng loại
    mo_ho: list  # [nid] note khớp nhiều câu
    chon: int = 0  # số note đã chọn trong Browser; 0 = cả bộ sưu tập

    def co_viec(self):
        """Có gì để sinh hoặc để báo (mở hộp) không."""
        return bool(self.cau or self.kanji or self.khong_khoa or self.trung or self.mo_ho)


class _Loai(NamedTuple):
    mid: int  # kiểu note dùng nhiều nhất của loại; 0 = chưa có note nào
    truong: frozenset  # tên các trường (casefold) của kiểu note đó
    co_dinh: tuple  # (did, tên) deck theo sinh_the_deck; () = theo các câu đủ loại
    chinh: tuple  # (did, tên) deck nhiều thẻ nhất của loại; () = chưa có thẻ
    loi: str


def _chu(col, c, nid):
    """Trường từ (truong_tu, kiểu note không có thì trường đầu) của note, chữ thuần."""
    note = col.get_note(nid)
    ten = c.get("truong_tu") or ""
    return chu_thuan(note[ten] if ten in note else note.fields[0])


def _deck_goc(col, nids):
    """{nid: did deck gốc của thẻ đầu tiên} (thẻ đang trong bộ thẻ lọc: deck trước khi vào bộ)."""
    kq = {}
    if nids:
        for nid, did in col.db.all(
            "select nid, case when odid != 0 then odid else did end from cards"
            f" where nid in {ids2str(nids)} order by nid, ord desc"
        ):
            kq[nid] = did
    return kq


def _doc_loai(col, c, loai_cua, tags, deck_goc, ten_deck):
    """{tag: _Loai}: kiểu note, deck cố định, deck chính cho note mới của từng loại."""
    dat = {str(t): str(d).strip() for t, d in (c.get("sinh_the_deck") or {}).items() if str(d or "").strip()}
    theo_tag = {t: [] for t in tags}
    for n, t in loai_cua.items():
        theo_tag[t].append(n)
    kq = {}
    for t in tags:
        nids = theo_tag[t]
        mid = nids and col.db.scalar(
            f"select mid from notes where id in {ids2str(nids)} group by mid order by count() desc, mid limit 1"
        )
        kieu = col.models.get(mid) if mid else None
        dem = Counter(deck_goc[n] for n in nids if n in deck_goc)
        chinh = ten_deck(dem.most_common(1)[0][0]) if dem else ()
        loi = "" if kieu else f"chưa có note {t} nào để biết kiểu note"
        co_dinh = ()
        if t in dat:
            did = col.decks.id_for_name(dat[t])
            co_dinh = (did or 0, dat[t])
            if did and col.decks.is_filtered(did):
                loi = loi or f"deck {dat[t]} (sinh_the_deck) là bộ thẻ lọc"
        truong = frozenset(f["name"].casefold() for f in kieu["flds"]) if kieu else frozenset()
        kq[t] = _Loai(mid or 0, truong, co_dinh, chinh, loi)
    return kq


def _deck_cau_du(cau_du, deck_goc):
    """{(loại có, deck của nó, loại khác): Counter(deck của loại khác)} trong các câu đủ loại, vd câu có JP_VN ở N2-N3
    thì VN_JP hay ở N2-N3, JP_LS ở Japanese_LS."""
    kq = {}
    for x in cau_du:
        d = {t: deck_goc[n] for t, n in x.items() if n in deck_goc}
        for s, ds in d.items():
            for t, dt in d.items():
                if s != t:
                    kq.setdefault((s, ds, t), Counter())[dt] += 1
    return kq


def _kanji_moi(col, c, nids):
    """([ChuKanji], lỗi): chữ kanji trong trường từ của các note `nids` chưa có note thẻ kanji (trừ chữ bo_qua của
    add-on Thẻ kanji), theo thứ tự xuất hiện."""
    goi, them = addon_the_kanji(), addon_the_kanji("them")
    if goi is None or them is None:
        return [], _LOI_ADDON_KJ
    k = KanjiKem(c)
    if not k.co():  # config tag_jp_kj trống: không dùng thẻ kanji
        return [], ""
    cfg = goi.cau_hinh()
    cac = them.doc_loai(col, cfg)
    if not any(not l.loi for l in cac):
        chi_tiet = "; ".join(f"{l.ten}: {l.loi}" for l in cac) or "chưa có kiểu note nào (loai)"
        return [], f"Config add-on Thẻ kanji: {chi_tiet}: không thêm được note thẻ kanji."
    _chu_kj, _the, thieu = k.kem_note(nids)
    bo = them.chu_bo_qua(cfg)
    cau = {ch: [] for ch in thieu if ch not in bo}
    if not cau:
        return [], ""
    for n in nids:
        for ch in k.chu_cua(n):
            if ch in cau:
                cau[ch].append(n)
    return [ChuKanji(ch, them.expression_chu(ch), ns, _chu(col, c, ns[0])) for ch, ns in cau.items()], ""


def ke_hoach(col, c, chon=None):
    """Đọc (luồng phụ): các câu thiếu loại, chữ kanji chưa có thẻ, các note không sinh được. Không ghi gì.
    chon: nid các note đã chọn trong Browser (None = cả bộ sưu tập): chỉ các câu có note đã chọn, chữ kanji của các
    câu đó, các note không sinh được trong số đã chọn. Kiểu note, deck vẫn học theo cả bộ sưu tập."""
    tags = cac_loai(c)
    cc = chia_cau(col, tags, c.get("truong_ghep") or [])
    cac_cau, nids_kj, khong_khoa, trung, mo_ho = cc.cau, cc.loai, cc.khong_khoa, cc.trung, cc.mo_ho
    if chon is not None:
        chon = set(chon)
        cac_cau = [x for x in cc.cau if chon.intersection(x.values())]
        nids_kj = {n for x in cac_cau for n in x.values()} | (chon & set(cc.loai))
        khong_khoa = [n for n in khong_khoa if n in chon]
        trung = [(n, m) for n, m in trung if n in chon or m in chon]
        mo_ho = [n for n in mo_ho if n in chon]
    thieu = [x for x in cac_cau if len(x) < len(tags)]
    ten = {}

    def ten_deck(did):
        if did not in ten:
            d = col.decks.get(DeckId(did), default=False)
            ten[did] = (did, d["name"]) if d else ()
        return ten[did]

    deck_goc = _deck_goc(col, list(cc.loai)) if thieu else {}
    lo = _doc_loai(col, c, cc.loai, tags, deck_goc, ten_deck) if thieu else {}
    hoc = _deck_cau_du([x for x in cc.cau if len(x) == len(tags)], deck_goc) if thieu else {}
    cau = []
    for x in sorted(thieu, key=lambda x: -max(x.values())):
        co = {t: x[t] for t in tags if t in x}
        goc = next(iter(co.values()))
        them = []
        for t in tags:
            if t in x:
                continue
            l = lo[t]
            loi = l.loi
            if not loi and not l.truong & {f.casefold() for f in cc.khoa[goc]}:
                loi = "kiểu note không có trường ghép nào của note gốc: note mới không ghép được"
            # deck: sinh_the_deck, không thì như các câu đủ loại (theo note có sẵn, loại đứng trước), không có câu nào
            # như thế thì deck chính của loại
            dem = next((hoc[k] for s, n in co.items() if (k := (s, deck_goc.get(n), t)) in hoc), None)
            deck = l.co_dinh or (ten_deck(dem.most_common(1)[0][0]) if dem else ()) or l.chinh
            if not deck:
                loi = loi or "không biết deck"
            them.append(Them(t, l.mid, deck[0] if deck else 0, deck[1] if deck else "", loi))
        cau.append(Cau(goc, co, them, _chu(col, c, goc)))
    kanji, kanji_loi = _kanji_moi(col, c, sorted(nids_kj, reverse=True)) if nids_kj else ([], "")
    return KeHoach(tags, len(cac_cau), cau, kanji, kanji_loi, khong_khoa, trung, mo_ho,
                   len(chon) if chon is not None else 0)


class KetQua(NamedTuple):
    changes: OpChanges
    them: dict  # {tag: số note đã thêm}, theo thứ tự loại
    so_kanji: int  # số note thẻ kanji đã thêm
    bo: int  # số note không thêm vì lúc ghi câu đã có loại đó / note gốc không còn trong câu nào
    loi: list


def ghi(col, c, viec, kanji):
    """viec: [(nid note gốc, Them)]; kanji: [(chữ, Expression)]. Đọc lại các câu lúc ghi: câu đã có loại đó (vd vừa
    thêm tay) hoặc note gốc không còn trong câu nào thì bỏ. Một bước hoàn tác TEN_HOAN_TAC, gồm cả bước thêm thẻ kanji
    của add-on Thẻ kanji."""
    tags = cac_loai(c)
    cau_cua = {n: x for x in chia_cau(col, tags, c.get("truong_ghep") or []).cau for n in x.values()}
    loai_cf = {t.casefold() for t in tags}
    bo_tag = {str(t).casefold() for t in c.get("sinh_the_bo_tag") or []}
    moi, dem, bo, da, kieu = [], Counter(), 0, set(), {}
    for goc, th in viec:
        x = cau_cua.get(goc)
        if x is None or th.tag in x or (id(x), th.tag) in da:
            bo += 1
            continue
        da.add((id(x), th.tag))
        nguon = col.get_note(goc)
        if th.mid not in kieu:
            kieu[th.mid] = col.models.get(th.mid)
        note = col.new_note(kieu[th.mid])
        theo_ten = {ten.casefold(): gia_tri for ten, gia_tri in nguon.items()}
        for i, f in enumerate(kieu[th.mid]["flds"]):
            if f["name"].casefold() in theo_ten:
                note.fields[i] = theo_ten[f["name"].casefold()]
        note.tags = [
            t for t in nguon.tags if t.casefold().split("::", 1)[0] not in loai_cf and t.casefold() not in bo_tag
        ] + [th.tag]
        moi.append((note, th))
        dem[th.tag] += 1
    if not moi and not kanji:
        return KetQua(OpChanges(), {}, 0, bo, [])
    pos = col.add_custom_undo_entry(TEN_HOAN_TAC)
    if moi:
        did = {}  # tên deck -> id: deck chưa có (hoặc vừa bị xoá) thì tạo, trong bước hoàn tác này
        for _note, th in moi:
            if th.deck not in did:
                co = th.did and col.decks.get(DeckId(th.did), default=False)
                did[th.deck] = th.did if co else col.decks.id(th.deck)
        col.add_notes([AddNoteRequest(note=note, deck_id=DeckId(did[th.deck])) for note, th in moi])
    so_kanji, loi = 0, []
    if kanji:
        goi, them = addon_the_kanji(), addon_the_kanji("them")
        if goi is None or them is None:
            loi.append(_LOI_ADDON_KJ)
        else:
            kq = them.ghi(col, goi.cau_hinh(), [(ch, e, False) for ch, e in kanji])
            so_kanji, loi = kq.so_them, list(kq.loi)
    return KetQua(col.merge_undo_entries(pos), {t: dem[t] for t in tags if dem[t]}, so_kanji, bo, loi)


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
    if not kh.co_viec():
        if kh.chon and not kh.so_cau:  # note mang tag loại nào cũng thuộc một câu hoặc một cảnh báo (có việc)
            tooltip(f"{kh.chon} note đã chọn không có note nào mang tag {', '.join(kh.loai)}.", period=4000,
                    parent=parent)
            return
        chu = f"Đủ cả: {kh.so_cau} câu{' của các note đã chọn' if kh.chon else ''} đều có {', '.join(kh.loai)}"
        tooltip(chu + (f".<br>{kh.kanji_loi}" if kh.kanji_loi else "; chữ kanji đều có thẻ."), period=4000,
                parent=parent)
        return
    HopThoaiSinhThe(parent, c, kh).exec()


def _bao(kq):
    phan = []
    if kq.them:
        phan.append(f"thêm {sum(kq.them.values())} note (" + ", ".join(f"{t} {n}" for t, n in kq.them.items()) + ")")
    if kq.so_kanji:
        phan.append(f"{kq.so_kanji} note thẻ kanji")
    if kq.bo:
        phan.append(f"bỏ {kq.bo} note: câu đã có loại đó hoặc đã đổi")
    chu = "Sinh thẻ: " + ("; ".join(phan) or "không thêm gì") + "."
    if kq.loi:
        chu += "<br>" + "<br>".join(html.escape(l) for l in kq.loi)
    if kq.them or kq.so_kanji:
        chu += "<br>Hoàn tác: Edit > Undo."
    tooltip(chu, period=6000)


def _la(ten):
    """Tên ngắn của deck: phần cuối sau ::."""
    return ten.rsplit("::", 1)[-1]


class HopThoaiSinhThe(QDialog):
    """Bảng câu thiếu loại (ô tích, câu, đã có, sẽ thêm → deck) và bảng chữ kanji chưa có thẻ (ô tích, chữ,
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

        bo_tag = ", ".join(str(t) for t in c.get("sinh_the_bo_tag") or []) or "-"
        gioi_thieu = QLabel(
            (f"<b>{kh.chon}</b> note đã chọn: " if kh.chon else "")
            + f"<b>{kh.so_cau}</b> câu ({html.escape(loai)}), <b>{len(kh.cau)}</b> câu thiếu loại. Note mới chép mọi trường"
            f" cùng tên và tag (trừ tag loại, {html.escape(bo_tag)}) từ note có sẵn của câu. Nháy đúp một dòng: xem"
            " trong Browser. Hoàn tác: Edit > Undo."
        )
        gioi_thieu.setWordWrap(True)
        bo_cuc.addWidget(gioi_thieu)
        if kh.cau:
            self.bang = self._bang(len(kh.cau), ["", "Câu", "Đã có", "Sẽ thêm → deck"], "sinh_the", [34, 360, 110, 300])
            for hang, x in enumerate(kh.cau):
                o = self._o_tich(self.bang, hang, self.o_cau, any(not th.loi for th in x.them))
                o.setToolTip("" if o.isEnabled() else "Không thêm được loại nào của câu này")
                them = QTableWidgetItem(
                    "  ·  ".join(f"{th.tag}: {th.loi}" if th.loi else f"{th.tag} → {_la(th.deck)}" for th in x.them)
                )
                them.setToolTip("\n".join(f"{th.tag}: {th.loi}" if th.loi else f"{th.tag} → {th.deck}" for th in x.them))
                if any(th.loi for th in x.them):
                    them.setForeground(_DO)
                o_chu = QTableWidgetItem(x.chu)
                o_chu.setToolTip(x.chu)
                for cot, o_bang in ((1, o_chu), (2, QTableWidgetItem(" + ".join(x.co))), (3, them)):
                    self.bang.setItem(hang, cot, o_bang)
            self.bang.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # không vẽ khung ô đang chọn
            qconnect(self.bang.cellDoubleClicked, lambda hang, _cot: mo_browser(list(kh.cau[hang].co.values())))
            bo_cuc.addWidget(self.bang, 3)
        if kh.kanji:
            kj = (c.get("tag_jp_kj") or "").strip()
            nhan = QLabel(
                f"<b>{len(kh.kanji)}</b> chữ kanji chưa có thẻ {html.escape(kj)}: thêm note bằng add-on Thẻ kanji"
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
        if kh.khong_khoa:
            truong = ", ".join(c.get("truong_ghep") or []) or "-"
            canh.append(f'<a href="khong_khoa">{len(kh.khong_khoa)} note trống mọi trường ghép</a> ({truong}):'
                        " note mới cũng không ghép được")
        if kh.trung:
            canh.append(f'<a href="trung">{len(kh.trung)} note trùng câu với note cùng loại</a>')
        if kh.mo_ho:
            canh.append(f'<a href="mo_ho">{len(kh.mo_ho)} note khớp nhiều câu</a>')
        if not kh.cau:
            canh.insert(0, f"Mọi câu ghép được đã đủ {html.escape(loai)}")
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
        return [(x.goc, th) for o, x in zip(self.o_cau, self.kh.cau) if o.isChecked() for th in x.them if not th.loi]

    def _kanji(self):
        return [
            (k.chu, self.bang_kj.item(hang, 2).text().strip() or k.expr)
            for hang, (o, k) in enumerate(zip(self.o_kj, self.kh.kanji))
            if o.isChecked()
        ]

    def _dem(self, *_):
        so_note, so_kj = len(self._viec()), sum(o.isChecked() for o in self.o_kj)
        phan = ([f"{so_note} note"] if so_note else []) + ([f"{so_kj} thẻ kanji"] if so_kj else [])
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
        nids = {"khong_khoa": kh.khong_khoa, "mo_ho": kh.mo_ho,
                "trung": list(dict.fromkeys(n for cap in kh.trung for n in cap))}.get(loai)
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
