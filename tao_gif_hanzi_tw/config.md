**Tạo GIF nét chữ Hán tiếng Đài Loan**: tạo GIF thứ tự nét cho chữ phồn thể theo chuẩn của Bộ Giáo
dục Đài Loan rồi điền vào `Image_TW-1` (note type không có trường đó thì điền `Image_TW`). Cùng cách
làm với add-on tiếng Nhật `tao_gif_kanji` và tiếng Trung `tao_gif_hanzi`.

**Mở cửa sổ "GIF Đài Loan"**

- Một note: bấm nút **GIF Đài Loan** bên phải nút *Preview* của trình sửa thẻ (Browser, Add, Edit).
  Nút chỉ hiện khi note có trường `Image_TW-1` hoặc `Image_TW`.
- Nhiều note: chọn các note trong Browser rồi bấm **Notes > GIF Đài Loan (…)…**, hoặc chuột phải,
  hoặc phím tắt (mặc định `Ctrl+Alt+W`).

**Trong cửa sổ**: giống add-on tiếng Nhật. Bảng note bên trái (trạng thái *Sẽ điền*, *Sẽ ghi đè*,
*Đã đúng*…), GIF động từng chữ bên phải, **Chạy** để tạo file còn thiếu rồi điền tất cả note đã tích
trong một lần (hoàn tác bằng Edit > Undo), **Dừng** để dừng sau chữ đang làm.

**Nét chữ**

- Lấy từ dữ liệu nét của Bộ Giáo dục Đài Loan (教育部「常用國字標準字體筆順學習網」), qua bản chép
  g0v/zh-stroke-data trên GitHub. Tự dạng và thứ tự nét theo chuẩn Đài Loan, có chữ khác chuẩn Trung
  Quốc đại lục (ví dụ 這: đại lục 10 nét, Đài Loan 11 nét). Chữ không có trong dữ liệu thì bỏ qua, các
  chữ khác vẫn được điền.
- Nét được tô theo hình viền thật của chữ (kiểu bút lông): nét đang viết màu cam hiện dần dọc theo
  đường giữa nét, nét đã xong màu xám đậm, khung cuối đủ chữ.
- Mỗi chữ có hai file trong `collection.media`, đuôi `_tw` để không trùng file tiếng Nhật / Trung
  cùng chữ:
  - `說_tw.svg`: chữ tô đen với số thứ tự nét (như SVG KanjiVG), kèm dữ liệu nét để tạo lại GIF
    không cần mạng;
  - `說_tw.gif`: GIF thứ tự nét.
- Trường đích được ghi thành `<img src="說_tw.svg"><img src="說_tw.gif">…`.

**Cách lấy chữ**

- Lấy ở trường nguồn đầu tiên có nội dung: mặc định `Taiwan`, rồi `Taiwanese`, `Traditional`. Đặt
  tên trường khác thì sửa `truong_nguon` / `truong_dich` bên dưới.
- Thẻ HTML, phần trong ngoặc vuông (`臺灣[tái wān]`, `[sound:…]`) bị bỏ.
- Mỗi chữ Hán lấy một lần, theo thứ tự. Chữ Latin, số, dấu câu, chú âm (ㄅㄆㄇ) bị bỏ.

| Khoá | Ý nghĩa |
|---|---|
| `truong_nguon` | Danh sách trường nguồn; lấy trường đầu tiên có chữ. |
| `truong_dich` | Danh sách trường đích; điền trường đầu tiên mà note có. |
| `bo_qua` | Các chữ không làm ảnh, ví dụ `"一二三"`. |
| `kich_thuoc` | Cạnh GIF tính bằng pixel, 100–600 (mặc định 300). |
| `ms_moi_net` | Thời gian vẽ một nét, 100–5000 ms (mặc định 600). Mỗi khung dài 40 ms. |
| `ms_giu_cuoi` | Thời gian giữ khung cuối (đủ nét), 500–10000 ms (mặc định 2000). |
| `ghi_de_gif` | Ô *Tạo lại GIF đã có*: `true` thì tạo lại và ghi đè GIF đã có. |
| `chi_dien_trong` | Ô *Chỉ điền khi … đang trống*: `true` thì giữ nguyên trường đích đã có nội dung khác. |
| `phim_tat` | Phím tắt mở cửa sổ trong Browser; `""` là không dùng phím tắt. |

Hai ô tích trong cửa sổ tự lưu vào đây.

Dữ liệu nét © Bộ Giáo dục Đài Loan (https://stroke-order.learningweb.moe.edu.tw), dùng cho việc học
cá nhân.
