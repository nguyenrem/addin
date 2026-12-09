"""Phần lõi (không giao diện) của cửa sổ Thẻ kanji: đọc note JP_KJ, đề xuất Expression, ghi.

Chữ kanji lấy từ:
- tên file trong collection.media: file tên đúng một chữ Hán, vd 漢.gif, 漢.svg (của tao_gif_kanji) -> 漢;
  bỏ 漢_zh.gif, 漢_tw.gif, 漢字.gif, kana, 々, bộ thủ ⺉…;
- note đã có: chữ kanji đầu tiên của trường chứa chữ (Japan).
Mỗi chữ một dòng (Dong) gồm các note của từng kiểu note trong config "loai". Kiểu note nào chưa có note của chữ đó thì
Ghi thêm note mới: trường Japan = chữ, Expression, tag, bộ. Chữ trong "bo_qua" không được thêm (vẫn điền Expression nếu
đã có note). Expression theo furigana.py (như "Python Fill > Furigana" của dự án TextToImageWebAPI); thẻ kanji theo âm
On / Kun của KANJIDIC2 (am.py; chỉ để đề xuất, không ghi vào note). Bộ thủ (trường Radical, vd 水 Thủy (85)) theo
am.py, chỉ điền ô đang trống.
Phạm vi ghi: "ca" = thêm note / tag + Expression + bộ thủ; "expr" = thêm note / tag + Expression; "bo" = chỉ điền bộ
thủ của note đã có.
"""

import html
import os
import re
import unicodedata
from typing import NamedTuple

from anki.collection import AddNoteRequest, OpChanges

from . import am, furigana

TEN_HOAN_TAC = "Thẻ kanji: điền Expression, bộ thủ"
PHAM_VI = ("ca", "expr", "bo")

# chữ Hán như tim_vn_jp_tuong_ung: CJK Unified Ideographs, mở rộng A, chữ tương thích, mở rộng B trở đi
# (không tính 々, 〆, bộ thủ ⺉…, kana, dấu câu)
_RE_KANJI = re.compile("[㐀-䶿一-鿿豈-﫿\U00020000-\U0003134f]")
_RE_THE = re.compile(r"<[^>]*>")


def chu_thuan(noi_dung):
    """Nội dung trường -> chữ thuần: bỏ thẻ HTML, &nbsp;…"""
    return unicodedata.normalize("NFC", html.unescape(_RE_THE.sub("", noi_dung or ""))).strip()


_RE_DONG_AM = re.compile(r"<br\s*/?>|</(?:div|p|li)>", re.IGNORECASE)
_RE_TACH_AM = re.compile("[、,，;；/／・]")


def tach_am(chuoi):
    """Chuỗi âm On / Kun (am.tra, vd "コウ、ゴ") -> danh sách âm (tách theo 、 , ; / ・ và xuống dòng)."""
    return [x.strip() for x in _RE_TACH_AM.split(chu_thuan(_RE_DONG_AM.sub("、", chuoi or ""))) if x.strip()]


def doc_on(on):
    """Âm On (KANJIDIC2) -> cách đọc trong Expression của thẻ kanji: mọi âm On, hiragana, nối bằng ・, không trùng,
    bỏ "-" / "."; vd "コウ、ゴ" -> "こう・ご" (Expression 降[こう・ご]); "" nếu không có âm On."""
    ra = []
    for x in tach_am(on):
        x = "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in x.replace("-", "").replace(".", ""))
        if x and x not in ra:
            ra.append(x)
    return "・".join(ra)


def doc_kun(kun):
    """Âm Kun (KANJIDIC2) -> âm Kun đứng một mình (chữ kanji tự là một từ): âm không có "." (cần okurigana) và "-" (tiền / hậu
    tố), nối bằng ・, không trùng; bỏ âm chỉ là âm có "." viết liền (うまれ = う.まれ). Vd 上 "うえ、-うえ、うわ-、かみ、
    あ.げる…" -> "うえ・かみ"; 降 "お.りる、ふ.る…" -> ""."""
    ds = tach_am(kun)
    co_cham = {x.strip("-").replace(".", "") for x in ds if "." in x}
    ra = []
    for x in ds:
        if "." not in x and "-" not in x and x not in co_cham and x not in ra:
            ra.append(x)
    return "・".join(ra)


