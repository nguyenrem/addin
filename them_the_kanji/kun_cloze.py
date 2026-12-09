"""Phần lõi (không giao diện) của cửa sổ "Thẻ Cloze âm Kun": mỗi chữ kanji một note kiểu Japanese_KJ-Kun (Cloze),
mỗi âm Kun có "." (okurigana) hoặc "-" (tiền / hậu tố) một thẻ con: mặt trước 与[...]える, mặt sau 与[あた]える và đủ
âm On / Kun.

Âm Kun lấy từ trường Kunyomi của note JP_KJ / VN_KJ (config "loai"); note chưa có thì KANJIDIC2 (am.py). Onyomi,
Radical (bộ thủ), Mean_VN cũng chép từ note JP_KJ / VN_KJ (Onyomi, Radical trống thì KANJIDIC2) để mặt sau hiện. Mỗi âm một dòng
trong trường Text: <div class="kun-dong" data-am="あた.える">与{{c1::[あた]}}える</div>.
- Âm trùng nhau khi bỏ "." (-が.き, -がき; う.まれる, うま.れる) chỉ thành một thẻ, theo cách tách của âm đầu.
- Các âm cho cùng một mặt trước gộp một thẻ, đáp án nối bằng ・ (止: と.める, とど.める => 止[と・とど]める), để mặt trước
  không bao giờ có hai đáp án khác nhau.
- Ghi lại note đã có giữ số cN của dòng đã có (thẻ con giữ lịch ôn), dòng mới lấy số tiếp theo; dòng không còn thì thẻ
  con của nó thành thẻ rỗng (Tools > Empty Cards để xoá).
"""

import html
import re
import unicodedata
from typing import NamedTuple

from anki.collection import AddNoteRequest, OpChanges

from . import am, them

TEN_KIEU = "Japanese_KJ-Kun"
TEN_HOAN_TAC = "Thẻ Cloze âm Kun"
LAY = ("dau", "tat_ca")  # dau: chỉ âm có "." / "-"; tat_ca: mọi âm Kun
TRUONG = ("Kanji", "Text", "Onyomi", "Kunyomi", "Radical", "Mean_VN", "Note_")
BO_MAC_DINH = "Kanji::KJ_Kun"
TAG_MAC_DINH = "KJ_KUN"

_DAU = str.maketrans({"．": ".", "。": ".", "－": "-", "‐": "-", "〜": "-", "～": "-", " ": "", "　": ""})
_RE_DONG = re.compile(r"<div class=\"kun-dong\"[^>]*>(.*?)</div>", re.S)
_RE_CLOZE = re.compile(r"\{\{c(\d+)::(.*?)\}\}", re.S)
_RE_SO = re.compile(r"\{\{c(\d+)::")

MAT_TRUOC = """<div class="kun-the kun-mat">
<div class="kun-hoi">Âm Kun</div>
{{cloze:Text}}
</div>"""

MAT_SAU = """<div class="kun-the kun-sau">
<div class="kun-hoi">Âm Kun</div>
{{cloze:Text}}
<hr id="answer">
<div class="kun-bang">
<div class="kun-hang kun-on"><span class="kun-nhan">On</span><span class="kun-ds">{{Onyomi}}</span></div>
<div class="kun-hang kun-kun"><span class="kun-nhan">Kun</span><span class="kun-ds">{{Kunyomi}}</span></div>
{{#Radical}}<div class="kun-hang kun-bo"><span class="kun-nhan">Bộ</span><span class="kun-bo-chu">{{Radical}}</span></div>{{/Radical}}
</div>
{{#Mean_VN}}<div class="kun-nghia">{{Mean_VN}}</div>{{/Mean_VN}}
{{#Note_}}<div class="kun-ghi">{{Note_}}</div>{{/Note_}}
</div>
<script>
/* Khối On / Kun: mỗi âm một ô, okurigana (sau ".") và "-" (tiền / hậu tố: 〜) chữ nhạt; âm của thẻ đang hỏi tô nền. */
(function () {
  var goc = document.querySelector(".kun-sau");
  if (!goc) return;
  var dang = goc.querySelector(".kun-dong .cloze");
  var hoi = dang && dang.closest(".kun-dong") ? (dang.closest(".kun-dong").getAttribute("data-am") || "").split("、") : [];
  goc.querySelectorAll(".kun-ds").forEach(function (o) {
    var ds = o.textContent.split(/[、,，;；\\/／・\\n]+/).map(function (x) { return x.trim(); }).filter(Boolean);
    var la_kun = !!o.closest(".kun-kun");
    o.textContent = "";
    ds.forEach(function (x) {
      var r = document.createElement("span");
      r.className = "kun-r" + (la_kun && hoi.indexOf(x) >= 0 ? " kun-dang" : "");
      var them = function (chu, phu) {
        if (!chu) return;
        var s = document.createElement("span");
        if (phu) s.className = "kun-phu";
        s.textContent = chu;
        r.appendChild(s);
      };
      var truoc = x.charAt(0) === "-", sau = x.length > 1 && x.charAt(x.length - 1) === "-";
      var p = x.replace(/^-|-$/g, "").split(".");
      if (truoc) them("〜", true);
      them(p[0], false);
      them(p.slice(1).join(""), true);
      if (sau) them("〜", true);
      o.appendChild(r);
    });
  });
})();
</script>"""

