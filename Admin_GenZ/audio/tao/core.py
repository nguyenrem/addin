"""Phần xử lý chính (không giao diện): cấu hình trường audio, đặt tên file, lập danh sách file cần tạo, ghi [sound:].

Tên file như TextToImageWebAPI: {tiền tố}-{dd-MM-yyyy}_{số:000}.mp3. Mỗi note một cặp số: lẻ (vd Audio_EN),
chẵn = lẻ + 1 (Audio_JP), phụ "-1" bám số lẻ (Audio_VN: JP-06-12-2026_467-1.mp3) hoặc bám số chẵn ("chan-1").
Note đã có [sound:] đúng mẫu ở một trường audio đã cấu hình thì các trường còn trống dùng lại cặp số đó (như chế độ
"Theo công thức trong Excel"); note chưa có thì lấy cặp số mới theo ngày, bỏ qua số đã có trong media, note khác hay
Output Folder của web app (file đã tạo nhưng chưa copy vào media). Note vừa bị Xoá audio hết các trường đúng mẫu
(cửa sổ Tạo audio còn mở): dùng lại cặp số trước lúc xoá (neo_cu của lap_ke_hoach), không lấy số mới.
File cùng tên đã có trong media thì không tạo lại, chỉ ghi vào trường. Chỉ ghi vào trường đang trống.
Hai cách tạo (config "cach_tao"): CACH_GOOGLE đọc chữ của trường nguồn bằng Google TTS; CACH_SAO mỗi file mới là bản
sao của file mẫu trong media (config "file_mau", mặc định ReName.mp3), cùng quy tắc tên, không gọi Google.
Xoá audio (ke_hoach_xoa, xoa_audio): bỏ [sound:] ở các trường audio đã chọn, file không còn note nào dùng vào thùng
rác media của Anki.
Đổi tên audio có sẵn cho đúng quy tắc tên trên: doi_ten.py.
Trường cấu hình "doc_kana": true: furigana 漢字[かな] đọc theo phần trong ngoặc (google_tts.lam_sach).
"""

import collections
import json
import os
import re
import threading
import time
from typing import NamedTuple

from anki.errors import NotFoundError
from anki.utils import ids2str

from . import google_tts as tts

TEN_HOAN_TAC = "Tạo audio"
TEN_XOA = "Xoá audio"
CACH_GOOGLE, CACH_SAO = "google", "sao_chep"  # cách tạo (config "cach_tao")
FILE_MAU = "ReName.mp3"  # mặc định "file_mau": file mẫu trong media của cách sao chép
LOI_TRUNG_TEN = "tên file vừa có trong media (lượt tạo khác dùng cùng số): bỏ, tạo lại để lấy số mới"
_RE_SO = re.compile(r"^(le|chan)(?:-(\d+))?$")
_RE_SOUND = re.compile(r"\[sound:([^\]]+)\]")
RE_TEN = re.compile(r"^(?P<p>.+?)-(?P<d>\d{1,2}-\d{1,2}-\d{4})_(?P<n>\d+)(?P<v>-\d+)?\.mp3$", re.IGNORECASE)
_RE_THE_TRU_ANH = re.compile(r"<(?!img\b)[^>]*>", re.IGNORECASE)


class TruongAudio(NamedTuple):
    kieu: str  # tên kiểu note
    audio: str  # trường ghi [sound:]
    nguon: str  # trường lấy chữ để đọc
    ngon_ngu: str  # english / japanese / vietnamese / chinese
    so: str  # le | chan | le-1 | chan-1 ...
    tien_to: str  # tiền tố tên file mới (JP, EN...)
    kana: bool = False  # "doc_kana": đọc furigana 漢字[かな] theo phần trong ngoặc

    @property
    def khoa(self):
        return f"{self.kieu}::{self.audio}"


