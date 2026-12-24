"""Nút loa trên thanh công cụ của trình sửa note (Add, Browser, Edit): tạo audio ngay cho các trường Audio còn
trống của note đang mở, theo cài đặt đã lưu (cách tạo: Google TTS hoặc bản sao file mẫu; giọng, khoảng lặng, tốc độ,
các trường đang tích trong cửa sổ Tạo audio).
Note đã có [sound:] đúng mẫu thì dùng lại cặp số đó; chưa có thì lấy cặp số mới của hôm nay (như "Số bắt đầu" tự động).

Note đã lưu: ghi luôn vào note (Edit > Undo được). Cửa sổ Add: chỉ điền vào trường, bấm Add mới lưu.
"""

import collections
import concurrent.futures
import functools
import os
import threading
import time
from typing import NamedTuple

from aqt import mw
from aqt.operations import CollectionOp, QueryOp
from aqt.operations.note import update_note
from aqt.qt import sip
from aqt.utils import showWarning, tooltip

from . import core
from . import google_tts as tts
from . import hop_thoai

LENH = "tao_audio"
ICON = os.path.join(os.path.dirname(os.path.abspath(__file__)), "icons", "loa.svg")
GOI_Y = "Tạo audio cho các trường Audio còn trống của note này (cách tạo như cửa sổ Tạo audio)"

_lan = None  # lượt đang chạy: mỗi lúc một lượt, hai lượt cùng lấy số mới của một ngày dễ trùng nhau
_khach = None  # ((đường dẫn khoá, mtime, request/phút), GoogleTTS): giữ token giữa các lần bấm


class _Lan:
    def __init__(self, editor, note):
        self.editor = editor
        self.note = note
        self.col = mw.col
        self.dung = threading.Event()


class KetQua(NamedTuple):
    ghi: dict  # {trường audio: tên file} (file mới tạo hoặc đã có sẵn trong media)
    moi: list  # file vừa tạo
    loi: list  # câu lỗi
    bo_qua: collections.Counter  # lý do -> số trường
    su_dung: dict  # {hạng giọng: [kí tự, request]}


def them_nut(buttons, editor, lay_cau_hinh):
    """editor_did_init_buttons: thêm nút loa."""
    buttons.append(editor.addButton(ICON, LENH, functools.partial(bam, lay_cau_hinh=lay_cau_hinh), tip=GOI_Y,
                                    disables=False))  # không cần con trỏ đang ở trong ô nào


def dong():
    """Đóng profile: dừng lượt đang chạy (kết quả về sau bị bỏ), bỏ token."""
    global _lan, _khach
    if _lan is not None:
        _lan.dung.set()
        _lan = None
    _khach = None


def bam(editor, lay_cau_hinh):
    if _lan is not None:
        tooltip("Đang tạo audio cho note trước, chờ xong đã.", parent=editor.widget)
        return
    if editor.note is None or mw.col is None:
        return
    # lưu chữ đang gõ dở vào note trước khi đọc
    editor.call_after_note_saved(functools.partial(_bat_dau, editor, lay_cau_hinh), keepFocus=True)


def _bat_dau(editor, lay_cau_hinh):
    global _lan
    note = editor.note
    if _lan is not None or note is None or mw.col is None:
        return
    cfg = lay_cau_hinh()
    cau_hinh, _sai = core.doc_cau_hinh(cfg)
    kieu = note.note_type()["name"]
    ds = cau_hinh.get(kieu)
    if not ds:
        tooltip(f"Kiểu note “{kieu}” chưa có trong config phần “audio” (Admin_GenZ > Cài đặt…).",
                parent=editor.widget, period=5000)
        return
    chon = {t.khoa for t in ds} - set(cfg.get("bo_chon") or [])
    if not chon:
        tooltip("Các trường audio của kiểu note này đang bỏ tích trong cửa sổ Tạo audio.", parent=editor.widget)
        return
    lan = _lan = _Lan(editor, note)
    tham_so = dict(kieu=kieu, gia_tri=dict(note.items()), nid=note.id, cau_hinh=cau_hinh, chon=chon,
                   giong=cfg["giong"], khoang_lang=float(cfg.get("khoang_lang") or 0),
                   toc_do=float(cfg.get("toc_do") or 1.0), tranh=hop_thoai.ten_dang_giu(),
                   khoa=str(cfg.get("khoa_google") or "").strip(), moi_phut=cfg.get("request_moi_phut"),
                   cach=core.CACH_SAO if cfg.get("cach_tao") == core.CACH_SAO else core.CACH_GOOGLE,
                   file_mau=str(cfg.get("file_mau") or core.FILE_MAU))
    tooltip("Đang tạo audio…", parent=editor.widget)
    QueryOp(parent=mw, op=lambda col: _chay(col, lan, **tham_so), success=functools.partial(_xong, lan)).failure(
        functools.partial(_hong, lan)).run_in_background()


def _lay_khach(khoa, moi_phut):
    global _khach
    duong_dan, _nguon = tts.tim_file_khoa(khoa)
    if not duong_dan:
        raise tts.LoiTTS("chưa có file khoá Google (mở Tạo audio trong Browser để chọn)")
    try:
        k = (duong_dan, os.path.getmtime(duong_dan), moi_phut)
    except OSError as e:
        raise tts.LoiTTS(f"không mở được file khoá: {e.strerror or e}") from None
    if _khach is None or _khach[0] != k:
        _khach = (k, tts.GoogleTTS(tts.KhoaGoogle(duong_dan), moi_phut))
    return _khach[1]


