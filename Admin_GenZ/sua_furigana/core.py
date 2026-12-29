"""Thêm dấu cách còn thiếu trước cụm furigana `chữ[cách đọc]` (phần lõi, không giao diện): sua(chữ), ghi(col, …).

Thiếu dấu cách thì thẻ hiện sai, tuỳ trường:
- Expression (khung chữ của mẫu thẻ, bộ lọc furigana của Anki): gốc của [ ] = mọi chữ kể từ dấu cách gần nhất.
  `あんなに練習[れんしゅう]` đặt chữ nhỏ lên cả "あんなに練習", `六[ろく]時[じ]` hiện lặp cả "六[ろく]". Thêm mọi dấu cách còn
  thiếu, ngay trước gốc thật: `あんなに 練習[れんしゅう]`, `六[ろく] 時[じ]`;
- trường khác (Note_, Explain…): mẫu thẻ tự tách gốc bằng cách so kana (fuMot), chỉ sai khi kana đứng trước tình cờ khớp:
  `に人気[にんき]` hiện 人気 đọc んき. Chỉ thêm ở những chỗ sai đó (chi_sai), chỗ hiện đúng để nguyên.

Gốc thật = đoạn dài nhất liền trước [ ] mà cách đọc phủ hết (_dau_goc), nên không cắt nhầm cụm vốn đúng:
1. theo từ điển: âm từng chữ của KANJIDIC2 (kanji/theo_tu.py), hoặc cách đọc của cả từ trong từ điển pykakasi (今日[きょう],
   和泉[いずみ]; 流行[はや]り: kèm kana ngay sau ]). Số đọc như số kanji: 3ヶ月[さんかげつ], 12時[じゅうにじ] để liền,
   30分[ぷん] -> 30 分[ぷん]. Kana phải khớp cách đọc: 母の日[ははのひ], お茶[おちゃ] để liền, お茶[ちゃ] -> お 茶[ちゃ];
2. từ điển không có: chỉ so kana, như fuMot của mẫu thẻ (お母さん[おかあさん] để liền).
Không chắc thì để yên. Chạy lại lần nữa không thêm gì."""

import functools
import re
from typing import NamedTuple

from anki.collection import OpChanges
from anki.utils import ids2str

from ..chung.truong import vi_tri
from ..kanji import furigana, theo_tu

TEN_HOAN_TAC = "Sửa furigana (thêm dấu cách)"

_HAN = "\u3005-\u3007\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\U00020000-\U0003134f"
_KANA = "\u3041-\u3096\u309d\u309e\u30a1-\u30fa\u30fc-\u30fe"
_KE = "ヶヵ"  # 3ヶ月: đọc か / が / こ, không phải kana của gốc
_BIEN = r"\s<>\[\]&;"  # chữ chặn gốc: khoảng trắng, thẻ HTML, ngoặc, &nbsp; …

_RE_HAN = re.compile(f"[{_HAN}]")
_RE_DOC = re.compile(f"[{_KANA}・／/、,，｜\\s]*[{_KANA}][{_KANA}・／/、,，｜\\s]*")
_RE_NGAN_DOC = re.compile("[・／/、,，｜]")  # nhiều cách đọc: 描[えが／か], 着[つ・ちゃく｜き]
_RE_CUM = re.compile(f"(?<![^{_BIEN}])([^{_BIEN}]+)\\[([^\\[\\]<>&]+)\\]")
_RE_NGAN_MAU = re.compile("[／/・、,，;；]")  # như fuMot
_RE_GOC_MAU = re.compile(f"[{_HAN}{_KE}{_KANA}]*$")  # như FU_NUT của mẫu thẻ
_RE_NBSP = re.compile(f"(?:&nbsp;|\u00a0)(?=[{_HAN}0-9０-９]+\\[[{_KANA}]+\\])")  # nbsp không ngăn được gốc
_RE_SO = re.compile("[0-9０-９]+(?:[,，][0-9０-９]{3})*")
_RE_NOI = re.compile("[・〜～]")  # nằm giữa gốc mà không đọc: 日・米[にちべい], 2〜3日[にさんにち]
_RE_DOAN = re.compile(f"(?P<H>[{_HAN}{_KE}0-9０-９A-Za-zＡ-Ｚａ-ｚ]+)|(?P<K>[{_KANA}]+)|(?P<D>.)", re.S)
_RE_DAU = re.compile(f"(?<![0-9０-９,，.])[0-9０-９]|[{_HAN}{_KE}{_KANA}]")  # chỗ gốc có thể bắt đầu (không cắt giữa số)
_RE_DAU_KANA = re.compile(f"[{_KANA}]+")
_KINH = "おごみ御"  # tiền tố một kana có thể nằm trong gốc: お腹[おなか]


