"""Add-on: nút "GIF kanji" bên phải nút Preview trong trình sửa thẻ (Browser; cửa sổ Add/Edit cũng có).

Bấm nút:
1. Lấy kanji trong trường Japan (trống thì Expression, bỏ furigana), không lặp, bỏ 一.
2. Kanji nào chưa có {kanji}.gif trong collection.media thì tạo GIF thứ tự nét, giống
   KanjiStrokeService của dự án TextToImageWebAPI (300×300, 600 ms mỗi nét, giữ cuối 2 s).
   Nét lấy từ {kanji}.svg trong media; chưa có thì tải từ KanjiVG (GitHub) và lưu luôn file .svg.
3. Điền Image_JP-1 = <img src="漢.svg"><img src="漢.gif">… (như TextConverterService.ConvertToImgTags).
Trường nguồn / đích, kích thước, tốc độ chỉnh ở Tools > Add-ons > (chọn add-on) > Config.
"""

from aqt import gui_hooks

from .nut import gan_nut

gui_hooks.editor_did_init.append(gan_nut)
