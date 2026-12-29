"""Admin_GenZ: các công cụ thẻ tiếng Nhật JP_VN / VN_JP / JP_LS / JP_KJ gộp trong một add-on.

Thư mục:
- chung/: config chia phần (cau_hinh), menu Admin_GenZ trên thanh menu chính và trong Browser (menu).
- tuong_ung/: bộ thẻ lọc (Tìm tương ứng, Tạo thẻ mới, Câu, Nghe), Sinh thẻ, ✎ KJ, xếp số nét, liên kết ngữ pháp.
- phan_loai/: tag 漢字 (từ đơn) / 単文 (câu đơn) / 長文 (câu dài) cho note từ vựng, tự gắn khi thêm note và sau đồng bộ.
- claude/: điền thẻ bằng Claude. kanji/: thẻ kanji JP_KJ (thêm note, điền Expression, dữ liệu âm KANJIDIC2).
- audio/: tao (Google TTS; đổi tên audio theo quy tắc), xoa_thua (xoá audio không dùng), mp4 (không tự phát video),
  audacity (mở âm thanh của thẻ bằng Audacity).
- gif/: GIF thứ tự nét chữ (Nhật / Trung / Đài Loan).
- sua_furigana/: nút Sửa furigana trong Browser (thêm dấu cách còn thiếu trước cụm kanji[cách đọc]).
- lam_trong/: nút Làm trống trường trong Browser (xoá nội dung một trường ở các note đã chọn).
- kiem_tra/: thieu_trung (thẻ thiếu / trùng), note_trung (lọc note trùng).
- tools/: script tạo dữ liệu (am_on_kun.tsv, so_net.tsv từ KANJIDIC2; jmdict.tsv cho phan_loai), chạy ngoài Anki.
Config: config.json (mỗi phần một khoá), giải thích ở config.md. Dữ liệu riêng: user_files/<phần>/.

Mỗi phần nạp riêng: phần nào lỗi thì báo khi mở hồ sơ, các phần khác vẫn chạy.
"""

import importlib
import traceback

from aqt import gui_hooks

from . import chung

CAC_PHAN = ("tuong_ung", "phan_loai", "claude", "kanji", "sua_furigana", "lam_trong", "audio.tao",
            "kiem_tra.thieu_trung", "kiem_tra.note_trung", "audio.xoa_thua", "audio.mp4", "audio.audacity", "gif")
_LOI = []  # [(phần, traceback)] của các phần không nạp được

for _phan in CAC_PHAN:
    try:
        importlib.import_module(f"{__name__}.{_phan}")
    except Exception:
        traceback.print_exc()
        _LOI.append((_phan, traceback.format_exc(limit=4)))


def _bao_loi():
    if not _LOI:
        return
    from aqt.utils import showWarning

    chi_tiet = "\n\n".join(f"[{p}]\n{t}" for p, t in _LOI)
    showWarning(f"{chung.TEN}: {len(_LOI)} phần không nạp được ({', '.join(p for p, _ in _LOI)}); các phần khác "
                f"vẫn chạy.\n\n{chi_tiet}", title=chung.TEN)
    _LOI.clear()


gui_hooks.profile_did_open.append(_bao_loi)
