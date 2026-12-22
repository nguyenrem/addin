"""Không tự phát video ở mặt chọn của các kiểu note / loại thẻ chọn (mặc định: hai mặt thẻ JP_VN, VN_JP của
Japanese_JP-VN, và Japanese_VN-JP). Mục config: "Kiểu note" (mọi loại thẻ) hoặc "Kiểu note::Loại thẻ".

Anki tự phát mọi thẻ [sound:] trên mặt thẻ, kể cả video; template không chặn được. Phần này bỏ video khỏi danh sách
tự phát qua hook av_player_will_play_tags. Bấm nút phát hoặc phím R vẫn phát được: hook này không chạy khi phát lại.
Chỉ có tác dụng trên Anki máy tính; điện thoại (AnkiDroid) do template xử lý. Config: phần "mp4".
"""

import os

from anki.sound import SoundOrVideoTag
from aqt import gui_hooks

from ... import chung

MAT = {"question": "truoc", "answer": "sau"}


def _cau_hinh():
    c = chung.cau_hinh("mp4")
    return (set(c.get("kieu_note", [])), set(c.get("mat", ["truoc", "sau"])),
            {d.lower().lstrip(".") for d in c.get("duoi_video", [])})


def _the(context):
    card = getattr(context, "card", None)
    return card() if callable(card) else card


def _bo_video(tags, side, context):
    if not tags:
        return
    kieu_note, mat, duoi = _cau_hinh()
    if MAT.get(side) not in mat:
        return
    card = _the(context)
    if card is None:
        return
    ten = card.note_type()["name"]
    if ten not in kieu_note and f"{ten}::{card.template()['name']}" not in kieu_note:
        return
    tags[:] = [t for t in tags if not (isinstance(t, SoundOrVideoTag)
                                       and os.path.splitext(t.filename)[1].lower().lstrip(".") in duoi)]


gui_hooks.av_player_will_play_tags.append(_bo_video)
