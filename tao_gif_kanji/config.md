**Tạo GIF nét kanji**: nút **GIF kanji** nằm bên phải nút *Preview* của trình sửa thẻ trong Browser
(cửa sổ Add / Edit cũng có, nằm sau *Cards...*).

Bấm nút thì add-on:

1. Lấy chữ ở trường nguồn đầu tiên có nội dung (mặc định `Japan`, trống thì `Expression`). Thẻ HTML,
   furigana `漢字[かんじ]` và `[sound:…]` bị bỏ.
2. Tách kanji theo thứ tự, mỗi chữ một lần. Kana và dấu câu bị bỏ, `々` vẫn giữ.
3. Với từng kanji, làm việc này trong `collection.media`:
   - chưa có `漢.gif` thì tạo GIF thứ tự nét, giống dự án TextToImageWebAPI;
   - chưa có `漢.svg` thì tải từ KanjiVG (GitHub) rồi lưu lại.
4. Ghi đè trường đích (mặc định `Image_JP-1`) bằng `<img src="漢.svg"><img src="漢.gif">…`.
   Hoàn tác được bằng Edit > Undo.

Nếu thiếu mạng mà phải tải SVG thì add-on báo lỗi và không điền trường. Kanji KanjiVG không có thì bị
bỏ qua.

Lần đồng bộ sau, file mới sẽ được đưa lên AnkiWeb như mọi file media khác.

| Khoá | Ý nghĩa |
|---|---|
| `truong_nguon` | Danh sách trường nguồn, lấy trường đầu tiên có chữ. |
| `truong_dich` | Trường được điền thẻ ảnh. |
| `bo_qua` | Các kanji không làm ảnh (mặc định `一`, như dự án C#). |
| `kich_thuoc` | Cạnh GIF tính bằng pixel, 100–600 (mặc định 300). |
| `ms_moi_net` | Thời gian vẽ một nét, 100–5000 ms (mặc định 600). Mỗi khung 40 ms, nên mặc định mỗi nét có 15 khung. |
| `ms_giu_cuoi` | Thời gian giữ khung cuối (đủ nét), 500–10000 ms (mặc định 2000). |
| `ghi_de_gif` | `false`: GIF đã có thì giữ nguyên. `true`: tạo lại và ghi đè (ví dụ để đổi GIF cũ 150×150 sang kiểu mới). |
