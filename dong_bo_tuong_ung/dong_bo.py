"""Phần xử lý chính (không giao diện): giữ nội dung các note tương ứng giống nhau.

Nhóm: các note tương ứng của một dòng config "nhom", mỗi tag một note, vd JP_VN + VN_JP + JP_LS, JP_KJ + VN_KJ.
Ghép nhóm như add-on Tìm tương ứng: hai note ghép được khi chung ít nhất một trường ghép (media so theo tên file,
chữ so sau khi bỏ HTML) và không trường ghép nào cả hai cùng có dữ liệu mà lại khác nhau. Nhóm đã ghép thì nhớ
theo id note, nên sửa cả trường ghép (vd Audio_JP) vẫn lan đúng.

Ảnh chụp (TrangThai.anh): mỗi note nhớ tag loại, kiểu note, mod, mã băm từng trường và mã băm tag lúc đồng bộ gần
nhất. Lần quét sau, trường nào của note khác ảnh chụp là trường vừa sửa: chép sang các note cùng nhóm. Nhiều note
cùng sửa một trường thành nội dung khác nhau: lấy note sửa sau cùng (cùng giờ: tag đứng trước trong config).
Trường lệch từ trước (không note nào đổi so với ảnh chụp) để nguyên: sửa ở hộp thoại (tim_lech / sua_lech).
"""

import html
import re
import time
import unicodedata
import zlib
from typing import NamedTuple

from anki.collection import OpChanges
from anki.utils import ids2str

_RE_MEDIA = re.compile(r"\[sound:([^\]]+)\]|\bsrc\s*=\s*[\"']?([^\"'\s>]+)", re.IGNORECASE)
_RE_THE_HTML = re.compile(r"<[^>]*>")
_RE_KHOANG_TRANG = re.compile(r"\s+")
TEN_TAG = "Tags"  # tên "trường" tag trong kết quả tim_lech / lựa chọn sua_lech
TEN_HOAN_TAC = "Đồng bộ thẻ tương ứng"
TEN_SUA_LECH = "Sửa lệch thẻ tương ứng"


def _gon(chu):
    chu = unicodedata.normalize("NFC", html.unescape(chu))
    return _RE_KHOANG_TRANG.sub(" ", chu).strip()


def lay_khoa(noi_dung):
    """Khoá so sánh của một trường ghép: tên file media nếu có, không thì phần chữ (giống add-on Tìm tương ứng)."""
    media = {_gon(a or b) for a, b in _RE_MEDIA.findall(noi_dung)}
    media.discard("")
    if media:
        return "|".join(sorted(media))
    return _gon(_RE_THE_HTML.sub("", noi_dung))


def bam(chu):
    return format(zlib.crc32(chu.encode("utf-8")), "08x")


class Loai(NamedTuple):
    tags: tuple  # các tag của nhóm, theo thứ tự config (cũng là thứ tự ưu tiên khi xung đột cùng giờ)
    ghep: tuple  # tên các trường ghép


def doc_loai(cfg):
    """Các loại nhóm hợp lệ trong config: mỗi loại ít nhất 2 tag; tag đã dùng ở loại trước thì bỏ."""
    kq, da_dung = [], set()
    for muc in cfg.get("nhom") or []:
        if not isinstance(muc, dict):
            continue
        tags = []
        for t in muc.get("tags") or []:
            t = str(t or "").strip()
            if t and " " not in t and t.casefold() not in da_dung:
                da_dung.add(t.casefold())
                tags.append(t)
        ghep = tuple(dict.fromkeys(str(t).strip() for t in muc.get("truong_ghep") or [] if str(t or "").strip()))
        if len(tags) >= 2 and ghep:
            kq.append(Loai(tuple(tags), ghep))
    return kq


def chu_ky(cac_loai):
    """Dấu config của các nhóm: đổi tag / trường ghép thì ảnh chụp cũ không dùng được nữa."""
    return [[list(l.tags), list(l.ghep)] for l in cac_loai]


