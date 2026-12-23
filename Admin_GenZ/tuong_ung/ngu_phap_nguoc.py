"""Chiều ngược của liên kết ngữ pháp (ngu_phap: câu ví dụ lưu trong khối gm-vd của note ngữ pháp): thẻ câu hiện các
điểm ngữ pháp nhận câu đó làm ví dụ, bấm mở điểm (mẫu thẻ: mặt sau JP_VN / VN_JP / JP_LS, <div id="vn-gm">).

Máy tính: card_will_show ghi vào div đó data-gm = JSON [{nid, mau, nghia, bt, ma}] (note ngữ pháp, mẫu ngữ pháp =
truong_tu, nghĩa = Mean_VI, biến thể của câu = data-bt của dòng, mã = gm_truong_tag, vd N3-G001); mẫu thẻ dựng ô, bấm:
pycmd("kjtu:<nid>") như ô từ liên quan. AnkiDroid: mẫu tự tìm (ankiSearchCardWithCallback). Không ghi gì vào note."""

import html
import json

from aqt import gui_hooks, mw

from .. import chung

MOC = '<div id="vn-gm"'


def diem_cua(col, c, nid):
    """[{nid, mau, nghia, bt, ma}] các điểm ngữ pháp (note gm_kieu_note) có câu `nid` trong khối gm-vd, theo mã rồi
    nid."""
    from .loai import thoat
    from .ngu_phap import KIEU_NOTE, TRUONG_NGHIA, TRUONG_VD, doc_lien_ket

    kieu = c.get("gm_kieu_note") or KIEU_NOTE
    truong = c.get("gm_truong_vd") or TRUONG_VD
    try:
        nids = col.find_notes(f'"note:{thoat(kieu)}" "{thoat(truong)}:*gm-vd*{int(nid)}*"')
    except Exception:  # kiểu note / trường không có
        return []
    ten_mau, ten_ma = c.get("truong_tu") or "Japan", c.get("gm_truong_tag") or "Tag"
    kq = []
    for n in nids:
        note = col.get_note(n)
        if truong not in note:
            continue
        bt = next((b for lk, b in doc_lien_ket(note[truong]) if nid in lk), None)
        if bt is None:  # chữ số của nid nằm chỗ khác trong Note_, không phải liên kết
            continue
        lay = lambda t: note[t] if t in note else ""  # noqa: E731
        kq.append({"nid": str(n), "mau": lay(ten_mau), "nghia": lay(TRUONG_NGHIA), "bt": bt, "ma": lay(ten_ma)})
    return sorted(kq, key=lambda d: (d["ma"], int(d["nid"])))


def ghi(text, col, c, nid):
    """HTML thẻ có <div id="vn-gm">: thêm data-gm (diem_cua) vào div đó."""
    if MOC not in text:
        return text
    ds = json.dumps(diem_cua(col, c, nid), ensure_ascii=False)
    return text.replace(MOC, f'{MOC} data-gm="{html.escape(ds, quote=True)}"', 1)


def _card_will_show(text, card, kind):
    if MOC not in text or mw.col is None:
        return text
    try:
        return ghi(text, mw.col, chung.cau_hinh("tuong_ung"), card.nid)
    except Exception:  # lỗi đọc: thẻ vẫn hiện, không có ô ngữ pháp
        import traceback

        traceback.print_exc()
        return text


def cai_dat():
    gui_hooks.card_will_show.append(_card_will_show)
