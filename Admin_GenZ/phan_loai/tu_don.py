"""Từ đơn: một chữ tiếng Nhật có phải từ đơn không (tag 漢字). Cần fugashi + unidic-lite (thu_vien/, core.nap).

Từ đơn: từ gốc, từ đã chia thể (割れます, 汚かった, 上手に, 触って, 来れば), từ ghép không trợ từ (研究室, 駐車禁止区域),
thể て + động từ phụ (急いでいる, 下見しておく), câu chào / cụm cố định (いらっしゃいませ, お先に失礼します), từ có trong
JMdict là danh từ / phó từ / liên từ… dù có trợ từ bên trong (いつでも, 出来るだけ, 女の人).
Không phải: cụm có trợ từ (頓服を飲みます, 約束を破る), câu (nhiều vế, danh từ + です, trợ từ cuối câu, でしょう), mảnh
ngữ pháp (ましょうか, 〜という).

Cách xét (sau khi bỏ HTML, furigana, chú thích trong ngoặc （…）, dấu câu ở hai đầu):
1. "A／B": một cách viết là từ đơn thì tính (có ＋ / 〜: mẫu ngữ pháp, không). Mẫu 〜: chỉ tính 〜 + một hậu tố / tiền tố / danh từ (～人).
2. Còn dấu cách / dấu câu ở giữa: bỏ dấu cách (もう 一度, 飲み 込んで) / dấu phẩy giữa số (二、三日) mà có trong JMdict
   (hoặc thể từ điển có) thì tính; một từ lặp lại (下がれ 下がれ) cũng tính; còn lại không. "từ：giải nghĩa" (婦人：女の人): một vế là từ đơn thì tính. Bỏ nhãn bài tập ở đầu (1 どうも, ×　友達).
   "A・B": mọi vế là từ đơn thì tính (前半・後半). Số viết kana (じゅうごかい), phân số (四分の三), chữ toàn katakana (tên, từ ngoại lai): từ đơn.
3. Tách từ (UniDic). Trợ từ / trợ động từ đứng riêng, mở đầu bằng trợ từ / trợ động từ (mảnh ngữ pháp), đuôi でしょう /
   だろう: không.
4. Có trong JMdict (nguyên dạng; đưa động / tính từ cuối về thể từ điển; bỏ です ở cuối sau thán từ / kính ngữ): không
   có trợ từ bên trong thì tính; có trợ từ thì tính khi JMdict ghi là từ (danh / phó / liên thể / liên từ, thán từ),
   kính ngữ / câu chào (お世話になります), tục ngữ / thành ngữ bốn chữ, hoặc cụm không phải cụm động / tính từ (これから,
   気をつけて); cụm động / tính từ (シャワーを浴びます, 背が高い) là cụm có trợ từ. Thán từ + câu chào (どうぞお元気で) cũng tính.
5. Còn lại: không có trợ từ (trừ đuôi chia て / ても / ば / たり, thể cấm な, て + động từ phụ, と sau phó từ), không có
   trợ động từ giữa các từ (きれいな人, 静かにする); phần nội dung đúng một dạng: chuỗi danh từ ghép (+ する), một phó từ
   + する (がっかりする), một động từ (động từ ghép), tính từ, na-tính từ (+ だ / な / に / で / じゃない), phó từ, thán
   từ, liên từ, liên thể từ. Danh từ / phó từ + です / だ / じゃない: câu (学生です, 僕じゃない, そうじゃありません).
Từ đơn mà là số đếm / giờ (四十二, 七時): lý do riêng "số đếm / giờ". Cụm số lượng (水2杯, 3個以下, 9時10分到着): không."""

import re
import unicodedata

import fugashi
import unidic_lite