def doc_cau_hinh(cfg):
    """({kiểu note: [TruongAudio]}, [dòng cấu hình sai]) từ cfg["kieu_note"]."""
    ra, sai = {}, []
    for muc in cfg.get("kieu_note") or []:
        if not isinstance(muc, dict):
            sai.append(str(muc))
            continue
        ten = muc.get("ten")
        ds_ten = [ten] if isinstance(ten, str) else [str(x) for x in ten or []]
        tien_to = str(muc.get("tien_to") or "JP").strip()
        for t in muc.get("truong") or []:
            t = t if isinstance(t, dict) else {}
            audio, nguon = str(t.get("audio") or "").strip(), str(t.get("nguon") or "").strip()
            ngon_ngu, so = str(t.get("ngon_ngu") or "").strip().lower(), str(t.get("so") or "").strip().lower()
            if not (audio and nguon and ngon_ngu in tts.MA_NGON_NGU and _RE_SO.match(so)):
                sai.append(f"{', '.join(ds_ten)}: {t}")
                continue
            for k in ds_ten:
                ra.setdefault(k, []).append(TruongAudio(k, audio, nguon, ngon_ngu, so, tien_to,
                                                        bool(t.get("doc_kana"))))
    return ra, sai


def la_trong(noi_dung):
    """Trường chỉ có khoảng trắng, &nbsp; hoặc thẻ HTML rỗng (ảnh vẫn tính là có nội dung)."""
    return not _RE_THE_TRU_ANH.sub("", noi_dung).replace("&nbsp;", "").strip()


def ten_file(tien_to, ngay, le, so):
    m = _RE_SO.match(so)
    n = le + 1 if m[1] == "chan" else le
    return f"{tien_to}-{ngay}_{n:03d}" + (f"-{m[2]}" if m[2] else "") + ".mp3"


def _neo(truong, ds):
    """(tiền tố, ngày, số lẻ) từ [sound:] đúng mẫu đã có ở các trường audio: trường số lẻ trước, rồi chẵn, rồi phụ.
    Không có (hoặc số suy ra < 1): None."""
    for t in sorted(ds, key=lambda t: (t.so != "le", t.so != "chan", t.so)):
        for ten in _RE_SOUND.findall(truong.get(t.audio, "")):
            m = RE_TEN.match(ten.strip())
            if not m:
                continue
            le = int(m["n"]) - (1 if t.so.startswith("chan") else 0)
            if le >= 1:
                return m["p"], m["d"], le
    return None


class NoteAudio(NamedTuple):
    nid: int
    kieu: str
    truong: dict  # {tên trường: nội dung} của các trường audio và nguồn đã cấu hình (có trong kiểu note)
    neo: tuple  # (tiền tố, ngày, số lẻ) hoặc None


class DuLieu(NamedTuple):
    notes: list  # [NoteAudio] theo nid tăng dần (thứ tự tạo note)
    da_dung: dict  # {(tiền tố viết thường, ngày): {số}}: số đã có file trong media hoặc note trỏ tới
    media: set  # tên file trong media (viết thường)
    thieu: list  # [(kiểu note, trường)] cấu hình nhắc tới nhưng kiểu note không có


# Số mới đã cấp cho lượt đang chạy (nút trên trình sửa) mà file chưa ghi xong: lượt khác lập kế hoạch thì tránh.
_dang_giu = set()  # {(tiền tố viết thường, ngày, số)}
_khoa_giu = threading.Lock()


def giu_so(ten_file, giu=True):
    """Giữ (giu=True) hoặc trả các số trong tên file mới cho tới khi file đã nằm trong media."""
    with _khoa_giu:
        for ten in ten_file:
            m = RE_TEN.match(ten)
            if m:
                k = (m["p"].lower(), m["d"], int(m["n"]))
                if giu:
                    _dang_giu.add(k)
                else:
                    _dang_giu.discard(k)


def so_da_dung(col, ten_media):
    ra = collections.defaultdict(set)

    def them(ten):
        m = RE_TEN.match(ten.strip())
        if m:
            ra[(m["p"].lower(), m["d"])].add(int(m["n"]))

    for ten in ten_media:
        them(ten)
    for flds in col.db.list("select flds from notes where flds like '%[sound:%'"):
        for ten in _RE_SOUND.findall(flds):
            them(ten)
    with _khoa_giu:
        for p, d, n in _dang_giu:
            ra[(p, d)].add(n)
    return ra


