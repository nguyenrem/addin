"""Xếp thẻ kanji trong bộ thẻ lọc theo số nét: chữ nhiều nét ra trước.

- Tự xếp: bấm Build mọi bộ thẻ lọc add-on tạo (Tạo thẻ mới, Tìm tương ứng, Nghe, Bộ JP_KJ từ danh sách) mà có thẻ
  kanji (config kj_xep_net, mặc định bật). Lệnh tay (vd sau khi bấm Rebuild của Anki: Anki xếp lại theo ô Order của
  nó): danh sách deck > bánh răng của bộ thẻ lọc > XEP_TAY; hoặc màn hình của bộ (bấm tên bộ) > nút XEP_NUT ngay sau
  Rebuild / Empty, chỉ bộ có thẻ kanji (co_the_kanji).
- Số nét: so_net.tsv (KANJIDIC2, tạo bằng tools/tao_so_net.py). Chữ của note kanji: kanji.KanjiKem (truong_kanji).
- Thứ tự: số nét giảm dần; cùng số nét: thẻ mới (chưa ôn lần nào) trước; rồi giữ thứ tự Anki đã xếp. Chữ không có
  trong bảng: sau mọi chữ có số nét; thẻ không phải note kanji: sau cùng, giữ thứ tự.
- Cách xếp: chỉ đổi chỗ vị trí (due) của các thẻ trong bộ lọc với nhau, một bước hoàn tác. Empty / xoá bộ lọc vẫn trả
  thẻ về lịch cũ (Anki giữ hạn cũ ở odue). Điện thoại: vị trí đồng bộ theo thẻ, cùng thứ tự.
- Anki vẫn: cho thẻ đang học dở (learning, không có vị trí) ra trước theo giờ hẹn; chia thẻ mới và thẻ ôn thành hai hàng
  xen kẽ nhau, mỗi hàng đúng thứ tự trên."""

import os
import unicodedata

from aqt import mw
from aqt.operations import CollectionOp
from aqt.utils import tooltip

from .. import chung

XEP_TAY = "Xếp theo số nét (nhiều nét trước)"
XEP_NUT = "Xếp theo số nét"  # nút ở hàng nút dưới màn hình của bộ thẻ lọc
LENH_NUT = "kjnet"  # pycmd của nút đó
TEN_HOAN_TAC = "Xếp thẻ kanji theo số nét"
_TEP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "so_net.tsv")
_BANG = None  # {chữ: số nét}; None = chưa đọc


def so_net(chu):
    """Số nét của chữ kanji theo KANJIDIC2; 0 nếu không có trong bảng (chữ tương thích: tra theo chữ chuẩn NFKC)."""
    global _BANG
    if _BANG is None:
        _BANG = {}
        with open(_TEP, encoding="utf-8") as f:
            for dong in f:
                if dong.startswith("#") or "\t" not in dong:
                    continue
                so, cac = dong.rstrip("\r\n").split("\t", 1)
                for ch in cac:
                    _BANG[ch] = int(so)
    return _BANG.get(chu) or _BANG.get(unicodedata.normalize("NFKC", chu), 0)


def co_vi_tri(kieu, hang):
    """Thẻ trong bộ lọc có vị trí (due = thứ tự) không: hàng thẻ mới / ôn (kể cả thẻ học dở khi bộ lọc không đổi lịch:
    Anki đưa vào hàng ôn), hoặc thẻ mới / ôn đang suspend / bury. Thẻ học dở (learning, preview): due là giờ hẹn."""
    return hang in (0, 2) or (hang < 0 and kieu in (0, 2))


def thu_tu_moi(the, chu_cua):
    """the: [(cid, nid, type, queue, due)] của bộ lọc; chu_cua: {nid: chữ} các note kanji. -> ([(cid, due mới)] các thẻ
    đổi vị trí, số thẻ kanji được xếp, số thẻ kanji đang học dở). Các vị trí cũ chia lại theo thứ tự mới."""
    co = [t for t in the if co_vi_tri(t[2], t[3])]

    def khoa(t):
        cid, nid, kieu, _hang, due = t
        ch = chu_cua.get(nid)
        return (0, -so_net(ch), kieu != 0, due, cid) if ch else (1, 0, False, due, cid)

    cac_vi_tri = sorted(t[4] for t in co)
    doi = [(t[0], vt) for t, vt in zip(sorted(co, key=khoa), cac_vi_tri) if t[4] != vt]
    so_xep = sum(1 for t in co if t[1] in chu_cua)
    hoc_do = sum(1 for t in the if t[1] in chu_cua and not co_vi_tri(t[2], t[3]))
    return doi, so_xep, hoc_do


