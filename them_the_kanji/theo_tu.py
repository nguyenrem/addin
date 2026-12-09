"""Cách đọc của chữ kanji trong một từ, cho thẻ kanji (JP_KJ) đi kèm bộ thẻ lọc (add-on Tìm tương ứng).

Đọc trường Expression (furigana) của thẻ từ, vd "随[ずい] 分[ぶん]" hay "独学[どくがく]", ra âm của từng chữ kanji, đưa
về âm gốc theo KANJIDIC2 (am.py), chỉ phần âm của chữ (không okurigana):
- furigana từng chữ: 随[ずい] 分[ぶん] -> 随 ずい, 分 ぶん -> ふん (bỏ biến âm);
- furigana cả cụm: tách theo âm KANJIDIC2, vd 独学[どくがく] -> 独 どく, 学 がく; 一緒[いっしょ] -> 一 いち, 緒 しょ;
- biến âm đưa về âm gốc: rendaku (友達 ともだち: 達 だち -> たち), handakuten (月日 がっぴ: 日 ぴ -> ひ), âm ngắt っ
  (一緒: 一 いっ -> いち), renjō (反応 はんのう: 応 のう -> おう), okurigana viết tắt (割引 わりびき: 割 わり -> わ,
  引 びき -> ひ), 々 (人々 ひとびと: 々 không phải chữ riêng), ヶ (一ヶ月 いっかげつ), cắt âm On cuối ち / つ / く / き ở
  chữ không đứng cuối cụm (日本 にほん: 日 に -> にち; 蜜柑 みかん: 蜜 み -> みつ);
- không tách được (熟字訓 今日[きょう], 大人[おとな], 土産[みやげ]; ateji 天幕[テント]; âm ngoài KANJIDIC2; nhiều cách
  tách ngang nhau): bỏ qua, ghi lý do.
Không ghi gì vào collection: chỉ tính (xem tim_vn_jp_tuong_ung/kanji.py).
"""

import html
import re
import unicodedata

from . import am

# chữ Hán (không tính 々): như them.py
_RE_KANJI = re.compile("[㐀-䶿一-鿿豈-﫿\U00020000-\U0003134f]")
_LAP = "々"  # lặp chữ trước: âm của chữ trước (thường rendaku), không phải chữ riêng
_KE = "ヶヵケカ"  # 一ヶ月: đọc か / が / こ, không phải chữ riêng
# furigana như bộ lọc furigana của Anki: cụm liền trước [ ] (sau dấu cách / thẻ HTML) + cách đọc
_RE_FURI = re.compile(r" ?([^ >\[\]]+?)\[([^\]]*)\]")
_RE_THE = re.compile(r"<[^>]*>")
_RE_KHOI = re.compile(r"<br\s*/?>|</?(?:div|p|li|ul|ol)\b[^>]*>", re.IGNORECASE)
_DUC = dict(zip("かきくけこさしすせそたちつてとはひふへほ", "がぎぐげござじずぜぞだぢづでどばびぶべぼ"))
_BAN = dict(zip("はひふへほ", "ぱぴぷぺぽ"))
_DUC_KHAC = {"ち": "じ", "つ": "ず"}  # rendaku viết theo chính tả hiện đại: 世界中 せかいじゅう, 三日月 みかづき / ず
_HANG_I = dict(zip("うくぐすつぬぶむる", "いきぎしちにびみり"))  # đuôi động từ -> dạng liên dụng (書く -> 書き)
_NA = dict(zip("あいうえお", "なにぬねの"))  # renjō: ん + nguyên âm -> な行 (反応 はんのう)
_MA = dict(zip("あいうえお", "まみむめも"))  # renjō sau âm "-m" cổ (三位 さんみ)
_TACH_AM = re.compile("[、,，;；/／・]")

# điểm phạt mỗi kiểu biến âm: chọn cách tách ít phạt nhất; cắt âm chỉ dùng khi không còn cách nào khác
_P_GOC, _P_BIEN, _P_NOI, _P_CAT = 0, 1, 2, 5


