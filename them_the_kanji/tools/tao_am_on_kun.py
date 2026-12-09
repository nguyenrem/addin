"""Build ../am_on_kun.tsv (On / Kun readings and radical of every kanji) and ../bo_thu.tsv (the 214 Kangxi radicals)
from KANJIDIC2.

KANJIDIC2: https://www.edrdg.org/kanjidic/kanjidic2.xml.gz, (c) Electronic Dictionary Research and Development Group,
CC BY-SA 4.0 (https://www.edrdg.org/edrdg/licence.html). Kept: <reading r_type="ja_on"> and r_type="ja_kun" in
KANJIDIC2 order, joined with "、" (the format the JP-KJ / VN-KJ card templates parse); <rad_value rad_type="classical">
(Kangxi radical number); for each radical, its first <reading r_type="vietnam"> (Han-Viet name).
Radical character: NFKC of the Kangxi Radicals block (U+2F00 + n - 1), e.g. 85 -> 水.

Run: python -I tools/tao_am_on_kun.py path/to/kanjidic2.xml.gz
"""

import gzip
import os
import sys
import unicodedata
import xml.etree.ElementTree as ET

GOC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DICH = os.path.join(GOC, "am_on_kun.tsv")
DICH_BO = os.path.join(GOC, "bo_thu.tsv")
# radicals whose KANJIDIC2 entry has no Vietnamese reading: take it from the Japanese form
_DANG_KHAC = {"戶": "戸", "靑": "青", "黃": "黄", "黑": "黒"}


def doc(nguon):
    """-> (date of creation, [(kanji, On, Kun, radical number or "")], {kanji: [Vietnamese readings]})."""
    ngay, ra, viet = "", [], {}
    with gzip.open(nguon) as f:
        for _, el in ET.iterparse(f):
            if el.tag == "date_of_creation":
                ngay = el.text or ""
            if el.tag != "character":
                continue
            k = el.findtext("literal")
            on, kun, vn = [], [], []
            for r in el.iter("reading"):
                ds = {"ja_on": on, "ja_kun": kun, "vietnam": vn}.get(r.get("r_type"))
                chu = (r.text or "").strip()
                if ds is not None and chu and chu not in ds:
                    ds.append(chu)
            bo = next((r.text for r in el.iter("rad_value") if r.get("rad_type") == "classical"), "") or ""
            if vn:
                viet[k] = vn
            if on or kun or bo:
                ra.append((k, "、".join(on), "、".join(kun), bo.strip()))
            el.clear()
    ra.sort(key=lambda x: ord(x[0]))
    return ngay, ra, viet


def bo_thu(viet):
    """[(number, radical character, Han-Viet name)] for the 214 Kangxi radicals."""
    ra = []
    for so in range(1, 215):
        chu = unicodedata.normalize("NFKC", chr(0x2F00 + so - 1))
        ten = (viet.get(chu) or viet.get(_DANG_KHAC.get(chu, ""), [""]))[0]
        ra.append((so, chu, unicodedata.normalize("NFC", ten)))  # KANJIDIC2 writes some names decomposed (NFD)
    return ra


def main(nguon):
    ngay, ra, viet = doc(nguon)
    nguon_ghi = f"from KANJIDIC2 ({ngay}), (c) EDRDG, CC BY-SA 4.0: https://www.edrdg.org/edrdg/licence.html\n"
    with open(DICH, "w", encoding="utf-8", newline="\n") as f:
        f.write("# On / Kun readings and radical " + nguon_ghi)
        f.write("# Changes: only ja_on / ja_kun (joined with 、) and the classical radical number kept. "
                "Columns: kanji, On, Kun, radical\n")
        for k, on, kun, bo in ra:
            f.write(f"{k}\t{on}\t{kun}\t{bo}\n")
    bo = bo_thu(viet)
    with open(DICH_BO, "w", encoding="utf-8", newline="\n") as f:
        f.write("# The 214 Kangxi radicals; Han-Viet name " + nguon_ghi)
        f.write("# Changes: first r_type=\"vietnam\" reading of the radical character. Columns: number, radical, name\n")
        for so, chu, ten in bo:
            f.write(f"{so}\t{chu}\t{ten}\n")
    print(f"{len(ra)} kanji -> {DICH}; {sum(1 for x in bo if x[2])}/214 radical names -> {DICH_BO}")


if __name__ == "__main__":
    main(sys.argv[1])