class TrangThai:
    """Ảnh chụp lần đồng bộ gần nhất. anh: {nid: [tag, mid, mod, mã băm các trường nối liền, mã băm tag]};
    nhom: [[nid, ...]] (mọi note đang theo dõi đều nằm trong đúng một nhóm, có thể chỉ một note)."""

    def __init__(self, du_lieu=None):
        d = du_lieu if isinstance(du_lieu, dict) else {}
        self.khoa = d.get("khoa")
        try:
            self.anh = {int(k): list(v) for k, v in (d.get("anh") or {}).items()}
            self.nhom = [[int(n) for n in g] for g in d.get("nhom") or []]
        except (TypeError, ValueError):
            self.anh, self.nhom = {}, []

    def ra_dict(self):
        return {"phien_ban": 1, "khoa": self.khoa, "anh": {str(k): v for k, v in self.anh.items()}, "nhom": self.nhom}

    def nhan(self, kq):
        """Cập nhật ảnh chụp theo kết quả một lần quét (sau khi đã ghi)."""
        if kq.lam_lai:
            self.anh = {}
        for n in kq.bo:
            self.anh.pop(n, None)
        self.anh.update(kq.anh)
        self.anh.update(kq.anh_sau)
        self.nhom = kq.nhom
        self.khoa = kq.khoa


class KetQua:
    """Kết quả một lần quét: những gì cần ghi và ảnh chụp mới."""

    def __init__(self):
        self.ghi = {}  # nid -> ({tên trường: nội dung mới}, list tag mới hoặc None)
        self.anh = {}  # nid -> ảnh chụp mới (note không ghi)
        self.anh_sau = {}  # nid -> ảnh chụp sau khi ghi (ap_dung điền)
        self.bo = set()  # nid bỏ khỏi ảnh chụp (đã xoá / đổi tag loại)
        self.nhom = []
        self.nguon = set()  # nid các note vừa sửa (nguồn lan)
        self.so_nhom_lan = 0  # số nhóm có lan
        self.xung_dot = []  # [(nhãn nhóm, tên trường)]
        self.trung = []  # [(nid, tag)] note mới trùng note đã có trong nhóm (cùng tag, cùng trường ghép)
        self.so_moi = 0  # số note mới được theo dõi
        self.so_ghi = 0  # số note đã ghi (ap_dung điền)
        self.khoa = None  # dấu config nhóm (chu_ky)
        self.lam_lai = False  # dựng lại toàn bộ ảnh chụp
        self.loai_cua = {}  # nid -> tag loại (để báo cáo)
        self.thong_ke = []  # [(tags, số nhóm đủ, số nhóm thiếu)] theo từng loại


class _Bang:
    """Tên trường theo kiểu note, đọc một lần."""

    def __init__(self, col):
        self.col, self._ten = col, {}

    def ten(self, mid):
        if mid not in self._ten:
            kieu = self.col.models.get(mid)
            self._ten[mid] = [f["name"] for f in kieu["flds"]] if kieu else []
        return self._ten[mid]

    def vi_tri(self, mid, ten):
        cf = ten.casefold()
        return next((i for i, t in enumerate(self.ten(mid)) if t.casefold() == cf), None)


def _bang_tag(cac_loai):
    """{tag.casefold(): (thứ tự loại, thứ tự tag trong loại, tag)}."""
    return {t.casefold(): (i, j, t) for i, l in enumerate(cac_loai) for j, t in enumerate(l.tags)}


def _tag_loai(tags, bang):
    """Tag loại đầu tiên (theo config) mà note mang, tính cả tag con (JP_VN::x); None nếu không có."""
    trung = []
    for t in tags:
        cf = t.casefold()
        goc = cf.split("::", 1)[0]
        if cf in bang:
            trung.append(bang[cf])
        elif goc in bang:
            trung.append(bang[goc])
    return min(trung) if trung else None


def _la_rieng(tag, bang, rieng):
    cf = tag.casefold()
    return cf in rieng or cf in bang or cf.split("::", 1)[0] in bang


