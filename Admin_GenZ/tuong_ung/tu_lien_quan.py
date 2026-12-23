"""Từ liên quan trên thẻ JP_VN: mỗi từ đơn trong bộ thẻ lọc, mỗi chữ kanji của nó vài từ đơn khác có chữ đó.

Ghi vào trường vn_lq_truong (mặc định Tu_KJ) của note từ (kiểu note kieu_note_tu), làm trống rồi ghi mới mỗi lần. Mỗi
chữ một khối <div class="vn-kj" data-chu="生">, trong đó khối kj-tu như Note_ của thẻ JP-KJ (theo_tu.khoi_note: mỗi
từ một dòng <span data-nid data-am data-on …>, data-nid = note của từ). Chữ không có từ nào: không có khối. Mẫu thẻ
JP_VN (hai mặt) hiện mỗi chữ một hàng ô; bấm ô: máy tính pycmd("kjtu:<nid>") mở Preview (Shift + bấm: Browser),
AnkiDroid khung xem trước trong thẻ.

Từ đơn: như nhom_cau (tag tag_cau_don, mặc định 漢字; không có tag từ / câu thì phân loại theo chữ). Chọn từ như nhóm ★
của thẻ JP-KJ (kanji._lien_quan, theo các ô của nút ★: cách chọn kj_lien_quan, phủ âm kj_phu_am, ưu tiên
kj_uu_tien_he_thong / kj_uu_tien_co): từ đã học trước, thiếu thì thêm từ chưa học. Chỉ lấy từ đơn (note mang tag từ
đơn), không lấy chính từ đó (mọi note cùng chữ), không lặp một từ ở hai chữ. Số từ mỗi chữ: vn_lq_so (0 = tắt; nút
"◇ JP_VN" ở các tab, NutSo).

Khi ghi: mỗi lần một bộ thẻ lọc được Build / Rebuild trên máy tính (hộp của Anki, nút Rebuild, các bộ add-on tạo, Cập
nhật nhóm câu: theo_doi_bo_loc) thì làm mới từ liên quan của các từ đơn có thẻ JP_VN trong bộ đó; menu Admin_GenZ >
Ôn tập > "Từ liên quan cho thẻ JP_VN..." (mo: các bộ thẻ lọc đang có); Browser: note đã chọn (chay)."""

import html
import re
from typing import NamedTuple

from anki.utils import ids2str
from aqt import mw
from aqt.operations import CollectionOp, QueryOp
from aqt.qt import (
    QApplication,
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QSpinBox,
    Qt,
    QTimer,
    QVBoxLayout,
    QWidgetAction,
    qconnect,
)
from aqt.utils import tooltip

from .. import chung
from .hop_thoai_chung import _hop_loc_dang_mo
from .kanji import KanjiKem, _lien_quan, _nhom_tu, cach_lien_quan, co_uu_tien, theo_tu, uu_tien_he_thong
from .loai import kieu_tu, ord_loai
from .nhom_cau import DON, NhomCau, _co_tag, _la_tu_don

TRUONG = "Tu_KJ"  # mặc định vn_lq_truong
SO = 3  # mặc định vn_lq_so: số từ mỗi chữ
TOI_DA = 20
LOP = "vn-kj"  # lớp khối của mỗi chữ trong trường (mẫu thẻ JP_VN)
TEN_HOAN_TAC = "Từ liên quan JP_VN"
_RE_KHOI = re.compile(r'<div class="' + LOP + r'" data-chu="([^"]*)"[^>]*>(.*?)(?=<div class="' + LOP + r'"|$)', re.S)
_RE_DATA_NID = re.compile(r'\bdata-nid="([\d,]+)"')
_RE_HTML = re.compile(r"<[^>]+>|&nbsp;")
_RE_DOC = re.compile(r"[^\[\]]*?([^\[\]\u3040-\u30ff]+)\[([^\]]*)\]")  # gốc (không kana) + [cách đọc]


