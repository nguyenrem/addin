"""Từ liên quan trên thẻ từ (JP_VN, VN_JP, JP_LS): mỗi từ đơn trong bộ thẻ lọc, mỗi chữ kanji của nó vài từ đơn
khác có chữ đó.

Ghi vào trường vn_lq_truong (mặc định Tu_KJ) của note từ (các kiểu note kieu_note_tu), làm trống rồi ghi mới mỗi lần. Mỗi
chữ một khối <div class="vn-kj" data-chu="生">, trong đó khối kj-tu như Note_ của thẻ JP-KJ (theo_tu.khoi_note: mỗi
từ một dòng <span data-nid data-am data-on …>, data-nid = note của từ). Chữ không có từ nào: không có khối. Mẫu thẻ
hiện mỗi chữ một hàng ô (JP_VN hai mặt, VN_JP / JP_LS mặt sau); bấm ô: máy tính pycmd("kjtu:<nid>") mở Preview
(Shift + bấm: Browser), AnkiDroid khung xem trước trong thẻ.

Từ đơn: như nhom_cau (tag tag_cau_don, mặc định 漢字; không có tag từ / câu thì phân loại theo chữ). Chọn từ như nhóm ★
của thẻ JP-KJ (kanji._lien_quan, theo các ô của nút ★: cách chọn kj_lien_quan, phủ âm kj_phu_am, ưu tiên
kj_uu_tien_he_thong / kj_uu_tien_co): từ đã học trước, thiếu thì thêm từ chưa học. Chỉ lấy từ đơn (note mang tag từ
đơn) mà chữ hiện trên ô đúng là một từ (la_mot_tu: không lấy cụm / câu chào, từ + giải nghĩa, A・B, A／B, chú thích
trong ngoặc…), không lấy chính từ đó (mọi note cùng chữ), không lặp một từ ở hai chữ. Số từ mỗi chữ: vn_lq_so (0 =
tắt; nút "◇ JP_VN" ở các tab, NutSo).

Khi ghi: mỗi lần một bộ thẻ lọc được Build / Rebuild trên máy tính (hộp của Anki, nút Rebuild, các bộ add-on tạo, Cập
nhật nhóm câu: theo_doi_bo_loc) thì làm mới từ liên quan của các từ đơn có thẻ JP_VN / VN_JP / JP_LS trong bộ đó; hoặc
bấm nút NUT ở màn hình bộ thẻ lọc (nut_duoi, cạnh Rebuild / Empty): như Rebuild mà không xếp lại thẻ, vd sau khi thêm
từ vựng cho các chữ thiếu từ.

Chữ thiếu từ (danh sách, DS): chữ kanji của một từ đơn mà không có từ đơn nào khác (chữ hiện là một từ, la_mot_tu) có
chữ đó để làm từ liên quan. Mỗi lần tính (Rebuild, nút NUT) tự ghi lại danh sách: user_files/tuong_ung/
kanji_thieu_tu.json (trạng thái: chữ, từ có chữ đó, ngày ghi nhận) và kanji_thieu_tu.txt (chỉ các chữ, mỗi chữ một
dòng). Mỗi lần tính luôn xét lại cả các từ đang có trong danh sách (dù ở bộ khác): thêm từ vựng
có chữ đó (note mang tag từ đơn) rồi bấm NUT thì chữ đó ra khỏi danh sách, ô từ liên quan của các từ đó có từ mới.
Mở danh sách: menu Admin_GenZ > Ôn tập > MENU_DS, hoặc nút "◇ n chữ thiếu từ" ở màn hình bộ thẻ lọc."""

import datetime
import html
import json
import os
import re
from typing import NamedTuple

from anki.utils import ids2str
from aqt import mw
from aqt.operations import CollectionOp, QueryOp
from aqt.qt import QDesktopServices, QMenu, QPushButton, QSpinBox, QTimer, QUrl, QWidgetAction, qconnect
from aqt.utils import tooltip

from .. import chung
from .hop_thoai_chung import VIEC_CAU, _hop_loc_dang_mo, tab_cua
from .kanji import KanjiKem, _lien_quan, _nhom_tu, cau_hinh_tab, cach_lien_quan, co_uu_tien, theo_tu
from .kanji import uu_tien_he_thong
from .loai import cac_kieu, cac_loai, ord_theo_kieu, tim_kieu
from .nhom_cau import NhomCau, tu_don