def kanji_trong_media(thu_muc):
    """Các chữ kanji có file tên đúng một chữ trong thư mục, không trùng, theo mã Unicode (= theo bộ thủ).
    漢_zh.gif, 漢_tw.gif (GIF tiếng Trung / Đài Loan), 漢字.gif, 嬉1.gif… bị bỏ."""
    chu = set()
    with os.scandir(thu_muc) as ds:
        for f in ds:
            goc = unicodedata.normalize("NFC", os.path.splitext(f.name)[0])
            if _RE_KANJI.fullmatch(goc) and f.is_file():
                chu.add(goc)
    return sorted(chu)


def chu_bo_qua(cfg):
    return set(_RE_KANJI.findall(unicodedata.normalize("NFC", cfg.get("bo_qua") or "")))


def _vi_tri(kieu, ten):
    """Vị trí trường `ten` (không phân biệt hoa thường) trong kiểu note; None nếu không có."""
    ten = (ten or "").casefold()
    return next((i for i, f in enumerate(kieu["flds"]) if f["name"].casefold() == ten), None)


class Loai(NamedTuple):
    ten: str  # kiểu note, vd Japanese_JP-KJ
    nhan: str  # nhãn ngắn trong bảng: tag đầu tiên (JP_KJ), không có tag thì tên kiểu note
    mid: int
    i_chu: int  # vị trí trường chứa chữ kanji (Japan)
    i_expr: int  # vị trí trường Expression
    tags: tuple
    bo: str
    loi: str  # "" hoặc lý do không dùng được
    i_bo: int = -1  # vị trí trường Radical (bộ thủ), -1: kiểu note không có (không điền)


def doc_loai(col, cfg):
    """Các kiểu note trong cfg["loai"]; kiểu note thiếu / thiếu trường thì Loai.loi ghi lý do."""
    ten_expr = cfg.get("truong_expression") or "Expression"
    ra = []
    for l in cfg.get("loai") or []:
        ten = l.get("kieu_note") or ""
        tags = tuple((l.get("tag") or "").split())
        nhan = tags[0] if tags else ten
        bo = (l.get("bo") or "").strip() or "Kanji"
        ten_chu = l.get("truong") or "Japan"
        kieu = col.models.by_name(ten)
        if not kieu:
            ra.append(Loai(ten, nhan, 0, -1, -1, tags, bo, "không có kiểu note này"))
            continue
        i_chu, i_expr = _vi_tri(kieu, ten_chu), _vi_tri(kieu, ten_expr)
        i_bo = _vi_tri(kieu, cfg.get("truong_bo") or "Radical")
        loi = ""
        if i_chu is None or i_expr is None:
            loi = f"không có trường {ten_chu if i_chu is None else ten_expr}"
        ra.append(Loai(ten, nhan, kieu["id"], -1 if i_chu is None else i_chu, -1 if i_expr is None else i_expr, tags,
                       bo, loi, -1 if i_bo is None else i_bo))
    return ra


def _truong(cac, i):
    """Nội dung trường thứ i, None nếu không có trường đó."""
    return cac[i] if 0 <= i < len(cac) else None


def _note_theo_chu(col, l):
    """Note của kiểu note l: [(chữ kanji, nid, các trường, thiếu tag của l không)], chữ = chữ kanji đầu tiên của trường
    chứa chữ."""
    can = {t.casefold() for t in l.tags}
    ra = []
    for nid, flds, tags in col.db.all("select id, flds, tags from notes where mid = ? order by id", l.mid):
        cac = flds.split("\x1f")
        m = _RE_KANJI.search(chu_thuan(cac[l.i_chu])) if l.i_chu < len(cac) else None
        if m:
            ra.append((m.group(), nid, cac, not can <= {t.casefold() for t in tags.split()}))
    return ra


