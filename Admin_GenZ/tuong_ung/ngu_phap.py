"""Thẻ ngữ pháp (kiểu note gm_kieu_note, mặc định Japanese_GM; mỗi note một điểm ngữ pháp): liên kết câu ví dụ.
Phần lõi, không giao diện (hộp liên kết: hop_lien_ket.py).

Liên kết chỉ lưu trong trường gm_truong_vd (mặc định Note_) của note ngữ pháp: khối <div class="gm-vd"> do add-on
ghi (chữ người dùng tự ghi ngoài khối giữ nguyên), mỗi câu một dòng
  <span data-nid="1,2,3" data-bt="ちゅう">Expression của câu, furigana thành <ruby></span>
- data-nid: note của câu (note từ trong hệ thống: ba thẻ JP_VN / VN_JP / JP_LS, loai.py; hoặc note mang tag gm_tag_vd,
  mặc định EX_GM: câu ví dụ ngữ pháp nhập sẵn, chỉ có thẻ JP_VN; liên kết ghi trước khi gộp ba kiểu note có ba nid,
  bản gộp đổi về một): mẫu thẻ bấm dòng thì pycmd("kjtu:1,2,3") mở Preview như Note_ thẻ JP_KJ; còn một note là tìm
  lại được câu.
- data-bt: biến thể (không bắt buộc), vd ちゅう / じゅう của "N + 中 (ちゅう / じゅう)": mẫu thẻ tô màu, lọc theo biến thể.
Không gắn tag, không sửa note câu. Mỗi lần ghi một note ngữ pháp thì dựng lại cả khối: chữ theo Expression hiện tại
của câu, nid theo câu hiện tại, câu trùng gộp một dòng, câu đã xoá hết note thì bỏ.
Ghép theo tag (ghep_theo_tag): mọi note ngữ pháp có trường gm_truong_tag (mặc định Tag) = T, vd N3-G001, nhận các câu
mang tag con của gm_tag_vd có phần cuối T-<số cột Ví dụ><a, b…>, vd EX_GM::N3::N3-G001-2a; biến thể tự điền
(bt_tu_dong). Câu đã liên kết giữ nguyên, không bỏ liên kết nào.
"""

import html
import re
import unicodedata
from typing import NamedTuple

from anki.collection import OpChanges
from anki.utils import ids2str

from .hop_thoai_chung import chu_thuan
from .kanji import addon_the_kanji
from .loai import dk_tu, thoat

