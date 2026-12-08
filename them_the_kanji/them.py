"""Thêm note kanji từ tên file trong collection.media.

Mỗi chữ kanji có file tên đúng một chữ (vd 漢.gif, 漢.svg do tao_gif_kanji tạo) thành một note của từng kiểu note
trong config "loai": chỉ điền trường "truong" (Japan) bằng chữ đó, gắn tag "tag", vào bộ "bo". Chữ đã có note của
kiểu note đó (chữ kanji đầu tiên của trường) thì bỏ qua, nên chạy lại chỉ thêm chữ mới. Note có sẵn của kiểu note
đó mà thiếu tag thì gắn thêm tag. Không ghi gì vào media.
"""

import html
import os
import re
import unicodedata

from anki.collection import AddNoteRequest, OpChanges

# chữ Hán như tim_vn_jp_tuong_ung: CJK Unified Ideographs, mở rộng A, chữ tương thích, mở rộng B trở đi
# (không tính 々, 〆, bộ thủ ⺉…, kana, dấu câu)
_RE_KANJI = re.compile("[㐀-䶿一-鿿豈-﫿\U00020000-\U0003134f]")
_RE_THE = re.compile(r"<[^>]*>")


def _chu_thuan(noi_dung):
    return unicodedata.normalize("NFC", html.unescape(_RE_THE.sub("", noi_dung or ""))).strip()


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


def _vi_tri(kieu, ten):
    """Vị trí trường `ten` (không phân biệt hoa thường) trong kiểu note; None nếu không có."""
    ten = (ten or "").casefold()
    return next((i for i, f in enumerate(kieu["flds"]) if f["name"].casefold() == ten), None)


def doc_note(col, mid, i, tags):
    """Note đã có của kiểu note `mid`: (các chữ đã có note: chữ kanji đầu tiên trong trường thứ i của mỗi note,
    id các note thiếu một trong các tag `tags`)."""
    co, thieu_tag, can = set(), [], {t.casefold() for t in tags}
    for nid, flds, tag in col.db.all("select id, flds, tags from notes where mid = ?", mid):
        cac = flds.split("\x1f")
        m = _RE_KANJI.search(_chu_thuan(cac[i])) if i < len(cac) else None
        if m:
            co.add(m.group())
        if not can <= {t.casefold() for t in tag.split()}:
            thieu_tag.append(nid)
    return co, thieu_tag


def them(col, cfg):
    """Thêm note kanji còn thiếu cho mọi kiểu note trong cfg["loai"] (một bước undo); note đã có của các kiểu note
    đó mà thiếu tag thì gắn thêm (add-on Tìm tương ứng tìm thẻ kanji theo tag).
    Trả (OpChanges, số chữ kanji trong media,
    [(kiểu note, số note thêm, số chữ đã có, bộ, tag, số note gắn tag, lỗi)])."""
    bo_qua = set(_RE_KANJI.findall(unicodedata.normalize("NFC", cfg.get("bo_qua") or "")))
    kanji = [k for k in kanji_trong_media(col.media.dir()) if k not in bo_qua]
    yeu_cau, gan_tag, kq = [], [], []
    for loai in cfg.get("loai") or []:
        ten, truong = loai.get("kieu_note") or "", loai.get("truong") or "Japan"
        ten_bo, tags = (loai.get("bo") or "").strip() or "Kanji", (loai.get("tag") or "").split()
        kieu = col.models.by_name(ten)
        if not kieu:
            kq.append((ten, 0, 0, ten_bo, tags, 0, "không có kiểu note này"))
            continue
        i = _vi_tri(kieu, truong)
        if i is None:
            kq.append((ten, 0, 0, ten_bo, tags, 0, f"không có trường {truong}"))
            continue
        da_co, thieu_tag = doc_note(col, kieu["id"], i, tags)
        if thieu_tag:
            gan_tag.append((thieu_tag, " ".join(tags)))
        thieu = [k for k in kanji if k not in da_co]
        if thieu:
            did = col.decks.id_for_name(ten_bo)
            if did and col.decks.is_filtered(did):
                kq.append((ten, 0, len(kanji) - len(thieu), ten_bo, tags, len(thieu_tag), f"bộ {ten_bo} là bộ lọc"))
                continue
            did = did or col.decks.id(ten_bo)
            for k in thieu:
                note = col.new_note(kieu)
                note.fields[i] = k
                note.tags = list(tags)
                yeu_cau.append(AddNoteRequest(note=note, deck_id=did))
        kq.append((ten, len(thieu), len(kanji) - len(thieu), ten_bo, tags, len(thieu_tag), ""))
    changes = OpChanges()
    for nids, tag in gan_tag:
        changes = col.tags.bulk_add(nids, tag).changes
    if yeu_cau:
        changes = col.add_notes(yeu_cau)
    return changes, len(kanji), kq


def bao_cao(so_kanji, kq):
    """Vd: 6419 chữ kanji trong collection.media / Japanese_JP-KJ: +6419 → Kanji::JP_KJ (đã có 0)."""
    dong = [f"{so_kanji} chữ kanji trong collection.media"]
    for ten, so_them, so_co, ten_bo, tags, so_gan, loi in kq:
        if loi:
            chu = f"{ten}: lỗi, {loi}"
        else:
            chu = f"{ten}: +{so_them}" + (f" → {ten_bo}" if so_them else "") + f" (đã có {so_co})"
        if so_gan:
            chu += f"; gắn tag {' '.join(tags)} cho {so_gan} note có sẵn"
        dong.append(chu)
    return "\n".join(dong)