TRUONG = "Tu_KJ"  # mặc định vn_lq_truong
SO = 3  # mặc định vn_lq_so: số từ mỗi chữ
TOI_DA = 20
LOP = "vn-kj"  # lớp khối của mỗi chữ trong trường (mẫu thẻ)
TEN_HOAN_TAC = "Từ liên quan"
NUT = "◇ Cập nhật gợi ý"  # nút ở màn hình bộ thẻ lọc (nut_duoi)
LENH_NUT, LENH_DS = "vn_lq_cap_nhat", "vn_lq_ds"
MENU_DS = "Chữ kanji chưa có từ gợi ý..."  # Admin_GenZ > Ôn tập: mở danh sách chữ thiếu từ
TEP_DS = "kanji_thieu_tu"  # user_files/tuong_ung/<TEP_DS>.json (trạng thái) + .txt (chỉ các chữ, mỗi chữ một dòng)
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


def note_tu(col, c, cids):
    """nid các note kiểu từ có thẻ từ (loại tag_jp_vn / tag_vn_jp / tag_jp_ls: mẫu nào cũng hiện bảng) trong `cids`,
    theo thứ tự thẻ, không trùng."""
    o = {mid: {d for d in (m.get(t) for t in cac_loai(c)) if d is not None} for mid, m in ord_theo_kieu(c, col).items()}
    if not any(o.values()) or not cids:
        return []
    nid_cua = {cid: nid for cid, nid, mid, od in col.db.all(
        f"select c.id, c.nid, n.mid, c.ord from cards c join notes n on n.id = c.nid where c.id in {ids2str(cids)}"
    ) if od in o.get(mid, ())}
    return list(dict.fromkeys(nid_cua[cid] for cid in cids if cid in nid_cua))


def _nids_don(col, c):
    """nid mọi note kiểu từ mang tag từ đơn (tag_cau_don; tag con cũng tính): các từ được lấy làm từ liên quan."""
    tags = NhomCau(c).tag_don
    if not tags:
        return set()
    tim = " or ".join('"tag:' + t.replace("\\", "\\\\").replace('"', '\\"') + '"' for t in tags)
    return set(col.find_notes(f"{tim_kieu(c, col)} ({tim})"))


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


_MOT_TU = {}  # chữ hiện -> la_mot_tu (nhớ như _GOC)
# lý do từ đơn (phan_loai.tu_don.phan_loai) của một từ: từ trong JMdict (cả dạng đã chia, cả từ có trợ từ bên trong mà
# JMdict ghi là từ: 少しずつ, いつの間にか), hoặc đúng một từ loại (động từ, danh từ + する, tính từ…). Không lấy: cụm / câu
# chào (失礼します, 一人で), từ + giải nghĩa (消費期限：…), nhiều cách viết (A／B), nhiều từ (A・B), bỏ dấu cách mới là từ
# (少々 お待ち ください), từ lặp lại, câu chào ghép, cụm + です, mẫu 〜, danh từ ghép ngoài từ điển (日本料理講習会)
_LY_DO_TU = {"từ điển (từ)", "từ điển, đã chia (từ)", "từ điển (từ, có trợ từ)", "động từ", "động từ ghép",
             "danh từ + する", "na-tính từ", "na-tính từ (chia)", "na-tính từ ghép (chia)", "tính từ", "phó từ",
             "thán từ", "liên từ", "liên thể từ", "danh từ", "danh từ ghép (động từ + danh từ)"}
_CUM_TU = {"từ điển (cụm)", "từ điển, đã chia (cụm)"}  # cụm trong JMdict: xét như cờ e dưới
_TU_LOAI = set("narc")  # cờ JMdict danh / phó / liên thể / liên từ: có thì là từ dù có cờ cụm e (万里の長城, 実は)
_SO_TOI_DA = 4  # số đếm / giờ: tối đa 4 chữ (三人, 十時八分; không lấy 一億五千…円)
_RE_LA = re.compile(r"[0-9０-９A-Za-zＡ-Ｚａ-ｚ①-⑳()（）]")  # chữ số, chữ Latin, ngoặc chú thích: không phải một từ