LOP = "gm-vd"  # lớp khối add-on ghi trong Note_ của note ngữ pháp
TEN_HOAN_TAC = "Liên kết ngữ pháp"
TEN_GHEP = "Ghép câu ví dụ ngữ pháp theo tag"
KIEU_NOTE = "Japanese_GM"  # mặc định gm_kieu_note
TRUONG_VD = "Note_"  # mặc định gm_truong_vd
TAG_VD = "EX_GM"  # mặc định gm_tag_vd
TRUONG_TAG = "Tag"  # mặc định gm_truong_tag
TRUONG_NGHIA = "Mean_VI"  # nghĩa của điểm ngữ pháp: hiện trong hộp liên kết
_RE_MO = re.compile(r'<div class="' + LOP + r'"[^>]*>', re.IGNORECASE)
_RE_DIV = re.compile(r"<div\b[^>]*>|</div\s*>", re.IGNORECASE)
_RE_DONG = re.compile(r"<span\b([^>]*)>", re.IGNORECASE)
_RE_THUOC = re.compile(r'\bdata-(nid|bt)="([^"]*)"')
_RE_BR_CUOI = re.compile(r"(?:\s|&nbsp;)*<br\s*/?>(?:\s|&nbsp;)*$", re.IGNORECASE)
_RE_NGOAC = re.compile(r"[(（][^()（）]*[)）]")
_RE_TACH_BT = re.compile(r"[/／・、,，;；]")
_RE_DEM = re.compile(r"[\s〜～~…‥⋯・･]")  # bỏ ở hai đầu mảnh
_RE_LATIN = re.compile(r"[A-Za-zÀ-ɏḀ-ỿＡ-Ｚａ-ｚ]")
_RE_TU_LOAI = re.compile(r"詞|形|語幹")  # 名詞, 動詞, 形容詞, 辞書形, ます形…
_RE_NHAT = re.compile(r"[々぀-ヿ㐀-䶿一-鿿豈-﫿]")
_NGAN = "/／+＋"  # dấu ngăn mảnh ngoài ngoặc
_NGAN_LC = "()（）/／・、,，;；+＋"  # dấu ngăn mảnh trong ngoặc lựa chọn
_RE_XUONG_DONG = re.compile(r"<br\s*/?>|</?(?:div|p|li)\b[^>]*>", re.IGNORECASE)
_RE_THE_HTML = re.compile(r"<[^>]*>")
_RE_BO_DOC = re.compile(r"([々㐀-䶿一-鿿豈-﫿])\[[^\[\]]*\]")
# furigana 漢字[かんじ] -> <ruby> khi không có add-on Thẻ kanji (theo_tu.ruby kỹ hơn: kana đầu cách đọc, dấu câu dính)
_RE_FURI = re.compile(r" ?([々㐀-䶿一-鿿豈-﫿]+)\[([^\[\]]+)\]")
_RE_KHOI = re.compile(r"<br\s*/?>|</?(?:div|p|li|ul|ol)\b[^>]*>", re.IGNORECASE)
# bt_tu_dong: chú thích có chữ Latin trong ngoặc ("で (nơi chốn)"), chỗ trống (N, V-る, Aな-で), dấu
_RE_CHU_THICH = re.compile(r"[(（][^()（）]*[A-Za-zÀ-ɏḀ-ỿ][^()（）]*[)）]")
_RE_CHO_TRONG = re.compile(r"[A-Za-zＡ-Ｚａ-ｚ]+[-ー]?[^\s+＋/／〜～()（）]*")
_RE_DAU_BT = re.compile(r"[\s〜～~…‥⋯・･()（）+＋/／]")
_RE_TAG_CAU = re.compile(r"^(.+)-(\d+)([a-z]*)$", re.IGNORECASE)  # phần cuối tag câu: N3-G001-2a


def _vi_tri_khoi(noi_dung):
    """(đầu, cuối) của khối gm-vd trong Note_, None nếu không có. Đếm <div> lồng nhau."""
    m = _RE_MO.search(noi_dung or "")
    if not m:
        return None
    sau = 1
    for d in _RE_DIV.finditer(noi_dung, m.end()):
        sau += -1 if d.group(0).startswith("</") else 1
        if sau == 0:
            return m.start(), d.end()
    return m.start(), len(noi_dung)


def doc_lien_ket(noi_dung):
    """Note_ của note ngữ pháp -> [(nids, biến thể)] các câu đã liên kết, theo thứ tự dòng."""
    vt = _vi_tri_khoi(noi_dung)
    if not vt:
        return []
    ra = []
    for m in _RE_DONG.finditer(noi_dung, vt[0], vt[1]):
        thuoc = dict(_RE_THUOC.findall(m.group(1)))
        nids = tuple(int(x) for x in thuoc.get("nid", "").split(",") if x.strip().isdigit())
        if nids:
            ra.append((nids, html.unescape(thuoc.get("bt", "")).strip()))
    return ra


def gop(cu, khoi):
    """Note_ mới: thay khối gm-vd cũ bằng `khoi` (khối rỗng = xoá khối, cả <br> ngay trước nó); chưa có khối: Note_
    trống -> khối, Note_ có chữ của người dùng -> giữ chữ đó, thêm <br> + khối ở cuối (như theo_tu.gop_note)."""
    cu = cu or ""
    vt = _vi_tri_khoi(cu)
    if vt:
        truoc = cu[: vt[0]] if khoi else _RE_BR_CUOI.sub("", cu[: vt[0]])
        return truoc + khoi + cu[vt[1]:]
    if not chu_thuan(cu):
        return khoi
    return cu + ("<br>" + khoi if khoi else "")


