"""Thẻ kanji (JP_KJ): cửa sổ thêm note kanji còn thiếu, điền trường Expression dạng furigana 漢[かん] (như
"Python Fill > Furigana" của dự án TextToImageWebAPI, xem furigana.py; thẻ kanji theo âm On / Kun của KANJIDIC2, xem
am.py).

Mở ở menu Admin_GenZ > Tạo thẻ > "Thẻ kanji: thêm note, điền Expression".
Không tự chạy khi mở Anki: chỉ ghi khi bấm Ghi.
Chữ kanji lấy từ tên file trong collection.media (vd 漢.gif, 漢.svg do phần gif tạo) và từ note đã có.
Config: phần "kanji".
"""

from aqt import gui_hooks, mw

from .. import chung

PHAN = "kanji"
# khoá của bản cũ: tự thêm kanji mỗi lần mở hồ sơ; điền âm On / Kun (trường Onyomi / Kunyomi); thẻ Cloze âm Kun;
# điền bộ thủ (trường Radical) và ô "Ghi" chọn phạm vi ghi
_BO = ("tu_dong", "truong_on", "truong_kun", "truong_nghia", "kun_lay", "kun_bo", "kun_tag", "kun_kieu_note",
       "truong_bo", "dang_bo", "ghi")


def _sach(conf):
    """Bỏ khoá cũ (_BO); thẻ VN_KJ đã bỏ: bỏ dòng loai của kiểu note Japanese_VN-KJ / tag VN_KJ."""
    for khoa in _BO:
        conf.pop(khoa, None)
    if isinstance(conf.get("loai"), list):
        conf["loai"] = [
            l for l in conf["loai"]
            if not (isinstance(l, dict) and (l.get("kieu_note") == "Japanese_VN-KJ" or l.get("tag") == "VN_KJ"))
        ]
    return conf


def cau_hinh():
    return _sach(chung.cau_hinh(PHAN))


def luu_cau_hinh(**khoa):
    """Ghi các lựa chọn của cửa sổ vào config, giữ nguyên các khoá khác."""
    conf = chung.cau_hinh(PHAN)
    conf.update(khoa)
    chung.ghi_cau_hinh(PHAN, _sach(conf))


def _mo():
    if mw.col is None:
        return
    from . import hop_thoai

    hop_thoai.mo(cau_hinh, luu_cau_hinh)


def _dong_cua_so():
    import sys

    mod = sys.modules.get(f"{__name__}.hop_thoai")
    if mod is not None:
        mod.dong()


def _them_menu():
    action = chung.them_menu("tao_the", "Thẻ kanji: thêm note, điền Expression", _mo, thu_tu=30)
    action.setToolTip(
        "Cửa sổ JP_KJ: thêm note cho kanji mới trong collection.media, điền Expression 漢[かん] (furigana như code "
        "cũ), chọn cách đọc (âm On / Kun KANJIDIC2). Chỉ ghi khi bấm Ghi."
    )


_them_menu()
gui_hooks.profile_will_close.append(_dong_cua_so)