def tag_chung(tags, bang, rieng):
    """Các tag được đồng bộ: bỏ tag loại (và tag con của nó) và tag riêng (vd leech, marked)."""
    return sorted((t for t in tags if not _la_rieng(t, bang, rieng)), key=str.casefold)


def _chup(tag, mid, mod, truong, tags_chung, tq):
    """Ảnh chụp một note đọc lúc tq (giây). mod chỉ tính theo giây: note sửa từ giây trước lúc đọc trở đi thì có thể
    còn bị sửa tiếp mà mod không đổi, nên nhớ mod = -1 để lần quét sau so lại bằng mã băm."""
    return [tag, mid, mod if mod < tq - 1 else -1, "".join(bam(x) for x in truong), bam(" ".join(tags_chung))]


def _doc_thanh_vien(col, cac_loai, bang):
    """{nid: (thứ tự loại, tag, mid, mod, [tag], sfld)} của mọi note mang tag loại."""
    if not cac_loai:
        return {}
    tim = " or ".join(f'"tag:{t}"' for l in cac_loai for t in l.tags)
    nids = col.find_notes(tim)
    kq = {}
    if not nids:
        return kq
    sql = f"select id, mid, mod, tags, sfld from notes where id in {ids2str(nids)}"
    nho = {}  # chuỗi tag -> (tag loại, [tag]): nhiều note chung một chuỗi tag (vd mọi note kanji)
    for nid, mid, mod, tags, sfld in col.db.all(sql):
        if tags not in nho:
            ds = tags.split()
            nho[tags] = (_tag_loai(ds, bang), ds)
        tl, ds = nho[tags]
        if tl is not None:
            kq[nid] = (tl[0], tl[2], mid, mod, ds, str(sfld))
    return kq


def _doc_truong(col, nids):
    """{nid: [nội dung các trường]}."""
    kq = {}
    nids = list(nids)
    for i in range(0, len(nids), 5000):
        for nid, flds in col.db.all(f"select id, flds from notes where id in {ids2str(nids[i:i + 5000])}"):
            kq[nid] = flds.split("\x1f")
    return kq


def _khoa_ghep(loai, mid, truong, bt):
    """{tên trường ghép (casefold): khoá} các trường ghép có dữ liệu."""
    kq = {}
    for ten in loai.ghep:
        i = bt.vi_tri(mid, ten)
        if i is not None and i < len(truong):
            k = lay_khoa(truong[i])
            if k:
                kq[ten.casefold()] = k
    return kq


def _ghep_note_moi(loai, nhom, tu_do, moi, hien, truong, bt, kq):
    """Ghép các note tự do (note mới, note đang đứng riêng) của một loại vào nhóm có sẵn chưa có tag của note đó,
    hoặc với nhau. nhom: [[nid]] các nhóm hiện có của loại này (sửa tại chỗ). Note trùng (nhóm khớp đã có tag
    này) hoặc khớp nhiều nhóm mơ hồ thì đứng riêng; note mới trùng thì ghi vào kq.trung."""
    don_vi = {}  # id -> {"tags": {tag: nid}, "khoa": {trường: set(khoá)}}
    chi_muc = {}  # (trường, khoá) -> set(id đơn vị)

    def them_khoa(u, khoa):
        for f, k in khoa.items():
            don_vi[u]["khoa"].setdefault(f, set()).add(k)
            chi_muc.setdefault((f, k), set()).add(u)

    for u, g in enumerate(nhom):
        don_vi[u] = {"tags": {hien[n][1]: n for n in g}, "khoa": {}}
        for n in g:
            them_khoa(u, _khoa_ghep(loai, hien[n][2], truong.get(n, []), bt))
    tiep = len(nhom)
    thu_tu = {t: j for j, t in enumerate(loai.tags)}

    def hop_nhau(a, b):
        ka, kb = don_vi[a]["khoa"], don_vi[b]["khoa"]
        return not (don_vi[a]["tags"].keys() & don_vi[b]["tags"].keys()) and all(
            ka[f] & kb[f] for f in ka.keys() & kb.keys()
        )

    for n in sorted(tu_do, key=lambda n: (thu_tu.get(hien[n][1], 99), n)):
        tag = hien[n][1]
        khoa = _khoa_ghep(loai, hien[n][2], truong.get(n, []), bt)
        ung_vien = set()
        for f, k in khoa.items():
            ung_vien |= chi_muc.get((f, k), set())
        hop, trung = [], False
        for u in sorted(ung_vien):
            dv = don_vi[u]
            if any(f in dv["khoa"] and k not in dv["khoa"][f] for f, k in khoa.items()):
                continue  # lệch một trường ghép: không phải nhóm của note này
            if tag in dv["tags"]:
                trung = True
            else:
                hop.append(u)
        gop = bool(hop) and not trung and all(hop_nhau(a, b) for i, a in enumerate(hop) for b in hop[i + 1:])
        if trung and n in moi:
            kq.trung.append((n, tag))
        if gop:
            dich = hop[0]
            for u in hop[1:]:
                don_vi[dich]["tags"].update(don_vi[u]["tags"])
                for f, ks in don_vi[u]["khoa"].items():
                    for k in ks:
                        chi_muc[(f, k)].discard(u)
                        them_khoa(dich, {f: k})
                del don_vi[u]
            don_vi[dich]["tags"][tag] = n
            them_khoa(dich, khoa)
        else:
            don_vi[tiep] = {"tags": {tag: n}, "khoa": {}}
            them_khoa(tiep, khoa)
            tiep += 1
    nhom[:] = [sorted(dv["tags"].values(), key=lambda n: thu_tu.get(hien[n][1], 99)) for dv in don_vi.values()]