def ten_file_web():
    """Tên file trong Output Folder của TextToImageWebAPI (audioOutputFolder trong settings.json) — file web app đã
    tạo nhưng chưa copy vào media vẫn giữ số của nó. Không có hay không đọc được thì []."""
    thu_muc = str(tts.cai_dat_web().get("audioOutputFolder") or "").strip()
    if not thu_muc:
        return []
    try:
        return os.listdir(thu_muc)
    except (OSError, ValueError):
        return []


def _note_audio(nid, kieu, gia_tri, cau_hinh, thieu):
    ds = cau_hinh.get(kieu) or []
    truong = {}
    for t in ds:
        for f in (t.audio, t.nguon):
            if f in gia_tri:
                truong[f] = gia_tri[f]
            else:
                thieu.add((kieu, f))
    return NoteAudio(nid, kieu, truong, _neo(truong, ds))


def _du_lieu(col, notes, thieu, tranh=()):
    ten_media = os.listdir(col.media.dir())
    da_dung = so_da_dung(col, ten_media + ten_file_web() + list(tranh))
    return DuLieu(notes, da_dung, {t.lower() for t in ten_media}, sorted(thieu))


def doc(col, nids, cau_hinh):
    """Đọc các note đã chọn + số đã dùng + tên file trong media (chạy ở luồng phụ)."""
    mo_hinh, notes, thieu = {}, [], set()
    for nid, mid, flds in col.db.all(f"select id, mid, flds from notes where id in {ids2str(nids)} order by id"):
        if mid not in mo_hinh:
            m = col.models.get(mid)
            mo_hinh[mid] = (m["name"], [f["name"] for f in m["flds"]]) if m else ("", [])
        kieu, ten_truong = mo_hinh[mid]
        notes.append(_note_audio(nid, kieu, dict(zip(ten_truong, flds.split("\x1f"))), cau_hinh, thieu))
    return _du_lieu(col, notes, thieu)


def doc_mot_note(col, kieu, gia_tri, cau_hinh, nid=0, tranh=()):
    """Như doc() cho note đang mở trong trình sửa (nội dung lấy từ trình sửa, nid 0 = note chưa lưu).
    tranh: tên file mới mà cửa sổ Tạo audio đang mở đã định dùng — số của chúng coi như đã dùng."""
    thieu = set()
    return _du_lieu(col, [_note_audio(nid, kieu, gia_tri, cau_hinh, thieu)], thieu, tranh)


def thong_ke(du_lieu, cau_hinh):
    """{khoá trường: [số note của kiểu đó, số trường audio trống, số trường có [sound:]]} cho các kiểu note có trong
    lựa chọn."""
    ra = {}
    for na in du_lieu.notes:
        for t in cau_hinh.get(na.kieu) or []:
            dem = ra.setdefault(t.khoa, [0, 0, 0])
            dem[0] += 1
            if t.audio in na.truong and la_trong(na.truong[t.audio]):
                dem[1] += 1
            if _RE_SOUND.search(na.truong.get(t.audio, "")):
                dem[2] += 1
    return ra


class Viec:
    """Một file mp3: tạo mới (gọi Google) hoặc đã có sẵn trong media; ghi vào một hay nhiều (note, trường)."""

    __slots__ = ("ten", "ngon_ngu", "giong", "ssml", "dich", "co_san", "mo_ta")

    def __init__(self, ten, ngon_ngu, giong, ssml, co_san, mo_ta):
        self.ten = ten
        self.ngon_ngu = ngon_ngu
        self.giong = giong
        self.ssml = ssml  # "" = cách sao chép: không gọi Google
        self.dich = []  # [(nid, trường audio)]
        self.co_san = co_san
        self.mo_ta = mo_ta  # "Audio_EN ← Mean_JP": hiện trong danh sách lỗi


