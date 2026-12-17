"""Cách đọc của chữ kanji trong một từ, cho thẻ kanji (JP_KJ) đi kèm bộ thẻ lọc (add-on Tìm tương ứng).

Đọc trường Expression (furigana) của thẻ từ, vd "随[ずい] 分[ぶん]" hay "独学[どくがく]", ra âm của từng chữ kanji, đưa
về âm gốc theo KANJIDIC2 (am.py), chỉ phần âm của chữ (không okurigana):
- furigana từng chữ: 随[ずい] 分[ぶん] -> 随 ずい, 分 ぶん -> ふん (bỏ biến âm);
- furigana cả cụm: tách theo âm KANJIDIC2, vd 独学[どくがく] -> 独 どく, 学 がく; 一緒[いっしょ] -> 一 いち, 緒 しょ;
- biến âm đưa về âm gốc: rendaku (友達 ともだち: 達 だち -> たち), handakuten (月日 がっぴ: 日 ぴ -> ひ), âm ngắt っ
  (一緒: 一 いっ -> いち), renjō (反応 はんのう: 応 のう -> おう), okurigana viết tắt (割引 わりびき: 割 わり -> わ,
  引 びき -> ひ), 々 (人々 ひとびと: 々 không phải chữ riêng), ヶ (一ヶ月 いっかげつ), cắt âm On cuối ち / つ / く / き ở
  chữ không đứng cuối cụm (日本 にほん: 日 に -> にち; 蜜柑 みかん: 蜜 み -> みつ);
- tách hỏng thì thử ghép: chữ / số / kana đứng trước (lỗi dữ liệu: 30 分[さんじゅっぷん] -> 三十分 -> 分 ふん; báo lại),
  okurigana đứng sau mà KANJIDIC2 ghi liền (其[そ]の -> その), cụm một chữ nằm sát cụm khác (大[おと] 人[な]しい ->
  大人[おとな]);
- vẫn không tách được (熟字訓 今日[きょう], 大人[おとな]; ateji 天幕[テント]; âm ngoài KANJIDIC2; nhiều cách tách ngang
  nhau): để nguyên cả cụm, Expression thẻ kanji ghi sau âm riêng: 今[こん]、 今日[きょう].
Không ghi gì vào collection: chỉ tính (xem tim_vn_jp_tuong_ung/kanji.py).
"""

import html
import re
import unicodedata
from typing import NamedTuple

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


def _chu_tach(expression):
    """Chữ thuần của Expression để tìm cụm furigana: dòng (<br>, <div>) -> dấu cách, bỏ thẻ HTML, &nbsp; -> dấu cách."""
    chu = html.unescape(_RE_THE.sub("", _RE_KHOI.sub(" ", expression or "")))
    return unicodedata.normalize("NFC", chu).replace("\u00a0", " ")


def cac_cum(expression):
    """Các cụm furigana trong Expression (HTML): [(cụm, cách đọc)]; bỏ [sound:…]."""
    return [(m.group(1), m.group(2)) for m in _RE_FURI.finditer(_chu_tach(expression))
            if not m.group(2).startswith("sound:")]


_CHU_SO = "〇一二三四五六七八九"


def so_kanji(so):
    """Số Ả Rập (tối đa 4 chữ số, cả chữ số toàn góc) -> số kanji: 1 -> 一, 30 -> 三十, 100 -> 百, 2024 -> 二千二十四."""
    n = int(unicodedata.normalize("NFKC", so))
    if not n:
        return "〇"
    ra = ""
    for gia_tri, chu in ((1000, "千"), (100, "百"), (10, "十")):
        q, n = divmod(n, gia_tri)
        if q:
            ra += ("" if q == 1 else _CHU_SO[q]) + chu
    return ra + (_CHU_SO[n] if n else "")


_RE_TRUOC = re.compile(r"[0-9０-９\u3040-\u309f\u30a0-\u30ff々\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]+$")
_RE_KANA_SAU = re.compile(r"[\u3040-\u309f\u30a0-\u30ff]+")