def co_the_kanji(did, c):
    """Bộ `did` có thẻ của note mang tag thẻ kanji (kanji.LOAI_KANJI, vd JP_KJ; kể cả tag con JP_KJ::…) không. Một câu
    SQL, để hiện nút mỗi lần vẽ màn hình của bộ."""
    from .kanji import LOAI_KANJI

    for khoa in LOAI_KANJI:
        kj = (c.get(khoa) or "").strip().lower()
        if kj and mw.col.db.scalar(
            "select 1 from cards c join notes n on n.id = c.nid where c.did = ?"
            " and (instr(lower(n.tags), ?) > 0 or instr(lower(n.tags), ?) > 0) limit 1",
            did, f" {kj} ", f" {kj}::",
        ):
            return True
    return False


def chu_cac_note(c, nids):
    """{nid: chữ} các note kanji (mọi loại thẻ kanji, kanji.LOAI_KANJI) trong `nids`."""
    from .kanji import LOAI_KANJI, KanjiKem

    ra = {}
    for khoa in LOAI_KANJI:
        k = KanjiKem(c, khoa)
        if k.co():
            for n in nids:
                ch = k.la_note_kanji(n)
                if ch and n not in ra:
                    ra[n] = ch
    return ra


def ghi_vi_tri(col, doi, ten=TEN_HOAN_TAC):
    """Ghi due mới [(cid, due)] (đổi chỗ thẻ trong bộ thẻ lọc), một bước hoàn tác `ten`."""
    pos = col.add_custom_undo_entry(ten)
    cac = []
    for cid, due in doi:
        the = col.get_card(cid)
        the.due = due
        cac.append(the)
    col.update_cards(cac)
    return col.merge_undo_entries(pos)


def xep_bo(did, c, parent=None, xong=None, bao="tat_ca"):
    """Xếp thẻ kanji của bộ thẻ lọc `did` theo số nét (thu_tu_moi), một bước hoàn tác TEN_HOAN_TAC. c: config add-on.
    xong(): gọi sau cùng, kể cả khi không xếp được gì hay lỗi. bao: "tat_ca" = báo mọi trường hợp (lệnh tay); "da_xep"
    = chỉ báo khi đã xếp (tự xếp sau Build: bộ thẻ từ thì im); "khong" = không báo gì (✎ KJ báo tiếp), trừ lỗi."""
    cha = parent or mw
    im = bao != "tat_ca"

    def tiep():
        if xong:
            xong()

    bo = mw.col.decks.get(did, default=False) if mw.col is not None else None
    if not bo or not bo.get("dyn"):
        if not im:
            tooltip("Chỉ xếp được bộ thẻ lọc.", parent=cha)
        return tiep()
    the = mw.col.db.all("select id, nid, type, queue, due from cards where did = ?", did)
    chu_cua = chu_cac_note(c, {t[1] for t in the})
    if not chu_cua:
        if not im:
            tooltip("Bộ thẻ lọc này không có thẻ kanji.", parent=cha)
        return tiep()
    doi, so_xep, hoc_do = thu_tu_moi(the, chu_cua)
    ghi_chu = f"<br>{hoc_do} thẻ đang học dở: Anki cho ra trước, theo giờ hẹn." if hoc_do else ""
    if not doi:
        if not im:
            tooltip(f"{so_xep} thẻ kanji đã đúng thứ tự số nét.{ghi_chu}", parent=cha)
        return tiep()
    chu_bao = (f"Đã xếp <b>{so_xep} thẻ kanji</b> theo số nét: nhiều nét trước, cùng số nét thì thẻ mới trước."
                f"{ghi_chu}<br>Hoàn tác: Edit > Undo.")

    def xong_ghi(_r):
        if bao != "khong":
            tooltip(chu_bao, period=6000, parent=chung.song(cha))
        tiep()

    def loi(e):
        tooltip(f"Xếp theo số nét: lỗi {e}", period=6000, parent=chung.song(cha))
        tiep()

    CollectionOp(cha, lambda col: ghi_vi_tri(col, doi)).success(xong_ghi).failure(loi).run_in_background()