class KeHoach(NamedTuple):
    tao: list  # [Viec] cần gọi Google
    co_san: list  # [Viec] file đã có trong media: chỉ ghi trường
    bo_qua: collections.Counter  # lý do -> số trường
    so_note: int  # số note sẽ được ghi ít nhất một trường
    ky_tu: int  # số kí tự SSML sẽ gửi (Google tính tiền theo số này)
    moi: list  # tên các file mới lấy số mới (không dùng lại số của note), theo thứ tự
    cu: tuple = ()  # tên file dùng lại số cũ của note (suy từ trường audio còn lại / trước lúc xoá), theo thứ tự
    cu_xoa: int = 0  # trong cu: số file theo cặp số trước lúc xoá (neo_cu: note bị xoá hết audio)


def _so_dau(bat_dau, dung):
    so = bat_dau if bat_dau and bat_dau > 0 else max(dung, default=0) + 1
    return so + 1 if so % 2 == 0 else so


def cap_so_moi(ke_tiep, tien_to, dung, bat_dau):
    """Số lẻ của cặp số mới kế tiếp: lẻ và lẻ + 1 đều chưa có trong `dung`. ke_tiep: {tiền tố: số} nhớ giữa các note của
    một lượt (cùng ngày). bat_dau: như lap_ke_hoach."""
    le = ke_tiep.get(tien_to.lower()) or _so_dau(bat_dau, dung)
    while le in dung or le + 1 in dung:
        le += 2
    ke_tiep[tien_to.lower()] = le + 2
    return le


def lap_ke_hoach(du_lieu, cau_hinh, chon, ngay, bat_dau, giong, khoang_lang, toc_do, cach=CACH_GOOGLE, chi=None,
                 neo_cu=None):
    """chon: tập khoá trường được tích. bat_dau: số lẻ đầu cho note chưa có số; 0 = ngay sau số lớn nhất đã dùng
    của ngày đó. giong: {ngôn ngữ: tên giọng}. cach: CACH_GOOGLE (SSML gửi Google) hoặc CACH_SAO (bản sao file mẫu:
    Viec.ssml rỗng, chỉ cần trường nguồn có chữ như khi đọc). chi: tập (nid, trường audio) được tạo (vd đúng các trường
    vừa xoá); None = mọi trường. neo_cu: {nid: (tiền tố, ngày, số lẻ)} trước lúc Xoá audio: note không còn trường
    audio nào đúng mẫu (xoá hết) thì dùng lại cặp số đó; số đó không cấp cho note khác."""
    ke_tiep, theo_ten, bo_qua, nids, moi, cu, cu_xoa = {}, {}, collections.Counter(), set(), [], [], 0
    neo_cu = neo_cu or {}
    giu_cu = collections.defaultdict(set)  # {(tiền tố viết thường, ngày): {số}} của neo_cu
    for p, d, le in neo_cu.values():
        giu_cu[(p.lower(), d)].update((le, le + 1))
    for na in du_lieu.notes:
        can = []
        for t in cau_hinh.get(na.kieu) or []:
            if t.khoa not in chon or chi is not None and (na.nid, t.audio) not in chi:
                continue
            if t.audio not in na.truong or t.nguon not in na.truong:
                bo_qua["kiểu note thiếu trường đã cấu hình"] += 1
                continue
            if not la_trong(na.truong[t.audio]):
                continue
            if cach == CACH_SAO:
                if tts.lam_sach(na.truong[t.nguon]):
                    can.append((t, ""))
                else:
                    bo_qua[f"{t.nguon} trống"] += 1
                continue
            ssml = tts.tao_ssml(na.truong[t.nguon], giong[t.ngon_ngu], khoang_lang, toc_do, t.kana)
            if not ssml:
                bo_qua[f"{t.nguon} trống"] += 1
                continue
            if len(ssml.encode("utf-8")) > tts.GIOI_HAN_BYTE:
                bo_qua[f"{t.nguon} quá dài (> {tts.GIOI_HAN_BYTE} byte)"] += 1
                continue
            can.append((t, ssml))
        if not can:
            continue
        neo = na.neo or neo_cu.get(na.nid)
        if neo:
            tien_to, ngay_note, le = neo
        else:
            tien_to, ngay_note = can[0][0].tien_to, ngay
            dung = du_lieu.da_dung.get((tien_to.lower(), ngay), set()) | giu_cu.get((tien_to.lower(), ngay), set())
            le = cap_so_moi(ke_tiep, tien_to, dung, bat_dau)
        for t, ssml in can:
            ten = ten_file(tien_to, ngay_note, le, t.so)
            v = theo_ten.get(ten.lower())
            if v is None:
                co_san = ten.lower() in du_lieu.media
                v = theo_ten[ten.lower()] = Viec(ten, t.ngon_ngu, giong[t.ngon_ngu], ssml, co_san,
                                                 f"{t.audio} ← {t.nguon}")
                if neo:
                    cu.append(ten)
                    cu_xoa += not na.neo
                elif not co_san:
                    moi.append(ten)
            v.dich.append((na.nid, t.audio))
        nids.add(na.nid)
    tao = [v for v in theo_ten.values() if not v.co_san]
    co_san = [v for v in theo_ten.values() if v.co_san]
    return KeHoach(tao, co_san, bo_qua, len(nids), sum(len(v.ssml) for v in tao), moi, cu, cu_xoa)


