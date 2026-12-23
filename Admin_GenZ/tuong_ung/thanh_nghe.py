"""Trình phát có thanh chạy ở mặt trước thẻ nghe JP_LS (mẫu Self/Japanese_LS, #ls-thanh): mẫu không chứa thẻ âm thanh
của Anki (Anki tự phát thì mẫu không biết đang phát tới đâu) mà tự phát bằng <audio>, nên cần tên file.

- card_will_show: thẻ có <div id="ls-thanh" data-truong="Audio_JP"> thì ghi tên các file âm thanh của trường đó (theo
  thứ tự, không trùng) vào data-am (JSON) của chính div đó. AnkiDroid không có add-on: mẫu tự lấy qua JS API.
- Thẻ nghe luôn tự phát: ở màn ôn, Anki chỉ cho trang tự phát khi bộ thẻ bật tự phát âm thanh (setPlaybackRequiresGesture
  ngay trước card_will_show); mặt trước có trình phát thì add-on cho phép luôn. Mặt sau / thẻ sau: Anki đặt lại.
- Phím R / F5 (nghe lại) ở mặt trước thẻ đó: gọi lsPhatLai() của mẫu thay cho phát lại của Anki (không có gì để phát)."""

import html
import json
import re

from aqt import gui_hooks, mw

MOC = 'id="ls-thanh"'
_RE_THANH = re.compile(r'<div\b[^>]*\bid="ls-thanh"[^>]*>')
_RE_TRUONG = re.compile(r'\bdata-truong="([^"]*)"')
_RE_AM = re.compile(r"\[sound:([^\]]+)\]")


def ten_file(note, truong):
    """Tên các file âm thanh trong trường `truong` của note, theo thứ tự, không trùng."""
    if truong not in note:
        return []
    return list(dict.fromkeys(html.unescape(x).strip() for x in _RE_AM.findall(note[truong]) if x.strip()))


def ghi_ten(text, note):
    """HTML thẻ có #ls-thanh: thêm data-am = JSON tên file của trường data-truong (mặc định Audio_JP)."""
    if MOC not in text:
        return text
    m = _RE_THANH.search(text)
    if not m or "data-am=" in m.group(0):
        return text
    t = _RE_TRUONG.search(m.group(0))
    truong = html.unescape(t.group(1)) if t else "Audio_JP"
    try:
        ds = ten_file(note, truong)
    except Exception:  # note lỗi / không đọc được: mẫu báo "không có file"
        ds = []
    them = f' data-am="{html.escape(json.dumps(ds, ensure_ascii=False), quote=True)}"'
    return text[: m.end() - 1] + them + text[m.end() - 1:]


def _card_will_show(text, card, kind):
    if MOC not in text:
        return text
    if kind == "reviewQuestion":
        try:
            mw.reviewer.web.setPlaybackRequiresGesture(False)
        except Exception:  # màn ôn chưa có web: mẫu nhắc bấm nút
            pass
    try:
        note = card.note()
    except Exception:
        return text
    return ghi_ten(text, note)


def _phat_lai(goc):
    r = mw.reviewer
    try:
        la_ls = r.card is not None and r.state == "question" and MOC in r.card.question()
    except Exception:
        la_ls = False
    if la_ls:
        r.web.eval("window.lsPhatLai && window.lsPhatLai()")
    else:
        goc()


def _phim(state, shortcuts):
    if state != "review":
        return
    for i, x in enumerate(shortcuts):
        if isinstance(x, tuple) and len(x) >= 2 and x[0] in ("r", "R", "F5") and callable(x[1]):
            shortcuts[i] = (x[0], lambda goc=x[1]: _phat_lai(goc), *x[2:])


def cai_dat():
    gui_hooks.card_will_show.append(_card_will_show)
    gui_hooks.state_shortcuts_will_change.append(_phim)