def hira(s):
    """Katakana -> hiragana (ー giữ nguyên)."""
    return "".join(chr(ord(c) - 0x60) if "ァ" <= c <= "ヶ" else c for c in s)


def chu_thuan(noi_dung):
    return unicodedata.normalize("NFC", html.unescape(_RE_THE.sub("", noi_dung or ""))).strip()


_BIEN = {}


def bien_the(k):
    """({cách đọc trong từ: (âm gốc, điểm phạt)}, {âm cắt: (âm gốc, điểm phạt)}) của chữ k theo KANJIDIC2. Âm gốc:
    On viết hiragana, Kun lấy phần trước "." (chỉ âm của chữ), bỏ "-". Rỗng nếu KANJIDIC2 không có chữ này."""
    if k in _BIEN:
        return _BIEN[k]
    on, kun = am.tra(k)
    goc = []  # (âm gốc, đuôi okurigana)
    cat = []  # âm On cuối ち / つ / く / き: cắt được khi chữ không đứng cuối cụm (日本 にほん)
    for x in _TACH_AM.split(on):
        x = hira(x.replace("-", "").strip())
        if x:
            goc.append((x, ""))
            if len(x) > 1 and x[-1] in "ちつくき":
                cat.append(x)
    for x in _TACH_AM.split(kun):
        x = x.replace("-", "").strip()
        if x:
            than, _, duoi = x.partition(".")
            goc.append((than, duoi))
    ra = {}

    def them(doc, g, p):
        if doc and (doc not in ra or ra[doc][1] > p):
            ra[doc] = (g, p)

    for g, duoi in goc:
        cac = [(g, _P_GOC)]
        if duoi:  # okurigana viết tắt / gộp trong furigana: 割引[わりびき], 漬物[つけもの], 生[うまれ]
            cac += [(g + duoi[:-1], _P_BIEN), (g + duoi, _P_BIEN)]
            if duoi[-1] in _HANG_I:
                cac.append((g + duoi[:-1] + _HANG_I[duoi[-1]], _P_BIEN))
        for doc, p in cac:
            them(doc, g, p)
            if doc[0] in _DUC:
                them(_DUC[doc[0]] + doc[1:], g, p + _P_BIEN)
            if doc[0] in _DUC_KHAC:
                them(_DUC_KHAC[doc[0]] + doc[1:], g, p + _P_BIEN)
            if doc[0] in _BAN:
                them(_BAN[doc[0]] + doc[1:], g, p + _P_BIEN)
            if len(doc) > 1 and doc[-1] in "つちくきり":  # âm ngắt: 一緒 いっ, 学校 がっ, 切手 きっ
                them(doc[:-1] + "っ", g, p + _P_BIEN)
                if doc[0] in _DUC:
                    them(_DUC[doc[0]] + doc[1:-1] + "っ", g, p + 2 * _P_BIEN)
    cuoi = {}  # cắt âm: chỉ dùng khi chữ không đứng cuối cụm (_tach)
    for g in cat:
        if g[:-1] not in ra:
            cuoi[g[:-1]] = (g, _P_CAT)
    _BIEN[k] = (ra, cuoi)
    return _BIEN[k]


class Tach:
    """Kết quả tách một cụm furigana: am = [(chữ, âm trong từ, âm gốc)] (chỉ chữ kanji, không 々 / ヶ) hoặc None;
    loi = lý do khi None."""

    __slots__ = ("cum", "am", "loi")

    def __init__(self, cum, am_=None, loi=""):
        self.cum, self.am, self.loi = cum, am_, loi