def la_mot_tu(e):
    """Chữ hiện `e` (Expression, furigana kiểu Anki) của một từ đơn có đúng là một từ không: ô từ liên quan chỉ lấy
    các chữ này. Tag từ đơn (phan_loai) tính rộng (câu chào, từ + giải nghĩa, A・B…), nên xét lại chữ bằng
    phan_loai.tu_don.phan_loai: lý do phải là của một từ (_LY_DO_TU, _CUM_TU; dạng trong JMdict có cờ cụm e mà không
    có cờ _TU_LOAI, vd 失礼ですが, お願いします, 風邪ひく: chỉ lấy khi đúng một động / tính từ + đuôi chia: 違います,
    参ります; số đếm / giờ tối đa _SO_TOI_DA chữ); chữ hiện không có chữ số, chữ Latin, ngoặc chú thích (止めて
    （息を止める音）), nhãn bài tập (×　友達). Thiếu bộ tách từ: True (như trước: theo tag)."""
    if e not in _MOT_TU:
        try:
            from ..phan_loai import core

            jm = core.nap()
            from ..phan_loai import tu_don

            t = tu_don.chuan(e)
            tho = html.unescape(re.sub(r"\[[^\]]*\]", "", _RE_HTML.sub(" ", e or "")))
            don, ly = tu_don.phan_loai(e, jm)
            if not don or _RE_LA.search(tho) or tu_don._NHAN_BT.match(t):
                kq = False
            elif ly in _LY_DO_TU or ly in _CUM_TU:
                ts = tu_don._tach(t)
                co = set(jm.get(t) or jm.get(tu_don._goc(ts) or "", "")) if ly.startswith("từ điển") else set()
                kq = "e" not in co or bool(co & _TU_LOAI) or tu_don._mot_tu(ts, jm)
            else:
                kq = ly == "số đếm / giờ" and len(t) <= _SO_TOI_DA
        except Exception:
            kq = True
        _MOT_TU[e] = kq
    return _MOT_TU[e]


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
    thieu_truong: str = ""  # tên trường khi không kiểu note từ nào có trường đó ("" = có)
    thieu: tuple = ()  # ((chữ, nid), …): chữ kanji của từ nid không có từ đơn nào khác có chữ đó (chữ thiếu từ)


def ke_hoach(col, k, nids, so):
    """Từ liên quan (KeHoach) cho các note từ đơn `nids` (k: KanjiKem), tối đa `so` từ mỗi chữ; None nếu phần Thẻ
    kanji (tách âm, khối Note_) không nạp được. Chỉ đọc."""
    tt = theo_tu()
    if tt is None:
        return None
    c = k.c
    ten = ten_truong(c)
    # vị trí trường ghi theo kiểu note (kiểu nào không có trường đó: bỏ note của kiểu đó)
    i_tr = {m["id"]: [f["name"] for f in m["flds"]].index(ten) for m in cac_kieu(c, col)
            if ten in [f["name"] for f in m["flds"]]}
    if not i_tr:
        return KeHoach([], 0, 0, 0, ten)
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

    def nhom(ds, ch, n):  # ứng viên: từ đơn khác, chữ hiện là một từ (la_mot_tu)
        return _nhom_tu(k, tt, ch, None, [x for x in ds.get(ch, ()) if x in don and x != n
                                          and la_mot_tu(k._doc_cua[x][0] or k._doc_cua[x][1])])

    hien = {nid: (flds.split("\x1f"), i_tr[mid]) for nid, mid, flds in col.db.all(
        f"select id, mid, flds from notes where id in {ids2str(nids)}") if mid in i_tr} if nids else {}
    viec, so_tu, khong_co, thieu = [], 0, 0, []
    for n in nids:
        if n not in hien:
            continue
        truong, i = hien[n]
        cu_gt = truong[i] if i < len(truong) else ""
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
            if not any(khoa_chung[khoa] != ban for t in tang for khoa in t):  # không có từ đơn nào khác có chữ này
                thieu.append((ch, n))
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
    return KeHoach(viec, len(nids), so_tu, khong_co, thieu=tuple(thieu))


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