def quet(col, cfg, tt, lan=True):
    """So collection với ảnh chụp tt. lan=False: chỉ chụp lại (lần đầu, mở lại collection), không chép gì.
    Không ghi gì vào collection: trả về KetQua để ap_dung ghi và để cập nhật tt."""
    kq = KetQua()
    tq = int(time.time())
    cac_loai = doc_loai(cfg)
    bang = _bang_tag(cac_loai)
    rieng = {str(t).casefold() for t in cfg.get("tag_rieng") or []}
    bo_qua = {str(t).casefold() for t in cfg.get("truong_bo_qua") or []}
    dong_bo_tag = bool(cfg.get("dong_bo_tag", True))
    bt = _Bang(col)
    hien = _doc_thanh_vien(col, cac_loai, bang)
    kq.loai_cua = {n: h[1] for n, h in hien.items()}
    kq.khoa = chu_ky(cac_loai)
    anh = tt.anh if tt.khoa == kq.khoa else {}
    kq.lam_lai = not anh  # lần đầu / đổi config nhóm: dựng lại toàn bộ ảnh chụp
    nhom_cu = tt.nhom if anh else []

    dung = {n for n, e in anh.items() if n in hien and hien[n][1] == e[0]}
    nhom = [[n for n in g if n in dung] for g in nhom_cu]
    nhom = [g for g in nhom if g]
    co_nhom = {n for g in nhom for n in g}
    kq.bo = set(anh) - co_nhom
    moi = [n for n in hien if n not in co_nhom]
    kq.so_moi = len(moi)
    doi = {n for n in co_nhom if hien[n][3] != anh[n][2] or hien[n][2] != anh[n][1]}

    # loại cần ghép lại: có note mới hoặc có note bị bỏ (note đứng riêng có thể ghép vào nhóm vừa thiếu)
    loai_ghep = {hien[n][0] for n in moi}
    for n in kq.bo:
        tl = bang.get(str(anh[n][0]).casefold())
        if tl:
            loai_ghep.add(tl[0])
    # nội dung cần đọc: note mới + mọi note của loại cần ghép + thành viên nhóm có note đổi
    nhom_doi = [g for g in nhom if any(n in doi for n in g)]
    can_doc = set(moi) | {n for g in nhom_doi for n in g}
    can_doc |= {n for n in co_nhom if hien[n][0] in loai_ghep}
    truong = _doc_truong(col, can_doc)

    if loai_ghep:
        theo_loai = {}
        for g in nhom:
            theo_loai.setdefault(hien[g[0]][0], []).append(g)
        moi_set = set(moi)
        for i_loai in sorted(loai_ghep):
            ds = theo_loai.get(i_loai, [])
            tu_do = [n for n in moi if hien[n][0] == i_loai] + [g[0] for g in ds if len(g) == 1]
            ds = [g for g in ds if len(g) > 1]
            _ghep_note_moi(cac_loai[i_loai], ds, tu_do, moi_set, hien, truong, bt, kq)
            theo_loai[i_loai] = ds
        nhom = [g for i in sorted(theo_loai) for g in theo_loai[i]]
    kq.nhom = nhom

    # lan nội dung trong các nhóm có note đổi
    for g in nhom:
        if not any(n in doi for n in g):
            continue
        uu_tien = {t: j for j, t in enumerate(cac_loai[hien[g[0]][0]].tags)}
        de_nghi, de_nghi_tag = {}, []  # tên trường (casefold) -> [(mod, -ưu tiên, nid, tên, nội dung)]
        for n in g:
            if n not in doi or n not in anh:
                continue
            mid, mod = hien[n][2], hien[n][3]
            e = anh[n]
            tr = truong.get(n, [])
            ten = bt.ten(mid)
            cu = e[3]
            if e[1] != mid or len(cu) != 8 * len(tr) or len(ten) != len(tr):
                continue  # đổi kiểu note / số trường: không biết trường nào vừa sửa
            for i, x in enumerate(tr):
                if bam(x) != cu[8 * i:8 * i + 8] and ten[i].casefold() not in bo_qua:
                    de_nghi.setdefault(ten[i].casefold(), []).append((mod, -uu_tien.get(hien[n][1], 99), n, ten[i], x))
            if dong_bo_tag:
                tc = tag_chung(hien[n][4], bang, rieng)
                if bam(" ".join(tc)) != e[4]:
                    de_nghi_tag.append((mod, -uu_tien.get(hien[n][1], 99), n, tc))
        if not lan or not (de_nghi or de_nghi_tag):
            continue
        nhan = _gon(_RE_THE_HTML.sub(" ", hien[g[0]][5]))[:40]
        dich = {}  # tên trường (casefold) -> (tên, nội dung)
        for cf, ds in de_nghi.items():
            kq.nguon.update(x[2] for x in ds)
            thang = max(ds)
            if len({x[4] for x in ds}) > 1:
                kq.xung_dot.append((nhan, thang[3]))
            dich[cf] = (thang[3], thang[4])
        tag_dich = None
        if de_nghi_tag:
            kq.nguon.update(x[2] for x in de_nghi_tag)
            thang = max(de_nghi_tag)
            if len({tuple(x[3]) for x in de_nghi_tag}) > 1:
                kq.xung_dot.append((nhan, TEN_TAG))
            tag_dich = thang[3]
        co_lan = False
        for n in g:
            mid = hien[n][2]
            tr = truong.get(n, [])
            ten = bt.ten(mid)
            sua = {}
            for i, t in enumerate(ten):
                if t.casefold() in dich and i < len(tr) and tr[i] != dich[t.casefold()][1]:
                    sua[t] = dich[t.casefold()][1]
            tags_moi = None
            if tag_dich is not None:
                tags = hien[n][4]
                if [t.casefold() for t in tag_chung(tags, bang, rieng)] != [t.casefold() for t in tag_dich]:
                    tags_moi = [t for t in tags if _la_rieng(t, bang, rieng)] + list(tag_dich)
            if sua or tags_moi is not None:
                kq.ghi[n] = (sua, tags_moi)
                co_lan = True
        kq.so_nhom_lan += co_lan

    # ảnh chụp mới cho note mới / note đổi mà không ghi (note ghi được chụp sau khi ghi)
    for n in set(moi) | doi:
        if n in kq.ghi:
            continue
        h = hien[n]
        kq.anh[n] = _chup(h[1], h[2], h[3], truong.get(n, []), tag_chung(h[4], bang, rieng), tq)

    for i_loai, l in enumerate(cac_loai):
        ds = [g for g in nhom if hien[g[0]][0] == i_loai]
        kq.thong_ke.append((l.tags, sum(len(g) == len(l.tags) for g in ds), sum(len(g) < len(l.tags) for g in ds)))
    return kq