def _tien_to(truoc):
    """Bước 2a: các tiền tố thử ghép vào trước cụm hỏng, ngắn trước: [(chữ gốc, chữ ghép)]. Lấy chuỗi số / kana /
    kanji không furigana liền trước cụm (qua dấu cách; dừng ở "]" của cụm trước); số viết lại bằng kanji, không cắt giữa
    số (30 分 -> 三十分, 役に 立 -> 役に立, お 正月 -> お正月)."""
    truoc = truoc.rstrip(" ")
    m = _RE_TRUOC.search(truoc) if truoc and not truoc.endswith("]") else None
    if not m:
        return []
    tok, ra = m.group()[-6:], []
    for i in range(len(tok) - 1, -1, -1):
        if tok[i].isdigit() and i and tok[i - 1].isdigit():
            continue
        p = tok[i:]
        if re.search("[0-9０-９]{5,}", p):
            continue
        ra.append((p, re.sub("[0-9０-９]+", lambda s: so_kanji(s.group()), p)))
    return ra


def _tach_doc(goc, d):
    """Bước 1: tách một cách đọc d của cụm goc (bỏ kana đứng trước nếu cần): [(chữ, âm, gốc)] hoặc None."""
    dau = _RE_KANJI.search(goc).start()
    for g in [goc] + ([goc[dau:]] if dau else []):
        kq = _tach(g, d)
        if kq not in (None, "ngang"):
            return kq
    return None


def _sua_truoc(truoc, goc, d):
    """Bước 2a, furigana gồm cả chữ đứng trước (lỗi dữ liệu): (tiền tố gốc, tiền tố ghép, [(chữ, âm, gốc)] chỉ các
    chữ của cụm) hoặc None. 30 分[さんじゅっぷん] -> 三十分 -> 分 ふん."""
    so = len(_RE_KANJI.findall(goc))
    for p, p_kj in _tien_to(truoc):
        kq = _tach(p_kj + goc, d)
        if kq not in (None, "ngang") and len(kq) >= so:
            return p, p_kj, kq[len(kq) - so:]
    return None


def _am_lien(k):
    """Âm KANJIDIC2 không có "." của chữ k (chữ gánh cả âm), hiragana, bỏ "-": 其 -> {"それ", "その", "き", …}."""
    on, kun = am.tra(k)
    ra = {hira(x.replace("-", "").strip()) for x in _TACH_AM.split(on) if x.strip()}
    ra |= {x.replace("-", "").strip() for x in _TACH_AM.split(kun) if x.strip() and "." not in x}
    ra.discard("")
    return ra


def _ghep_sau(sau, goc, d):
    """Bước 2b, okurigana đứng ngoài mà KANJIDIC2 ghi liền: cụm một chữ (chữ đứng cuối cụm), kana dính ngay sau "]"
    ghép với cách đọc thành đúng một âm KANJIDIC2 không có ".": (kana đã ghép, âm) hoặc None. 其[そ]の -> その."""
    ks = _RE_KANJI.findall(goc)
    m = _RE_KANA_SAU.match(sau)
    if len(ks) != 1 or goc[-1] != ks[0] or not m:
        return None
    lien = _am_lien(ks[0])
    for n in range(1, min(len(m.group()), 4) + 1):
        r = hira(d) + hira(m.group()[:n])
        if r in lien:
            return m.group()[:n], r
    return None


def _nen(goc, d):
    """Chữ nền của cụm để nguyên: bỏ kana / dấu đứng trước chữ kanji đầu tiên nếu cách đọc không có (お可[か] -> 可)."""
    dau = _RE_KANJI.search(goc).start()
    if dau and not hira(d).startswith(hira(goc[:dau])):
        return goc[dau:]
    return goc


class KetQua(NamedTuple):
    """Âm các chữ kanji trong một Expression (am_trong_tu)."""

    am: dict  # chữ -> [âm gốc], theo thứ tự, không trùng
    cum: dict  # chữ -> [cụm để nguyên chứa chữ đó, vd "今日[きょう]"]
    nguyen: list  # các cụm để nguyên
    sua: list  # [(cụm gốc, cụm đã ghép)]: nghi lỗi dữ liệu, vd ("30 分[さんじゅっぷん]", "三十分[さんじゅっぷん]")
    ghep: list  # [(cụm gốc, kết quả)]: okurigana ghép, vd ("其[そ]の", "其[その]")
    bien: dict = None  # chữ -> [(âm trong từ, âm gốc)] khi bị biến âm (la_bien_am), vd 一緒: {"一": [("いっ", "いち")]}