def _ruby(expression):
    tt = addon_the_kanji("theo_tu")
    if tt is not None and hasattr(tt, "ruby"):
        return tt.ruby(expression)
    chu = re.sub(r"(?:&nbsp;|\s)+", " ", _RE_KHOI.sub(" ", expression or "")).strip()
    return _RE_FURI.sub(lambda m: m.group(0) if m.group(2).startswith("sound:")
                        else f"<ruby><rb>{m.group(1)}</rb><rt>{m.group(2)}</rt></ruby>", chu)


def khoa_tim(chu):
    """Chữ để so khi tìm (ô lọc của hộp liên kết): NFKC, chữ thường, bỏ dấu cách."""
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", chu or "").casefold())


class _Manh(NamedTuple):
    tu: int
    den: int
    ten: str
    loai: int  # 2 chỗ trống, 1 chữ cố định, 0 khác
    lc: bool  # nằm trong ngoặc lựa chọn


def phan_tich(chu):
    """Mẫu ngữ pháp (chữ thô, xuống dòng là "\\n") -> (tên các biến thể gợi ý, chỗ của biến thể [(đầu, cuối, tên)]).
    Cách đọc 漢字[かな] không tính. Mẫu thẻ Japanese_JP-GM (gmPhanTich, ở cả hai mặt) tính y như vậy để gạch chân, tô
    màu: sửa thì sửa cả hai.
    - Mảnh: đoạn giữa các dấu + / và xuống dòng, bỏ khoảng trắng, 〜 … ở hai đầu. Loại 2 = chỗ trống (chữ Latin ngoài
      ngoặc, hoặc từ loại như 名詞, 辞書形: N, V-る, A-い, Naだ), 1 = chữ cố định (chữ Nhật khác: といい, から), 0 = khác.
    - Ngoặc có dấu ngăn / ・ 、 , ; (≥ 2 phần, mỗi phần ≤ 12 ký tự) là lựa chọn: "中 (ちゅう / じゅう)" -> ちゅう, じゅう;
      ngoặc khác là chú thích, thuộc mảnh: "Adj(i)-くない".
    - Dấu / ngoài ngoặc: mảnh hai bên cùng loại -> chỉ chọn mảnh đó: "N + から / で + つくります" -> から, で; khác loại
      -> chọn cả cụm, mỗi cụm một phương án: "V-た + ことがある / V-る + ことがある". Mỗi dòng cũng là một phương án.
    - Biến thể: các lựa chọn; phương án không có lựa chọn: phần khác các phương án khác (bỏ các mảnh chung ở đầu /
      cuối): "N/Naだ + といい<br>A-い + といい" -> N, Naだ, A-い; chỉ một phương án: từng chỗ trống:
      "V-可能形 + ようになる" -> V-可能形. Mỗi biến thể ≤ 12 ký tự (không tính khoảng trắng, chú thích trong ngoặc), có
      chữ; xếp theo chỗ trong mẫu."""
    # cách đọc [かな] sau chữ Hán thành ký tự đệm cùng độ dài: vị trí khớp chữ thô, tên bỏ hẳn cách đọc
    dem = _RE_BO_DOC.sub(lambda m: m.group(1) + "\x01" * (len(m.group(0)) - 1), chu)
    n = len(dem)

    def ten(a, b):
        return re.sub(r"\s+", " ", dem[a:b].replace("\x01", "")).strip()

    def dai(t):
        return len(re.sub(r"\s", "", _RE_NGOAC.sub("", t)))

    def loai(t):
        if _RE_LATIN.search(_RE_NGOAC.sub("", t)) or _RE_TU_LOAI.search(t):
            return 2
        return 1 if _RE_NHAT.search(t) else 0

    def cat(a, b):
        while a < b and _RE_DEM.match(dem[a]):
            a += 1
        while b > a and _RE_DEM.match(dem[b - 1]):
            b -= 1
        return a, b

    # vung: 0 ngoài ngoặc, 1 trong ngoặc chú thích, 2 trong ngoặc lựa chọn
    vung, lc = [0] * n, []
    for m in _RE_NGOAC.finditer(dem):
        a, b = m.span()
        phan, i = [], a + 1
        for x in _RE_TACH_BT.split(m.group(0)[1:-1]):
            r = cat(i, i + len(x))
            if r[0] < r[1]:
                phan.append(r)
            i += len(x) + 1
        chon = bool(_RE_TACH_BT.search(m.group(0))) and len(phan) > 1 and all(dai(ten(*r)) <= 12 for r in phan)
        vung[a:b] = [2 if chon else 1] * (b - a)
        if chon:
            lc.append((a, b, phan))
    manh, a = [], 0
    for i in range(n + 1):
        if i < n and dem[i] != "\n" and not (vung[i] == 0 and dem[i] in _NGAN) and not (
                vung[i] == 2 and dem[i] in _NGAN_LC):
            continue
        x, y = cat(a, i)
        if x < y:
            t = ten(x, y)
            manh.append(_Manh(x, y, t, loai(t), vung[x] == 2))
        a = i + 1
    # phương án: từng dòng, các đoạn ngăn bằng / ngoài ngoặc; đoạn sau thuộc phương án mới khi mảnh hai bên dấu / khác
    # loại (một chỗ trống, một chữ cố định)
    nhom, dau = [], 0
    for d in dem.split("\n"):
        cuoi, doan, a = dau + len(d), [], dau
        for i in range(dau, cuoi + 1):
            if i < cuoi and not (vung[i] == 0 and dem[i] in "/／"):
                continue
            ps = [p for p in manh if not p.lc and p.tu >= a and p.den <= i]
            if ps:
                doan.append((a, i, ps))
            a = i + 1
        dau = cuoi + 1
        for j, x in enumerate(doan):
            L, F = doan[j - 1][2][-1].loai if j else 0, x[2][0].loai
            if not j or (L and F and L != F):
                nhom.append([x])
            else:
                nhom[-1].append(x)
    # mỗi phương án: muc = các mảnh (khoá: tên bỏ khoảng trắng, để so), cụm lựa chọn tính một mục; lua = các lựa chọn
    ds = []
    for g in nhom:
        ps = [p for x in g for p in x[2]]
        muc, lua = [], []

        def moc(t, a, b):
            muc.append((re.sub(r"\s", "", t), a, b))

        if len(g) == 1:
            for p in g[0][2]:
                moc(p.ten, p.tu, p.den)
        else:
            p0, pn = g[0][2], g[-1][2]
            lua = [(p0[-1].tu, p0[-1].den)] + [(x[2][0].tu, x[2][-1].den) for x in g[1:-1]] + [(pn[0].tu, pn[0].den)]
            for p in p0[:-1]:
                moc(p.ten, p.tu, p.den)
            moc(ten(lua[0][0], lua[-1][1]), lua[0][0], lua[-1][1])
            for p in pn[1:]:
                moc(p.ten, p.tu, p.den)
        chon = bool(lua) or any(c[0] >= g[0][0] and c[1] <= g[-1][1] for c in lc)
        if chon or any(p.loai for p in ps):
            ds.append((muc, lua, ps, chon))
    # các mảnh chung ở đầu / cuối mọi phương án (mỗi phương án còn ít nhất một mục)
    h = t = 0
    if len(ds) > 1:
        ng = min(len(x[0]) for x in ds)
        while h < ng - 1 and all(x[0][h][0] == ds[0][0][h][0] for x in ds):
            h += 1
        while h + t < ng - 1 and all(x[0][-1 - t][0] == ds[0][0][-1 - t][0] for x in ds):
            t += 1
    cho = []

    def them(a, b):
        """Biến thể [a, b): có mảnh chữ, ≤ 12 ký tự."""
        bt = ten(a, b)
        ok = bool(bt) and dai(bt) <= 12 and any(p.loai and p.tu >= a and p.den <= b for p in manh)
        if ok:
            cho.append((a, b, bt))
        return ok

    for _a, _b, phan in lc:
        for r in phan:
            them(*r)
    for muc, lua, ps, chon in ds:
        for r in lua:
            them(*r)
        if chon:
            continue
        if len(ds) > 1:  # phần khác; dài quá thì từng chỗ trống trong đó
            g = muc[h:len(muc) - t]
            a, b = g[0][1], g[-1][2]
            if them(a, b):
                continue
            ps = [p for p in ps if p.tu >= a and p.den <= b]
        for p in ps:
            if p.loai == 2:
                them(p.tu, p.den)
    ra, goi_y = [], []
    for p in sorted(cho, key=lambda x: (x[0], -x[1])):
        if any(q[0] < p[1] and q[1] > p[0] for q in ra):
            continue
        ra.append(p)
        if p[2] not in goi_y:
            goi_y.append(p[2])
    return goi_y, ra