CSS = """/* Japanese_KJ-Kun: thẻ Cloze âm Kun (add-on Thẻ kanji tạo; sửa tuỳ ý, add-on không ghi đè) */
.card { font-family: "Yu Gothic UI", "Yu Gothic", "Meiryo", "Hiragino Sans", "Noto Sans JP", sans-serif;
    font-size: 22px; text-align: center; color: #1f2933; background: #fff; }
.card.nightMode { color: #e5e7eb; background: #1f2933; }
.kun-hoi { font-size: 14px; letter-spacing: 0.1em; color: #94a3b8; }
.kun-dong { font-size: 52px; line-height: 1.5; }
/* mỗi thẻ con chỉ hiện dòng của nó; các âm khác nằm ở khối On / Kun mặt sau */
.kun-dong:not(:has(.cloze)) { display: none; }
.kun-noi { color: #94a3b8; }
.cloze { font-weight: 700; color: #1e8449; }
.nightMode .cloze { color: #82e0aa; }
.kun-bang { display: inline-block; max-width: 100%; margin-top: 0.4em; text-align: left; font-size: 20px;
    line-height: 1.7; }
.kun-hang { display: flex; align-items: baseline; column-gap: 0.8em; margin: 0.2em 0; }
.kun-nhan { flex: none; min-width: 2.4em; padding: 0 0.4em; border-radius: 0.35em; font-size: 0.6em; font-weight: 700;
    line-height: 1.75; text-align: center; color: #fff; }
.kun-on .kun-nhan { background: #b03a2e; }
.kun-kun .kun-nhan { background: #1e8449; }
.kun-bo .kun-nhan { background: #6d4c9f; }
.kun-bo-chu { color: #6d4c9f; }
.nightMode .kun-bo-chu { color: #c3a6ee; }
.kun-ds { flex: 1; min-width: 0; display: flex; flex-wrap: wrap; column-gap: 0.8em; }
.kun-r { white-space: nowrap; }
.kun-on .kun-r { color: #b03a2e; }
.kun-kun .kun-r { color: #1e8449; }
.kun-phu { color: #94a3b8; }
.kun-dang { padding: 0 0.2em; border-radius: 0.3em; background: rgba(30, 132, 73, 0.15); }
.nightMode .kun-on .kun-r { color: #f1948a; }
.nightMode .kun-kun .kun-r { color: #82e0aa; }
.kun-nghia, .kun-ghi { margin-top: 0.6em; font-size: 18px; color: #475569; }
.nightMode .kun-nghia, .nightMode .kun-ghi { color: #cbd5e1; }
"""


class Muc(NamedTuple):
    """Một thẻ con: một mặt trước (chữ, okurigana, vị trí "-"), một hoặc nhiều âm."""

    truoc: bool  # "-" đầu: hậu tố, đứng sau chữ khác (〜書[が]き)
    sau: bool  # "-" cuối: tiền tố, đứng trước chữ khác (生[なま]〜)
    goc: tuple  # phần đọc của chữ kanji (trước "."): ("あた",), gộp: ("と", "とど")
    oku: str  # okurigana (sau ".")
    am: tuple  # các âm gốc: ("あた.える",)