class Dong:
    """Một chữ kanji: các note của từng kiểu note, đề xuất Expression, lựa chọn trong cửa sổ."""

    __slots__ = ("k", "media", "notes", "thieu_tag", "nguon", "furi", "doc", "sua_cach", "tay", "am", "bo", "bo_cu",
                 "theo_am")

    def __init__(self, k, so_loai):
        self.k = k
        self.media = False  # có file trong collection.media
        self.notes = [[] for _ in range(so_loai)]  # mỗi kiểu note: [(nid, Expression)]
        self.thieu_tag = []  # vị trí kiểu note có note thiếu tag của kiểu đó (Ghi sẽ gắn)
        self.nguon = k  # chữ để điền furigana: trường Japan của note đầu tiên, chưa có note thì chính chữ đó
        # Expression đề xuất: thẻ kanji -> âm Kun đứng một mình 上[うえ・かみ] (doc_kun), không có thì mọi âm On
        # 降[こう・ご] (doc_on); còn lại add_furigana(nguon)
        self.furi = ""
        self.theo_am = ""  # furi theo "kun" / "on" của thẻ kanji; "": theo pykakasi
        self.doc = []  # các cách đọc để chọn (cách của furi đứng đầu); [] nếu nguon không phải một chữ
        self.sua_cach = None  # fix_furigana_spaces(Expression đầu tiên đã có [ ]), None nếu không note nào có
        self.tay = None  # Expression chọn / gõ tay trong cửa sổ
        self.am = ("", "")  # (On, Kun) theo KANJIDIC2: chỉ để đề xuất Expression, không ghi vào note
        self.bo = ""  # bộ thủ theo KANJIDIC2, vd 水 Thủy (85)
        self.bo_cu = {}  # nid -> Radical hiện tại; None: kiểu note không có trường Radical

    def bo_moi(self):
        """Bộ thủ điền vào ô Radical trống: giá trị đã có ở note khác của chữ này (các note giữ cùng một giá trị),
        chưa note nào có thì KANJIDIC2."""
        return next((b for b in self.bo_cu.values() if b is not None and chu_thuan(b)), "") or self.bo

    def can_bo(self):
        """nid các note sẽ được điền bộ thủ: ô Radical đang trống mà có giá trị để điền."""
        bo = self.bo_moi()
        return [n for n, b in self.bo_cu.items() if b is not None and bo and not chu_thuan(b)]

    def trang_thai_bo(self):
        """dien: Ghi điền bộ thủ | khong_co: note có trường Radical mà chưa có bộ, KANJIDIC2 cũng không có | dung."""
        if self.can_bo():
            return "dien"
        if not self.bo_moi() and any(b is not None for b in self.bo_cu.values()):
            return "khong_co"
        return "dung"

    def de_xuat(self, quy_tac):
        """quy_tac "giu" (như code cũ): Expression đã có [ ] thì giữ, chỉ sửa dấu cách (thẻ kanji: giữ âm add-on Tìm
        tương ứng điền theo từ, vd 随[ずい]); "lai" hoặc chưa có [ ]: thẻ kanji theo âm Kun đứng một mình / âm On
        (上[うえ・かみ], 降[こう・ご]), còn lại furigana từ Japan."""
        if quy_tac == "giu" and self.sua_cach is not None:
            return self.sua_cach
        return self.furi

    def moi(self, quy_tac):
        return self.tay if self.tay is not None else self.de_xuat(quy_tac)

    def cu(self):
        return [e for ds in self.notes for _, e in ds]

    def nids(self):
        return [n for ds in self.notes for n, _ in ds]

    def thieu(self, cac_loai, bo_qua):
        """Vị trí các kiểu note chưa có note của chữ này (Ghi sẽ thêm)."""
        if self.k in bo_qua:
            return []
        return [i for i, l in enumerate(cac_loai) if not l.loi and not self.notes[i]]

    def trang_thai_expr(self, quy_tac):
        """Expression so với Expression mới: dung | khong_doc | dien | sua."""
        moi = self.moi(quy_tac)
        cu = self.cu()
        if all(e == moi for e in cu):
            return "dung"
        if self.tay is None and not furigana.co_furigana(moi):
            return "khong_doc"
        if all(not chu_thuan(e) for e in cu if e != moi):
            return "dien"
        return "sua"

    def trang_thai(self, cac_loai, bo_qua, quy_tac, pham_vi="ca"):
        """Việc chính của dòng theo phạm vi ghi: them (thiếu note / tag) | dien | sua (Expression) | bo (điền bộ
        thủ) | khong_doc (không có cách đọc cho Expression) | dung."""
        if pham_vi == "bo":
            return "bo" if self.trang_thai_bo() == "dien" else "dung"
        if self.thieu(cac_loai, bo_qua) or self.thieu_tag:
            return "them"
        te = self.trang_thai_expr(quy_tac)
        if te in ("dien", "sua"):
            return te
        if pham_vi == "ca" and self.trang_thai_bo() == "dien":
            return "bo"
        return te


