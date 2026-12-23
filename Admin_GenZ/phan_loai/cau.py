"""Câu (note không phải từ đơn): câu đơn (単文) hay câu dài (長文)."""

import re

from .tu_don import _TAGGER, chuan, phan_loai

_KET = "。．.!！?？\n"
_MO, _DONG = "「『(（【", "」』)）】"
_PHU = {"居る", "有る", "置く", "仕舞う", "見る", "来る", "行く", "呉れる", "貰う", "上げる", "頂く", "下さる", "欲しい",
        "遣る", "差し上げる", "見せる", "御座る", "いらっしゃる", "参る"}  # động từ phụ sau て: không phải vế mới
_MAU = {"良い", "構う", "結構", "行ける", "成る", "駄目", "どう", "宜しい"}  # てもいい, なければならない, たらいい: mẫu, không nối vế
_KEP = {"に": {"つく", "付く", "就く", "依る", "因る", "由る", "取る", "対する", "関する", "於く", "渡る", "亘る", "向ける",
              "比べる", "応じる", "伴う", "従う", "際する", "沿う", "基づく", "加える", "代わる", "先立つ", "当たる", "掛ける",
              "限る"},
        "と": {"為る"}, "を": {"通じる", "通す", "除く", "巡る", "以る"}}  # trợ từ kép: について, として, を通して
_NOI = {"て", "ば", "が", "けれど", "けど", "けれども", "ので", "から", "のに", "し", "ても", "ながら", "たり", "と"}


def cac_cau(t):
    """Tách câu theo 。！？ xuống dòng (không tách trong ngoặc); bỏ câu không có chữ."""
    cau, hien, sau = [], [], 0
    for ch in t:
        if ch in _MO:
            sau += 1
        elif ch in _DONG:
            sau = max(0, sau - 1)
        if ch in _KET and not sau:
            cau.append("".join(hien)); hien = []
        else:
            hien.append(ch)
    cau.append("".join(hien))
    return [c.strip() for c in cau if re.search(r"[0-9A-Za-z぀-ヿ㐀-鿿]", c)]


def tok(s):
    return [(w.surface, w.feature.pos1, w.feature.pos2, w.feature.lemma or w.surface, w.feature.cForm or "")
            for w in _TAGGER(s)]


def vi_ngu(x):
    return x[1] in ("動詞", "形容詞", "形状詞") or x[1] == "助動詞" and x[3] in ("だ", "です")


def noi_ve(ts):
    """Các chỗ nối hai vế trong một câu: (chỉ số, chữ nối)."""
    ra = []
    for k, x in enumerate(ts):
        sau = [y for y in ts[k + 1:] if y[1] not in ("補助記号", "空白")]
        if not sau or not any(vi_ngu(y) or y[1] in ("名詞", "代名詞") for y in sau):
            continue  # cuối câu (待って。 忙しいから。 行きたいんですけど。): không phải nối vế
        truoc = [y for y in ts[:k] if y[1] not in ("補助記号", "空白")]
        if all(y[1] == "助動詞" or y[2] == "準体助詞" for y in truoc):
            continue  # liên từ đầu câu: だから, ですから, なので
        sau = [y for y in sau if y[1] != "接頭辞"]  # お-くれ
        nd = next((y for y in sau if y[1] not in ("助詞",)), sau[0])  # từ nội dung kế tiếp (bỏ も, は: てもいい)
        if nd[3] in _MAU or x[3] == "て" and sau[0][0] == "は" and nd[3] in ("行く", "駄目", "成る"):
            continue  # てもいい, てはいけない, てはだめ
        if x[1] == "助詞" and x[2] == "接続助詞" and x[3] in _NOI:
            if x[3] == "て" and sau[0][1] in ("動詞", "形容詞") and sau[0][3] in _PHU:
                continue  # て-いる, て-ください, てほしい
            if x[3] == "て" and k >= 2 and ts[k - 2][1] == "助詞" and ts[k - 1][3] in _KEP.get(ts[k - 2][0], ()):
                continue  # について, として
            if x[3] == "て" and k >= 2 and ts[k - 1][3] == "為る" and ts[k - 2][1] == "副詞":
                continue  # どうして, こうして
            if x[3] == "と" and not (k and ts[k - 1][1] in ("動詞", "形容詞", "助動詞")):
                continue
            ra.append((k, x[0]))
        elif x[1] == "助動詞" and x[4].startswith("仮定形") and x[3] in ("た", "だ"):  # たら, なら
            ra.append((k, x[0]))
        elif x[1] == "助動詞" and x[3] == "だ" and x[0] == "で" and ts[k + 1:k + 2] and ts[k + 1][0] in "、,":
            ra.append((k, x[0]))  # 嘘が嫌いで、本当のこと…
        elif x[1] in ("動詞", "形容詞") and x[4].startswith("連用形") and ts[k + 1:k + 2] and ts[k + 1][0] in "、,":
            ra.append((k, x[0] + "、"))  # 連用中止: 朝起き、顔を洗う
    return ra


def co_vi_ngu(ts):
    return any(vi_ngu(y) for y in ts)


def vi_phay(ts, jm):
    """Vế trước dấu phẩy có vị ngữ, vế sau cũng có (疲れていないかどうか、チェックしてみましょう): chữ vế trước; vế trước
    chỉ là một từ / câu chào (すみません、わかりました、) thì không tính."""
    for k, x in enumerate(ts):
        if x[0] in "、,，" and co_vi_ngu(ts[:k]) and co_vi_ngu(ts[k + 1:]):
            dau = "".join(y[0] for y in ts[:k])
            if not phan_loai(dau, jm)[0]:
                return dau
    return None


def do_dai(t):
    return len(re.sub(r"[\W_]", "", t))


def cau_dai(s, jm, dai=25):
    """(câu dài?, lý do). Câu dài: từ hai câu có vị ngữ (。！？ xuống dòng), câu có hai vế (nối bằng て, から, たら…, hoặc
    vế có vị ngữ + 、), hoặc có vị ngữ và dài từ `dai` chữ (không tính dấu câu, dấu cách)."""
    t = chuan(s)
    cs = cac_cau(t)
    ts_cs = [tok(c) for c in cs]
    n = sum(co_vi_ngu(ts) for ts in ts_cs)
    if n >= 2:
        return True, f"{n} câu"
    for ts in ts_cs:
        v = noi_ve(ts)
        if v:
            return True, "nối vế: " + v[0][1]
        if vi_phay(ts, jm):
            return True, "vế + 、"
    if dai and do_dai(t) >= dai and n:  # chuỗi không vị ngữ (ngày giờ viết kana) không tính
        return True, f"dài ≥{dai}"
    return False, "một vế"