def bien_the_goi_y(ten):
    """Biến thể gợi ý theo trường tên của điểm ngữ pháp (HTML), luật ở phan_tich."""
    chu = _RE_THE_HTML.sub("", _RE_XUONG_DONG.sub("\n", ten or "")).replace("&nbsp;", " ")
    return phan_tich(html.unescape(chu))[0]


def kieu_gm(col, c):
    """Kiểu note ngữ pháp (dict) theo config gm_kieu_note; None nếu không có."""
    return col.models.by_name((c.get("gm_kieu_note") or KIEU_NOTE).strip())


def _vi_tri(kieu, ten):
    ten = (ten or "").casefold()
    return next((i for i, f in enumerate(kieu["flds"]) if f["name"].casefold() == ten), None)


def doc_truong(col, nids, ten):
    """{nid: nội dung trường `ten`} (kiểu note không có trường đó: trường sắp xếp), đọc thẳng bảng notes."""
    kq, vi_tri = {}, {}
    nids = list(nids)
    for i in range(0, len(nids), 5000):
        for nid, mid, flds, sfld in col.db.all(
            f"select id, mid, flds, sfld from notes where id in {ids2str(nids[i:i + 5000])}"
        ):
            if mid not in vi_tri:
                kieu = col.models.get(mid)
                vi_tri[mid] = _vi_tri(kieu, ten) if kieu else None
            cac, j = flds.split("\x1f"), vi_tri[mid]
            kq[nid] = cac[j] if j is not None and j < len(cac) else str(sfld)
    return kq