def _so_kanji(m):
    """Số Ả Rập -> số kanji, tới 8 chữ số: 1,000 -> 千, 20000 -> 二万."""
    so = re.sub("[,，]", "", m.group())
    if len(so) > 8:
        return m.group()
    van, le = divmod(int(so), 10000)
    if not van:
        return theo_tu.so_kanji(so[-4:])
    return ("一" if van == 1 else theo_tu.so_kanji(str(van))) + "万" + (theo_tu.so_kanji(str(le)) if le else "")


def _phu_het(goc, doc, sau):
    """Từ điển: `doc` (hiragana) là cách đọc của cả `goc`? sau: kana ngay sau ] (流行[はや]り)."""
    if not _RE_HAN.search(goc) and not _RE_SO.search(goc):
        return False
    g = _RE_NOI.sub("", _RE_SO.sub(_so_kanji, goc))
    if g[0] in _KE:  # の3 ヶ月分[かげつぶん]
        return len(g) > 1 and doc[0] in "かがこ" and _phu_het(g[1:], doc[1:] or " ", "")
    if theo_tu._tach(g, doc) is not None:
        return True
    return any(doc + sau[:n] in furigana.cach_doc(g + sau[:n]) for n in range(len(sau) + 1))


def _khop_kana(chu, doc):
    """Các chỗ mà từ đó tới hết `chu` khớp `doc` khi chỉ so kana (cụm kanji khớp chữ nào cũng được), sớm trước, tính
    sau dấu câu cuối cùng: (vị trí, đoạn kana đứng đầu, [(cụm kanji, phần cách đọc)])."""
    doan = [(m.lastgroup, m.start(), m.group()) for m in _RE_DOAN.finditer(chu)]
    doan = doan[max((i + 1 for i, d in enumerate(doan) if d[0] == "D"), default=0):]
    for i, (loai, vt, s) in enumerate(doan):
        for j in range(len(s) if loai == "K" else 1):
            phan = [(loai, s[j:])] + [(x[0], x[2]) for x in doan[i + 1:]]
            m = re.fullmatch("".join("(.+?)" if t == "H" else re.escape(theo_tu.hira(x)) for t, x in phan), doc)
            if m:
                yield vt + j, s[j:] if loai == "K" else "", list(zip([x for t, x in phan if t == "H"], m.groups()))


def _so_kana(chu, doc):
    """Không có trong từ điển: vị trí gốc sớm nhất mà kana của gốc khớp cách đọc; None: không khớp. Một kana lẻ (は,
    と…) khớp chữ đầu cách đọc thường là tình cờ: chỉ nhận お / ご / み."""
    for vt, kana, cum in _khop_kana(chu, doc):
        if (len(kana) != 1 or kana in _KINH or not cum) and all(len(r) >= len(_RE_HAN.findall(x)) for x, r in cum):
            return vt
    return None


def _mau_the_sai(chu, vt, doc):
    """Ở trường mẫu thẻ tự tách gốc (furiNut + fuMot): gốc = kanji, kana liền trước [ ], bắt đầu ở chỗ đầu tiên khớp
    kana (nhiều cách đọc, không khớp: từ đầu). Chỗ đó khác gốc thật `vt` thì đang hiện sai."""
    dau = _RE_GOC_MAU.search(chu).start()
    if vt <= dau:
        return False  # trước gốc thật là dấu câu, chữ Latin, số: mẫu thẻ dừng đúng ở đó
    goc, d = chu[dau:], theo_tu.hira(doc)
    dau_mau = 0 if _RE_NGAN_MAU.search(doc) else next((v for v, _, cum in _khop_kana(goc, d) if cum), 0)
    return dau_mau != vt - dau


