"""Ngữ cảnh của câu nghe: thẻ câu mang tag nghe (data-tag, vd 聴解 Video; loại 単文 / 長文) hiện vài câu cùng nhóm trước
+ sau (mẫu thẻ: mặt sau JP_VN / VN_JP / JP_LS, <div id="vn-ngc">).

Nhóm (mondai) = tag con của một tag nghe trên note, vd 聴解::2026-05-23::01, Video::2026-08-25::03: chỉ lấy các câu
mang đúng tag đó (kiểu note nào cũng được). Thứ tự trong nhóm: theo tên file đầu của trường âm thanh,
<đầu>-<dd-mm-yyyy>_<số>[-<phụ>], vd JP-06-01-2026_190.mp3 (audio cắt nhỏ, tạo theo ngày): ngày 06-01-2026, số 190 (xep).
Lấy data-so câu mỗi phía trong nhóm: câu đầu nhóm chỉ có câu sau, câu cuối nhóm chỉ có câu trước. Note chưa có tag
nhóm (câu thêm sau): các câu mang tag nghe cùng ngày ghi, trừ câu đã thuộc một nhóm.

Thông số nằm trên chính div của mẫu (một chỗ cho cả máy tính và AnkiDroid): data-tag (các tag nghe, cách nhau dấu
cách), data-loai (các tag loại câu; trống: mọi câu), data-so (số câu mỗi phía), data-truong (trường âm thanh).
Số câu mỗi phía: nút Ngữ cảnh ở tab Câu (NutNguCanh, config cau_ngc_so, mặc định SO); Build ghi số đó vào data-so
của mọi mẫu thẻ có div này (ap_so / dat_so: chỉ sửa chữ của mẫu, không phải đồng bộ toàn bộ).
Máy tính: card_will_show ghi vào div data-ngc = JSON {ngay, ds: [{nid, jp, vi, am: [file], la}]} (jp = Expression hoặc
Japan, vi = Mean_VI, la: câu đang học); mẫu dựng danh sách, nghe từng câu / cả đoạn. AnkiDroid: mẫu tự tìm, cùng luật
(ngcNhom / ngcChon / ngcXep). Không ghi gì vào note."""

import copy
import html
import json
import re
from collections import Counter

from anki.utils import ids2str
from aqt import gui_hooks, mw
from aqt.qt import QMenu, QPushButton, QSpinBox, QWidgetAction, qconnect
from aqt.utils import tooltip

RE_DIV = re.compile(r'<div id="vn-ngc"[^>]*>')
RE_THUOC = re.compile(r'\bdata-(tag|loai|so|truong)="([^"]*)"')
RE_AM = re.compile(r"\[sound:([^\]]+)\]")
RE_TEN = re.compile(r"^(.*?[-_])(\d{2}-\d{2}-\d{4})_(\d+)(?:-(\d+))?\.\w+$")
RE_SO = re.compile(r'\sdata-so="[^"]*"')
SO, TOI_DA = 3, 20  # số câu mỗi phía: mặc định (như data-so của mẫu gốc), tối đa
KHOA_SO = "cau_ngc_so"  # config: số câu mỗi phía (nút NutNguCanh của tab Câu)
TEN_HOAN_TAC = "Ngữ cảnh câu nghe: số câu (mẫu thẻ)"


def khoa(ten):
    """Tên file -> (đầu + ngày, ngày, số, số phụ), None nếu không đúng dạng <đầu>-<dd-mm-yyyy>_<số>[-<phụ>]."""
    m = RE_TEN.match(ten or "")
    return (m.group(1) + m.group(2), m.group(2), int(m.group(3)), int(m.group(4) or 0)) if m else None


def thong_so(div):
    """Thẻ mở <div id="vn-ngc" …> -> ([tag nghe], [loại], số câu mỗi phía, trường âm thanh)."""
    t = {k: html.unescape(v) for k, v in RE_THUOC.findall(div)}
    try:
        so = max(1, int(t.get("so") or 3))
    except ValueError:
        so = 3
    return (t.get("tag") or "聴解").split(), (t.get("loai") or "").split(), so, (t.get("truong") or "Audio_JP").strip()


def co_tag(tags, t):
    """Danh sách tag có tag t hoặc tag con của nó (không phân biệt hoa thường, như tag: trong câu tìm của Anki)."""
    t = t.casefold()
    return any(x.casefold() == t or x.casefold().startswith(t + "::") for x in tags)


def nhom_cua(tags, nghe):
    """Tag nhóm của note: tag con đầu tiên (theo chữ) của một tag nghe, vd 聴解::2026-05-23::01; None: chưa có nhóm."""
    con = sorted({x for x in tags for t in nghe if x.casefold().startswith(t.casefold() + "::")}, key=str.casefold)
    return con[0] if con else None