def la_bien_am(trong_tu, goc):
    """Âm của chữ trong từ khác âm gốc vì biến âm: 連濁 (友達 だち ← たち, 割引 びき ← ひ), âm ngắt (一緒 いっ ← いち,
    学校 がっ ← がく), 半濁音 (一杯 ぱい ← はい), cắt âm cuối (日本 に ← にち), 連声 (反応 のう ← おう). Okurigana viết gộp
    trong furigana (割引 わり ← わ, 書き ← か) không phải biến âm: âm trong từ vẫn bắt đầu bằng âm gốc."""
    return trong_tu != goc and not trong_tu.startswith(goc)


_DA_TACH = {}  # Expression -> KetQua (Expression giống nhau ở JP_VN / VN_JP / JP_LS)


def am_trong_tu(expression):
    """Âm từng chữ kanji trong một Expression (KetQua). Không sửa kết quả trả về (được nhớ lại)."""
    if expression in _DA_TACH:
        return _DA_TACH[expression]
    if len(_DA_TACH) > 50000:
        _DA_TACH.clear()
    _DA_TACH[expression] = kq = _am_trong_tu(expression)
    return kq


def _am_trong_tu(expression):
    """Mỗi cụm furigana, mỗi cách đọc (描く[えがく／かく]): 1. tách theo KANJIDIC2; 2a. ghép chữ / số / kana đứng trước
    (lỗi dữ liệu); 2b. ghép okurigana đứng sau (其[そ]の); 3. cụm một chữ vẫn hỏng nằm sát cụm khác (chỉ cách dấu
    cách): ghép thành một cụm (大[おと] 人[な]しい -> 大人[おとな]); 4. còn lại: để nguyên cụm (今日[きょう])."""
    chu = _chu_tach(expression)
    nhom = []  # [đầu, cuối, goc, [(cách đọc, [(chữ, âm, gốc)] | None)]]
    sua, ghep = [], []
    for m in _RE_FURI.finditer(chu):
        goc, doc = m.group(1), m.group(2)
        if doc.startswith("sound:") or not _RE_KANJI.search(goc):
            continue
        cac = []
        for d in [x.strip() for x in re.split("[／/・、,]", doc) if x.strip()]:
            kq = _tach_doc(goc, hira(d))
            if kq is None:
                s = _sua_truoc(chu[:m.start(1)], goc, hira(d))
                if s:
                    p, p_kj, kq = s
                    sua.append((f"{p} {goc}[{d}]", f"{p_kj}{goc}[{d}]"))
            if kq is None:
                g = _ghep_sau(chu[m.end():], goc, d)
                if g:
                    k = _RE_KANJI.findall(goc)[0]
                    kq = [(k, g[1], g[1])]
                    ghep.append((f"{goc}[{d}]{g[0]}", f"{k}[{g[1]}]"))
            cac.append((d, kq))
        if cac:
            nhom.append([m.start(1), m.end(), goc, cac])

    def hong_mot(i):  # cụm một chữ, một cách đọc, không tách được
        _, _, goc, cac = nhom[i]
        return len(cac) == 1 and cac[0][1] is None and len(_RE_KANJI.findall(goc)) == 1

    def sat(i):  # cụm i và i + 1 chỉ cách nhau bởi dấu cách, cụm sau chỉ có một cách đọc
        return not chu[nhom[i][1]:nhom[i + 1][0]].strip() and len(nhom[i][3]) == 1 and len(nhom[i + 1][3]) == 1

    goc_cua = list(range(len(nhom)))  # bước 3: gộp cụm (union-find)

    def tim(i):
        while goc_cua[i] != i:
            i = goc_cua[i]
        return i

    for i in range(len(nhom)):
        if hong_mot(i):
            if i and sat(i - 1):
                goc_cua[tim(i)] = tim(i - 1)
            if i + 1 < len(nhom) and sat(i):
                goc_cua[tim(i + 1)] = tim(i)
    am_, cum, nguyen, bien = {}, {}, [], {}

    def them_am(ds):
        for c, r, g in ds:
            if g not in am_.setdefault(c, []):
                am_[c].append(g)
            if la_bien_am(r, g) and (r, g) not in bien.get(c, []):
                bien.setdefault(c, []).append((r, g))

    def them_cum(nen, doc):
        x = f"{nen}[{doc}]"
        if x not in nguyen:
            nguyen.append(x)
        for c in _RE_KANJI.findall(nen):
            if x not in cum.setdefault(c, []):
                cum[c].append(x)

    da = set()
    for i, (_, _, goc, cac) in enumerate(nhom):
        r = tim(i)
        if r in da:
            continue
        thanh = [j for j in range(len(nhom)) if tim(j) == r]
        if len(thanh) > 1:  # bước 3: một cụm ghép
            da.add(r)
            nen = "".join(_nen(nhom[j][2], nhom[j][3][0][0]) if j == thanh[0] else nhom[j][2] for j in thanh)
            doc = "".join(nhom[j][3][0][0] for j in thanh)
            kq = _tach(nen, hira(doc))
            if kq not in (None, "ngang"):
                them_am(kq)
            else:
                them_cum(nen, doc)
            continue
        for d, kq in cac:
            if kq is not None:
                them_am(kq)
            else:  # bước 4: để nguyên cụm
                them_cum(_nen(goc, d), d)
    return KetQua(am_, cum, nguyen, sua, ghep, bien)