def so_moi_chu(c):
    """config vn_lq_so: số từ liên quan mỗi chữ kanji, 0..TOI_DA (0 = tắt)."""
    try:
        return max(0, min(TOI_DA, int(c.get("vn_lq_so", SO))))
    except (TypeError, ValueError):
        return SO


def ten_truong(c):
    """config vn_lq_truong: tên trường ghi từ liên quan trong kiểu note từ."""
    return str(c.get("vn_lq_truong") or TRUONG).strip()


def note_jp_vn(col, c, cids):
    """nid các note kiểu từ có thẻ JP_VN (loại tag_jp_vn) trong `cids`, theo thứ tự thẻ, không trùng."""
    m = col.models.by_name(kieu_tu(c))
    o = ord_loai(c, col).get(c.get("tag_jp_vn") or "JP_VN")
    if not m or o is None or not cids:
        return []
    nid_cua = dict(col.db.all(
        f"select c.id, c.nid from cards c join notes n on n.id = c.nid where c.id in {ids2str(cids)} and c.ord = ?"
        " and n.mid = ?", o, m["id"]))
    return list(dict.fromkeys(nid_cua[cid] for cid in cids if cid in nid_cua))


def tu_don(col, c, nids):
    """Các note trong `nids` là từ đơn, theo thứ tự: như nhom_cau (note trong hệ thống: NhomCau.cua_note; note khác:
    tag câu > tag từ > phân loại theo chữ của trường truong_tu)."""
    if not nids:
        return []
    nc = NhomCau(c)
    kq = nc.cua_note(nids) if nc.bat else {}
    don, ghep = [t.casefold() for t in nc.tag_don], [t.casefold() for t in nc.tag_ghep]
    con = [n for n in nids if n not in kq]
    if con:
        vi_tri = {}
        for nid, mid, flds, sfld, tags in col.db.all(
            f"select id, mid, flds, sfld, tags from notes where id in {ids2str(con)}"
        ):
            ds_tag = [t.casefold() for t in tags.split()]
            if _co_tag(ds_tag, ghep):
                kq[nid] = None
            elif _co_tag(ds_tag, don):
                kq[nid] = DON
            else:
                if mid not in vi_tri:
                    kieu = col.models.get(mid)
                    ten = [f["name"].casefold() for f in kieu["flds"]] if kieu else []
                    vi_tri[mid] = ten.index(nc.truong.casefold()) if nc.truong.casefold() in ten else None
                truong, i = flds.split("\x1f"), vi_tri[mid]
                kq[nid] = DON if _la_tu_don(truong[i] if i is not None and i < len(truong) else str(sfld)) else None
    return [n for n in nids if kq.get(n) == DON]


def _nids_don(col, c):
    """nid mọi note kiểu từ mang tag từ đơn (tag_cau_don; tag con cũng tính): các từ được lấy làm từ liên quan."""
    tags = NhomCau(c).tag_don
    if not tags:
        return set()
    tim = " or ".join('"tag:' + t.replace("\\", "\\\\").replace('"', '\\"') + '"' for t in tags)
    return set(col.find_notes(f'"note:{kieu_tu(c)}" ({tim})'))


def _chuan(e):
    """(chữ, cách đọc hiragana) của Expression kiểu Anki (漢字[かんじ], cụm cách nhau bởi dấu cách): một từ viết furigana
    khác nhau (彼女[かのじょ] / 彼[かの] 女[じょ]) ra cùng một khoá; cùng chữ khác cách đọc (解[と]く / 解[ほど]く) khác."""
    e = html.unescape(_RE_HTML.sub(" ", e or ""))
    chu = re.sub(r"\[[^\]]*\]|\s", "", e)
    doc = "".join(_RE_DOC.sub(lambda m: m.group(0)[: m.start(1) - m.start(0)] + m.group(2), t) for t in e.split())
    return chu, re.sub(r"[\u30a1-\u30f6]", lambda m: chr(ord(m.group(0)) - 0x60), doc)


_GOC = {}  # Expression -> _goc_tu (nhớ: một từ gặp ở nhiều chữ, nhiều lần ghi)