def chup_lai(col, cfg, nids):
    """Ảnh chụp hiện tại của các note (sau khi ghi)."""
    cac_loai = doc_loai(cfg)
    bang = _bang_tag(cac_loai)
    rieng = {str(t).casefold() for t in cfg.get("tag_rieng") or []}
    kq = {}
    tq = int(time.time())
    nids = list(nids)
    for i in range(0, len(nids), 5000):
        for nid, mid, mod, flds, tags in col.db.all(
            f"select id, mid, mod, flds, tags from notes where id in {ids2str(nids[i:i + 5000])}"
        ):
            tl = _tag_loai(tags.split(), bang)
            if tl is not None:
                kq[nid] = _chup(tl[2], mid, mod, flds.split("\x1f"), tag_chung(tags.split(), bang, rieng), tq)
    return kq


def _chuan_bi(col, ghi):
    """Note cần ghi cho các thay đổi {nid: ({tên trường: nội dung}, tags hoặc None)}: đọc note mới nhất ngay trước
    khi ghi và chỉ đổi đúng các trường cần đổi; note đã giống thì bỏ."""
    notes = []
    for nid, (sua, tags) in ghi.items():
        try:
            note = col.get_note(nid)
        except Exception:  # note vừa bị xoá
            continue
        ten = [f["name"].casefold() for f in note.note_type()["flds"]]
        doi = False
        for t, x in sua.items():
            if t.casefold() in ten:
                i = ten.index(t.casefold())
                if note.fields[i] != x:
                    note.fields[i] = x
                    doi = True
        if tags is not None and [t.casefold() for t in note.tags] != [t.casefold() for t in tags]:
            note.tags = list(tags)
            doi = True
        if doi:
            notes.append(note)
    return notes