def _dau_cu(k, cu):
    """Cụm k[…] trong Expression cũ của thẻ kanji (âm riêng của chữ, vd 昨[さく] trong "昨[さく]、 昨日[きのう]"); ""."""
    for goc, doc in cac_cum(cu):
        if goc.strip() == k:
            return f"{k}[{doc}]"
    return ""


def am_dung_rieng(k):
    """k[âm đứng một mình] theo KANJIDIC2 như add-on Thẻ kanji (them.doc_kun / doc_on): 昨[さく], 海[うみ]; ""."""
    from .them import doc_kun, doc_on

    on, kun = am.tra(k)
    r = doc_kun(kun) or doc_on(on)
    return f"{k}[{r}]" if r else ""


TACH_CUM = "、 "  # ngăn âm riêng và các cụm để nguyên; dấu cách để furigana của cụm sau đúng chỗ


TACH_MO_RONG = "｜"  # ngăn âm của các từ đang ôn và âm mở rộng (chỉ có ở các từ "Đã học nhiều"): 着[つ・ちゃく｜き]


def expression_kanji(k, cac_am, cac_cum=(), cu="", mo_rong=()):
    """Expression của thẻ kanji: 随[ずい]; nhiều âm nối ・: 生[せい・う]; âm mở rộng `mo_rong` (âm chỉ có ở các từ "Đã học
    nhiều") đứng sau "｜", nhiều âm cũng nối ・: 着[つ・ちゃく｜き], không có âm nào của từ đang ôn: 着[｜き]; cụm để
    nguyên đứng sau, ngăn bằng "、 ": 今[こん]、 今日[きょう]. Không có âm riêng nào mà có cụm: đầu là k[…] của Expression
    cũ `cu`, không có thì âm đứng một mình KANJIDIC2 (昨[さく]、 昨日[きのう])."""
    mo_rong = [x for x in mo_rong if x not in cac_am]
    doc = "・".join(cac_am) + (TACH_MO_RONG + "・".join(mo_rong) if mo_rong else "")
    dau = f"{k}[{doc}]" if doc else ""
    if not dau and cac_cum:
        dau = _dau_cu(k, cu) or am_dung_rieng(k)
    return TACH_CUM.join(dict.fromkeys(x for x in [dau, *cac_cum] if x))


# ---------- trường Note_ của thẻ kanji: Expression của các thẻ từ ----------

LOP_KHOI = "kj-tu"  # <div class="kj-tu">: khối add-on ghi trong Note_; chữ ngoài khối là của người dùng, giữ nguyên
_RE_MO = re.compile(r'<div class="' + LOP_KHOI + r'"[^>]*>', re.IGNORECASE)
_RE_DIV = re.compile(r"<div\b[^>]*>|</div\s*>", re.IGNORECASE)
_RE_HAN_CUOI = re.compile("[㐀-䶿一-鿿豈-﫿\U00020000-\U0003134f々〆ヶヵ]+$")  # chữ Hán cuối cụm furigana
_RE_SO_CHU = re.compile(r"[0-9A-Za-z０-９Ａ-Ｚａ-ｚ]")