def _goc_tu(e):
    """Từ gốc của Expression `e`: các lemma (bộ tách từ của phần phan_loai) của các từ nội dung, bỏ động từ phụ (する,
    いる, なさる…): 治ります / 治りません -> (治る,), 休憩 / 休憩します -> (休憩,), お見合い -> (見合い,). Thiếu bộ tách từ
    hay không có từ nội dung: (chữ,) của _chuan."""
    if e not in _GOC:
        g = None
        try:
            from ..phan_loai import core

            core.nap()
            from ..phan_loai import tu_don

            g = tuple(t[3] for t in tu_don._tach(tu_don.chuan(e)) if t[1] in tu_don._NOI_DUNG
                      and not (t[1] == "動詞" and (t[2] == "非自立可能" or t[3] == "為る")))
        except Exception:
            g = None
        _GOC[e] = g or (_chuan(e)[0],)
    return _GOC[e]


def _gop(tang, khoa_cua):
    """Các tầng ứng viên (như kanji._nhom_tu) với các từ cùng khoá khoa_cua(nhóm) gộp làm một (ở mọi tầng): khoá chung =
    khoá gặp đầu tiên, mọi note hiện Expression của nhóm gặp đầu tiên (khoi_note gộp một dòng, data-nid="1,2"). Trả
    (các tầng mới, {khoá chung: khoa_cua})."""
    chung_, cua = {}, {}  # khoa_cua -> (khoá chung, Expression đại diện); khoá chung -> khoa_cua
    ra = []
    for nhom in tang:
        moi = {}
        for khoa, g in nhom.items():
            kc = khoa_cua(g)
            k, e = chung_.setdefault(kc, (khoa, g[2][0][2]))
            cua[k] = kc
            ds = [(x[0], x[1], e, x[3]) for x in g[2]]
            if k in moi:
                x = moi[k]
                moi[k] = [x[0] + g[0], min(x[1], g[1]), x[2] + ds, x[3] + g[3]]
            else:
                moi[k] = [g[0], g[1], ds, g[3]]
        ra.append(moi)
    return ra, cua


def _cu(gia_tri):
    """{chữ: {nid}} các từ liên quan đang ghi trong trường (xoay vòng: lần sau bắt đầu sau các từ này)."""
    return {m.group(1): {int(x) for g in _RE_DATA_NID.findall(m.group(2)) for x in g.split(",") if x}
            for m in _RE_KHOI.finditer(gia_tri or "")}


class KeHoach(NamedTuple):
    viec: list  # [(nid, giá trị mới của trường)], chỉ note có đổi
    so_note: int  # số từ đơn đã xét
    so_tu: int  # tổng số từ liên quan (mọi chữ, mọi note)
    khong_co: int  # số từ đơn không chữ nào có từ liên quan (kể cả từ không có chữ kanji)
    thieu_truong: str = ""  # tên trường khi kiểu note từ chưa có trường đó ("" = có)