class LoiMau(Exception):
    """Không dùng được file mẫu của cách sao chép."""


def doc_file_mau(thu_muc, ten):
    """Nội dung file mẫu `ten` (vd ReName.mp3) trong thư mục media `thu_muc`; không có / rỗng: LoiMau."""
    ten = os.path.basename(str(ten or "").strip())
    if not ten:
        raise LoiMau("chưa đặt file mẫu (config audio: file_mau)")
    try:
        with open(os.path.join(thu_muc, ten), "rb") as f:
            du_lieu = f.read()
    except OSError as e:
        raise LoiMau(f"không mở được file mẫu {ten} trong media: {e.strerror or e}") from None
    if not du_lieu:
        raise LoiMau(f"file mẫu {ten} rỗng")
    return du_lieu


def ghi_file(thu_muc, ten, du_lieu):
    """Ghi file mới vào thư mục media, giữ nguyên tên: media.write_data của Anki đổi tên sang chữ thường
    (JP-… thành jp-…), lệch kiểu tên của web app. Không ghi đè: trùng tên thì để file cũ, trả về False.
    Anki tự thấy file mới khi đồng bộ / Check Media."""
    try:
        with open(os.path.join(thu_muc, ten), "xb") as f:
            f.write(du_lieu)
    except FileExistsError:
        return False
    return True


class KetQuaGhi(NamedTuple):
    changes: object  # OpChanges (CollectionOp đọc thuộc tính này)
    so_note: int  # số note đã ghi
    bo_qua: int  # số trường bỏ qua vì đã có nội dung lúc ghi


def ghi_truong(col, ket_qua):
    """Ghi [sound:tên] vào các trường vẫn còn trống: ket_qua = {nid: {trường: tên file}}. Một bước Undo."""
    pos = col.add_custom_undo_entry(TEN_HOAN_TAC)
    notes, bo_qua = [], 0
    for nid, truong in ket_qua.items():
        try:
            note = col.get_note(nid)
        except NotFoundError:
            continue
        doi = False
        for ten_truong, ten in truong.items():
            if ten_truong not in note:
                continue
            if la_trong(note[ten_truong]):
                note[ten_truong] = f"[sound:{ten}]"
                doi = True
            else:
                bo_qua += 1
        if doi:
            notes.append(note)
    if notes:
        col.update_notes(notes)
    return KetQuaGhi(col.merge_undo_entries(pos), len(notes), bo_qua)


# ---------- xoá audio ----------