class Diem(NamedTuple):
    """Một điểm ngữ pháp (note ngữ pháp)."""

    nid: int
    ten: str  # trường từ (truong_tu, vd Japan), chữ thuần; trống thì nghĩa
    nghia: str  # Mean_VI, chữ thuần
    lk: list  # [(nids, biến thể)] các câu đã liên kết, theo thứ tự trong Note_
    bt: list  # biến thể gợi ý: theo tên (bien_the_goi_y), rồi các biến thể đã dùng


def doc_diem(col, c):
    """Mọi điểm ngữ pháp, theo tên. [] nếu chưa có kiểu note ngữ pháp."""
    kieu = kieu_gm(col, c)
    if not kieu:
        return []
    nids = col.models.nids(kieu["id"])
    ten = doc_truong(col, nids, c.get("truong_tu") or "Japan")
    nghia = doc_truong(col, nids, TRUONG_NGHIA) if _vi_tri(kieu, TRUONG_NGHIA) is not None else {}
    vd = doc_truong(col, nids, c.get("gm_truong_vd") or TRUONG_VD)
    ra = []
    for n in nids:
        t, ng = chu_thuan(ten.get(n, "")), chu_thuan(nghia.get(n, ""))
        lk = doc_lien_ket(vd.get(n, ""))
        bt = bien_the_goi_y(str(ten.get(n, "")))  # HTML: cần xuống dòng
        bt += [b for b in dict.fromkeys(b for _, b in lk) if b and b not in bt]
        ra.append(Diem(n, t or ng, ng, lk, bt))
    return sorted(ra, key=lambda d: (khoa_tim(d.ten), d.nid))


class Cau(NamedTuple):
    nids: tuple  # các note của câu (một note từ)
    chu: str  # trường từ (truong_tu) của note đầu, chữ thuần


def tag_vd(c):
    """Tag của câu ví dụ ngữ pháp nhập sẵn (gm_tag_vd, mặc định EX_GM); "" = không dùng."""
    return str(c.get("gm_tag_vd", TAG_VD) or "").strip()


def dk_cau(c, col=None):
    """Câu tìm các note câu: note từ (loai.dk_tu) và note mang tag gm_tag_vd (cả tag con)."""
    dk, tag = dk_tu(c, col), tag_vd(c)
    return f'({dk} OR "tag:{thoat(tag)}")' if tag else dk