def ap_dung(col, cfg, kq, gop_vao=None):
    """Ghi kq.ghi trong một bước hoàn tác: gộp vào bước gop_vao (bước của lần sửa gây ra) nếu nó vẫn là bước
    cuối, không thì một bước riêng TEN_HOAN_TAC. Điền kq.anh_sau. Trả về OpChanges."""
    notes = _chuan_bi(col, kq.ghi)
    if notes:
        gop = gop_vao if gop_vao is not None and col.undo_status().last_step == gop_vao else None
        if gop is None:
            gop = col.add_custom_undo_entry(TEN_HOAN_TAC)
        col.update_notes(notes)
        try:
            changes = col.merge_undo_entries(gop)
        except Exception:  # bước đích không còn: để bước của update_notes đứng riêng
            changes = OpChanges(note=True, note_text=True, browser_table=True)
    else:
        changes = OpChanges()
    kq.so_ghi = len(notes)
    kq.anh_sau = chup_lai(col, cfg, set(kq.ghi))
    return changes


# ---------- lệch từ trước: cho hộp thoại ----------


class Lech(NamedTuple):
    nhom: tuple  # nid các note trong nhóm, theo thứ tự tag
    tags: tuple  # tag loại của từng note
    nhan: str  # chữ đại diện của nhóm (trường sắp xếp của note đầu)
    truong: str  # tên trường, hoặc TEN_TAG
    noi_dung: tuple  # nội dung của từng note (tag: các tag chung nối bằng dấu cách); None = kiểu note không có trường
    mod: tuple  # giờ sửa của từng note