def ke_hoach(col, k, nids, so):
    """Từ liên quan (KeHoach) cho các note từ đơn `nids` (k: KanjiKem), tối đa `so` từ mỗi chữ; None nếu phần Thẻ
    kanji (tách âm, khối Note_) không nạp được. Chỉ đọc."""
    tt = theo_tu()
    if tt is None:
        return None
    c = k.c
    ten = ten_truong(c)
    m = col.models.by_name(kieu_tu(c))
    ten_cac = [f["name"] for f in m["flds"]] if m else []
    if ten not in ten_cac:
        return KeHoach([], 0, 0, 0, ten)
    i_tr = ten_cac.index(ten)
    if k._the is None:
        k._doc_kanji()
    if k._hoc is None:
        k._doc_hoc()
    nids = [n for n in nids if n not in k._chu_note]
    k._doc_tu(nids)
    don = _nids_don(col, c)
    cach, phu_am = cach_lien_quan(c), bool(c.get("kj_phu_am"))
    uu_tien = k.nids_co(co_uu_tien(c))
    trong_he = k.nids_he_thong() if uu_tien_he_thong(c) else set()
    am_trong = {}

    def am_cua_tu(n, ch):
        if (n, ch) not in am_trong:
            am_trong[(n, ch)] = tuple(tt.am_trong_tu(k._doc_cua[n][0]).am.get(ch, ()))
        return am_trong[(n, ch)]

    def nhom(ds, ch, n):
        return _nhom_tu(k, tt, ch, None, [x for x in ds.get(ch, ()) if x in don and x != n])

    hien = {nid: flds.split("\x1f") for nid, flds in col.db.all(
        f"select id, flds from notes where id in {ids2str(nids)}")} if nids else {}
    viec, so_tu, khong_co = [], 0, 0
    for n in nids:
        if n not in hien:
            continue
        cu_gt = hien[n][i_tr] if i_tr < len(hien[n]) else ""
        cu = _cu(cu_gt)
        e_n = k._doc_cua[n][0] or k._doc_cua[n][1]
        da_goc = set()  # từ gốc đã lấy ở các chữ trước: không lặp một từ ở hai chữ
        khoi = []
        for ch in k._chu_cua.get(n, ()):
            # cùng từ = cùng từ gốc + cùng âm của chữ ch trong từ (解[と]く / 解[ほど]く là hai từ; 彼女[かのじょ] /
            # 彼[かの] 女[じょ], 治ります / 治りません là một); bỏ chính từ đó (mọi dạng của nó)
            def khoa_cua(g, ch=ch):
                return _goc_tu(g[2][0][2]), am_cua_tu(g[2][0][1], ch)

            ban = (_goc_tu(e_n), am_cua_tu(n, ch))

            def con(t):
                return {khoa: g for khoa, g in t.items() if khoa_cua(g) != ban and khoa_cua(g)[0] not in da_goc}

            da_hoc = nhom(k._hoc, ch, n)
            tang = [da_hoc]
            if len({khoa_cua(g) for g in con(da_hoc).values()}) < so:  # thiếu từ đã học: thêm từ chưa học
                if k._moi is None:
                    k._doc_moi()
                tang.append(nhom(k._moi, ch, n))
            elif uu_tien or trong_he:
                # cờ / note trong hệ thống ở note chưa học của một từ đã học: từ đó vẫn tính (chỉ để xếp hạng, như
                # kanji.ke_hoach)
                if k._moi is None:
                    k._doc_moi()
                co_moi = {khoa: g for khoa, g in nhom(k._moi, ch, n).items()
                          if khoa in da_hoc and any(x[1] in uu_tien or x[1] in trong_he for x in g[2])}
                if co_moi:
                    tang.append(co_moi)
            tang, khoa_chung = _gop(tang, khoa_cua)
            tang = [{khoa: g for khoa, g in t.items() if khoa_chung[khoa] != ban and khoa_chung[khoa][0] not in da_goc}
                    for t in tang]
            am_cua = (lambda g, ch=ch: am_cua_tu(g[2][0][1], ch)) if phu_am else None
            da_co = set(am_cua_tu(n, ch)) if am_cua else ()
            tu2, nids2, so2, _ = _lien_quan(tang, (), so, cach, am_cua, da_co, cu.get(ch, ()), uu_tien, trong_he)
            if not so2:
                continue
            da_goc |= {_goc_tu(e) for e in tu2}
            so_tu += so2
            so_on = {khoa: g[0] for khoa, g in tang[0].items()}
            khoi.append(f'<div class="{LOP}" data-chu="{html.escape(ch)}">'
                        + tt.khoi_note(tu2, k.kj_note_dang, nids=nids2, chu=ch, so_on=so_on) + "</div>")
        khong_co += not khoi
        moi = "".join(khoi)
        if moi != cu_gt:
            viec.append((n, moi))
    return KeHoach(viec, len(nids), so_tu, khong_co)