def cac_muc(kun, lay="dau"):
    """Nội dung ô Kunyomi -> [Muc] theo thứ tự âm. lay "dau": chỉ âm có "." / "-"; "tat_ca": mọi âm."""
    ra, da_co, theo_mat = [], {}, {}  # da_co: khoá âm -> vị trí Muc
    for x in them.tach_am(kun):
        x = x.translate(_DAU)
        if lay == "dau" and "." not in x and "-" not in x:
            continue
        truoc, sau = x.startswith("-"), len(x) > 1 and x.endswith("-")
        goc, _cham, oku = x.strip("-").partition(".")
        oku = oku.replace(".", "")
        if not goc:
            continue
        khoa = (truoc, sau, goc + oku)
        if khoa in da_co:  # cùng một âm, tách khác: chỉ ghi thêm vào âm gốc (mặt sau tô nền cả hai)
            j = da_co[khoa]
            if x not in ra[j].am:
                ra[j] = ra[j]._replace(am=ra[j].am + (x,))
            continue
        mat = (truoc, sau, oku)
        if mat in theo_mat:
            j = theo_mat[mat]
            m = ra[j]
            ra[j] = m._replace(goc=m.goc + ((goc,) if goc not in m.goc else ()), am=m.am + (x,))
        else:
            j = theo_mat[mat] = len(ra)
            ra.append(Muc(truoc, sau, (goc,), oku, (x,)))
        da_co[khoa] = j
    return ra


def dap_an(muc):
    return "・".join(muc.goc)


def dong_html(k, muc, so):
    """Một dòng của trường Text: <div class="kun-dong" data-am="…">〜書{{c3::[が]}}き</div>."""
    noi = '<span class="kun-noi">〜</span>'
    return (f'<div class="kun-dong" data-am="{html.escape("、".join(muc.am))}">' + (noi if muc.truoc else "")
            + f"{k}{{{{c{so}::[{dap_an(muc)}]}}}}{html.escape(muc.oku)}" + (noi if muc.sau else "") + "</div>")


def mat_truoc(k, muc):
    """Mặt trước của thẻ con dạng chữ: 〜書[…]き."""
    return ("〜" if muc.truoc else "") + f"{k}[…]{muc.oku}" + ("〜" if muc.sau else "")


def mat_sau(k, muc):
    return ("〜" if muc.truoc else "") + f"{k}[{dap_an(muc)}]{muc.oku}" + ("〜" if muc.sau else "")


def _mat(noi_dung):
    """Khoá nhận ra một dòng (giữ số cN khi ghi lại): chữ của dòng, phần cloze thay bằng □, vd 〜書□き."""
    return them.chu_thuan(_RE_CLOZE.sub("□", noi_dung))


def so_cu(text):
    """Trường Text đã có -> ({khoá dòng: số cN}, mọi số cN trong trường)."""
    theo_dong = {}
    for m in _RE_DONG.finditer(text or ""):
        c = _RE_CLOZE.search(m.group(1))
        if c:
            theo_dong.setdefault(_mat(m.group(1)), int(c.group(1)))
    return theo_dong, {int(x) for x in _RE_SO.findall(text or "")}


def tao_text(k, ds_muc, text_cu=""):
    """Trường Text mới: (text, [số cN của mỗi Muc], số cN mới, số cN cũ không còn = thẻ rỗng). Dòng đã có (cùng khoá)
    giữ số cN, dòng mới lấy số sau số lớn nhất đã dùng."""
    theo_dong, da_dung = so_cu(text_cu)
    tiep = max(da_dung, default=0) + 1
    so_ds, dung = [], set()
    for muc in ds_muc:
        so = theo_dong.get(_mat(dong_html(k, muc, 0)))
        if so is None or so in dung:
            so, tiep = tiep, tiep + 1
        dung.add(so)
        so_ds.append(so)
    text = "".join(dong_html(k, muc, so) for muc, so in zip(ds_muc, so_ds))
    return text, so_ds, sorted(dung - da_dung), sorted(da_dung - dung)


class Kieu(NamedTuple):
    """Kiểu note Cloze âm Kun."""

    ten: str
    mid: int  # 0: chưa có, Ghi tạo
    vt: dict  # tên trường (casefold) -> vị trí
    loi: str  # "" hoặc lý do không dùng được
    so_note: int = 0

    def i(self, ten):
        return self.vt.get(ten.casefold(), -1)