_TAGGER = fugashi.Tagger(f'-d "{unidic_lite.DICDIR}"')
_RE_THE = re.compile(r"</?[a-z!][^>]*>|&nbsp;|\[sound:[^\]]*\]", re.I)  # thẻ HTML (<その 夜…> là chữ)
_RE_FURI = re.compile(r" ?([^ >]+?)\[(.+?)\]")  # luật furigana của Anki: dấu cách trước chữ gốc bị nuốt
_DAU = " \t　。．.!！?？…‥「」『』\"'“”()（）【】・、,，:："  # bỏ ở hai đầu (〜 thì giữ: mẫu ngữ pháp)
_GIUA = re.compile(r"[\s　。．!！?？、,，;；:：「」『』()（）【】/／=＝+＋…‥~～〜]")
_PHU_TE = {"居る", "置く", "有る", "仕舞う", "見る", "来る", "行く"}  # động từ phụ sau て/で: いる, おく, ある, しまう, みる, くる, いく
_DUOI_CHIA = (("て",), ("て", "も"), ("ば",), ("たり",))  # đuôi chia cuối từ (lemma): 触って, 食べても, 来れば, 読んだり
_NOI_DUNG = {"名詞", "代名詞", "動詞", "形容詞", "形状詞", "副詞", "感動詞", "連体詞", "接続詞"}
_LEX = set("narci")  # cờ JMdict của từ (không phải cụm thuần): danh từ, phó từ, liên thể từ, liên từ, thán từ
_NGOAC = re.compile(r"[（(][^（()）]*[）)]|[（(][^（()）]*$")  # chú thích trong ngoặc: 電源（切／入）, 玉葱（1/4個）
_KATA = re.compile(r"^[ァ-ヺー]+$")
_NHAN_BT = re.compile(r"^(?:(?:[0-9０-９]{1,2}[．.]?|[①-⑳]|[a-zａ-ｚ]|[×○◯])[ 　]+)+")  # nhãn bài tập: "1 どうも", "×　友達"
_SO = r"(?:いち|いっ|に|さん|よん|ご|ろく|ろっ|なな|しち|はち|はっ|きゅう|く(?=じ)|じゅう|じゅっ|ひゃく|びゃく|ぴゃく|" \
      r"ろっぴゃく|はっぴゃく|せん|ぜん|まん|ゼロ|れい)"
_SO_KANA = re.compile(  # số viết bằng kana (+ trợ số từ): じゅうごかい, にじゅういち, よんせんごひゃくえん
    rf"{_SO}{{2,}}|{_SO}+(?:かい|がい|だん|さい|ほん|ぼん|ぽん|まい|にん|じ|ふん|ぷん|えん|こ|つ|だい|ばん|ど|ねん|がつ|にち|か|"
    r"しゅうかん|じかん|かげつ|さつ|ひき|びき|ぴき|はい|ばい|ぱい|ちゃく|そく|ぞく|けん|げん)")
_SO_CHU = "〇一二三四五六七八九十百千0-9０-９"
_PHAN_SO = re.compile(rf"[{_SO_CHU}]+分の[{_SO_CHU}]+")  # phân số: 二分の一, 四分の三
_HE = ("だ", "です", "じゃ")  # hệ từ (lemma của trợ động từ)
_CHI_THI = {"こう", "そう", "ああ", "どう"}  # phó từ chỉ thị / nghi vấn: そうする, どうする là câu
_JP = re.compile(r"[぀-ヿ㐀-鿿豈-﫿]")
_HIRA = re.compile(r"^[ぁ-ゟー]+$")


def nap_jmdict(duong):
    """{dạng: cờ từ loại} (doc_jmdict.py)."""
    with open(duong, encoding="utf-8") as f:
        return dict(l.rstrip("\n").split("\t") for l in f if "\t" in l)


def chuan(s):
    """Chữ để xét: bỏ HTML, [sound:], furigana, dấu câu / ngoặc / khoảng trắng ở hai đầu."""
    s = _RE_FURI.sub(r"\1", _RE_THE.sub(" ", s or "").replace(" ", ""))  #  : dấu tách từ của nguồn
    s = unicodedata.normalize("NFC", s)
    return (_NGOAC.sub("", s).strip(_DAU) or s.strip(_DAU)).strip()