def ruby(expression):
    """Expression (furigana 漢[かん]) -> HTML <ruby> như bộ lọc furigana: của Anki: mẫu thẻ JP-KJ hiện Note_ thô
    (JS chỉ dựng furigana cho Expression), nên ghi sẵn <ruby> để thấy chữ nhỏ trên đầu. Dòng (<br>, <div>) -> dấu
    cách, để mỗi từ một dòng.
    Khác bộ lọc của Anki: furigana chỉ nằm trên phần chữ Hán cuối cụm. Dữ liệu thiếu dấu cách trước chữ Hán
    (「会[あ]う」の謙譲語[けんじょうご]) làm cụm dính cả kana / dấu câu đứng trước ("「会", "う」の謙譲語"): phần đó để ngoài
    <ruby>; là kana đầu cách đọc (お茶[おちゃ]) thì bỏ khỏi cách đọc luôn. Phần đó có chữ số / chữ Latin
    (30分[さんじゅっぷん]: cách đọc gồm cả số) thì giữ cả cụm như cũ."""
    chu = _RE_KHOI.sub(" ", expression or "")
    chu = re.sub(r"(?:&nbsp;|\s)+", " ", chu).strip()

    def doi(m):
        goc, doc = m.group(1), m.group(2)
        if doc.startswith("sound:"):
            return m.group(0)
        truoc, han = "", _RE_HAN_CUOI.search(goc)
        if han and han.start() and not _RE_SO_CHU.search(goc[: han.start()]):
            truoc, goc = goc[: han.start()], han.group(0)
            if hira(doc).startswith(hira(truoc)) and len(doc) > len(truoc):
                doc = doc[len(truoc):]
        return f"{truoc}<ruby><rb>{goc}</rb><rt>{doc}</rt></ruby>"

    return _RE_FURI.sub(doi, chu)


# chỗ cắt vế của câu dài: dấu câu, xuống dòng. Không cắt ở dấu cách: dấu cách là ranh giới furigana, dấu cách
# toàn góc là khoảng cách giữa từ trong giáo trình (神戸[こうべ]の　あおい 美術館[びじゅつかん]は…)
_DAU_VE = "、。，,！？!?；;：:…‥\n"
_MO_NGOAC, _DONG_NGOAC = "「『（(【〈《“‘", "」』）)】〉》”’"
_RE_DOC = re.compile(r"\[[^\]]*\]")


def _bo_doc(chu):
    """Bỏ cách đọc [ … ] và dấu cách: chữ hiện trên thẻ."""
    return re.sub(r"\s+", "", _RE_DOC.sub("", chu))


def _bo_ngoac_le(ve):
    """Bỏ ngoặc lẻ ở hai đầu vế sau khi cắt: 「こっちへ来て -> こっちへ来て, 」と言いました -> と言いました."""
    while ve:
        dau, cuoi = ve[0], ve[-1]
        if dau in _DONG_NGOAC or (dau in _MO_NGOAC and _DONG_NGOAC[_MO_NGOAC.index(dau)] not in ve):
            ve = ve[1:].strip()
        elif cuoi in _MO_NGOAC or (cuoi in _DONG_NGOAC and _MO_NGOAC[_DONG_NGOAC.index(cuoi)] not in ve):
            ve = ve[:-1].strip()
        else:
            break
    return ve


_RE_HIRA = re.compile("[ぁ-ゟ]+")
_TRO_TU = "をがはにでともへやの"  # trợ từ một chữ đứng ngay sau danh từ: 練習を, 公園は
# chữ hiragana lẻ giữa hai phần chữ Hán mà không phải okurigana trong từ ghép (食べ物): trợ từ, て / た của động từ,
# く của trạng từ (早く着く)
_KHONG_OKURI = _TRO_TU + "てたく"