def _goi(khach, viec, dung):
    try:
        return khach.tong_hop(viec.ssml, viec.giong, dung), None
    except tts.LoiTTS as e:
        return None, str(e)
    except Exception as e:  # lỗi lạ cũng báo, không bỏ dở các file khác
        return None, f"{type(e).__name__}: {e}"


def _chay(col, lan, kieu, gia_tri, nid, cau_hinh, chon, giong, khoang_lang, toc_do, tranh, khoa, moi_phut,
          cach=core.CACH_GOOGLE, file_mau=core.FILE_MAU):
    """Luồng phụ: lập kế hoạch cho một note, gọi Google (cách sao chép: chép file mẫu), ghi file vào media."""
    du = core.doc_mot_note(col, kieu, gia_tri, cau_hinh, nid, tranh)
    kh = core.lap_ke_hoach(du, cau_hinh, chon, time.strftime("%d-%m-%Y"), 0, giong, khoang_lang, toc_do, cach)
    ghi = {truong: v.ten for v in kh.co_san for _nid, truong in v.dich}
    moi, loi, su_dung = [], [], {}
    if not kh.tao:
        return KetQua(ghi, moi, loi, kh.bo_qua, su_dung)
    core.giu_so(kh.moi)
    try:
        thu_muc = col.media.dir()
        if cach == core.CACH_SAO:
            mau = core.doc_file_mau(thu_muc, file_mau)
            ket_qua = [(mau, None)] * len(kh.tao)
        else:
            khach = _lay_khach(khoa, moi_phut)
            with concurrent.futures.ThreadPoolExecutor(len(kh.tao)) as ex:
                ket_qua = list(ex.map(lambda v: _goi(khach, v, lan.dung), kh.tao))
        for v, (du_lieu, sai) in zip(kh.tao, ket_qua):
            if sai is None:
                if v.ssml:
                    dem = su_dung.setdefault(tts.hang_giong(v.giong), [0, 0])
                    dem[0] += len(v.ssml)
                    dem[1] += 1
                try:
                    if core.ghi_file(thu_muc, v.ten, du_lieu):
                        moi.append(v.ten)
                        ghi.update((truong, v.ten) for _nid, truong in v.dich)
                        continue
                    sai = core.LOI_TRUNG_TEN
                except OSError as e:
                    sai = f"không ghi được file: {e.strerror or e}"
            loi.append(f"{v.mo_ta}: {sai}")
    except (tts.LoiTTS, core.LoiMau) as e:  # khoá / file mẫu: cả lượt không tạo được
        loi.append(str(e))
    finally:
        core.giu_so(kh.moi, giu=False)
    return KetQua(ghi, moi, loi, kh.bo_qua, su_dung)


def _xong(lan, kq):
    global _lan
    if _lan is lan:
        _lan = None
    if lan.dung.is_set() or mw.col is None or mw.col is not lan.col:
        return
    hop_thoai.cong_su_dung(kq.su_dung)
    if not kq.ghi:
        _bao(lan, kq, [])
        return
    editor = lan.editor
    if editor.note is lan.note and not sip.isdeleted(editor.widget):
        editor.call_after_note_saved(functools.partial(_dien, lan, kq), keepFocus=True)
    else:
        _ngoai_trinh_sua(lan, kq)


def _dien(lan, kq):
    """Điền vào note trong trình sửa (các trường vẫn còn trống), note đã lưu thì lưu luôn."""
    editor, note = lan.editor, lan.note
    if editor.note is not note:
        _ngoai_trinh_sua(lan, kq)
        return
    da_ghi = [t for t in kq.ghi if t in note and core.la_trong(note[t])]
    for t in da_ghi:
        note[t] = f"[sound:{kq.ghi[t]}]"
    if da_ghi:
        if note.id:
            update_note(parent=editor.widget, note=note).run_in_background(initiator=editor)
        editor.loadNoteKeepingFocus()
    _bao(lan, kq, da_ghi)


def _ngoai_trinh_sua(lan, kq):
    """Trình sửa đã sang note khác (hoặc đã đóng) trước khi tạo xong."""
    nid = lan.note.id
    if nid:  # note đã lưu (Browser chọn note khác, hoặc đã bấm Add): ghi thẳng vào collection
        CollectionOp(parent=mw, op=lambda col: core.ghi_truong(col, {nid: kq.ghi})).success(
            lambda r: _bao(lan, kq, list(kq.ghi) if r.so_note else [])).run_in_background()
        return
    for ten in kq.moi:  # note chưa lưu đã bị bỏ: file vừa tạo không note nào dùng
        try:
            os.remove(os.path.join(mw.col.media.dir(), ten))
        except OSError:
            pass
    tooltip("Tạo audio: note chưa lưu đã đóng trước khi tạo xong, bỏ file vừa tạo.", parent=mw, period=5000)


def _bao(lan, kq, da_ghi):
    phan = []
    if da_ghi:
        phan.append("đã điền " + ", ".join(da_ghi))
    if kq.loi:
        phan.append(f"{len(kq.loi)} lỗi — " + "; ".join(kq.loi[:3]))
    if kq.bo_qua:
        phan.append("bỏ qua " + ", ".join(f"{ly_do} ({n})" for ly_do, n in kq.bo_qua.items()))
    if not phan:
        phan.append("không còn trường audio trống cần tạo")
    cha = lan.editor.widget if not sip.isdeleted(lan.editor.widget) else mw
    tooltip("Tạo audio: " + "; ".join(phan) + ".", parent=cha, period=8000 if kq.loi else 4000)


def _hong(lan, e):
    global _lan
    if _lan is lan:
        _lan = None
    showWarning(f"Tạo audio lỗi: {e}", parent=mw)