def tim_lech(col, cfg, tt):
    """Các (nhóm, trường) mà nội dung các note trong nhóm khác nhau.
    Trả về ({tags loại: [Lech]}, [(tags loại, số nhóm đủ, số nhóm thiếu)])."""
    cac_loai = doc_loai(cfg)
    bang = _bang_tag(cac_loai)
    rieng = {str(t).casefold() for t in cfg.get("tag_rieng") or []}
    bo_qua = {str(t).casefold() for t in cfg.get("truong_bo_qua") or []}
    dong_bo_tag = bool(cfg.get("dong_bo_tag", True))
    bt = _Bang(col)
    hien = _doc_thanh_vien(col, cac_loai, bang)
    tat_ca = [[n for n in g if n in hien] for g in tt.nhom]
    tat_ca = [g for g in tat_ca if g]
    thong_ke = [
        (l.tags, sum(len(g) == len(l.tags) for g in ds), sum(len(g) < len(l.tags) for g in ds))
        for i, l in enumerate(cac_loai)
        for ds in [[g for g in tat_ca if hien[g[0]][0] == i]]
    ]
    nhom = [g for g in tat_ca if len(g) > 1]
    truong = _doc_truong(col, {n for g in nhom for n in g})
    kq = {l.tags: [] for l in cac_loai}
    for g in nhom:
        i_loai = hien[g[0]][0]
        l = cac_loai[i_loai]
        thu_tu = {t: j for j, t in enumerate(l.tags)}
        g = sorted(g, key=lambda n: thu_tu.get(hien[n][1], 99))
        tags = tuple(hien[n][1] for n in g)
        mods = tuple(hien[n][3] for n in g)
        nhan = _gon(_RE_THE_HTML.sub(" ", hien[g[0]][5]))
        ten_theo = {}
        for n in g:
            for t in bt.ten(hien[n][2]):
                ten_theo.setdefault(t.casefold(), t)
        for cf, t in ten_theo.items():
            if cf in bo_qua:
                continue
            nd = []
            for n in g:
                i = bt.vi_tri(hien[n][2], t)
                tr = truong.get(n, [])
                nd.append(tr[i] if i is not None and i < len(tr) else None)
            co = [x for x in nd if x is not None]
            if len(set(co)) > 1:
                kq[l.tags].append(Lech(tuple(g), tags, nhan, t, tuple(nd), mods))
        if dong_bo_tag:
            nd = tuple(" ".join(tag_chung(hien[n][4], bang, rieng)) for n in g)
            if len({x.casefold() for x in nd}) > 1:
                kq[l.tags].append(Lech(tuple(g), tags, nhan, TEN_TAG, nd, mods))
    return kq, thong_ke


def sua_lech(col, cfg, chon):
    """chon: [(Lech, vị trí note được lấy)]. Chép nội dung note được lấy sang các note còn lại của nhóm (đọc lại nội
    dung mới nhất lúc ghi). Một bước hoàn tác TEN_SUA_LECH. Trả về (OpChanges, số note đã ghi)."""
    cac_loai = doc_loai(cfg)
    bang = _bang_tag(cac_loai)
    rieng = {str(t).casefold() for t in cfg.get("tag_rieng") or []}
    ghi = {}
    for lech, j in chon:
        try:
            nguon = col.get_note(lech.nhom[j])
        except Exception:
            continue
        if lech.truong == TEN_TAG:
            tc = tag_chung(nguon.tags, bang, rieng)
            for n in lech.nhom:
                if n == nguon.id:
                    continue
                try:
                    tags = col.get_note(n).tags
                except Exception:
                    continue
                sua, _ = ghi.get(n, ({}, None))
                ghi[n] = (sua, [t for t in tags if _la_rieng(t, bang, rieng)] + tc)
        else:
            ten = [f["name"].casefold() for f in nguon.note_type()["flds"]]
            if lech.truong.casefold() not in ten:
                continue
            x = nguon.fields[ten.index(lech.truong.casefold())]
            for n in lech.nhom:
                if n != nguon.id:
                    sua, tags = ghi.get(n, ({}, None))
                    sua = dict(sua)
                    sua[lech.truong] = x
                    ghi[n] = (sua, tags)
    notes = _chuan_bi(col, ghi)
    if not notes:
        return OpChanges(), 0
    pos = col.add_custom_undo_entry(TEN_SUA_LECH)
    col.update_notes(notes)
    return col.merge_undo_entries(pos), len(notes)