def _cum_quanh(ve, chu, toi_da):
    """Vế câu dài hơn `toi_da` chữ -> các cụm (bunsetsu) quanh chữ `chu`, tối đa `toi_da` chữ: đoạn gợi ý ngắn.
    Cụm: chữ không phải hiragana đứng sau hiragana mở cụm mới (お / ご cuối dãy hiragana đi theo chữ sau: お客様);
    ngoặc cũng ngăn cụm, dấu cách thì không. Lấy cụm có chữ (dài quá mà ngay sau phần chữ Hán / katakana là trợ từ: cắt sau trợ
    từ, 練習をするのに… -> 練習を; です / でし không phải trợ từ で), rồi thêm cụm sau, cụm trước xen kẽ khi còn vừa;
    cụm có chữ dài hơn `toi_da` thì chỉ cụm đó. Không cắt trong cụm furigana; cụm furigana dính chữ đứng trước
    (やマンガでは時々[ときどき], thiếu dấu cách) tách như ruby()."""
    tok, i = [], 0  # (chữ thô, chữ hiện)
    for m in _RE_FURI.finditer(ve):
        tok += [(c, c) for c in ve[i: m.start()]]
        goc, doc = m.group(1), m.group(2)
        han = _RE_HAN_CUOI.search(goc)
        if han and han.start() and not _RE_SO_CHU.search(goc[: han.start()]):
            truoc = goc[: han.start()]
            tok += [(c, c) for c in truoc]
            if hira(doc).startswith(hira(truoc)) and len(doc) > len(truoc):
                doc = doc[len(truoc):]
            tok.append((f" {han.group(0)}[{doc}]", han.group(0)))
        else:
            tok.append((m.group(0), goc))
        i = m.end()
    tok += [(c, c) for c in ve[i:]]

    def loai(hien):  # s: dấu cách; x: ngoặc; h: hiragana; n: còn lại (chữ Hán, katakana, số, cụm furigana)
        if not hien.strip():
            return "s"
        if hien in _MO_NGOAC + _DONG_NGOAC:
            return "x"
        return "h" if _RE_HIRA.fullmatch(hien) else "n"

    # dấu cách không ngăn cụm: dữ liệu hay cách từng từ (これ だけ やれば, cả U+205F), cụm là theo loại chữ.
    # Một chữ hiragana giữa hai phần chữ Hán mà không phải trợ từ: okurigana trong từ ghép (食べ物, 乗り場), cùng cụm
    cum, truoc, duoi = [], None, []  # duoi: các chữ hiragana từ sau phần không phải hiragana gần nhất của cụm
    for t in tok:
        lo = loai(t[1])
        if lo == "s" and cum:
            cum[-1].append(t)
            continue
        okuri = duoi is not None and len(duoi) == 1 and duoi[0] not in _KHONG_OKURI
        if not cum or lo == "x" or truoc == "x" or (lo == "n" and truoc == "h" and not okuri):
            keo = []
            if lo == "n" and truoc == "h":
                j = len(cum[-1]) - 1
                while j > 0 and loai(cum[-1][j][1]) == "s":
                    j -= 1
                if cum[-1][j][1] in "おご":
                    keo = cum[-1][j:]
                    del cum[-1][j:]
                    if not cum[-1]:
                        cum.pop()
            cum.append(keo)
            duoi = None if lo == "h" else []  # cụm mở bằng hiragana: chưa có phần chữ Hán
        cum[-1].append(t)
        truoc = lo
        if lo == "n":
            duoi = []
        elif lo == "h" and duoi is not None:
            duoi.append(t[1])

    def dai(c):
        return len(_bo_doc("".join(h for _, h in c)))

    def bo_cach(i, c):
        while i < len(c) and loai(c[i][1]) == "s":
            i += 1
        return i

    def dau(c, j):
        """c[: hết trợ từ đứng ngay sau phần không phải hiragana có c[j]] (練習をするのに… -> 練習を, 食べ物はおいしい
        -> 食べ物は: okurigana lẻ trong từ ghép vẫn thuộc phần đó); None nếu không có trợ từ đó (です / でし không phải
        trợ từ で)."""
        i = bo_cach(j + 1, c)
        while i < len(c):
            if loai(c[i][1]) == "n":
                i = bo_cach(i + 1, c)
                continue
            i2 = bo_cach(i + 1, c)
            if c[i][1] not in _KHONG_OKURI and loai(c[i][1]) == "h" and i2 < len(c) and loai(c[i2][1]) == "n":
                i = i2
                continue
            break
        if i < len(c) and c[i][1] in _TRO_TU and not (c[i][1] == "で" and c[i + 1: i + 2] and c[i + 1][1] in "すし"):
            return c[: i + 1]
        return None

    k = next((j for j, c in enumerate(cum) if chu in "".join(h for _, h in c)), None)
    if k is None:
        return ve
    sau = True  # còn thêm được cụm phía sau (đã lấy phần đầu một cụm thì thôi: không còn liền nhau)
    if dai(cum[k]) > toi_da:
        d = dau(cum[k], next(x for x, t in enumerate(cum[k]) if chu in t[1]))
        if d:
            cum[k], sau = d, False
    do = [dai(c) for c in cum]
    a, b, n = k, k + 1, do[k]
    while True:
        them = False
        for huong in (1, -1) if sau else (-1,):
            j = b if huong == 1 else a - 1
            while 0 <= j < len(cum) and not do[j]:  # cụm chỉ có dấu cách
                j += huong
            if not 0 <= j < len(cum):
                continue
            if n + do[j] <= toi_da:
                n, a, b, them = n + do[j], min(a, j), max(b, j + 1), True
            elif huong == 1:  # cụm sau dài quá: phần đầu tới trợ từ (日本の + 食べ物は), rồi thôi thêm phía sau
                d = next((dau(cum[j], x) for x, t in enumerate(cum[j]) if loai(t[1]) == "n"), None)
                if d and n + dai(d) <= toi_da:
                    cum[j], do[j] = d, dai(d)
                    n, b, them = n + do[j], j + 1, True
                sau = False
        if not them:
            break
    return _bo_ngoac_le("".join(t for c in cum[a:b] for t, _ in c).strip()) or ve


