"""Build ../am_on_kun.tsv (On / Kun readings of every kanji) from KANJIDIC2.

KANJIDIC2: https://www.edrdg.org/kanjidic/kanjidic2.xml.gz, (c) Electronic Dictionary Research and Development Group,
CC BY-SA 4.0 (https://www.edrdg.org/edrdg/licence.html). Only <reading r_type="ja_on"> and r_type="ja_kun" are kept,
in KANJIDIC2 order, joined with "、" (used to propose the kanji-card Expression).

Run: python -I tools/tao_am_on_kun.py path/to/kanjidic2.xml.gz
"""

import gzip
import os
import sys
import xml.etree.ElementTree as ET

DICH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "kanji", "am_on_kun.tsv")


def doc(nguon):
    """-> (date of creation, [(kanji, On, Kun)]) for every kanji that has an On or Kun reading."""
    ngay, ra = "", []
    with gzip.open(nguon) as f:
        for _, el in ET.iterparse(f):
            if el.tag == "date_of_creation":
                ngay = el.text or ""
            if el.tag != "character":
                continue
            on, kun = [], []
            for r in el.iter("reading"):
                ds = {"ja_on": on, "ja_kun": kun}.get(r.get("r_type"))
                chu = (r.text or "").strip()
                if ds is not None and chu and chu not in ds:
                    ds.append(chu)
            if on or kun:
                ra.append((el.findtext("literal"), "、".join(on), "、".join(kun)))
            el.clear()
    ra.sort(key=lambda x: ord(x[0]))
    return ngay, ra


def main(nguon):
    ngay, ra = doc(nguon)
    with open(DICH, "w", encoding="utf-8", newline="\n") as f:
        f.write(f"# On / Kun readings from KANJIDIC2 ({ngay}), (c) EDRDG, CC BY-SA 4.0: "
                "https://www.edrdg.org/edrdg/licence.html\n")
        f.write("# Changes: only ja_on / ja_kun kept, joined with 、. Columns: kanji, On, Kun\n")
        for k, on, kun in ra:
            f.write(f"{k}\t{on}\t{kun}\n")
    print(f"{len(ra)} kanji -> {DICH}")


if __name__ == "__main__":
    main(sys.argv[1])
