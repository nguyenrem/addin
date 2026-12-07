"""Nút "GIF kanji" bên phải nút Preview của trình sửa thẻ, và việc bấm nút.

Bấm nút: lưu trường đang sửa -> lấy kanji ở trường nguồn -> (nền) tạo {kanji}.gif còn thiếu,
tải {kanji}.svg còn thiếu từ KanjiVG, lưu vào collection.media -> điền trường đích.
"""

import json
import os
import tempfile

from aqt import mw
from aqt.operations import QueryOp
from aqt.operations.note import update_note
from aqt.utils import showWarning, tooltip

from . import kanji as kj
from .ve_gif import tao_gif

LENH = "tao_gif_kanji"
ID_NUT = "tao-gif-kanji"
NHAN = "GIF kanji"

_MAC_DINH = {
    "truong_nguon": ["Japan", "Expression"],
    "truong_dich": "Image_JP-1",
    "bo_qua": "一",
    "kich_thuoc": 300,
    "ms_moi_net": 600,
    "ms_giu_cuoi": 2000,
    "ghi_de_gif": False,
}
_GIOI_HAN = {"kich_thuoc": (100, 600), "ms_moi_net": (100, 5000), "ms_giu_cuoi": (500, 10000)}

_dang_chay = False


def cau_hinh():
    cfg = dict(_MAC_DINH)
    cfg.update(mw.addonManager.getConfig(__name__.split(".")[0]) or {})
    if isinstance(cfg["truong_nguon"], str):
        cfg["truong_nguon"] = [cfg["truong_nguon"]]
    for khoa, (thap, cao) in _GIOI_HAN.items():
        try:
            cfg[khoa] = min(cao, max(thap, int(cfg[khoa])))
        except (TypeError, ValueError):
            cfg[khoa] = _MAC_DINH[khoa]
    cfg["bo_qua"] = str(cfg["bo_qua"] or "")
    return cfg


# Chèn một nhóm nút riêng ngay sau nhóm [Fields...][Cards...][Preview] (#notetype), chép class của
# nút có sẵn để cùng kiểu (sáng/tối). Không dùng class anki-addon-button: nút add-on khác sẽ bị bấm đúp.
_JS = r"""
(function () {
  const ID = %(id)s;
  let lan = 0;
  function gan() {
    if (document.getElementById(ID)) return true;
    const muc = document.getElementById("notetype");
    const nhom = muc && muc.querySelector(".button-group");
    if (!nhom) return false;
    const mau = nhom.querySelector("button");
    const boc = nhom.querySelector(".button-group-item");
    const g = nhom.cloneNode(false);
    g.removeAttribute("id");
    const b = document.createElement("button");
    b.id = ID;
    b.type = "button";
    b.tabIndex = -1;
    b.className = mau ? mau.className.replace(/\bactive\b/g, "").trim() : "label-button";
    b.title = %(goi_y)s;
    b.textContent = %(nhan)s;
    const tron = (x) => {
      x.style.setProperty("--border-left-radius", "5px");
      x.style.setProperty("--border-right-radius", "5px");
    };
    tron(b);
    b.addEventListener("mousedown", (e) => e.preventDefault());
    b.addEventListener("click", () => bridgeCommand(%(lenh)s));
    if (boc) {
      const w = boc.cloneNode(false);
      w.removeAttribute("id");
      tron(w);
      w.appendChild(b);
      g.appendChild(w);
    } else {
      g.appendChild(b);
    }
    nhom.after(g);
    return true;
  }
  (function thu() {
    if (!gan() && ++lan < 150) setTimeout(thu, 100);
  })();
})();
"""


def gan_nut(editor):
    """gui_hooks.editor_did_init: đăng ký lệnh và chèn nút vào thanh công cụ."""
    editor._links[LENH] = _bam
    cfg = cau_hinh()
    goi_y = (
        f"Tạo GIF thứ tự nét cho kanji trong {' / '.join(cfg['truong_nguon'])}, "
        f"lưu vào collection.media rồi điền {cfg['truong_dich']}"
    )
    editor.web.eval(
        _JS % {"id": json.dumps(ID_NUT), "goi_y": json.dumps(goi_y), "nhan": json.dumps(NHAN), "lenh": json.dumps(LENH)}
    )


def _bam(editor):
    if editor.note is None or _dang_chay:
        return
    try:
        editor.call_after_note_saved(lambda: _chay(editor), keepFocus=True)
    except TypeError:  # trình sửa thẻ mới (thử nghiệm) không có keepFocus
        editor.call_after_note_saved(lambda: _chay(editor))


def _chay(editor):
    global _dang_chay
    note = editor.note
    if note is None:
        return
    cfg = cau_hinh()
    dich = cfg["truong_dich"]
    cua_so = editor.parentWindow
    if dich not in note:
        tooltip(f"Loại note “{note.note_type()['name']}” không có trường {dich}.", parent=cua_so)
        return
    nguon, chu = kj.lay_nguon(note, cfg["truong_nguon"])
    if not nguon:
        tooltip(f"Trường {' / '.join(cfg['truong_nguon'])} trống hoặc không có trong loại note này.", parent=cua_so)
        return
    ds = kj.tach_kanji(chu, cfg["bo_qua"])
    if not ds:
        tooltip(f"Trường {nguon} không có kanji.", parent=cua_so)
        return
    thu_muc = mw.col.media.dir()

    def xong(kq):
        global _dang_chay
        _dang_chay = False
        _dien(editor, note, nguon, ds, kq, cfg)

    def hong(loi):
        global _dang_chay
        _dang_chay = False
        showWarning(f"Tạo GIF kanji lỗi: {loi}", parent=cua_so, title="GIF kanji")

    _dang_chay = True
    QueryOp(parent=cua_so, op=lambda col: _tao_media(col, thu_muc, ds, cfg), success=xong).failure(
        hong
    ).with_progress(f"Đang tạo GIF nét chữ: {''.join(ds)}").run_in_background()