def ve_co_chu(expression, chu, toi_da=10):
    """Câu trong Note_ của thẻ kanji -> đoạn gợi ý ngắn có chữ `chu`. Expression dài hơn `toi_da` chữ (không tính cách
    đọc, dấu cách) thì cắt vế ở 、 。 ， ！ ？ ； ： … và xuống dòng (không cắt trong [ ], ở dấu cách, ở dấu phẩy / dấu
    hai chấm giữa hai chữ số: 7,600円, 10:30), lấy vế đầu tiên có `chu`, bỏ ngoặc lẻ 「」『』（）… ở hai đầu và thẻ
    HTML; vế còn dài hơn `toi_da` chữ: chỉ các cụm quanh chữ (_cum_quanh).
    Ngắn, không vế nào có `chu`, hoặc toi_da <= 0: trả nguyên Expression.
    Vd câu "…慣[な]れているので、このヘルメットだとちょっと 寒[さむ]いです。": 慣 -> vế trước 、 rồi cụm quanh chữ; 寒 ->
    vế sau 、 rồi cụm quanh chữ: 寒[さむ]いです."""
    if not chu or not toi_da or toi_da <= 0:
        return expression
    e = chu_thuan(_RE_KHOI.sub("\n", expression or "")).replace("\u00a0", " ")
    if len(_bo_doc(e)) <= toi_da:
        return expression
    cac_ve, dau, trong = [], 0, False
    for i, c in enumerate(e):
        if c == "[":
            trong = True
        elif c == "]":
            trong = False
        elif not trong and c in _DAU_VE:
            if c in ",，:：" and e[i - 1: i].isdigit() and e[i + 1: i + 2].isdigit():  # 7,600円, 10:30
                continue
            cac_ve.append(e[dau:i])
            dau = i + 1
    cac_ve.append(e[dau:])
    for ve in cac_ve:
        ve = _bo_ngoac_le(ve.strip())
        if chu in _bo_doc(ve):
            return _cum_quanh(ve, chu, toi_da) if len(_bo_doc(ve)) > toi_da else ve
    return expression


def khoa_tu(expression):
    """Khoá so trùng một dòng Note_: chữ thuần (bỏ thẻ HTML), bỏ dấu cách; "" nếu không có chữ."""
    return re.sub(r"\s+", "", chu_thuan(_RE_KHOI.sub(" ", (expression or "").strip())))


class DongNote(NamedTuple):
    """Một dòng (ô) của khối Note_: các từ cùng khoa_tu gộp một dòng, theo từ gặp đầu tiên."""
    khoa: str  # khoa_tu
    e: str  # Expression của dòng (từ đầu tiên)
    nids: list  # note của các từ gộp vào dòng, theo thứ tự, không trùng
    cum: bool  # đọc chữ của thẻ theo cụm (熟字訓 / 当て字): data-cum
    bien: str  # chữ đó bị biến âm: "いっ:いち" (âm trong từ:âm gốc, nhiều cặp ngăn ;), không thì ""
    am: str  # âm gốc của chữ đó trong từ, nhiều âm nối ・; không rõ thì ""