def chia(col, c):
    """{nid: (nid,)}: mọi note câu (dk_cau), mỗi note một câu."""
    return {n: (n,) for n in col.find_notes(dk_cau(c, col))}


def doc_cau(col, c):
    """(các câu [Cau], mới thêm trước; {nid: vị trí câu trong danh sách})."""
    cua = chia(col, c)
    ds = sorted(set(cua.values()), key=lambda x: -max(x))
    chu = doc_truong(col, [x[0] for x in ds], c.get("truong_tu") or "Japan")
    cau = [Cau(x, chu_thuan(chu.get(x[0], ""))) for x in ds]
    return cau, {n: i for i, x in enumerate(ds) for n in x}


def _chuan(col, lk, cua):
    """Liên kết [(nids, biến thể)] theo câu hiện tại: nids = câu hiện tại của note đầu tiên còn trong `cua` ({nid: nids
    câu}); không note nào còn trong đó: các note còn trong bộ sưu tập; không còn note nào: bỏ. Câu trùng: một liên
    kết, biến thể của liên kết đầu (trống thì của liên kết sau)."""
    nids_cu = {n for nids, _ in lk for n in nids if n not in cua}
    con = set(col.db.list(f"select id from notes where id in {ids2str(nids_cu)}")) if nids_cu else set()
    moi = {}
    for nids, bt in lk:
        n = next((n for n in nids if n in cua), None)
        cau = cua[n] if n is not None else tuple(x for x in nids if x in con)
        if cau and (cau not in moi or (not moi[cau] and bt)):
            moi[cau] = moi.get(cau) or bt
    return list(moi.items())


def _dong(col, c, nids, bt):
    """Một dòng của khối: Expression (truong_doc_tu; trống thì trường từ) của note đầu, furigana thành <ruby>."""
    note = col.get_note(nids[0])
    ten_doc, ten_tu = c.get("truong_doc_tu") or "Expression", c.get("truong_tu") or "Japan"
    chu = note[ten_doc] if ten_doc in note and chu_thuan(note[ten_doc]) else (
        note[ten_tu] if ten_tu in note else note.fields[0])
    thuoc = f' data-nid="{",".join(map(str, nids))}"' + (f' data-bt="{html.escape(bt)}"' if bt else "")
    return f"<span{thuoc}>{_ruby(chu)}</span>"


def dung_khoi(col, c, lk, cua=None):
    """Các liên kết lk [(nids, biến thể)] -> khối HTML ("" nếu không còn câu nào), theo câu hiện tại (_chuan; cua
    None = đọc lại)."""
    lk = _chuan(col, lk, chia(col, c) if cua is None else cua)
    if not lk:
        return ""
    return f'<div class="{LOP}">' + "<br>".join(_dong(col, c, nids, bt) for nids, bt in lk) + "</div>"


class KetQua(NamedTuple):
    changes: OpChanges
    them: int  # số câu thêm liên kết
    doi: int  # số câu đổi biến thể
    bo: int  # số câu bỏ liên kết
    so_diem: int  # số note ngữ pháp đã ghi