def ghi(col, viec, ten):
    """Ghi `viec` [(nid, giá trị)] vào trường `ten`, một bước hoàn tác TEN_HOAN_TAC."""
    pos = col.add_custom_undo_entry(TEN_HOAN_TAC)
    notes = []
    for nid, gt in viec:
        try:
            note = col.get_note(nid)
        except Exception:  # note đã bị xoá
            continue
        if ten in note and note[ten] != gt:
            note[ten] = gt
            notes.append(note)
    if notes:
        col.update_notes(notes)
    return col.merge_undo_entries(pos)


def chay(nids, parent=None, c=None, im=False, xong=None):
    """Tìm rồi ghi từ liên quan cho các note `nids` (chỉ từ đơn; chạy nền), báo bằng tooltip. im: không báo khi không
    có từ đơn nào / số từ đang tắt (tự chạy sau khi Build / Rebuild bộ thẻ lọc). xong(): gọi sau khi ghi xong."""
    c = c if c is not None else chung.cau_hinh("tuong_ung")
    so = so_moi_chu(c)
    if mw.col is None or not nids:
        return
    if not so:
        if not im:
            tooltip("◇ Từ liên quan JP_VN đang tắt (số từ mỗi chữ = 0).", parent=chung.song(parent))
        return
    ten = ten_truong(c)

    def tinh(col):
        don = tu_don(col, c, list(nids))
        return ke_hoach(col, KanjiKem(c), don, so) if don else KeHoach([], 0, 0, 0)

    def da_tinh(kh):
        cha = chung.song(parent)
        if kh is None:
            tooltip("◇ Từ liên quan JP_VN: phần Thẻ kanji (Admin_GenZ/kanji) không nạp được.", parent=cha)
            return
        if kh.thieu_truong:
            tooltip(f"◇ Từ liên quan JP_VN: kiểu note {kieu_tu(c)} chưa có trường <b>{html.escape(kh.thieu_truong)}"
                    "</b> (nạp mẫu thẻ mới trước).", period=8000, parent=cha)
            return
        if not kh.so_note:
            if not im:
                tooltip("◇ Từ liên quan JP_VN: không có từ đơn nào (thẻ JP_VN, tag từ đơn).", parent=cha)
            return
        thieu = f"; {kh.khong_co} từ không có từ liên quan" if kh.khong_co else ""
        if not kh.viec:
            tooltip(f"◇ Từ liên quan JP_VN: {kh.so_note} từ đơn đã đúng, không đổi gì{thieu}.", parent=cha)
            return
        bao = (f"◇ Từ liên quan JP_VN: ghi {len(kh.viec)} / {kh.so_note} từ đơn ({kh.so_tu} từ liên quan, tối đa "
               f"{so} từ mỗi chữ){thieu}. Hoàn tác: Edit > Undo.")
        op = CollectionOp(mw, lambda col: ghi(col, kh.viec, ten)).success(
            lambda _r: (tooltip(bao, period=7000, parent=chung.song(parent)), xong and xong()))
        op.run_in_background()

    QueryOp(parent=chung.song(parent), op=tinh, success=da_tinh).with_progress(
        "Đang tìm từ liên quan cho thẻ JP_VN…").run_in_background()


_CHO = set()  # did các bộ thẻ lọc vừa Build / Rebuild, chờ làm mới từ liên quan
_HEN = []  # QTimer chờ (một cái)


def theo_doi_bo_loc():
    """Bọc SchedulerBase.rebuild_filtered_deck / add_or_update_filtered_deck (mọi đường Build / Rebuild bộ thẻ lọc trên
    máy tính đều qua hai hàm này): xong thì hẹn làm mới từ liên quan của bộ đó (_lam_moi). Gọi một lần khi nạp."""
    from anki.scheduler.base import SchedulerBase

    if getattr(SchedulerBase, "_vn_lq", False):
        return
    rebuild, them = SchedulerBase.rebuild_filtered_deck, SchedulerBase.add_or_update_filtered_deck

    def rebuild_moi(self, deck_id, *a, **k):
        kq = rebuild(self, deck_id, *a, **k)
        _bao_bo(deck_id)
        return kq

    def them_moi(self, deck, *a, **k):
        kq = them(self, deck, *a, **k)
        _bao_bo(getattr(kq, "id", 0))
        return kq

    SchedulerBase.rebuild_filtered_deck = rebuild_moi
    SchedulerBase.add_or_update_filtered_deck = them_moi
    SchedulerBase._vn_lq = True