def _cac_dong(cac_expression, nids=None, chu=None):
    """Các dòng của khối Note_ (khoi_note), theo thứ tự gặp: [DongNote]. nids: như khoi_note; chu: chữ kanji của thẻ
    (không có: không xét cụm, biến âm, âm)."""
    dong = {}  # khoá -> [Expression, [nid], cụm, biến âm, âm]
    for j, e in enumerate(cac_expression):
        e = (e or "").strip()
        khoa = khoa_tu(e)
        if not khoa:
            continue
        if khoa not in dong:
            cum, bien, am_ = False, "", ""
            if chu:
                kq = am_trong_tu(e)
                cum = bool(kq.cum.get(chu))
                bien = ";".join(f"{r}:{g}" for r, g in (kq.bien or {}).get(chu) or ())
                am_ = "・".join(kq.am.get(chu) or ())
            dong[khoa] = [e, [], cum, bien, am_]
        nid = nids[j] if nids is not None and j < len(nids) else None
        if nid and nid not in dong[khoa][1]:
            dong[khoa][1].append(nid)
    return [DongNote(k, *v) for k, v in dong.items()]


def o_tren_the(cac_expression, nids=None, chu=None):
    """Các ô của khối Note_ (khoi_note, cùng tham số) theo thứ tự hiện trên thẻ JP_KJ: mẫu thẻ đưa ô đặc biệt lên đầu
    khối, đọc theo cụm (data-cum) trước, rồi biến âm (data-bien), mỗi nhóm giữ thứ tự; sau đó các ô khác như cũ.
    Từ có cả hai: nhóm đọc theo cụm, như mẫu thẻ. Trả [DongNote]."""
    return sorted(_cac_dong(cac_expression, nids, chu), key=lambda d: 0 if d.cum else 1 if d.bien else 2)


def khoi_note(cac_expression, dang="ruby", nids=None, chu=None, lop="", so_on=None):
    """Khối Note_ của thẻ kanji: Expression của các thẻ từ, mỗi từ một dòng, không trùng (so khoa_tu); "" nếu không
    có từ. dang: "ruby" (furigana hiện sẵn) hoặc "goc" (chép nguyên Expression, ngoặc [ ] hiện thô trên thẻ).
    nids: id note của từng từ, cùng thứ tự với cac_expression; có thì mỗi dòng bọc <span data-nid="…"> (các note ra
    cùng một dòng: "1,2") để mẫu thẻ JP_KJ bấm vào mở Browser tìm thẻ gốc.
    chu: chữ kanji của thẻ; từ đọc chữ đó theo cụm (熟字訓 / 当て字, vd 二十日[はつか] của 日) thì dòng có
    data-cum="1"; chữ đó bị biến âm trong từ (la_bien_am, vd 一緒[いっしょ] của 一) thì data-bien="いっ:いち" (âm trong
    từ:âm gốc, nhiều cặp ngăn bằng ;). Mẫu thẻ xếp hai loại lên đầu nhóm, hai nhóm riêng: đọc theo cụm nền đỏ nhạt
    luôn đứng trước, rồi biến âm nền cam. Âm gốc của chữ đó trong từ (như trong Expression thẻ kanji, nhiều âm nối
    ・): data-am="にち", mẫu thẻ tô ô theo màu của âm, bấm âm trên Expression thì chỉ hiện các từ đọc âm đó. Dòng gộp
    từ nhiều từ: theo từ đang hiện (từ đầu).
    lop: thêm lớp cho khối, vd "kj-tu-nhieu" (nhóm từ đã học nhiều nhất: mẫu thẻ hiện thành nhóm riêng).
    so_on: {khoa_tu của dòng: số lần ôn của từ}; có (> 0) thì dòng có data-on="12" (mẫu thẻ hiện số nhỏ ở góc ô)."""
    ra = []
    for d in _cac_dong(cac_expression, nids, chu):
        chu_dong = ruby(d.e) if dang == "ruby" else re.sub(r"\s+", " ", _RE_KHOI.sub(" ", d.e)).strip()
        on = (so_on or {}).get(d.khoa, 0)
        thuoc = (f' data-nid="{",".join(str(n) for n in d.nids)}"' if d.nids else "") + \
                (' data-cum="1"' if d.cum else "") + (f' data-bien="{d.bien}"' if d.bien else "") + \
                (f' data-am="{html.escape(d.am)}"' if d.am else "") + (f' data-on="{on}"' if on > 0 else "")
        ra.append(f"<span{thuoc}>{chu_dong}</span>" if thuoc else chu_dong)
    lop = f"{LOP_KHOI} {lop}" if lop else LOP_KHOI
    return f'<div class="{lop}">' + "<br>".join(ra) + "</div>" if ra else ""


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