def doc(col, cfg):
    """Đọc mọi chữ kanji (chạy ở luồng phụ): (các Loai, [Dong] theo mã Unicode, số chữ trong collection.media)."""
    cac_loai = doc_loai(col, cfg)
    bo_qua = chu_bo_qua(cfg)
    media = set(kanji_trong_media(col.media.dir()))
    dong = {}
    for k in media - bo_qua:
        dong[k] = Dong(k, len(cac_loai))
        dong[k].media = True
    for i, l in enumerate(cac_loai):
        if l.loi:
            continue
        for k, nid, cac, thieu_tag in _note_theo_chu(col, l):
            d = dong.get(k)
            if d is None:
                d = dong[k] = Dong(k, len(cac_loai))
                d.media = k in media
            if not d.cu():
                d.nguon = chu_thuan(cac[l.i_chu]) or k
            d.notes[i].append((nid, cac[l.i_expr] if l.i_expr < len(cac) else ""))
            d.bo_cu[nid] = _truong(cac, l.i_bo)
            if thieu_tag and i not in d.thieu_tag:
                d.thieu_tag.append(i)
    for d in dong.values():
        d.am = am.tra(d.k)
        d.bo = am.bo(d.k, cfg.get("dang_bo"))
        d.furi = furigana.add_furigana(d.nguon)
        if d.nguon == d.k:  # thẻ kanji: âm Kun đứng một mình, không có thì mọi âm On (KANJIDIC2)
            dau = d.furi[len(d.k) + 1:-1] if d.furi.startswith(d.k + "[") and d.furi.endswith("]") else ""
            kun, on = doc_kun(d.am[1]), doc_on(d.am[0])
            if kun or on:
                d.theo_am = "kun" if kun else "on"
                d.furi = f"{d.k}[{kun or on}]"
            # nút chọn: đề xuất, âm On, từng âm Kun đứng một mình, cách pykakasi
            d.doc = list(dict.fromkeys(x for x in [kun or on, on] + kun.split("・") + [dau] + furigana.cach_doc(d.k)
                                       if x))
        for e in d.cu():
            if furigana.co_furigana(e):
                d.sua_cach = furigana.fix_furigana_spaces(e)
                break
    return cac_loai, sorted(dong.values(), key=lambda d: d.k), len(media)


class KetQuaGhi(NamedTuple):
    changes: OpChanges
    so_expr: int  # note đổi Expression
    so_tag: int  # note được gắn tag còn thiếu
    so_them: int  # note mới
    loi: list
    so_bo: int = 0  # note được điền bộ thủ


def _dien_bo(note, l, bo):
    """Điền bộ thủ vào ô Radical đang trống của note; True nếu có điền."""
    if bo and 0 <= l.i_bo < len(note.fields) and not chu_thuan(note.fields[l.i_bo]):
        note.fields[l.i_bo] = bo
        return True
    return False


