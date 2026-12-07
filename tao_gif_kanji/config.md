**Tạo GIF nét kanji**: tạo GIF thứ tự nét cho kanji rồi điền vào `Image_JP-1`, giống dự án
TextToImageWebAPI.

**Mở cửa sổ "GIF kanji"**

- Một note: bấm nút **GIF kanji** bên phải nút *Preview* của trình sửa thẻ trong Browser. Cửa sổ
  Add / Edit cũng có nút này, nằm sau *Cards...*. Nút chỉ hiện khi note có trường `Image_JP-1`.
- Nhiều note: chọn các note trong Browser rồi bấm **Notes > GIF kanji (Image_JP-1)…**, hoặc chuột
  phải, hoặc phím tắt (mặc định `Ctrl+Alt+G`). Khi chọn từ 2 note trở lên, Browser ẩn trình sửa
  thẻ nên nút trong trình sửa thẻ không hiện.

**Trong cửa sổ**

- Bảng bên trái liệt kê các note: câu nguồn, kanji và trạng thái (*Sẽ điền*, *Sẽ ghi đè*, *Đã đúng*,
  *cần làm N kanji*…). Note có việc cần làm được tích sẵn. Bỏ tích note nào thì note đó không bị đụng.
- Khung bên phải hiện GIF động của từng kanji trong note đang chọn, cùng nội dung trường đích hiện
  tại và sau khi chạy.
- **Chạy** (hoặc Enter) làm hai bước:
  1. Tạo `漢.gif` còn thiếu trong `collection.media`, tải `漢.svg` còn thiếu từ KanjiVG. Bảng tự nhảy
     theo kanji đang làm (bỏ tích *Theo dõi kanji đang tạo* để tắt), GIF hiện ra ngay khi tạo xong.
  2. Điền trường đích của các note đã tích, tất cả trong một lần, hoàn tác được bằng Edit > Undo.
- **Dừng**: làm xong kanji đang dở rồi dừng. Note đã đủ ảnh vẫn được điền; note còn thiếu thì giữ
  nguyên và vẫn được tích để chạy lại.
- Kanji tải lỗi (mất mạng): note chứa kanji đó không được điền. Kanji KanjiVG không có: bỏ qua kanji
  đó, các kanji khác vẫn được điền.
- Việc tạo GIF chạy nền: trong lúc chờ vẫn ôn thẻ, sửa thẻ bình thường. Đóng cửa sổ khi đang chạy thì
  được hỏi lại; note chưa điền giữ nguyên.

**Cách lấy chữ**

- Lấy ở trường nguồn đầu tiên có nội dung: mặc định `Japan`, trống thì `Expression`.
- Thẻ HTML, furigana `漢字[かんじ]` và `[sound:…]` bị bỏ.
- Mỗi kanji lấy một lần, theo thứ tự. Kana và dấu câu bị bỏ, `々` vẫn giữ.
- Trường đích được ghi thành `<img src="漢.svg"><img src="漢.gif">…`.

| Khoá | Ý nghĩa |
|---|---|
| `truong_nguon` | Danh sách trường nguồn; lấy trường đầu tiên có chữ. |
| `truong_dich` | Trường được điền thẻ ảnh; có thể ghi danh sách, lấy trường đầu tiên mà note có. |
| `bo_qua` | Các kanji không làm ảnh (mặc định `一`, như dự án C#). |
| `kich_thuoc` | Cạnh GIF tính bằng pixel, 100–600 (mặc định 300). |
| `ms_moi_net` | Thời gian vẽ một nét, 100–5000 ms (mặc định 600). Mỗi khung dài 40 ms, nên mặc định một nét có 15 khung. |
| `ms_giu_cuoi` | Thời gian giữ khung cuối (đủ nét), 500–10000 ms (mặc định 2000). |
| `ghi_de_gif` | Ô *Tạo lại GIF đã có*: `true` thì tạo lại và ghi đè GIF đã có, ví dụ để đổi GIF cũ 150×150 sang kiểu mới. |
| `chi_dien_trong` | Ô *Chỉ điền khi … đang trống*: `true` thì giữ nguyên trường đích đã có nội dung khác. |
| `phim_tat` | Phím tắt mở cửa sổ trong Browser; `""` là không dùng phím tắt. Tránh `Ctrl+Shift+G`: Browser đã dùng cho *Grade Now*. |

Hai ô tích trong cửa sổ tự lưu vào đây.

Add-on cùng bộ: `tao_gif_hanzi` (tiếng Trung, `Image_ZH-1`, `Ctrl+Alt+H`) và `tao_gif_hanzi_tw`
(tiếng Đài Loan, `Image_TW-1`, `Ctrl+Alt+W`).