def _tach(s):
    return [(w.surface, w.feature.pos1, w.feature.pos2, w.feature.lemma, w.feature.orthBase or w.surface,
             w.feature.cForm or "") for w in _TAGGER(s)]


def _goc(ts):
    """Đưa động / tính từ cuối về thể từ điển, bỏ đuôi chia sau nó (trợ động từ, て + động từ phụ). None nếu không."""
    i = max((k for k, t in enumerate(ts) if t[1] in ("動詞", "形容詞") and not (t[2] == "非自立可能" and k and
             ts[k - 1][3] == "て")), default=None)
    if i is None:
        return None
    sau = ts[i + 1:]
    for k, t in enumerate(sau):
        if t[1] == "助動詞":
            continue
        if t[1] == "助詞" and t[3] == "て" and k + 1 < len(sau) and sau[k + 1][3] in _PHU_TE:
            continue
        if t[1] == "動詞" and t[3] in _PHU_TE and k and sau[k - 1][3] == "て":
            continue
        return None
    return "".join(t[0] for t in ts[:i]) + ts[i][4]


def _tro_tu(ts):
    """Trợ từ đầu tiên không thuộc: đuôi chia cuối từ (て, ても, ば, たり; thể cấm 忘れるな), て + động từ phụ, と sau
    phó từ ở cuối. None nếu không có."""
    cuoi = 0
    for duoi in _DUOI_CHIA:
        n = len(duoi)
        if len(ts) > n and tuple(x[3] for x in ts[-n:]) == duoi and all(x[1] == "助詞" for x in ts[-n:]) and \
                ts[-n - 1][1] in ("動詞", "形容詞", "助動詞"):
            cuoi = n
    if len(ts) >= 2 and ts[-1][0] == "な" and ts[-1][2] == "終助詞" and ts[-2][1] == "動詞" and \
            ts[-2][5].startswith(("終止形", "連体形")):  # 止めるな: UniDic hay gán 連体形
        cuoi = 1
    for k, x in enumerate(ts):
        if x[1] != "助詞" or k >= len(ts) - cuoi:
            continue
        if x[3] == "て" and k + 1 < len(ts) and ts[k + 1][1] == "動詞" and ts[k + 1][3] in _PHU_TE and k and \
                not (ts[k - 1][1] == "形容詞" or ts[k - 1][3] in ("ない", "ず")):  # 予約しないで行く: hai hành động
            continue
        if x[3] == "と" and k == len(ts) - 1 and k and ts[k - 1][1] == "副詞":
            continue
        return x[0]
    return None


def _phu(truoc, x):
    """Động từ không tự lập x đứng sau token `truoc` có là phần phụ không (không tính là từ nội dung riêng):
    sau trợ từ / động từ (書いてある, 読み始める), sau trợ động từ trừ hệ từ (ある sau じゃ / で: 静かじゃありません),
    sau thán từ chỉ ください / なさい (ごめんください; さあ行きましょう là câu)."""
    if truoc[1] in ("助詞", "動詞"):
        return True
    if truoc[1] == "助動詞":
        return truoc[3] not in _HE or x[3] == "有る"
    return truoc[1] == "感動詞" and x[3] in ("下さる", "為さる")


def _tro_rieng(t, ts, jm):
    """Trợ từ / trợ động từ viết riêng (が, で, から, まで, たい): UniDic tách chữ đứng một mình hay gán nhầm từ loại nên
    xét theo JMdict: chữ kana mà JMdict ghi là trợ từ / trợ động từ, không phải động / tính từ / hậu tố (して, さん) hay
    một thán từ / phó từ / danh từ (ねえ, より, こと). Liên từ từ hai chữ (でも, ので, ところで) vẫn là từ."""
    co = set(jm.get(t, ""))
    if not _HIRA.match(t) or not co & {"p", "x"} or "c" in co and len(t) >= 2:
        return False
    if any(x[1] in ("動詞", "形容詞", "接尾辞") for x in ts):
        return False
    return not (len(ts) == 1 and ts[0][1] in ("感動詞", "副詞", "名詞", "代名詞"))