def ghi(col, cfg, viec, pham_vi="ca"):
    """Ghi các chữ trong viec [(chữ, Expression mới, có ghi Expression vào note đã có không)] (phần tử thứ ba bỏ trống
    = có) trong một bước hoàn tác TEN_HOAN_TAC, theo phạm vi ghi (PHAM_VI):
    - "ca" / "expr": Expression mới vào mọi note đã có của chữ đó, gắn tag của kiểu note nếu thiếu, thêm note cho kiểu
      note còn thiếu (Japan = chữ, Expression mới);
    - "ca" / "bo": điền bộ thủ vào ô Radical đang trống (Dong.bo_moi), cả note mới;
    - "bo" không đổi Expression, không gắn tag, không thêm note.
    Đọc lại note ngay lúc ghi. Trả KetQuaGhi."""
    cac_loai = doc_loai(col, cfg)
    bo_qua = chu_bo_qua(cfg)
    co_expr, co_bo = pham_vi in ("ca", "expr"), pham_vi in ("ca", "bo")
    can = {}
    for muc in viec:
        k, moi, ghi_expr = (tuple(muc) + (True,))[:3]
        can[k] = (moi, ghi_expr and co_expr)
    co = []  # mỗi kiểu note: {chữ: [nid]}
    for l in cac_loai:
        m = {}
        if not l.loi:
            for k, nid, _cac, _thieu_tag in _note_theo_chu(col, l):
                if k in can:
                    m.setdefault(k, []).append(nid)
        co.append(m)
    notes, them_moi, loi = [], [], []
    so_expr = so_tag = so_bo = 0
    for k, (moi, ghi_expr) in can.items():
        cua_chu = [(l, col.get_note(nid)) for i, l in enumerate(cac_loai) if not l.loi for nid in co[i].get(k, [])]
        d = Dong(k, 0)  # bộ thủ điền vào ô trống: như cửa sổ (Dong.bo_moi), theo nội dung note lúc ghi
        d.bo = am.bo(k, cfg.get("dang_bo"))
        d.bo_cu = {note.id: _truong(note.fields, l.i_bo) for l, note in cua_chu}
        bo_thu = d.bo_moi() if co_bo else ""
        for l, note in cua_chu:
            doi = False
            if ghi_expr and note.fields[l.i_expr] != moi:
                note.fields[l.i_expr] = moi
                so_expr += 1
                doi = True
            if co_bo and _dien_bo(note, l, bo_thu):
                so_bo += 1
                doi = True
            if co_expr:
                da_co = {t.casefold() for t in note.tags}
                thieu_tag = [t for t in l.tags if t.casefold() not in da_co]
                if thieu_tag:
                    note.tags = list(note.tags) + thieu_tag
                    so_tag += 1
                    doi = True
            if doi:
                notes.append(note)
        if co_expr and k not in bo_qua:
            for i, l in enumerate(cac_loai):
                if not l.loi and not co[i].get(k):
                    them_moi.append((l, k, moi, bo_thu))
    bo = {}  # tên bộ -> id bộ; None: chưa có (tạo lúc ghi); 0: là bộ lọc, không thêm được
    for l, *_ in them_moi:
        if l.bo not in bo:
            did = col.decks.id_for_name(l.bo)
            bo[l.bo] = 0 if did and col.decks.is_filtered(did) else (did or None)
            if bo[l.bo] == 0:
                loi.append(f"bộ {l.bo} là bộ lọc: không thêm note {l.nhan}")
    them_moi = [x for x in them_moi if bo[x[0].bo] != 0]
    if not notes and not them_moi:
        return KetQuaGhi(OpChanges(), 0, 0, 0, loi, 0)
    pos = col.add_custom_undo_entry(TEN_HOAN_TAC)
    if notes:
        col.update_notes(notes)
    if them_moi:
        yeu_cau = []
        for l, k, moi, bo_thu in them_moi:
            if bo[l.bo] is None:
                bo[l.bo] = col.decks.id(l.bo)
            note = col.new_note(col.models.get(l.mid))
            note.fields[l.i_chu] = k
            note.fields[l.i_expr] = moi
            _dien_bo(note, l, bo_thu)
            note.tags = list(l.tags)
            yeu_cau.append(AddNoteRequest(note=note, deck_id=bo[l.bo]))
        col.add_notes(yeu_cau)
    return KetQuaGhi(col.merge_undo_entries(pos), so_expr, so_tag, len(them_moi), loi, so_bo)