def xep(ds):
    """Các câu [(khoá audio | None, nid, …)] -> (thứ tự, ngày của nhóm). Ngày của nhóm = ngày audio có nhiều câu nhất
    (bằng nhau: ngày sớm hơn). Câu có audio ngày đó theo số (số phụ, nid). Câu còn lại (audio tạo lại vào ngày khác, tên
    file khác dạng) theo nid, mỗi câu chen ngay sau câu có nid nhỏ hơn gần nhất (không có: lên đầu): nhập hàng loạt thì
    nid liên tiếp theo thứ tự gốc. Mẫu thẻ (ngcXep, AnkiDroid) làm y như vậy."""
    dem = Counter(x[0][1] for x in ds if x[0])
    ngay = min(dem, key=lambda d: (-dem[d], "-".join(reversed(d.split("-"))))) if dem else ""
    goc = sorted((x for x in ds if x[0] and x[0][1] == ngay), key=lambda x: (x[0][2], x[0][3], x[1]))
    for x in sorted((x for x in ds if not (x[0] and x[0][1] == ngay)), key=lambda x: x[1]):
        truoc = [i for i, y in enumerate(goc) if y[1] < x[1]]
        goc.insert(max(truoc, key=lambda i: goc[i][1]) + 1 if truoc else 0, x)
    return goc, ngay


def ngu_canh(col, note, tag, loai, so, truong):
    """{ngay, ds} của note: so câu cùng nhóm trước + sau nó (thứ tự: xep); note chưa có tag nhóm: so câu mang tag nghe
    cùng ngày ghi (theo tên file), chưa thuộc nhóm nào. Kiểu note nào cũng được, như mẫu thẻ trên AnkiDroid (câu nghe
    tách sang Japanese_Sentence vẫn thấy câu của Japanese_JP-VN). None: note không phải câu nghe (thiếu tag / loại /
    trường; chưa có nhóm mà tên file khác dạng) hoặc không có câu nào khác. tag: các tag nghe (chuỗi: cách nhau dấu cách)."""
    nghe = tag.split() if isinstance(tag, str) else list(tag)
    if truong not in note or not any(co_tag(note.tags, t) for t in nghe) or (
            loai and not any(co_tag(note.tags, x) for x in loai)):
        return None
    from .loai import thoat

    nhom = nhom_cua(note.tags, nghe)
    k = None
    if nhom:
        tim = f'"tag:{thoat(nhom)}"'
    else:
        am = RE_AM.findall(note[truong])
        k = khoa(am[0]) if am else None
        if not k:
            return None
        tim = ("(" + " OR ".join(f'"tag:{thoat(t)}"' for t in nghe) + ")"
               + "".join(f' -"tag:{thoat(t)}::*"' for t in nghe) + f' "{thoat(truong)}:*{thoat(k[0])}\\_*"')
    nids = col.find_notes(tim)
    if len(nids) < 2:
        return None
    vi_tri = {}  # mid -> (vị trí trường âm thanh, {tên: vị trí} các trường lấy chữ)
    ds = []
    for nid, mid, flds in col.db.all(f"select id, mid, flds from notes where id in {ids2str(nids)}"):
        if mid not in vi_tri:
            kieu = col.models.get(mid)
            ten = [f_["name"] for f_ in kieu["flds"]] if kieu else []
            vi_tri[mid] = (ten.index(truong) if truong in ten else None,
                           {k_: ten.index(k_) for k_ in ("Expression", "Japan", "Mean_VI") if k_ in ten})
        i_am, i_lay = vi_tri[mid]
        f = flds.split("\x1f")
        cac = RE_AM.findall(f[i_am]) if i_am is not None and i_am < len(f) else []
        if not cac:  # không có âm thanh: không nghe được, không tính
            continue
        kk = khoa(cac[0])
        if k and (not kk or kk[0] != k[0]):  # chưa có nhóm: chỉ câu cùng đầu + ngày ghi
            continue
        lay = lambda t, f=f, i_lay=i_lay: f[i_lay[t]] if t in i_lay and i_lay[t] < len(f) else ""  # noqa: E731
        ds.append((kk, nid, {"nid": str(nid), "jp": lay("Expression") or lay("Japan"), "vi": lay("Mean_VI"),
                             "am": cac, "la": nid == note.id}))
    ds, ngay = xep(ds)
    vt = next((j for j, x in enumerate(ds) if x[2]["la"]), None)
    if vt is None or len(ds) < 2:
        return None
    return {"ngay": ngay, "ds": [x[2] for x in ds[max(0, vt - so): vt + so + 1]]}


def ghi(text, col, note):
    """HTML thẻ có <div id="vn-ngc">: thêm data-ngc (ngu_canh, null: không phải câu nghe) vào div đó."""
    m = RE_DIV.search(text)
    if not m:
        return text
    du_lieu = ngu_canh(col, note, *thong_so(m.group(0)))
    them = html.escape(json.dumps(du_lieu, ensure_ascii=False), quote=True)
    return text[: m.start()] + '<div id="vn-ngc" data-ngc="' + them + '"' + m.group(0)[len('<div id="vn-ngc"'):] + text[m.end():]


def _card_will_show(text, card, kind):
    if '<div id="vn-ngc"' not in text or mw.col is None:
        return text
    try:
        return ghi(text, mw.col, card.note())
    except Exception:  # lỗi đọc: thẻ vẫn hiện, không có ngữ cảnh
        import traceback

        traceback.print_exc()
        return text