def _theo_tu_dien(chu, cac, sau):
    """Vị trí sớm nhất mà từ điển cho cách đọc phủ hết phần còn lại của `chu`; None: không có.
    - Kana đứng đầu mà phần sau nó cũng phủ hết thì kana đó nằm ngoài: に は入[はい]れる là は + い tình cờ khớp, đúng là
      には 入[はい]れる.
    - Chữ kanji ngay trước tự nó cũng đọc như vậy thì cùng một từ: 躊躇[ためら]う, 彷徨[さまよ]う (chữ nào cũng ためら.う)."""
    def duoc(phan, kem=sau):
        return any(_phu_het(phan, d, kem) for d in cac)

    for m in _RE_DAU.finditer(chu):
        i = m.start()
        if duoc(chu[i:]):
            kana = _RE_DAU_KANA.match(chu, i)
            if kana and kana.end() < len(chu) and duoc(chu[kana.end():]):
                return kana.end()
            while i and _RE_HAN.match(chu[i - 1]) and duoc(chu[i - 1], ""):
                i -= 1
            return i
    return None


@functools.lru_cache(maxsize=50000)
def _dau_goc(chu, doc, sau=""):
    """Vị trí trong `chu` (chữ liền trước [ ], không có khoảng trắng) mà gốc thật bắt đầu; None: không chắc."""
    cac = [theo_tu.hira(x) for x in _RE_NGAN_DOC.split(re.sub(r"\s", "", doc)) if x]
    vt = _theo_tu_dien(chu, cac, sau)
    if vt is None:
        vt = next((v for v in (_so_kana(chu, d) for d in cac) if v is not None), None)
    return vt


def sua(chu, chi_sai=False):
    """(chữ đã thêm dấu cách trước các cụm furigana, số chỗ thêm). chi_sai: chỉ thêm ở chỗ mẫu thẻ tự tách sai gốc."""
    if "[" not in chu:
        return chu, 0
    chu, so = (chu, 0) if chi_sai else _RE_NBSP.subn(" ", chu)
    ra, cuoi = [], 0
    for m in _RE_CUM.finditer(chu):
        goc, doc = m.groups()
        if not _RE_DOC.fullmatch(doc):
            continue  # [sound:…], pinyin, ghi chú trong ngoặc
        vt = _dau_goc(goc, doc, re.match(f"[{_KANA}]{{0,3}}", chu[m.end():]).group())
        if vt is None or (vt == 0 and chu[max(0, m.start() - 1):m.start()] in ("", " ", "\n", "\r", "\t", ">", "[")):
            continue
        if chi_sai and not _mau_the_sai(goc, vt, doc):
            continue
        ra += [chu[cuoi:m.start() + vt], " "]
        cuoi, so = m.start() + vt, so + 1
    return "".join(ra) + chu[cuoi:], so


class KetQua(NamedTuple):
    changes: OpChanges
    so_note: int  # note đã sửa
    so_cho: int  # dấu cách đã thêm


def ghi(col, nids, cac_truong):
    """Sửa các note `nids` trong một bước hoàn tác: trường trong `cac_truong` (tên) thêm mọi dấu cách còn thiếu, trường
    khác chỉ chỗ đang hiện sai (sua). Không có gì để sửa thì không ghi gì. Trả KetQua."""
    vt = {}  # id kiểu note -> {vị trí các trường trong cac_truong}
    notes, so_cho = [], 0
    for nid, mid, flds in col.db.all(f"select id, mid, flds from notes where id in {ids2str(nids)}"):
        if mid not in vt:
            kieu = col.models.get(mid)
            vt[mid] = {vi_tri(kieu, t) for t in cac_truong}
        moi = [(i, *sua(chu, chi_sai=i not in vt[mid])) for i, chu in enumerate(flds.split("\x1f"))]
        if any(so for _, _, so in moi):
            note = col.get_note(nid)
            for i, chu, so in moi:
                note.fields[i] = chu
                so_cho += so
            notes.append(note)
    if not notes:
        return KetQua(OpChanges(), 0, 0)
    pos = col.add_custom_undo_entry(TEN_HOAN_TAC)
    col.update_notes(notes)
    return KetQua(col.merge_undo_entries(pos), len(notes), so_cho)