class KeHoachXoa(NamedTuple):
    truong: dict  # {nid: [trường audio có [sound:]]}
    file: list  # tên file trong các trường đó, theo thứ tự gặp, không lặp
    dem: collections.Counter  # khoá trường -> số trường sẽ xoá


def ke_hoach_xoa(du_lieu, cau_hinh, chon):
    """Các trường audio đang tích (`chon`) có [sound:] của các note đã đọc (doc)."""
    truong, file, dem = {}, {}, collections.Counter()
    for na in du_lieu.notes:
        for t in cau_hinh.get(na.kieu) or []:
            ten = _RE_SOUND.findall(na.truong.get(t.audio, "")) if t.khoa in chon else []
            if not ten or t.audio in truong.get(na.nid, ()):
                continue
            truong.setdefault(na.nid, []).append(t.audio)
            dem[t.khoa] += 1
            file.update((x.strip(), None) for x in ten)
    return KeHoachXoa(truong, list(file), dem)


class KetQuaXoa(NamedTuple):
    changes: object  # OpChanges (CollectionOp đọc thuộc tính này)
    so_note: int
    so_truong: int
    rac: list  # file đã chuyển vào thùng rác media
    con_dung: int  # số file note khác vẫn dùng: giữ


def xoa_audio(col, kh, giu=()):
    """Bỏ mọi [sound:] trong các trường của kế hoạch (còn lại chỉ khoảng trắng / thẻ rỗng thì để trống), rồi chuyển
    vào thùng rác media của Anki các file đó mà không note nào còn dùng (khôi phục: Tools > Check Media > Restore
    Deleted), trừ file trong `giu` (vd file mẫu). Một bước Undo cho phần trường; file trong thùng rác không theo Undo."""
    pos = col.add_custom_undo_entry(TEN_XOA)
    notes, so_truong = [], 0
    for nid, ds in kh.truong.items():
        try:
            note = col.get_note(nid)
        except NotFoundError:
            continue
        doi = False
        for f in ds:
            if f in note and _RE_SOUND.search(note[f]):
                con = _RE_SOUND.sub("", note[f])
                note[f] = "" if la_trong(con) else con.strip()
                so_truong += 1
                doi = True
        if doi:
            notes.append(note)
    if notes:
        col.update_notes(notes)
    dung = {x.strip().lower() for flds in col.db.list("select flds from notes where flds like '%[sound:%'")
            for x in _RE_SOUND.findall(flds)}
    bo = dung | {str(x).lower() for x in giu}
    media = {t.lower(): t for t in os.listdir(col.media.dir())}
    rac = [media[t.lower()] for t in kh.file if t.lower() in media and t.lower() not in bo]
    if rac:
        col.media.trash_files(rac)
    return KetQuaXoa(col.merge_undo_entries(pos), len(notes), so_truong, rac,
                     sum(1 for t in kh.file if t.lower() in dung))


# ---------- bộ đếm kí tự (Google không có API báo còn bao nhiêu kí tự miễn phí) ----------


def doc_su_dung(thu_muc):
    try:
        with open(os.path.join(thu_muc, "su_dung.json"), encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def cong_su_dung(thu_muc, theo_hang):
    """Cộng {hạng giọng: [kí tự, số request]} vào tháng hiện tại (Admin_GenZ/user_files/audio/su_dung.json)."""
    if not theo_hang:
        return
    d = doc_su_dung(thu_muc)
    thang = d.setdefault(time.strftime("%Y-%m"), {})
    for hang, (ky_tu, so_lan) in theo_hang.items():
        cu = thang.get(hang) or [0, 0]
        thang[hang] = [cu[0] + ky_tu, cu[1] + so_lan]
    os.makedirs(thu_muc, exist_ok=True)
    tam = os.path.join(thu_muc, "su_dung.json.tmp")
    with open(tam, "w", encoding="utf-8") as f:
        json.dump(d, f, ensure_ascii=False, indent=1)
    os.replace(tam, os.path.join(thu_muc, "su_dung.json"))