def sua(col, c, viec):
    """viec: [(nid note ngữ pháp, them [nids câu], bo [nids câu], biến thể)]: liên kết các câu `them` với biến thể đó
    (câu đã liên kết: đổi biến thể), bỏ liên kết các câu `bo`; dựng lại khối của các note đó (dung_khoi). Một bước
    hoàn tác TEN_HOAN_TAC; note không đổi gì thì không ghi."""
    ten_vd = c.get("gm_truong_vd") or TRUONG_VD
    cua = chia(col, c)
    notes, so_them, so_doi, so_bo = [], 0, 0, 0
    for gm, them, bo, bt in viec:
        note = col.get_note(gm)
        if ten_vd not in note:
            raise Exception(f"Kiểu note ngữ pháp không có trường {ten_vd} (config gm_truong_vd).")
        lk = _chuan(col, doc_lien_ket(note[ten_vd]), cua)
        bt = (bt or "").strip()
        for cau in bo:
            cau = cua.get(cau[0], tuple(cau))
            truoc = len(lk)
            lk = [x for x in lk if not set(x[0]) & set(cau)]
            so_bo += truoc > len(lk)
        for cau in them:
            cau = cua.get(cau[0], tuple(cau))
            i = next((i for i, x in enumerate(lk) if set(x[0]) & set(cau)), None)
            if i is None:
                lk.append((cau, bt))
                so_them += 1
            elif lk[i][1] != bt:
                lk[i] = (lk[i][0], bt)
                so_doi += 1
        moi = gop(note[ten_vd], dung_khoi(col, c, lk, cua))
        if moi != note[ten_vd]:
            note[ten_vd] = moi
            notes.append(note)
    if not notes:
        return KetQua(OpChanges(), so_them, so_doi, so_bo, 0)
    pos = col.add_custom_undo_entry(TEN_HOAN_TAC)
    col.update_notes(notes)
    return KetQua(col.merge_undo_entries(pos), so_them, so_doi, so_bo, len(notes))


def chu_co_dinh(bt):
    """Phần chữ cố định của biến thể, để tìm trong câu: bỏ cách đọc [かな], chú thích có chữ Latin trong ngoặc
    ("で (nơi chốn)" -> で), chỗ trống ("N じゃありません" -> じゃありません; "Aな-で" -> trống), dấu, khoảng trắng."""
    t = _RE_CHU_THICH.sub("", _RE_BO_DOC.sub(r"\1", bt or ""))
    return _RE_DAU_BT.sub("", _RE_CHO_TRONG.sub("", t))


def bt_tu_dong(goi_y, cau, cot=0):
    """Biến thể của câu `cau` (chữ thuần, không cách đọc) trong các biến thể gợi ý `goi_y` của điểm ngữ pháp (bien_the_goi_y):
    các biến thể có chữ cố định (chu_co_dinh) nằm trong câu, bỏ biến thể có chữ cố định nằm gọn trong chữ cố định của
    một biến thể khác cũng khớp (でした trong じゃありませんでした). Còn một: biến thể đó; nhiều: biến thể thứ `cot` (cột
    Ví dụ, từ 1) nếu nó nằm trong số đó. Còn lại, hoặc gợi ý dưới 2 biến thể: "" (sửa tay ở hộp Liên kết ngữ pháp)."""
    if len(goi_y) < 2:
        return ""
    khop = [(b, l) for b in goi_y for l in (chu_co_dinh(b),) if l and l in cau]
    khop = [b for b, l in khop if not any(l != l2 and l in l2 for _, l2 in khop)]
    if len(khop) == 1:
        return khop[0]
    if len(khop) > 1 and 0 < cot <= len(goi_y) and goi_y[cot - 1] in khop:
        return goi_y[cot - 1]
    return ""


class KetQuaGhep(NamedTuple):
    changes: OpChanges
    so_diem: int  # số note ngữ pháp đã ghi
    them: int  # số câu thêm liên kết
    co_bt: int  # trong đó: số câu tự điền biến thể
    thieu: list  # Tag của các note ngữ pháp không có câu nào
    le: list  # T của các câu (tag …::T-<cột>) không note ngữ pháp nào có Tag = T