def _bao_bo(did):
    """Bộ `did` vừa Build / Rebuild (có thể từ luồng nền): ghi vào chỗ chờ, hẹn trên luồng chính."""
    if did:
        _CHO.add(int(did))
        mw.taskman.run_on_main(_hen)


def _hen(ms=800):
    if not _HEN:
        t = QTimer(mw)
        t.setSingleShot(True)
        qconnect(t.timeout, _lam_moi)
        _HEN.append(t)
    _HEN[0].start(ms)


def _lam_moi():
    """Làm mới từ liên quan của các bộ đang chờ: đợi Anki rảnh (không còn thao tác nền, hộp bộ thẻ lọc đã đóng: tạo
    nhiều bộ liền thì làm một lần cuối), rồi tính lại cho mọi từ đơn có thẻ JP_VN trong các bộ đó."""
    if not _CHO:
        return
    if mw.col is None:
        _CHO.clear()
        return
    if getattr(mw, "_background_op_count", 0) or _hop_loc_dang_mo():
        _hen()
        return
    dids = list(_CHO)
    _CHO.clear()
    c = chung.cau_hinh("tuong_ung")
    if not so_moi_chu(c):
        return
    nids = [n for did in dids for n in note_jp_vn(mw.col, c, mw.col.find_cards(f"did:{did}"))]
    if nids:
        chay(list(dict.fromkeys(nids)), None, c, im=True)


class NutSo(QPushButton):
    """Nút "◇ JP_VN" ở các tab tạo bộ thẻ lọc: số từ liên quan mỗi chữ trên thẻ JP_VN (config vn_lq_so; 0 = tắt).
    Chung cho mọi tab của cửa sổ: đổi ở một tab thì nút ở tab khác theo, rồi lưu config (luu: hàm lưu config)."""

    def __init__(self, c, luu):
        super().__init__()
        self.c, self._luu = c, luu
        self.setAutoDefault(False)
        menu = QMenu(self)
        self.o_so = QSpinBox()
        self.o_so.setRange(0, TOI_DA)
        self.o_so.setPrefix("Số từ mỗi chữ: ")
        self.o_so.setSpecialValueText("Số từ mỗi chữ: tắt")
        o = QWidgetAction(menu)
        o.setDefaultWidget(self.o_so)
        menu.addAction(o)
        qconnect(self.o_so.valueChanged, self._dat)
        self.setMenu(menu)
        self.setToolTip(
            f"Thẻ JP_VN của từ đơn (tag {', '.join(NhomCau(c).tag_don) or '-'}): mỗi chữ kanji của từ thêm vài từ đơn "
            f"khác có chữ đó, ghi vào trường {ten_truong(c)}; mẫu thẻ JP_VN hiện thành ô ở cả hai mặt, bấm ô xem thẻ "
            "gốc.\nLàm mới mỗi lần Build / Rebuild bộ thẻ lọc có thẻ JP_VN trên máy tính; bộ đang có: Admin_GenZ > Ôn "
            "tập > Từ liên quan cho thẻ JP_VN.\nChọn từ như ★ của thẻ kanji (cách chọn, phủ âm, ưu tiên VN_JP / JP_LS, cờ): từ đã học "
            "trước, thiếu thì thêm từ chưa học; không lặp một từ ở hai chữ. 0 = tắt.")
        self._hien()

    def _hien(self):
        so = so_moi_chu(self.c)
        self.o_so.blockSignals(True)
        self.o_so.setValue(so)
        self.o_so.blockSignals(False)
        self.setText(f"◇ JP_VN {so} từ / chữ" if so else "◇ JP_VN: tắt")

    def _dat(self, so):
        self.c["vn_lq_so"] = so
        for o in self.window().findChildren(NutSo):
            o._hien()
        self._luu(self.c)