def _duong(duoi):
    """Đường dẫn file danh sách chữ thiếu từ: user_files/tuong_ung/TEP_DS + duoi (".json" / ".txt")."""
    return os.path.join(chung.thu_muc_rieng("tuong_ung"), TEP_DS + duoi)


def doc_ds():
    """Danh sách chữ thiếu từ đã ghi: {chữ: {"nids": [nid từ có chữ đó], "ngay": "YYYY-MM-DD" ghi nhận}}; {} nếu chưa
    có / lỗi."""
    try:
        with open(_duong(".json"), encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return {}
    if not isinstance(d, dict):
        return {}
    return {ch: {"nids": [int(n) for n in v.get("nids", []) if str(n).isdigit()], "ngay": str(v.get("ngay") or "")}
            for ch, v in d.items() if isinstance(v, dict)}


def ds_moi(cu, kh, da_xet):
    """Danh sách sau một lần tính: kh (KeHoach) tính cho các note `da_xet` (mọi note đã đưa vào, kể cả note không còn là
    từ đơn / đã xoá: bỏ khỏi danh sách). Từ đã xét: theo kh.thieu (chữ còn trong danh sách giữ ngày ghi nhận cũ); từ
    chưa xét: giữ như cũ."""
    da_xet, moi = set(da_xet), {}
    for ch, v in cu.items():
        con = [n for n in v["nids"] if n not in da_xet]
        if con:
            moi[ch] = {"nids": con, "ngay": v["ngay"]}
    hom_nay = datetime.date.today().isoformat()
    for ch, n in kh.thieu:
        v = moi.setdefault(ch, {"nids": [], "ngay": (cu.get(ch) or {}).get("ngay") or hom_nay})
        if n not in v["nids"]:
            v["nids"].append(n)
    return moi


def _txt(ds):
    """Nội dung file .txt của danh sách `ds`: chỉ các chữ, mỗi chữ một dòng; chữ mới ghi nhận trước, cùng ngày theo
    thứ tự chữ."""
    xep = sorted(ds.items(), key=lambda p: (p[1]["ngay"], -ord(p[0][0])), reverse=True)
    return "".join(ch + "\r\n" for ch, _ in xep)


def ghi_ds(ds):
    """Ghi danh sách `ds` (JSON + .txt) nếu khác bản đang có. Trả "" hoặc lời báo khi không ghi được file .txt (lần
    ghi sau, hoặc khi mở danh sách, ghi lại)."""
    p = _duong(".json")
    moi = json.dumps(ds, ensure_ascii=False, indent=1, sort_keys=True)
    try:
        with open(p, encoding="utf-8") as f:
            cu = f.read()
    except OSError:
        cu = None
    if cu != moi:
        with open(p, "w", encoding="utf-8") as f:
            f.write(moi)
    p_txt = _duong(".txt")
    noi_dung = _txt(ds)
    try:
        with open(p_txt, encoding="utf-8", newline="") as f:
            if f.read() == noi_dung:
                return ""
    except OSError:
        pass
    try:
        with open(p_txt, "w", encoding="utf-8", newline="") as f:
            f.write(noi_dung)
    except OSError:
        return f"chưa ghi được {os.path.basename(p_txt)}"
    return ""


def mo_ds():
    """Mở file .txt danh sách chữ thiếu từ (ghi lại từ bản JSON trước khi mở)."""
    if mw.col is None:
        return
    ds = doc_ds()
    if not ds:
        tooltip("Chưa có chữ kanji nào thiếu từ gợi ý. Danh sách tự ghi mỗi lần Build / Rebuild bộ thẻ lọc có thẻ từ, "
                f"hoặc bấm {NUT} ở màn hình bộ thẻ lọc.", period=6000, parent=mw)
        return
    loi = ghi_ds(ds)
    if loi:
        tooltip(f"◇ Danh sách chữ thiếu từ: {loi}", period=6000, parent=mw)
    QDesktopServices.openUrl(QUrl.fromLocalFile(_duong(".txt")))


def _bao_ds(cu, ds):
    """Phần báo về danh sách chữ thiếu từ sau một lần tính: "" nếu không có chữ nào và không đổi."""
    moi = [ch for ch in ds if ch not in cu]
    het = [ch for ch in cu if ch not in ds]
    if not ds and not het:
        return ""
    ra = [f"{len(ds)} chữ chưa có từ gợi ý" + (f" (mới: {'、'.join(moi[:12])}{'…' if len(moi) > 12 else ''})"
                                               if moi else "")]
    if het:
        ra.append(f"đã có từ, bỏ khỏi danh sách: {'、'.join(het[:12])}{'…' if len(het) > 12 else ''}")
    return "<br>◇ " + "; ".join(ra) + f" (danh sách: Admin_GenZ > Ôn tập > {MENU_DS.rstrip('.')})."


def chay(nids, c, nut=False):
    """Tìm rồi ghi từ liên quan cho các note `nids` (chỉ từ đơn; chạy nền; tự chạy sau khi Build / Rebuild bộ thẻ
    lọc; nut: bấm NUT), báo bằng tooltip khi có ghi / lỗi. Luôn xét cả các từ trong danh sách chữ thiếu từ (doc_ds),
    rồi ghi lại danh sách (ds_moi, ghi_ds). Không có từ đơn nào / số từ đang tắt: im (nut: báo)."""
    so = so_moi_chu(c)
    if mw.col is None:
        return
    if not so:
        if nut:
            tooltip("◇ Từ liên quan đang tắt (nút \"◇ JP_VN\" ở các tab: 0 = tắt).", parent=mw)
        return
    ten = ten_truong(c)
    cu = doc_ds()
    tat = list(dict.fromkeys([*nids, *(n for v in cu.values() for n in v["nids"])]))
    if not tat:
        if nut:
            tooltip("◇ Bộ này không có thẻ từ (JP_VN / VN_JP / JP_LS).", parent=mw)
        return

    def tinh(col):
        don = tu_don(col, c, tat)
        kh = ke_hoach(col, KanjiKem(c), don, so) if don else KeHoach([], 0, 0, 0)
        if kh is None or kh.thieu_truong:
            return kh, cu, ""
        ds = ds_moi(cu, kh, tat)
        loi = ghi_ds(ds)
        return kh, ds, _bao_ds(cu, ds) + (f"<br>◇ Danh sách: {loi}." if loi else "")

    def lam_moi_man():
        if nut and getattr(mw, "state", "") == "overview":
            mw.overview.refresh()  # số chữ thiếu từ trên nút

    def da_tinh(kq):
        kh, _ds, bao_ds = kq
        if kh is None:
            tooltip("◇ Từ liên quan: phần Thẻ kanji (Admin_GenZ/kanji) không nạp được.", parent=mw)
            return
        if kh.thieu_truong:
            tooltip(f"◇ Từ liên quan: kiểu note từ chưa có trường <b>{html.escape(kh.thieu_truong)}"
                    "</b> (nạp mẫu thẻ mới trước).", period=8000, parent=mw)
            return
        lam_moi_man()
        if not kh.so_note:
            if nut or bao_ds:
                tooltip("◇ Từ liên quan: không có từ đơn nào để xét." + bao_ds, period=7000, parent=mw)
            return
        thieu = f"; {kh.khong_co} từ không có từ liên quan" if kh.khong_co else ""
        if not kh.viec:
            tooltip(f"◇ Từ liên quan: {kh.so_note} từ đơn đã đúng, không đổi gì{thieu}." + bao_ds,
                    period=7000 if bao_ds else 3000, parent=mw)
            return
        bao = (f"◇ Từ liên quan: ghi {len(kh.viec)} / {kh.so_note} từ đơn ({kh.so_tu} từ liên quan, tối đa "
               f"{so} từ mỗi chữ){thieu}. Hoàn tác: Edit > Undo." + bao_ds)
        CollectionOp(mw, lambda col: ghi(col, kh.viec, ten)).success(
            lambda _r: (tooltip(bao, period=9000, parent=mw), lam_moi_man())).run_in_background()

    QueryOp(parent=mw, op=tinh, success=da_tinh).with_progress("Đang tìm từ liên quan…").run_in_background()


def cap_nhat_bo(did):
    """Nút NUT: tính lại từ liên quan của các từ đơn có thẻ từ trong bộ thẻ lọc `did` (và các từ trong danh sách chữ
    thiếu từ), như sau Rebuild nhưng không xếp lại thẻ."""
    if mw.col is None:
        return
    c = chung.cau_hinh("tuong_ung")
    chay(note_tu(mw.col, c, mw.col.find_cards(f"did:{did}")), c, nut=True)


def nut_duoi(xu_ly, links):
    """Hook overview_will_render_bottom. Màn hình của một bộ thẻ lọc có thẻ từ (JP_VN / VN_JP / JP_LS), từ liên quan
    đang bật: nút NUT (cap_nhat_bo) ngay sau Rebuild / Empty; danh sách chữ thiếu từ có chữ: thêm nút mở danh sách."""
    if mw.col is None:
        return xu_ly
    bo = mw.col.decks.current()
    c = chung.cau_hinh("tuong_ung")
    if not bo.get("dyn") or not so_moi_chu(c) or not note_tu(mw.col, c, mw.col.find_cards(f"did:{bo['id']}")):
        return xu_ly
    did, so_ds = bo["id"], len(doc_ds())
    i = next((i + 1 for i, l in enumerate(links) if len(l) > 1 and l[1] == "empty"), len(links))
    links.insert(i, ["", LENH_NUT, NUT])
    if so_ds:
        links.insert(i + 1, ["", LENH_DS, f"◇ {so_ds} chữ thiếu từ"])

    def xu_ly_moi(url):
        if url == LENH_NUT:
            cap_nhat_bo(did)
            return False
        if url == LENH_DS:
            mo_ds()
            return False
        return xu_ly(url)

    return xu_ly_moi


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
    nhiều bộ liền thì làm một lần cuối), rồi tính lại cho mọi từ đơn có thẻ JP_VN / VN_JP / JP_LS trong các bộ đó.
    Bộ của tab Câu (ghi_tab): trước đó làm từ gợi ý cho thẻ câu theo ◇ / ★ riêng của tab Câu (chay_cau)."""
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
    tab = tab_cua(mw.col)
    cau = [n for did in dids if tab.get(did) == VIEC_CAU
           for n in note_tu(mw.col, c, mw.col.find_cards(f"did:{did}"))]

    def tu():
        if mw.col is None or not so_moi_chu(c):
            return
        nids = [n for did in dids for n in note_tu(mw.col, c, mw.col.find_cards(f"did:{did}"))]
        if nids:
            chay(list(dict.fromkeys(nids)), c)

    if cau:
        chay_cau(list(dict.fromkeys(cau)), c, sau=tu)  # xong rồi mới làm từ đơn: không ghi chồng hai việc nền
    else:
        tu()


TIEN_TO_CAU = "cau_"  # ★ / ◇ riêng của tab Câu (kanji.cau_hinh_tab): cau_vn_lq_so, cau_kj_lien_quan, …


def chay_cau(nids, c, sau=None):
    """Từ gợi ý trên thẻ câu (bộ của tab Câu): các note câu (không phải từ đơn) trong `nids`, mỗi chữ kanji của câu
    vài từ đơn khác có chữ đó, ghi vào trường như từ liên quan của từ đơn (ke_hoach, ten_truong). Số từ mỗi chữ, cách
    chọn: ◇ / ★ riêng của tab Câu (cau_vn_lq_so, cau_kj_lien_quan, cau_kj_phu_am, cau_kj_uu_tien_he_thong,
    cau_kj_uu_tien_co; chưa đặt: mặc định, không theo tab Tạo thẻ mới); 0 = tắt. Không đụng danh sách chữ thiếu từ.
    Chạy nền, một bước hoàn tác, báo bằng tooltip khi có ghi; xong (kể cả không ghi / lỗi) gọi sau()."""
    v = cau_hinh_tab(c, TIEN_TO_CAU)
    so = so_moi_chu(v)

    def het(*_):
        if sau:
            sau()

    if mw.col is None or not so or not nids:
        het()
        return
    ten = ten_truong(c)

    def tinh(col):
        don = set(tu_don(col, c, nids))
        cau = [n for n in nids if n not in don]
        return ke_hoach(col, KanjiKem(v), cau, so) if cau else KeHoach([], 0, 0, 0)

    def da_tinh(kh):
        if kh is None or kh.thieu_truong or not kh.viec:
            if kh is not None and kh.thieu_truong:
                tooltip(f"◇ Gợi ý thẻ câu: kiểu note câu chưa có trường <b>{html.escape(kh.thieu_truong)}</b> (nạp "
                        "mẫu thẻ mới trước).", period=8000, parent=mw)
            het()
            return
        thieu = f"; {kh.khong_co} câu không có từ gợi ý" if kh.khong_co else ""
        bao = (f"◇ Gợi ý thẻ câu: ghi {len(kh.viec)} / {kh.so_note} câu ({kh.so_tu} từ, tối đa {so} từ mỗi chữ)"
               f"{thieu}. Hoàn tác: Edit > Undo.")
        CollectionOp(mw, lambda col: ghi(col, kh.viec, ten)).success(
            lambda _r: (tooltip(bao, period=8000, parent=mw), het())).failure(het).run_in_background()

    QueryOp(parent=mw, op=tinh, success=da_tinh).failure(het).with_progress(
        "Đang tìm từ gợi ý cho thẻ câu…").run_in_background()


class NutSo(QPushButton):
    """Nút "◇ JP_VN" ở các tab tạo bộ thẻ lọc: số từ liên quan mỗi chữ trên thẻ từ (config vn_lq_so; 0 = tắt).
    Chung cho mọi tab của cửa sổ: đổi ở một tab thì nút ở tab khác theo, rồi lưu config (luu: hàm lưu config).
    tien_to (vd TIEN_TO_CAU, tab Câu "◇ Câu"): ◇ riêng của tab, khoá <tien_to>vn_lq_so (kanji.cau_hinh_tab): số từ
    gợi ý mỗi chữ trên thẻ câu của các bộ tab đó tạo (chay_cau); chỉ nút cùng tiền tố theo nhau."""

    def __init__(self, c, luu, tien_to=""):
        super().__init__()
        self.c, self._luu, self.tien_to = c, luu, tien_to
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
            f"Từ đơn (tag {', '.join(NhomCau(c).tag_don) or '-'}): mỗi chữ kanji của từ thêm vài từ đơn "
            f"khác có chữ đó, ghi vào trường {ten_truong(c)}; mẫu thẻ hiện thành ô (JP_VN hai mặt, VN_JP / JP_LS mặt "
            "sau), bấm ô xem thẻ gốc.\nTự làm mới mỗi lần Build / Rebuild bộ thẻ lọc có thẻ JP_VN / VN_JP / JP_LS trên "
            "máy tính.\nChọn từ như ★ của thẻ kanji (cách chọn, phủ âm, ưu tiên VN_JP / JP_LS, cờ): từ đã học "
            "trước, thiếu thì thêm từ chưa học; không lặp một từ ở hai chữ. 0 = tắt.")
        if tien_to:
            self.setToolTip(
                f"Thẻ câu của các bộ tab này tạo: mỗi chữ kanji của câu thêm vài từ đơn có chữ đó, ghi vào trường "
                f"{ten_truong(c)} (mẫu thẻ hiện thành ô như thẻ từ). Số riêng của tab, không theo tab Tạo thẻ mới.\n"
                "Tự làm mới mỗi lần Build / Rebuild các bộ đó trên máy tính.\nChọn từ theo nút ★ cạnh bên (riêng của "
                "tab): từ đã học trước, thiếu thì thêm từ chưa học; không lặp một từ ở hai chữ. 0 = tắt.")
        self._hien()

    def _hien(self):
        so = so_moi_chu(cau_hinh_tab(self.c, self.tien_to))
        self.o_so.blockSignals(True)
        self.o_so.setValue(so)
        self.o_so.blockSignals(False)
        ten = "Câu" if self.tien_to == TIEN_TO_CAU else "JP_VN"
        self.setText(f"◇ {ten} {so} từ / chữ" if so else f"◇ {ten}: tắt")

    def _dat(self, so):
        self.c[self.tien_to + "vn_lq_so"] = so
        for o in self.window().findChildren(NutSo):
            if o.tien_to == self.tien_to:
                o._hien()
        self._luu(self.c)