def doc_kieu(col, cfg):
    ten = cfg.get("kun_kieu_note") or TEN_KIEU
    kieu = col.models.by_name(ten)
    if not kieu:
        return Kieu(ten, 0, {}, "")
    vt = {f["name"].casefold(): i for i, f in enumerate(kieu["flds"])}
    loi = ""
    if kieu.get("type") != 1:
        loi = "không phải kiểu note Cloze"
    elif "kanji" not in vt or "text" not in vt:
        loi = "thiếu trường Kanji / Text"
    so = col.db.scalar("select count() from notes where mid = ?", kieu["id"])
    return Kieu(ten, kieu["id"], vt, loi, so)


def tao_kieu(col, ten):
    """Tạo kiểu note Cloze ten: trường TRUONG, mẫu thẻ MAT_TRUOC / MAT_SAU, CSS."""
    mm = col.models
    m = mm.new(ten)
    m["type"] = 1
    for f in TRUONG:
        mm.add_field(m, mm.new_field(f))
    t = mm.new_template("Âm Kun")
    t["qfmt"], t["afmt"] = MAT_TRUOC, MAT_SAU
    mm.add_template(m, t)
    m["css"] = CSS
    m["sortf"] = 0
    mm.add_dict(m)


class DongKun:
    """Một chữ kanji: âm Kun, các thẻ con, note Cloze đã có, việc Ghi sẽ làm."""

    __slots__ = ("k", "on", "kun", "bo", "nghia", "nguon", "so_kj", "nid", "muc", "so", "text", "moi", "rong", "doi",
                 "tt")

    def __init__(self, k):
        self.k = k
        self.on = self.kun = self.bo = self.nghia = ""  # giá trị sẽ ghi vào Onyomi / Kunyomi / Radical / Mean_VN
        self.nguon = ""  # nguồn âm Kun: "note" | "KANJIDIC2" | ""
        self.so_kj = 0  # số note JP_KJ / VN_KJ của chữ này
        self.nid = 0  # note Cloze đã có, 0: chưa có
        self.muc = []  # [Muc]
        self.so = []  # số cN của mỗi Muc
        self.text = ""  # trường Text mới
        self.moi = []  # số cN mới (thẻ con mới)
        self.rong = []  # số cN cũ không còn dòng (thẻ rỗng)
        self.doi = []  # tên các trường Ghi sẽ đổi (note đã có)
        self.tt = ""  # them | sua | dung | khong (không có âm cho thẻ con)


def doc(col, cfg, lay="dau"):
    """Đọc mọi chữ kanji (chạy ở luồng phụ): (Kieu, [DongKun] theo mã Unicode, số note Cloze trùng chữ bị bỏ qua)."""
    ten_nghia = cfg.get("truong_nghia") or "Mean_VN"
    nguon = {}  # chữ -> [On, Kun, nghĩa, bộ thủ, số note]
    for l in them.doc_loai(col, cfg):
        if l.loi:
            continue
        i_nghia = them._vi_tri(col.models.get(l.mid), ten_nghia)
        i_nghia = -1 if i_nghia is None else i_nghia
        for k, _nid, cac, _thieu_tag in them._note_theo_chu(col, l):
            x = nguon.setdefault(k, ["", "", "", "", 0])
            x[4] += 1
            for j, i in enumerate((l.i_on, l.i_kun, i_nghia, l.i_bo)):
                gt = them._truong(cac, i)
                if gt and not x[j] and them.chu_thuan(gt):
                    x[j] = gt
    kieu = doc_kieu(col, cfg)
    cu, so_trung = {}, 0  # chữ -> (nid, các trường) của note Cloze đã có
    if kieu.mid and not kieu.loi:
        for nid, flds in col.db.all("select id, flds from notes where mid = ? order by id", kieu.mid):
            cac = flds.split("\x1f")
            m = them._RE_KANJI.search(them.chu_thuan(them._truong(cac, kieu.i("Kanji")) or ""))
            if not m:
                continue
            if m.group() in cu:
                so_trung += 1
            else:
                cu[m.group()] = (nid, cac)
    ra = []
    for k in sorted(set(nguon) | set(cu)):
        d = DongKun(k)
        on, kun, d.nghia, bo, d.so_kj = nguon.get(k, ("", "", "", "", 0))
        kd_on, kd_kun = am.tra(k)
        d.bo = bo if them.chu_thuan(bo) else am.bo(k, cfg.get("dang_bo"))
        d.on = on if them.chu_thuan(on) else kd_on
        d.kun = kun if them.chu_thuan(kun) else kd_kun
        d.nguon = "note" if them.chu_thuan(kun) else ("KANJIDIC2" if kd_kun else "")
        d.muc = cac_muc(d.kun, lay)
        d.nid, cac = cu.get(k, (0, None))
        text_cu = (them._truong(cac, kieu.i("Text")) or "") if cac else ""
        d.text, d.so, d.moi, d.rong = tao_text(k, d.muc, text_cu)
        if not d.muc:
            d.tt = "khong"
        elif not d.nid:
            d.tt = "them"
        else:
            d.doi = [ten for ten, gt in (("Text", d.text), ("Onyomi", d.on), ("Kunyomi", d.kun), ("Radical", d.bo),
                                         ("Mean_VN", d.nghia))
                     if gt and kieu.i(ten) >= 0
                     and them._truong(cac, kieu.i(ten)) != unicodedata.normalize("NFC", gt)]  # Anki lưu NFC
            d.tt = "sua" if d.doi else "dung"
        ra.append(d)
    return kieu, ra, so_trung