def _le_phep(ts):
    """Kết thúc kiểu câu chào / lịch sự: ます, です (có thể + た), hoặc て (気をつけて)."""
    return any(x[1] == "助動詞" and x[3] in ("ます", "です") for x in ts[-2:]) or (ts[-1][1] == "助詞" and ts[-1][3] == "て")


def la_so(t):
    """Số đếm / giờ / ngày: có số từ, các phần còn lại là trợ số từ / hậu tố ngắn (四十二, 七時, 八回, 十時八分)."""
    ts = _tach(chuan(t))
    return any(x[2] == "数詞" for x in ts) and all(
        x[2] == "数詞" or x[1] in ("接尾辞", "接頭辞") or (x[1] == "名詞" and len(x[0]) <= 2) for x in ts)


def _mot_tu(ts, jm):
    """Đúng một động / tính từ (thể gốc có trong JMdict), còn lại là đuôi chia: 飲み込んで."""
    nd = [x for x in ts if x[1] not in ("助詞", "助動詞")]
    return len(nd) == 1 and nd[0][1] in ("動詞", "形容詞") and nd[0][4] in jm


_DEM_VAT = set("個本杯つ枚冊匹台着足軒人頭羽粒袋箱缶皿") | {"切れ", "カップ", "グラム", "キロ", "リットル"}  # trợ số từ đếm vật
_GIOI_HAN = {"以上", "以下", "未満", "以内"}


def _so_luong(t, jm):
    """Cụm số lượng (không phải từ đơn): vật + số + trợ số từ đếm vật (水2杯, ペン2本, 林檎3個), số + đơn vị + giới hạn
    (3個以下, 18歳以上), giờ + danh từ hành động (9時10分到着). Từ có trong JMdict (二日酔い, 三日月) không tính."""
    if t in jm:
        return False
    ts = [(w.surface, w.feature.pos1, w.feature.pos2, w.feature.pos3) for w in _TAGGER(t)]
    for i, x in enumerate(ts):
        if x[2] != "数詞" or (i and ts[i - 1][2] == "数詞"):
            continue
        k = i
        while k < len(ts) and ts[k][2] == "数詞":
            k += 1
        dem = ts[k][0] if k < len(ts) else ""
        truoc = ts[i - 1] if i else None
        if truoc and truoc[1] == "名詞" and truoc[2] == "普通名詞" and truoc[3] in ("一般", "サ変可能") and dem in _DEM_VAT:
            return True  # 水2杯
        j = k
        while j < len(ts) and (ts[j][2] == "数詞" or ts[j][3] in ("助数詞可能", "助数詞")):
            j += 1
        if j > k and j < len(ts) and (ts[j][0] in _GIOI_HAN or ts[j][3] == "サ変可能"):
            return True  # 3個以下, 9時10分到着
    return False


def _so_kana(t, jm):
    """Số viết bằng kana mà không phải một từ khác trong JMdict (いっぱい, しくしく là từ)."""
    return bool(_SO_KANA.fullmatch(t)) and t not in jm


def phan_loai(s, jm):
    """(từ đơn?, lý do) của chữ s. jm: {dạng: cờ từ loại} từ JMdict (nap_jmdict)."""
    don, ly = _phan_loai(s, jm)
    t = _NHAN_BT.sub("", chuan(s)) or chuan(s)
    if don and _so_luong(t, jm):
        return False, "cụm số lượng"
    if don and (la_so(s) or _so_kana(chuan(s), jm)):
        return True, "số đếm / giờ"
    return don, ly