def ghep_theo_tag(col, c, hoan_tac=True):
    """Ghép mọi note ngữ pháp với câu ví dụ theo tag: note ngữ pháp có trường gm_truong_tag (mặc định Tag) = T (vd
    N3-G001) nhận các note mang tag con của gm_tag_vd (mặc định EX_GM) có phần cuối T-<số cột Ví dụ><a, b…> (vd
    EX_GM::N3::N3-G001-2a; so tag không phân biệt hoa thường). Câu mới thêm vào cuối khối theo cột rồi a, b; câu đã liên
    kết giữ nguyên (cả biến thể), không bỏ liên kết nào; biến thể câu mới: bt_tu_dong theo tên điểm (truong_tu).
    hoan_tac: một bước hoàn tác TEN_GHEP; False: chỉ ghi, người gọi lo bước hoàn tác. Note không đổi gì thì không ghi."""
    kieu = kieu_gm(col, c)
    if not kieu:
        raise Exception(f"Chưa có kiểu note {c.get('gm_kieu_note') or KIEU_NOTE} (config gm_kieu_note).")
    tag = tag_vd(c)
    if not tag:
        raise Exception("Config gm_tag_vd trống: không biết câu ví dụ mang tag nào.")
    ten_vd, ten_tag = c.get("gm_truong_vd") or TRUONG_VD, c.get("gm_truong_tag") or TRUONG_TAG
    ten_tu = c.get("truong_tu") or "Japan"
    for t, k in ((ten_vd, "gm_truong_vd"), (ten_tag, "gm_truong_tag")):
        if _vi_tri(kieu, t) is None:
            raise Exception(f"Kiểu note {kieu['name']} không có trường {t} (config {k}).")
    # câu: {T (casefold): [(cột, a b, nid)]}; ten_t: T như trong tag
    goc, cau, ten_t = tag.casefold() + "::", {}, {}
    nids_cau = list(col.find_notes(f'"tag:{thoat(tag)}"'))
    for i in range(0, len(nids_cau), 5000):
        for nid, tags in col.db.all(f"select id, tags from notes where id in {ids2str(nids_cau[i:i + 5000])}"):
            for t in tags.split():
                m = _RE_TAG_CAU.match(t.rsplit("::", 1)[-1]) if t.casefold().startswith(goc) else None
                if m:
                    k = m.group(1).casefold()
                    cau.setdefault(k, []).append((int(m.group(2)), m.group(3).casefold(), nid))
                    ten_t.setdefault(k, m.group(1))
    chu = {n: _RE_BO_DOC.sub(r"\1", chu_thuan(x)) for n, x in doc_truong(col, nids_cau, ten_tu).items()}
    gm_nids = col.models.nids(kieu["id"])
    the = doc_truong(col, gm_nids, ten_tag)
    cua = chia(col, c)
    notes, so_them, so_bt, thieu, co_the = [], 0, 0, [], set()
    for gm in gm_nids:
        t = chu_thuan(the.get(gm, ""))
        if not t:
            continue
        co_the.add(t.casefold())
        ds = sorted(set(cau.get(t.casefold(), [])))
        if not ds:
            thieu.append(t)
            continue
        note = col.get_note(gm)
        lk = _chuan(col, doc_lien_ket(note[ten_vd]), cua)
        goi_y = bien_the_goi_y(note[ten_tu]) if ten_tu in note else []
        da = {n for nids, _ in lk for n in nids}
        for cot, _, n in ds:
            x = cua.get(n, (n,))
            if da & set(x):
                continue
            bt = bt_tu_dong(goi_y, chu.get(n, ""), cot)
            lk.append((x, bt))
            da |= set(x)
            so_them += 1
            so_bt += bool(bt)
        moi = gop(note[ten_vd], dung_khoi(col, c, lk, cua))
        if moi != note[ten_vd]:
            note[ten_vd] = moi
            notes.append(note)
    le = sorted(ten_t[k] for k in cau if k not in co_the)
    thieu.sort()
    if not notes:
        return KetQuaGhep(OpChanges(), 0, so_them, so_bt, thieu, le)
    if not hoan_tac:
        return KetQuaGhep(col.update_notes(notes), len(notes), so_them, so_bt, thieu, le)
    pos = col.add_custom_undo_entry(TEN_GHEP)
    col.update_notes(notes)
    return KetQuaGhep(col.merge_undo_entries(pos), len(notes), so_them, so_bt, thieu, le)


def bao_cao_ghep(kq, toi_da=20):
    """Chữ báo kết quả ghep_theo_tag (KetQuaGhep)."""
    dong = [f"Đã ghi {kq.so_diem} note ngữ pháp: thêm {kq.them} câu ví dụ ({kq.co_bt} câu tự điền biến thể)."]
    for ten, ds in (("Note ngữ pháp không có câu nào", kq.thieu), ("Câu không khớp note ngữ pháp nào (theo tag)", kq.le)):
        if ds:
            dong.append(f"{ten} ({len(ds)}): " + ", ".join(ds[:toi_da]) + (" …" if len(ds) > toi_da else ""))
    return "\n\n".join(dong)
