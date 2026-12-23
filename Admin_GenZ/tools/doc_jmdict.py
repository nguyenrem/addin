"""Bảng JMdict cho phần phan_loai (phan_loai/thu_vien/jmdict.tsv). Đọc JMdict_e.gz (argv[1]) -> TSV (argv[2]): dạng chữ \t các cờ từ loại (gộp mọi mục có dạng đó):
e cụm (expressions), n danh từ / đại từ / số / trợ số từ / tiền tố / hậu tố / na-tính từ, a phó từ, r liên thể từ,
q na-tính từ (kèm n), s hậu tố / trợ số từ, f tiền tố, k kính ngữ / lịch sự, d tục ngữ / thành ngữ bốn chữ, c liên từ, i thán từ, v động từ, j tính từ, x trợ động từ / hệ từ, p trợ từ."""
import gzip
import sys
import xml.etree.ElementTree as ET

CO = (("expressions", "e"), ("interjection", "i"), ("conjunction", "c"), ("adverb", "a"), ("pre-noun adjectival", "r"),
      ("verb", "v"), ("adjective (keiyoushi)", "j"),
      ("adjectival nouns", "nq"), ("noun", "n"), ("pronoun", "n"), ("numeric", "n"), ("counter", "n"), ("suffix", "n"),
      ("prefix", "n"))
DAU = (("particle", "p"), ("auxiliary", "x"), ("copula", "x"), ("suffix", "s"), ("counter", "s"), ("prefix", "f"),
       ("noun, used as a suffix", "s"), ("noun, used as a prefix", "f"))
MISC = (("honorific", "k"), ("humble", "k"), ("polite", "k"), ("proverb", "d"), ("yojijukugo", "d"))
nguon, dich = sys.argv[1], sys.argv[2]
dang = {}
with gzip.open(nguon, "rb") as f:
    for _, el in ET.iterparse(f, events=("end",)):
        if el.tag != "entry":
            continue
        co = set()
        for p in el.iter("pos"):
            t = (p.text or "").lower()
            co.update(c for k, c in CO if k in t)
            co.update(c for k, c in DAU if t.startswith(k))  # "adverb taking the 'to' particle" không phải trợ từ
        for m in el.iter("misc"):
            t = (m.text or "").lower()
            co.update(c for k, c in MISC if k in t)
        for t in list(el.iter("keb")) + list(el.iter("reb")):
            dang.setdefault(t.text, set()).update(co)
        el.clear()
with open(dich, "w", encoding="utf-8") as g:
    for k, v in dang.items():
        g.write(f"{k}\t{''.join(sorted(v))}\n")
print(len(dang))