def _cac_bo(col, c):
    """[(did, tên, nids từ đơn có thẻ JP_VN)] các bộ thẻ lọc có từ đơn như thế, theo tên."""
    ra = []
    for d in col.decks.all_names_and_ids():
        bo = col.decks.get(d.id)
        if not bo or not bo.get("dyn"):
            continue
        nids = note_jp_vn(col, c, col.find_cards(f"did:{d.id}"))
        nids = tu_don(col, c, nids) if nids else []
        if nids:
            ra.append((d.id, d.name, nids))
    return sorted(ra, key=lambda x: x[1])


def mo(parent=None, c=None, luu=None):
    """Hộp chọn các bộ thẻ lọc đang có rồi ghi từ liên quan (menu Ôn tập). c / luu: config đang dùng và hàm lưu."""
    if mw.col is None:
        return
    c = c if c is not None else chung.cau_hinh("tuong_ung")
    luu = luu or (lambda conf: chung.ghi_cau_hinh("tuong_ung", conf))
    cac = _cac_bo(mw.col, c)
    if not cac:
        tooltip("Không có bộ thẻ lọc nào có thẻ JP_VN của từ đơn.", parent=chung.song(parent))
        return
    hop = QDialog(chung.song(parent))
    hop.setWindowTitle("Từ liên quan cho thẻ JP_VN")
    bo_cuc = QVBoxLayout(hop)
    nhan = QLabel(
        f"Ghi vào trường <b>{html.escape(ten_truong(c))}</b> của các từ đơn có thẻ JP_VN trong các bộ đã chọn: mỗi chữ "
        "kanji vài từ đơn khác có chữ đó (chọn như ★ của thẻ kanji).")
    nhan.setWordWrap(True)
    bo_cuc.addWidget(nhan)
    ds = QListWidget()
    don = ("::" + NhomCau(c).ten_deck(DON) + "::").casefold()
    for did, ten, nids in cac:
        o = QListWidgetItem(f"{ten}  ({len(nids)} từ đơn)")
        o.setData(Qt.ItemDataRole.UserRole, nids)
        o.setFlags(o.flags() | Qt.ItemFlag.ItemIsUserCheckable)
        o.setCheckState(Qt.CheckState.Checked if don != "::::" and don in f"::{ten}::".casefold()
                        else Qt.CheckState.Unchecked)
        ds.addItem(o)
    bo_cuc.addWidget(ds)
    so = QSpinBox()
    so.setRange(1, TOI_DA)
    so.setPrefix("Số từ mỗi chữ: ")
    so.setValue(so_moi_chu(c) or SO)
    bo_cuc.addWidget(so)
    tu_dong = QCheckBox("Tự làm mới mỗi lần Build / Rebuild bộ thẻ lọc (tắt = số từ 0)")
    tu_dong.setChecked(bool(so_moi_chu(c)))
    bo_cuc.addWidget(tu_dong)
    nut = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
    nut.button(QDialogButtonBox.StandardButton.Ok).setText("Ghi")
    qconnect(nut.accepted, hop.accept)
    qconnect(nut.rejected, hop.reject)
    bo_cuc.addWidget(nut)
    hop.resize(560, 420)
    if not hop.exec():
        return
    chon = [n for i in range(ds.count()) if ds.item(i).checkState() == Qt.CheckState.Checked
            for n in ds.item(i).data(Qt.ItemDataRole.UserRole)]
    c["vn_lq_so"] = so.value() if tu_dong.isChecked() else 0
    luu(c)
    for w in QApplication.topLevelWidgets():  # nút ◇ của cửa sổ Tạo bộ thẻ lọc đang mở (c là config của nó)
        for o in w.findChildren(NutSo):
            o._hien()
    if chon:
        chay(list(dict.fromkeys(chon)), parent, dict(c, vn_lq_so=so.value()))