def tach_cum(goc, doc):
    """Tách cụm furigana goc[doc] (vd 独学[どくがく]) ra âm của từng chữ kanji. Tach."""
    cum = f"{goc}[{doc}]"
    goc = unicodedata.normalize("NFC", goc)
    if not _RE_KANJI.search(goc):
        return Tach(cum, [])
    # thiếu dấu cách trước cụm (お喋[しゃべ], 「会[あ]): bỏ kana / dấu đứng trước chữ kanji đầu tiên mà cách đọc
    # không có
    cac_doc = [hira(x.strip()) for x in re.split("[／/・、,]", doc) if x.strip()]  # 描く[えがく／かく]
    if not cac_doc:
        return Tach(cum, None, "không có cách đọc")
    dau = _RE_KANJI.search(goc).start()
    thu = [goc] + ([goc[dau:]] if dau else [])
    ket = []
    for d in cac_doc:
        kq = None
        for g in thu:
            kq = _tach(g, d)
            if kq is not None:
                break
        if kq is None:
            return Tach(cum, None, "không tách được theo âm KANJIDIC2")
        if kq == "ngang":
            return Tach(cum, None, "nhiều cách tách ngang nhau")
        ket += kq
    return Tach(cum, ket)


def _tach(goc, doc):
    """[(chữ, âm trong từ, âm gốc)] của cách tách ít phạt nhất; None: không tách được; "ngang": nhiều cách bằng nhau."""
    tot = []  # (điểm, [(chữ, âm, gốc)])
    da = {}  # (i, j, chữ trước) -> điểm tốt nhất đã thấy: cắt nhánh

    def di(i, j, truoc, ds, diem):
        if tot and diem > tot[0][0]:
            return
        khoa = (i, j, truoc)
        if da.get(khoa, 1 << 30) < diem:
            return
        da[khoa] = diem
        if i == len(goc):
            if j == len(doc):
                if not tot or diem < tot[0][0]:
                    tot[:] = [(diem, list(ds))]
                elif diem == tot[0][0] and [x[2] for x in ds] != [x[2] for x in tot[0][1]]:
                    tot.append((diem, list(ds)))
            return
        c = goc[i]
        if c == _LAP and truoc:
            for r, (_g, p) in bien_the(truoc)[0].items():
                if doc.startswith(r, j):
                    di(i + 1, j + len(r), truoc, ds, diem + p)
            return
        if c in _KE and 0 < i < len(goc) - 1:
            for r in "かがこ":
                if doc.startswith(r, j):
                    di(i + 1, j + 1, truoc, ds, diem)
            return
        if not _RE_KANJI.fullmatch(c):  # kana trong cụm: phải khớp đúng (引き出し[ひきだし])
            if j < len(doc) and hira(c) == doc[j]:
                di(i + 1, j + 1, truoc, ds, diem)
            return
        bien, cuoi = bien_the(c)
        if i < len(goc) - 1:
            bien = {**bien, **cuoi}
        for r, (g, p) in bien.items():
            if doc.startswith(r, j):
                ds.append((c, r, g))
                di(i + 1, j + len(r), c, ds, diem + p)
                ds.pop()
            # renjō: ん + あ行 -> な行 / ま行 (反応 はんのう, 三位 さんみ)
            if j and doc[j - 1] == "ん" and r[0] in _NA:
                for bang in (_NA, _MA):
                    r2 = bang[r[0]] + r[1:]
                    if doc.startswith(r2, j):
                        ds.append((c, r2, g))
                        di(i + 1, j + len(r2), c, ds, diem + p + _P_NOI)
                        ds.pop()

    di(0, 0, None, [], 0)
    if not tot:
        return None
    if len(tot) > 1:
        return "ngang"
    return tot[0][1]


def cac_cum(expression):
    """Các cụm furigana trong Expression (HTML): [(cụm, cách đọc)]; bỏ [sound:…]."""
    chu = html.unescape(_RE_KHOI.sub(" ", expression or ""))
    chu = _RE_THE.sub("", chu)
    return [(m.group(1), m.group(2)) for m in _RE_FURI.finditer(chu) if not m.group(2).startswith("sound:")]


_DA_TACH = {}  # Expression -> kết quả am_trong_tu (Expression giống nhau ở JP_VN / VN_JP / JP_LS)