def _bao(chu):
    mw.taskman.run_on_main(lambda: mw.progress.update(label=chu))


def _tao_media(col, thu_muc, ds, cfg):
    """Chạy nền. Trả {"gif": [kanji đã tạo GIF], "svg": [kanji đã tải SVG],
    "khong_co": [KanjiVG không có], "loi": ["kanji: lỗi mạng"]}."""
    kq = {"gif": [], "svg": [], "khong_co": [], "loi": []}
    for so, k in enumerate(ds, 1):
        duong_gif = os.path.join(thu_muc, f"{k}.gif")
        duong_svg = os.path.join(thu_muc, f"{k}.svg")
        can_gif = cfg["ghi_de_gif"] or not os.path.exists(duong_gif)
        can_svg = not os.path.exists(duong_svg)
        if not (can_gif or can_svg):
            continue
        _bao(f"Đang tạo GIF nét chữ: {k} ({so}/{len(ds)})")
        net = []
        if not can_svg:
            with open(duong_svg, encoding="utf-8", errors="replace") as f:
                net = kj.doc_net(f.read())
        if can_svg or (can_gif and not net):
            try:
                tai = kj.tai_svg(k)
            except Exception as e:
                kq["loi"].append(f"{k}: {e}")
                continue
            if tai is None:
                kq["khong_co"].append(k)
                continue
            if can_svg:
                _ghi(col, thu_muc, f"{k}.svg", tai)
                kq["svg"].append(k)
            if not net:
                net = kj.doc_net(tai.decode("utf-8", errors="replace"))
        if can_gif:
            if not net:
                kq["khong_co"].append(k)
                continue
            _ghi(col, thu_muc, f"{k}.gif", tao_gif(net, cfg["kich_thuoc"], cfg["ms_moi_net"], cfg["ms_giu_cuoi"]))
            kq["gif"].append(k)
    return kq


def _ghi(col, thu_muc, ten, du_lieu):
    """Lưu file vào collection.media đúng tên `ten` (ghi đè nếu đã có)."""
    duong = os.path.join(thu_muc, ten)
    if not os.path.exists(duong):
        col.media.write_data(ten, du_lieu)
        if os.path.exists(duong):
            return
    # Ghi đè: ghi file tạm rồi thay, để thư mục đổi thời gian sửa và lần đồng bộ sau thấy file mới
    so, tam = tempfile.mkstemp(dir=thu_muc, suffix=".tmp")
    try:
        with os.fdopen(so, "wb") as f:
            f.write(du_lieu)
        os.replace(tam, duong)
    except BaseException:
        try:
            os.remove(tam)
        except OSError:
            pass
        raise


def _dien(editor, note, nguon, ds, kq, cfg):
    dich = cfg["truong_dich"]
    cua_so = editor.parentWindow
    if kq["loi"]:
        showWarning(
            "Không tải được nét chữ từ KanjiVG (mạng?):\n" + "\n".join(kq["loi"]) + f"\n\nChưa điền {dich}, thử lại sau.",
            parent=cua_so,
            title="GIF kanji",
        )
        return
    thu_muc = mw.col.media.dir()

    def co(k, duoi):
        return os.path.exists(os.path.join(thu_muc, f"{k}.{duoi}"))

    ds_dien = [k for k in ds if co(k, "svg") or co(k, "gif")]
    gia_tri = "".join(kj.the_img(k, co(k, "svg"), co(k, "gif")) for k in ds_dien)
    if not gia_tri:
        tooltip(f"KanjiVG không có nét chữ cho: {''.join(ds)}. Chưa điền {dich}.", parent=cua_so)
        return

    dang_mo = editor.note is note
    if not dang_mo:  # đã chuyển sang note khác trong lúc chờ
        try:
            note = mw.col.get_note(note.id)
        except Exception:  # note chưa lưu (cửa sổ Add) hoặc đã bị xoá
            return
    doi = note[dich] != gia_tri
    if doi:
        note[dich] = gia_tri
        nap_lai = getattr(editor, "loadNoteKeepingFocus", None) if dang_mo else None
        if note.id:
            op = update_note(parent=cua_so, note=note)
            if nap_lai:
                op.run_in_background(initiator=editor)
                nap_lai()
            else:  # Browser / Edit tự nạp lại note sau khi lưu
                op.run_in_background()
        elif dang_mo:  # cửa sổ Add: note chưa lưu, chỉ hiện lại
            (nap_lai or getattr(editor, "reload_note", lambda: None))()

    dong = [
        f"{dich} ← {len(ds_dien)} kanji từ {nguon}: {''.join(ds_dien)}"
        if doi
        else f"{dich} đã đúng sẵn: {''.join(ds_dien)}"
    ]
    if kq["gif"]:
        dong.append(f"Tạo mới {len(kq['gif'])} GIF: {''.join(kq['gif'])}")
    if kq["svg"]:
        dong.append(f"Tải thêm SVG từ KanjiVG: {''.join(kq['svg'])}")
    if kq["khong_co"]:
        dong.append(f"KanjiVG không có: {''.join(kq['khong_co'])}")
    tooltip("<br>".join(dong), parent=cua_so, period=4000)