def _nhan(co, tro):
    """Dạng có trong JMdict với cờ `co` có tính là từ đơn không. tro: trợ từ bên trong.
    Có trợ từ: tính khi JMdict ghi là từ (danh / phó / liên thể / liên từ, thán từ), kính ngữ / câu chào (お世話になる),
    tục ngữ / thành ngữ bốn chữ, hoặc cụm không phải cụm động / tính từ (これから, 気をつけて); cụm động / tính từ thường
    (シャワーを浴びる, 背が高い) là cụm có trợ từ."""
    c = set(co or "")
    return bool(c) and (tro is None or bool(c & (_LEX | {"k", "d"})) or not c & {"v", "j"})


def _ten(co, tro):
    return ("cụm" if "e" in co and not set(co) & _LEX else "từ") + (", có trợ từ" if tro else "")


def _phan_loai(s, jm):
    t = _NHAN_BT.sub("", chuan(s)) or chuan(s)
    if not t or not _JP.search(t):
        return False, "không có chữ Nhật"
    if _so_kana(t, jm) or _PHAN_SO.fullmatch(t):
        return True, "số đếm / giờ"
    if _KATA.match(t):  # một từ viết katakana: tên riêng, từ ngoại lai (クイーンビー)
        return True, "katakana"
    if t.count("：") == 1 and not re.search(r"[、,，]", t):  # 婦人：女の人, バスが止まる所：バス停 (từ + giải nghĩa)
        if any(_phan_loai(x, jm)[0] for x in t.split("：") if x.strip(_DAU)):
            return True, "từ + giải nghĩa"
        return False, "nhiều vế / dấu câu ở giữa"
    phan = [x for x in re.split(r"／|(?<![0-9０-９])/|/(?![0-9０-９])", t) if x.strip()]
    if len(phan) > 1:  # nhiều cách viết của một từ: びしょびしょ／びっしょり, 役立つ／役に立つ (công thức ＋ / 〜: mẫu ngữ pháp)
        if not re.search(r"[+＋~～〜]", t) and any(_phan_loai(x, jm)[0] for x in phan):
            return True, "nhiều cách viết"
        return False, "nhiều vế / dấu câu ở giữa"
    if "・" in t and not _GIUA.search(t):  # 前半・後半, 先輩・後輩: mọi vế là từ đơn
        if all(_phan_loai(x, jm)[0] for x in t.split("・") if x):
            return True, "nhiều từ (・)"
        return False, "nhiều vế / dấu câu ở giữa"
    if t[0] in "~～〜" or t[-1] in "~～〜":  # mẫu có 〜: chỉ tính hậu tố / tiền tố / một danh từ (～人, 〜メートル)
        con = t.strip("~～〜")
        if not con or _GIUA.search(con):
            return False, "mẫu 〜"
        ts, co = _tach(con), set(jm.get(con, ""))
        if len(ts) == 1 and ts[0][1] in ("接尾辞", "接頭辞", "名詞"):
            return True, "hậu tố / tiền tố 〜"
        if t[0] in "~～〜" and ("s" in co and "p" not in co or _KATA.match(con) or
                               all(x[1] in ("名詞", "接尾辞") for x in ts)):  # 〜様, 〜号室, 〜列目, 〜センチ
            return True, "hậu tố / tiền tố 〜"
        if t[-1] in "~～〜" and (co & {"r", "f"} and all(x[1] not in ("副詞", "助詞", "助動詞") for x in ts) or
                                all(x[2] == "数詞" or x[1] == "接尾辞" for x in ts)):  # 大きな〜, ある〜 (もう〜: phó từ)
            return True, "hậu tố / tiền tố 〜"
        return False, "mẫu 〜"
    if _GIUA.search(t):
        gon = re.sub(rf"(?<=[{_SO_CHU}])[、,，・](?=[{_SO_CHU}])", "", re.sub(r"[ 　]+", "", t))
        if gon != t and not _GIUA.search(gon) and _phan_loai(gon, jm)[0] and \
                (gon in jm or _goc(_tach(gon)) in jm or _mot_tu(_tach(gon), jm) or _KATA.match(gon)):
            # もう 一度, 二、三日, 飲み 込んで, tên + họ katakana
            return True, "từ điển (bỏ dấu cách / phẩy)"
        lap = re.split(r"[ 　、,，]+", t)
        if len(lap) > 1 and len(set(lap)) == 1 and _phan_loai(lap[0], jm)[0]:  # いらっしゃいませ いらっしゃいませ
            return True, "một từ lặp lại"
        return False, "nhiều vế / dấu câu ở giữa"
    ts = _tach(t)
    if len(ts) == 1 and ts[0][1] in ("助詞", "助動詞") or _tro_rieng(t, ts, jm):
        return False, "trợ từ / trợ động từ đứng riêng"
    if ts[0][1] in ("助詞", "助動詞") and not set(jm.get(t, "")) & _LEX:
        return False, "mảnh ngữ pháp"
    if any(x[1] == "助動詞" and x[3] in ("です", "だ") and x[5].startswith("意志推量形") for x in ts):
        return False, "đuôi phỏng đoán でしょう / だろう (câu)"
    tro, le = _tro_tu(ts), _le_phep(ts)
    if _nhan(jm.get(t), tro):
        return True, "từ điển (" + _ten(jm[t], tro) + ")"
    g = _goc(ts)
    if g and g != t and _nhan(jm.get(g), tro):
        return True, "từ điển, đã chia (" + _ten(jm[g], tro) + ")"
    if ts[-1][1] == "助動詞" and ts[-1][3] in ("です", "だ"):  # お疲れ様です
        k = len(ts) - 1
        while k > 0 and ts[k][1] == "助動詞":
            k -= 1
        than = "".join(x[0] for x in ts[:k + 1])  # お疲れ様です, ほんの気持ちです (ワンです, お金です: câu)
        co_than = set(jm.get(than, ""))
        if ("i" in co_than or {"k", "e"} <= co_than) and not _KATA.match(than) and (tro is None or le):
            return True, "từ điển (cụm / thán từ) + です"
    # thán từ (どうぞ, どうも) + câu chào: cụm / thán từ trong JMdict, hoặc お / ご + từ đơn (どうぞお元気で)
    for k in range(1, len(ts)):
        dau, sau = "".join(x[0] for x in ts[:k]), ts[k:]
        if len(dau) >= 2 and all(x[1] in ("感動詞", "副詞") for x in ts[:k]) and "i" in jm.get(dau, ""):
            chu_sau = "".join(x[0] for x in sau)
            if sau[-1][1] == "副詞" or sau[0][1] in ("助詞", "助動詞"):  # 今晩はちょっと, そうですか, どうだった: câu
                continue
            co_sau = set(jm.get(chu_sau, ""))
            if co_sau & {"e", "i"} and not co_sau & {"v", "j", "x"} or \
                    (sau[0][1] == "接頭辞" and sau[0][0] in ("お", "ご", "御") and _phan_loai(chu_sau, jm)[0]):
                return True, "câu chào ghép"
    if tro is not None:
        return False, f"có trợ từ {tro}"
    if any(x[1] in ("補助記号", "記号") for x in ts):
        return False, "có ký hiệu"
    if _HIRA.match(t) and len(ts) == 1:
        return False, "chữ hiragana không có trong từ điển"
    # phần nội dung (bỏ động từ phụ sau て, động từ / tính từ không tự lập sau động từ / thán từ)
    nd = []
    for k, x in enumerate(ts):
        if x[1] not in _NOI_DUNG:
            continue
        if x[1] == "動詞" and x[2] == "非自立可能" and k and _phu(ts[k - 1], x):
            continue
        if x[1] == "形容詞" and x[2] == "非自立可能" and k and ts[k - 1][1] in ("動詞", "形容詞", "助動詞"):
            continue
        nd.append((k, x))
    if not nd:
        return False, "không có từ nội dung"
    loai = [x[1] for _, x in nd]
    danh = {"名詞", "代名詞", "形状詞"}
    giua = any(x[1] == "助動詞" for x in ts[:nd[-1][0]])  # きれいな人, 静かにする, 好きでいる事: cụm, không phải từ ghép
    if giua:
        return False, "nhiều từ: " + "+".join(loai)
    if all(l in danh for l in loai):
        if len(loai) > 1 and "代名詞" in loai:  # ここどこ
            return False, "nhiều từ: " + "+".join(loai)
        cuoi = nd[-1][1]
        duoi = ts[nd[-1][0] + 1:]
        if any(x[1] == "助動詞" and x[3] in _HE for x in duoi):
            if any(x[2] == "数詞" for x in ts):  # 二時十分です
                return False, "danh từ + です / だ (câu)"
            k_he = next(k for k in range(nd[-1][0] + 1, len(ts)) if ts[k][1] == "助動詞")
            than = "".join(x[0] for x in ts[:k_he])  # 個人的な: 個人 + 的
            if cuoi[1] == "形状詞" or "q" in jm.get(cuoi[0], "") + jm.get(cuoi[3] or "", "") + jm.get(than, "") or \
                    any(x[2] == "形状詞的" for x in ts[nd[-1][0] + 1:k_he]):
                # 勝手な, お元気で, 静かじゃない
                return True, "na-tính từ" + (" ghép" if len(loai) > 1 else "") + " (chia)"
            if len(duoi) == 1 and duoi[0][0] in ("な", "に", "で"):  # 人差し指で: trợ từ で sau danh từ
                return False, "danh từ + で / に / な"
            return False, "danh từ + です / だ (câu)"  # 学生です, 僕じゃない
        if len(loai) == 1:
            return True, "na-tính từ" if loai[0] == "形状詞" else "danh từ"
        return True, "danh từ ghép"
    if loai[-1] == "動詞" and nd[-1][1][3] == "為る" and len(loai) > 1:
        truoc = [x for _, x in nd[:-1]]  # một danh từ ghép (勉強, 西洋化) hoặc một phó từ (がっかり, 仲よく)
        if all(x[1] == "名詞" and x[2] != "数詞" for x in truoc) or \
                (len(truoc) == 1 and truoc[0][1] == "副詞" and truoc[0][0] not in _CHI_THI):
            return True, "danh từ + する"
        return False, "nhiều từ: " + "+".join(loai)
    if loai == ["副詞"] and any(x[1] == "助動詞" and x[3] in _HE for x in ts):  # そうじゃありません
        return False, "phó từ + です / だ (câu)"
    if all(l == "動詞" for l in loai):
        ks = [k for k, _ in nd]  # động từ ghép: các động từ trước ở thể liên dụng, liền nhau
        if all(ts[k][5].startswith("連用形") and ks[i + 1] == k + 1 for i, k in enumerate(ks[:-1])):
            return True, "động từ" + (" ghép" if len(ks) > 1 else "")
        return False, "nhiều động từ"
    if len(loai) == 1:
        return True, {"形容詞": "tính từ", "副詞": "phó từ", "感動詞": "thán từ", "接続詞": "liên từ",
                      "連体詞": "liên thể từ"}.get(loai[0], loai[0])
    if loai[0] == "動詞" and len(loai) == 2 and loai[1] == "名詞" and ts[nd[0][0]][5].startswith("連用形") and \
            nd[1][0] == nd[0][0] + 1:
        return True, "danh từ ghép (động từ + danh từ)"
    return False, "nhiều từ: " + "+".join(loai)
