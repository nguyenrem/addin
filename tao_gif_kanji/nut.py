"""Nút "GIF kanji" bên phải nút Preview của trình sửa thẻ: bấm thì mở cửa sổ GIF kanji."""

import json

from . import xu_ly as xl

LENH = "tao_gif_kanji"
ID_NUT = "tao-gif-kanji"
NHAN = "GIF kanji"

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
    cfg = xl.cau_hinh()
    goi_y = (
        f"Mở cửa sổ tạo GIF nét chữ cho kanji trong {' / '.join(cfg['truong_nguon'])} "
        f"rồi điền {cfg['truong_dich']}. Chọn nhiều note: Notes > GIF kanji ({cfg['phim_tat'] or 'chuột phải'})"
    )
    editor.web.eval(
        _JS % {"id": json.dumps(ID_NUT), "goi_y": json.dumps(goi_y), "nhan": json.dumps(NHAN), "lenh": json.dumps(LENH)}
    )


def _bam(editor):
    if editor.note is None:
        return
    try:  # lưu ô đang sửa trước khi đọc note
        editor.call_after_note_saved(lambda: _mo(editor), keepFocus=True)
    except TypeError:  # trình sửa thẻ mới (thử nghiệm) không có keepFocus
        editor.call_after_note_saved(lambda: _mo(editor))


def _mo(editor):
    from aqt.editor import EditorMode

    from . import hop_thoai

    note = editor.note
    if note is None:
        return
    cua_so = editor.parentWindow
    if getattr(editor, "editorMode", None) == EditorMode.BROWSER and hasattr(cua_so, "selected_notes"):
        hop_thoai.mo(cua_so, nids=list(cua_so.selected_notes()) or [note.id])
    elif note.id:
        hop_thoai.mo(cua_so, nids=[note.id])
    else:  # cửa sổ Add: note chưa lưu
        hop_thoai.mo(cua_so, note=note, editor=editor)
