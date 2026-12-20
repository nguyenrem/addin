"""Build ../so_net.tsv (stroke count of every kanji) from KANJIDIC2.

KANJIDIC2: https://www.edrdg.org/kanjidic/kanjidic2.xml.gz, (c) Electronic Dictionary Research and Development Group,
CC BY-SA 4.0 (https://www.edrdg.org/edrdg/licence.html). Only the first <stroke_count> of each kanji is kept (the
others are common miscounts); kanji grouped by stroke count, one line per count: "count<TAB>kanji...".
Used to order JP_KJ filtered decks: most strokes first (so_net.py).

Run: python -I tools/tao_so_net.py path/to/kanjidic2.xml.gz
"""

import gzip
import os
import sys
import xml.etree.ElementTree as ET

DICH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tuong_ung", "so_net.tsv")


def doc(nguon):
    """-> (date of creation, {stroke count: [kanji]})."""
    ngay, ra = "", {}
    with gzip.open(nguon) as f:
        for _, el in ET.iterparse(f):
            if el.tag == "date_of_creation":
                ngay = el.text or ""
            if el.tag != "character":
                continue
            so = el.findtext("misc/stroke_count")
            if so and so.strip().isdigit():
                ra.setdefault(int(so), []).append(el.findtext("literal"))
            el.clear()
    return ngay, ra


def main(nguon):
    ngay, ra = doc(nguon)
    with open(DICH, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"# Stroke counts from KANJIDIC2 ({ngay}), (c) EDRDG, CC BY-SA 4.0: "
                "https://www.edrdg.org/edrdg/licence.html\n")
        f.write("# Changes: only the first stroke_count kept, kanji grouped by it. Columns: stroke count, kanji\n")
        for so in sorted(ra):
            f.write(f"{so}\t{''.join(sorted(ra[so], key=ord))}\n")
    print(f"{sum(map(len, ra.values()))} kanji, {len(ra)} counts -> {DICH}")


if __name__ == "__main__":
    main(sys.argv[1])
