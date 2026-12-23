"""Tách câu sang kiểu note câu (không dùng Qt): note câu (tag tag_cau_don / tag_cau_dai, cả tag con) của các kiểu note
từ (kieu_note, trừ kieu_note_cau) chuyển sang kiểu note câu (kieu_note_cau đầu tiên, mặc định Japanese_Sentence). Chưa có kiểu
đó thì tạo: bản sao của kiểu note từ đầu tiên (cùng trường, cùng loại thẻ, cùng mẫu thẻ).
Đổi kiểu note của Anki: thẻ giữ lịch ôn, trường / loại thẻ ghép theo tên; đổi cấu trúc bộ sưu tập nên lần đồng bộ sau
phải đồng bộ một chiều. Config Admin_GenZ: chỗ nào ghi kiểu note từ thì thêm kiểu note câu (sua_config)."""

import re
from dataclasses import dataclass, field

from anki.utils import ids2str

TEN_UNDO = "Tách câu"
_DON = {("tuong_ung", "kieu_note_tu"), ("phan_loai", "kieu_note")}  # khoá ghi một tên: thành danh sách để thêm kiểu


def _thoat(s):
    return re.sub(r'([\\"*_])', r"\\\1", s)


@dataclass
class KeHoach:
    dich: str  # tên kiểu note câu
    mau: str | None  # chưa có kiểu note câu: tạo bằng cách chép kiểu này; None: đã có
    theo_kieu: list = field(default_factory=list)  # [(mid, tên kiểu, [nid])] note câu cần chuyển, theo kiểu note từ
    so_the: int = 0

    @property
    def so_note(self):
        return sum(len(n) for _, _, n in self.theo_kieu)

    def co_viec(self):
        return bool(self.mau or self.theo_kieu)


def nguon(ch):
    """Tên các kiểu note từ có thể chứa câu: kieu_note trừ kieu_note_cau."""
    return [t for t in ch.cac_kieu if t not in ch.kieu_cau]


def ke_hoach(col, ch):
    """Kế hoạch (chỉ đọc); None nếu không có kiểu note từ nào."""
    cac = [m for t in nguon(ch) if (m := col.models.by_name(t))]
    if not cac:
        return None
    dich = ch.kieu_cau[0]
    kh = KeHoach(dich, None if col.models.by_name(dich) else cac[0]["name"])
    tag = " OR ".join(f'"tag:{_thoat(t)}"' for t in dict.fromkeys((ch.cau_don, ch.cau_dai)))  # tag:X gồm cả X::…
    for m in cac:
        nids = list(col.find_notes(f'"note:{_thoat(m["name"])}" ({tag})'))
        if nids:
            kh.theo_kieu.append((m["id"], m["name"], nids))
    tat = [n for _, _, ns in kh.theo_kieu for n in ns]
    kh.so_the = col.db.scalar(f"select count() from cards where nid in {ids2str(tat)}") if tat else 0
    return kh


def ap_dung(col, kh):
    """Tạo kiểu note câu (nếu cần) rồi chuyển note: một bước undo. Trả OpChanges."""
    pos = col.add_custom_undo_entry(TEN_UNDO)
    if kh.mau:
        m = col.models.copy(col.models.by_name(kh.mau), add=False)
        m["name"] = kh.dich
        col.models.add_dict(m)
    mid = col.models.by_name(kh.dich)["id"]
    for cu, _, nids in kh.theo_kieu:
        req = col.models.change_notetype_info(old_notetype_id=cu, new_notetype_id=mid).input
        req.note_ids.extend(nids)
        col.models.change_notetype_of_notes(req)
    return col.merge_undo_entries(pos)


def sua_config(conf, cac_nguon, dich):
    """Config Admin_GenZ ({phần: {khoá: giá trị}}) có thêm kiểu `dich` cạnh các kiểu `cac_nguon`: danh sách có tên kiểu
    nguồn thì thêm `dich` ngay sau, có "nguồn::loại thẻ" thì thêm "dich::loại thẻ" (mọi phần, mọi độ sâu); khoá trong
    _DON ghi một tên nguồn thì thành [nguồn, dich]. Trả (config mới, [chỗ đổi: "phần.khoá: + giá trị"])."""
    cac_nguon = set(cac_nguon)
    doi = []

    def tuong_ung(x):
        if not isinstance(x, str):
            return None
        if x in cac_nguon:
            return dich
        k, sep, l = x.partition("::")
        return f"{dich}::{l}" if sep and k in cac_nguon else None

    def di(v, duong):
        if isinstance(v, dict):
            return {k: di(x, f"{duong}.{k}" if duong else str(k)) for k, x in v.items()}
        if isinstance(v, list):
            ra = []
            for i, x in enumerate(v):
                ra.append(di(x, f"{duong}[{i}]"))
                y = tuong_ung(x)
                if y and y not in v and y not in ra:
                    ra.append(y)
                    doi.append(f"{duong}: + {y}")
            return ra
        return v

    moi = {}
    for phan, c in conf.items():
        if isinstance(c, dict):
            c = {k: [v.strip()] if (phan, k) in _DON and isinstance(v, str) and v.strip() in cac_nguon else v
                 for k, v in c.items()}
        moi[phan] = di(c, str(phan))
    return moi, doi