class KetQuaKun(NamedTuple):
    changes: OpChanges
    tao_kieu: bool  # vừa tạo kiểu note
    so_them: int  # note mới
    the_them: int  # thẻ con của note mới
    so_sua: int  # note đã có được cập nhật
    the_moi: int  # thẻ con mới của note đã có
    the_rong: int  # thẻ con cũ thành thẻ rỗng
    loi: list


def _dat(note, kieu, d):
    for ten, gt in (("Kanji", d.k), ("Text", d.text), ("Onyomi", d.on), ("Kunyomi", d.kun), ("Radical", d.bo),
                    ("Mean_VN", d.nghia)):
        i = kieu.i(ten)
        if gt and 0 <= i < len(note.fields) and (ten != "Kanji" or not them.chu_thuan(note.fields[i])):
            note.fields[i] = gt


def ghi(col, cfg, cac_chu, lay="dau", ten_bo=""):
    """Ghi các chữ cac_chu trong một bước hoàn tác TEN_HOAN_TAC: thêm note Cloze cho chữ chưa có (tạo kiểu note nếu
    chưa có, bộ ten_bo, tag kun_tag), cập nhật Text / Onyomi / Kunyomi / Radical / Mean_VN của note đã có (giữ Note_ và
    số cN; kiểu note không có trường nào thì bỏ trường đó).
    Đọc lại collection lúc ghi. Trả KetQuaKun."""
    kieu, dong, _so_trung = doc(col, cfg, lay)
    if kieu.loi:
        return KetQuaKun(OpChanges(), False, 0, 0, 0, 0, 0, [f"{kieu.ten}: {kieu.loi}"])
    chon = set(cac_chu)
    them_moi = [d for d in dong if d.k in chon and d.tt == "them"]
    sua = [d for d in dong if d.k in chon and d.tt == "sua"]
    loi = []
    ten_bo = (ten_bo or cfg.get("kun_bo") or BO_MAC_DINH).strip()
    did = col.decks.id_for_name(ten_bo)
    if them_moi and did and col.decks.is_filtered(did):
        loi.append(f"bộ {ten_bo} là bộ lọc: không thêm note")
        them_moi = []
    if not them_moi and not sua:
        return KetQuaKun(OpChanges(), False, 0, 0, 0, 0, 0, loi)
    pos = col.add_custom_undo_entry(TEN_HOAN_TAC)
    tao = False
    if them_moi and not kieu.mid:
        tao_kieu(col, kieu.ten)
        kieu = doc_kieu(col, cfg)
        tao = True
    if sua:
        notes = []
        for d in sua:
            note = col.get_note(d.nid)
            _dat(note, kieu, d)
            notes.append(note)
        col.update_notes(notes)
    if them_moi:
        did = did or col.decks.id(ten_bo)
        tag = (cfg.get("kun_tag") or TAG_MAC_DINH).split()
        kieu_dict = col.models.get(kieu.mid)
        yeu_cau = []
        for d in them_moi:
            note = col.new_note(kieu_dict)
            _dat(note, kieu, d)
            note.tags = list(tag)
            yeu_cau.append(AddNoteRequest(note=note, deck_id=did))
        col.add_notes(yeu_cau)
    return KetQuaKun(col.merge_undo_entries(pos), tao, len(them_moi), sum(len(d.muc) for d in them_moi), len(sua),
                     sum(len(d.moi) for d in sua), sum(len(d.rong) for d in sua), loi)