def so_cau(c, khoa=KHOA_SO):
    """config `khoa` (mặc định cau_ngc_so): số câu ngữ cảnh mỗi phía, 1..TOI_DA."""
    try:
        return max(1, min(TOI_DA, int(c.get(khoa, SO))))
    except (TypeError, ValueError):
        return SO


def _dat_div(div, so):
    """Thẻ mở <div id="vn-ngc" …> với data-so="so" (thay giá trị cũ; chưa có thì thêm ngay sau id)."""
    moi = f' data-so="{so}"'
    if RE_SO.search(div):
        return RE_SO.sub(moi, div, count=1)
    return div.replace('<div id="vn-ngc"', '<div id="vn-ngc"' + moi, 1)


def mau_can_dat(col, so):
    """Bản sao các kiểu note có mẫu thẻ (mặt trước / sau) chứa <div id="vn-ngc"> mà data-so khác `so`, đã đặt lại
    data-so = so (_dat_div). Chỉ đọc."""
    ra = []
    for m in col.models.all():
        moi, doi = copy.deepcopy(m), False  # dict của col.models có thể là bản trong bộ nhớ đệm: không sửa thẳng
        for t in moi["tmpls"]:
            for k in ("qfmt", "afmt"):
                s = RE_DIV.sub(lambda x: _dat_div(x.group(0), so), t[k])
                if s != t[k]:
                    t[k], doi = s, True
        if doi:
            ra.append(moi)
    return ra


def dat_so(col, so):
    """Ghi data-so = so vào <div id="vn-ngc"> của mọi mẫu thẻ có div đó: máy tính (thong_so) và AnkiDroid (mẫu đọc
    data-so) cùng số. Chỉ sửa chữ của mẫu (không đổi schema: đồng bộ thường), một bước hoàn tác TEN_HOAN_TAC; mẫu đã
    đúng: không ghi gì. Trả số kiểu note đã sửa."""
    ds = mau_can_dat(col, so)
    if not ds:
        return 0
    pos = col.add_custom_undo_entry(TEN_HOAN_TAC)
    for m in ds:
        col.models.update_dict(m)
    col.merge_undo_entries(pos)
    return len(ds)


def ap_so(c, khoa=KHOA_SO, parent=None):
    """Lúc Build (tab Câu, ngay trước khi tạo các bộ: tab_the_moi.BangChon.truoc_tao): số câu ngữ cảnh của config vào
    mẫu thẻ (dat_so). Chạy ngay, không chờ việc nền: chuỗi tạo bộ vẫn bắt đầu liền như trước (tu_build xét ngay sau khi
    bấm). Lỗi: báo, vẫn Build."""
    if mw.col is None:
        return
    try:
        dat_so(mw.col, so_cau(c, khoa))
    except Exception as e:  # noqa: BLE001  (mẫu thẻ giữ số cũ, bộ vẫn tạo)
        tooltip(f"Ngữ cảnh câu nghe: chưa ghi được số câu vào mẫu thẻ ({html.escape(str(e))}).", period=6000,
                parent=parent)


class NutNguCanh(QPushButton):
    """Nút "Ngữ cảnh ±n câu" (tab Câu): số câu cùng mondai mỗi phía ở mặt sau thẻ câu nghe (config `khoa`, mặc định
    KHOA_SO; luu: hàm lưu config). Build ghi số đó vào mẫu thẻ (ap_so): mọi thẻ câu nghe theo, máy tính và AnkiDroid."""

    def __init__(self, c, luu, khoa=KHOA_SO):
        super().__init__()
        self.c, self._luu, self.khoa = c, luu, khoa
        self.setAutoDefault(False)
        menu = QMenu(self)
        self.o_so = QSpinBox()
        self.o_so.setRange(1, TOI_DA)
        self.o_so.setPrefix("Số câu mỗi phía: ")
        o = QWidgetAction(menu)
        o.setDefaultWidget(self.o_so)
        menu.addAction(o)
        qconnect(self.o_so.valueChanged, self._dat)
        self.setMenu(menu)
        self.setToolTip(
            "Thẻ câu nghe (単文 / 長文 mang tag 聴解 / Video), mặt sau: n câu trước + n câu sau cùng mondai (tag con, vd "
            "聴解::2026-05-23::01; xếp theo tên file âm thanh). Câu đầu nhóm chỉ có câu sau, câu cuối nhóm chỉ có câu "
            "trước; không lấy câu của nhóm khác.\nBuild: ghi số này vào mẫu thẻ (mọi thẻ câu nghe theo; máy tính và "
            "AnkiDroid cùng số, đồng bộ như thường).")
        self._hien()

    def _hien(self):
        so = so_cau(self.c, self.khoa)
        self.o_so.blockSignals(True)
        self.o_so.setValue(so)
        self.o_so.blockSignals(False)
        self.setText(f"Ngữ cảnh ±{so} câu")

    def _dat(self, so):
        self.c[self.khoa] = so
        self._hien()
        self._luu(self.c)


def cai_dat():
    gui_hooks.card_will_show.append(_card_will_show)
