"""Trình phát có thanh chạy (#ls-thanh) của các mẫu thẻ (thẻ từ: JP_LS mặt trước, JP_VN / VN_JP mặt sau, VN_JP mặt
trước, JP_LS mặt sau; GM; JP-KJ, nhiều âm thanh: thanh chia đoạn mỗi từ): mẫu không chứa thẻ âm thanh của Anki cho
trường đó (Anki tự phát thì mẫu không biết đang phát tới đâu) mà tự phát bằng <audio>, nên cần nội dung trường.

- card_will_show: mặt thẻ có <div id="ls-thanh" data-truong="…"> thì ghi vào chính div đó nội dung trường (data-am-goc:
  mẫu tách file, nid của từ, tiếng ngắt) và tên các file theo thứ tự, không trùng (data-am, JSON: cho mẫu cũ). Div có
  thêm data-cac-truong="A B …" (mẫu tự chọn trường lúc hiện, vd thẻ chia thể Japanese_VB: âm của thể gốc / thể đích):
  ghi thêm data-am-cac = JSON {trường: nội dung} các trường đó có âm thanh; mẫu đặt data-truong, data-am-goc trước khi
  trình phát chạy.
  AnkiDroid không có add-on: mẫu tự lấy trường qua JS API.
- Luôn tự phát: ở màn ôn, Anki chỉ cho trang tự phát khi bộ thẻ bật tự phát âm thanh (setPlaybackRequiresGesture ở
  _showQuestion, trước card_will_show; mặt sau giữ như mặt trước); mặt có trình phát thì add-on cho phép luôn.
- data-video="cho" (mặt sau JP_LS: phát sau video): Anki đang tự phát (video MP4) lúc hiện thì ghi data-cho-anki; mẫu
  chờ, Anki phát xong (av_player_did_end_playing, hàng đợi trống) thì gọi lsBatDau() của mẫu.
- Phím R / F5 (nghe lại) ở mặt có trình phát: gọi lsPhatLai() của mẫu thay cho phát lại của Anki."""

import html
import json
import re

from aqt import gui_hooks, mw
from aqt.qt import QTimer
from aqt.sound import av_player

MOC = 'id="ls-thanh"'
_RE_THANH = re.compile(r'<div\b[^>]*\bid="ls-thanh"[^>]*>')
_RE_TRUONG = re.compile(r'\bdata-truong="([^"]*)"')
_RE_CHO = re.compile(r'\bdata-video="cho"')
_RE_CAC = re.compile(r'\bdata-cac-truong="([^"]*)"')
_RE_AM = re.compile(r"\[sound:([^\]]+)\]")


def ten_file(note, truong):
    """Tên các file âm thanh trong trường `truong` của note, theo thứ tự, không trùng."""
    if truong not in note:
        return []
    return list(dict.fromkeys(html.unescape(x).strip() for x in _RE_AM.findall(note[truong]) if x.strip()))


def ghi_ten(text, note, anki_ban=False):
    """HTML thẻ có #ls-thanh: thêm data-am-goc = nội dung trường data-truong (mặc định Audio_JP), data-am = JSON tên
    file của trường đó; anki_ban: Anki đang tự phát gì đó, trình phát data-video="cho" thì thêm data-cho-anki (chờ
    lsBatDau)."""
    if MOC not in text:
        return text
    m = _RE_THANH.search(text)
    if not m or "data-am=" in m.group(0):
        return text
    t = _RE_TRUONG.search(m.group(0))
    truong = html.unescape(t.group(1)) if t else "Audio_JP"
    try:
        ds, goc = ten_file(note, truong), (note[truong] if truong in note else "")
    except Exception:  # note lỗi / không đọc được: mẫu báo "không có file"
        ds, goc = [], ""
    them = (f' data-am-goc="{html.escape(goc, quote=True)}"'
            f' data-am="{html.escape(json.dumps(ds, ensure_ascii=False), quote=True)}"')
    cac = _RE_CAC.search(m.group(0))
    if cac:  # mẫu tự chọn trường: nội dung mọi trường có âm trong danh sách
        try:
            nd = {t: note[t] for t in html.unescape(cac.group(1)).split() if t in note and _RE_AM.search(note[t])}
        except Exception:  # noqa: BLE001
            nd = {}
        them += f' data-am-cac="{html.escape(json.dumps(nd, ensure_ascii=False), quote=True)}"'
    if anki_ban and _RE_CHO.search(m.group(0)):
        them += " data-cho-anki"
    return text[: m.end() - 1] + them + text[m.end() - 1:]


def _anki_ban():
    try:
        return av_player.current_player is not None or bool(av_player._enqueued)
    except Exception:
        return False


def _card_will_show(text, card, kind):
    if MOC not in text:
        return text
    on = kind in ("reviewQuestion", "reviewAnswer")
    if on:
        try:
            mw.reviewer.web.setPlaybackRequiresGesture(False)
        except Exception:  # màn ôn chưa có web: mẫu không tự phát được (bấm nút)
            pass
    try:
        note = card.note()
    except Exception:
        return text
    return ghi_ten(text, note, anki_ban=on and _anki_ban())


def _mat_co_trinh_phat(r):
    """Mặt đang hiện ở màn ôn có trình phát #ls-thanh."""
    try:
        if r.card is None or r.state not in ("question", "answer"):
            return False
        return MOC in (r.card.question() if r.state == "question" else r.card.answer())
    except Exception:
        return False


def _phat_lai(goc):
    r = mw.reviewer
    if _mat_co_trinh_phat(r):
        r.web.eval("window.lsPhatLai && window.lsPhatLai()")
    else:
        goc()


def _anki_xong(*_a):
    """Anki phát xong một mục: hết hàng đợi thì báo trình phát đang chờ (data-cho-anki) bắt đầu."""
    def xem():
        if _anki_ban() or mw.state != "review" or not _mat_co_trinh_phat(mw.reviewer):
            return
        mw.reviewer.web.eval("window.lsBatDau && window.lsBatDau()")

    QTimer.singleShot(0, xem)


def _phim(state, shortcuts):
    if state != "review":
        return
    for i, x in enumerate(shortcuts):
        if isinstance(x, tuple) and len(x) >= 2 and x[0] in ("r", "R", "F5") and callable(x[1]):
            shortcuts[i] = (x[0], lambda goc=x[1]: _phat_lai(goc), *x[2:])


def cai_dat():
    gui_hooks.card_will_show.append(_card_will_show)
    gui_hooks.state_shortcuts_will_change.append(_phim)
    gui_hooks.av_player_did_end_playing.append(_anki_xong)
