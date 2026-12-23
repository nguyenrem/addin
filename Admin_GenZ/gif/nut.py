"""Nút bên phải nút Preview của trình sửa thẻ: bấm thì mở cửa sổ tạo GIF.

Một nút cho cả ba kiểu: nhãn, gợi ý theo kiểu của note đang sửa (kieu.cua_note, theo trường đích); note không có
trường đích của kiểu nào thì ẩn nút.
"""

import json

from . import kieu

LENH = "admin_genz_gif"
ID_NUT = "admin-genz-gif"
_BIEN = "__admin_genz_gif"  # JS nhớ {hien, nhan, goi_y}: note có thể được nạp trước khi nút kịp chèn

# Chèn một nhóm nút riêng ngay sau nhóm [Fields...][Cards...][Preview] (#notetype), chép class của
# nút có sẵn để cùng kiểu (sáng/tối). Không dùng class anki-addon-button: nút add-on khác sẽ bị bấm đúp.
_JS = r"""
(function () {
  const ID = %(id)s, BIEN = %(bien)s;
  let lan = 0;
  function gan() {
    if (document.getElementById(ID)) return true;
    const muc = document.getElementById("notetype");
    const nhom = muc && muc.querySelector(".button-group");
    if (!nhom) return false;
    const mau = nhom.querySelector("button");
    const boc = nhom.querySelector(".button-group-item");
    const g = nhom.cloneNode(false);
    const tt = window[BIEN] || {hien: false, nhan: "GIF", goi_y: ""};
    g.removeAttribute("id");
    g.style.display = tt.hien ? "" : "none";
    const b = document.createElement("button");
    b.id = ID;
    b.type = "button";
    b.tabIndex = -1;
    b.className = mau ? mau.className.replace(/\bactive\b/g, "").trim() : "label-button";
    b.title = tt.goi_y;
    b.textContent = tt.nhan;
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

_JS_HIEN = r"""
(function () {
  const tt = window[%(bien)s] = %(tt)s;
  const b = document.getElementById(%(id)s);
  const g = b && b.closest(".button-group");
  if (!g) return;
  g.style.display = tt.hien ? "" : "none";
  b.textContent = tt.nhan;
  b.title = tt.goi_y;
})();
"""


def _goi_y(xl):
    cfg = xl.cau_hinh()
    return (
        f"Mở cửa sổ tạo GIF nét chữ cho {xl.TU} trong {' / '.join(cfg['truong_nguon'])} (kiểu note không có: trường "
        f"sắp xếp) rồi điền {xl.ten_dich(cfg)}. "
        f"Chọn nhiều note: Browser > Admin_GenZ > GIF nét chữ ({cfg['phim_tat'] or 'chuột phải'})"
    )


def gan_nut(editor):
    """gui_hooks.editor_did_init: đăng ký lệnh và chèn nút (ẩn) vào thanh công cụ."""
    editor._links[LENH] = _bam
    editor.web.eval(_JS % {"id": json.dumps(ID_NUT), "bien": json.dumps(_BIEN), "lenh": json.dumps(LENH)})


def cap_nhat_nut(editor):
    """gui_hooks.editor_did_load_note: hiện nút với nhãn của kiểu note, ẩn nếu note không có trường đích."""
    web = getattr(editor, "web", None)
    if web is None:
        return
    xl = kieu.cua_note(editor.note) if editor.note is not None else None
    tt = {"hien": xl is not None, "nhan": xl.TIEU_DE if xl else "GIF", "goi_y": _goi_y(xl) if xl else ""}
    web.eval(_JS_HIEN % {"bien": json.dumps(_BIEN), "id": json.dumps(ID_NUT), "tt": json.dumps(tt)})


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
    xl = kieu.cua_note(note) if note is not None else None
    if xl is None:
        return
    cua_so = editor.parentWindow
    if getattr(editor, "editorMode", None) == EditorMode.BROWSER and hasattr(cua_so, "selected_notes"):
        from . import mo_nhieu

        mo_nhieu(cua_so, list(cua_so.selected_notes()) or [note.id])
    elif note.id:
        hop_thoai.mo(cua_so, xl, nids=[note.id])
    else:  # cửa sổ Add: note chưa lưu
        hop_thoai.mo(cua_so, xl, note=note, editor=editor)