def am_trong_tu(expression):
    """Âm của từng chữ kanji trong một Expression: ({chữ: [âm gốc, theo thứ tự, không trùng]}, [Tach lỗi]).
    Không sửa kết quả trả về (được nhớ lại)."""
    if expression in _DA_TACH:
        return _DA_TACH[expression]
    if len(_DA_TACH) > 50000:
        _DA_TACH.clear()
    _DA_TACH[expression] = kq = _am_trong_tu(expression)
    return kq


def _am_trong_tu(expression):
    am_, loi = {}, []
    for goc, doc in cac_cum(expression):
        t = tach_cum(goc, doc)
        if t.am is None:
            loi.append(t)
            continue
        for c, _r, g in t.am:
            ds = am_.setdefault(c, [])
            if g not in ds:
                ds.append(g)
    return am_, loi


def expression_kanji(k, cac_am):
    """Expression của thẻ kanji: 随[ずい], nhiều âm nối ・: 生[せい・う]."""
    return f"{k}[{'・'.join(cac_am)}]"


# ---------- trường Note_ của thẻ kanji: Expression của các thẻ từ ----------

LOP_KHOI = "kj-tu"  # <div class="kj-tu">: khối add-on ghi trong Note_; chữ ngoài khối là của người dùng, giữ nguyên
_RE_MO = re.compile(r'<div class="' + LOP_KHOI + r'"[^>]*>', re.IGNORECASE)
_RE_DIV = re.compile(r"<div\b[^>]*>|</div\s*>", re.IGNORECASE)


def ruby(expression):
    """Expression (furigana 漢[かん]) -> HTML <ruby> như bộ lọc furigana: của Anki: mẫu thẻ JP-KJ hiện Note_ thô
    (JS chỉ dựng furigana cho Expression), nên ghi sẵn <ruby> để thấy chữ nhỏ trên đầu. Dòng (<br>, <div>) -> dấu
    cách, để mỗi từ một dòng."""
    chu = _RE_KHOI.sub(" ", expression or "")
    chu = re.sub(r"(?:&nbsp;|\s)+", " ", chu).strip()

    def doi(m):
        if m.group(2).startswith("sound:"):
            return m.group(0)
        return f"<ruby><rb>{m.group(1)}</rb><rt>{m.group(2)}</rt></ruby>"

    return _RE_FURI.sub(doi, chu)


def khoi_note(cac_expression, dang="ruby"):
    """Khối Note_ của thẻ kanji: Expression của các thẻ từ, mỗi từ một dòng, không trùng (so chữ thuần); "" nếu không
    có từ. dang: "ruby" (furigana hiện sẵn) hoặc "goc" (chép nguyên Expression, ngoặc [ ] hiện thô trên thẻ)."""
    dong, da = [], set()
    for e in cac_expression:
        e = (e or "").strip()
        khoa = re.sub(r"\s+", "", chu_thuan(_RE_KHOI.sub(" ", e)))
        if not khoa or khoa in da:
            continue
        da.add(khoa)
        dong.append(ruby(e) if dang == "ruby" else re.sub(r"\s+", " ", _RE_KHOI.sub(" ", e)).strip())
    return f'<div class="{LOP_KHOI}">' + "<br>".join(dong) + "</div>" if dong else ""


def _vi_tri_khoi(note):
    """(đầu, cuối) của khối kj-tu trong Note_, None nếu không có. Đếm <div> lồng nhau."""
    m = _RE_MO.search(note or "")
    if not m:
        return None
    sau = 1
    for d in _RE_DIV.finditer(note, m.end()):
        sau += -1 if d.group(0).startswith("</") else 1
        if sau == 0:
            return m.start(), d.end()
    return m.start(), len(note)


def gop_note(cu, khoi):
    """Note_ mới: thay khối kj-tu cũ bằng `khoi` (khối rỗng = xoá khối); chưa có khối: Note_ trống -> khối, Note_ có
    chữ của người dùng -> giữ chữ đó, thêm khối ở cuối."""
    cu = cu or ""
    vt = _vi_tri_khoi(cu)
    if vt:
        return cu[: vt[0]] + khoi + cu[vt[1]:]
    if not chu_thuan(cu):
        return khoi
    return cu + ("<br>" + khoi if khoi else "")
