**Tạo GIF nét chữ Hán tiếng Trung**: tạo GIF thứ tự nét cho chữ Hán rồi điền vào `Image_ZH-1`
(note type không có trường đó thì điền `Image_ZH`). Cùng cách làm với add-on tiếng Nhật `tao_gif_kanji`.

**Mở cửa sổ "GIF Trung"**

- Một note: bấm nút **GIF Trung** bên phải nút *Preview* của trình sửa thẻ (Browser, Add, Edit). Nút
  chỉ hiện khi note có trường `Image_ZH-1` hoặc `Image_ZH`.
- Nhiều note: chọn các note trong Browser rồi bấm **Notes > GIF Trung (…)…**, hoặc chuột phải, hoặc
  phím tắt (mặc định `Ctrl+Alt+H`).

**Trong cửa sổ**: giống add-on tiếng Nhật. Bảng note bên trái (trạng thái *Sẽ điền*, *Sẽ ghi đè*,
*Đã đúng*…), GIF động từng chữ bên phải, **Chạy** để tạo file còn thiếu rồi điền tất cả note đã tích
trong một lần (hoàn tác bằng Edit > Undo), **Dừng** để dừng sau chữ đang làm.

**Nét chữ**

- Lấy từ Make Me a Hanzi (gói hanzi-writer-data trên jsDelivr): thứ tự nét chuẩn Trung Quốc đại lục,
  có cả giản thể lẫn phồn thể. Chữ không có trong dữ liệu thì bỏ qua, các chữ khác vẫn được điền.
- Nét được tô theo hình viền thật của chữ (kiểu bút lông): nét đang viết màu cam hiện dần dọc theo
  đường giữa nét, nét đã xong màu xám đậm, khung cuối đủ chữ.
- Mỗi chữ có hai file trong `collection.media`, đuôi `_zh` để không trùng file tiếng Nhật cùng chữ:
  - `这_zh.svg`: chữ tô đen với số thứ tự nét (như SVG KanjiVG), kèm dữ liệu nét để tạo lại GIF
    không cần mạng;
  - `这_zh.gif`: GIF thứ tự nét.
- Trường đích được ghi thành `<img src="这_zh.svg"><img src="这_zh.gif">…`.

**Cách lấy chữ**

- Lấy ở trường nguồn đầu tiên có nội dung (mặc định `Chinese`).
- Thẻ HTML, phần trong ngoặc vuông (`汉字[hàn zì]`, `[sound:…]`) bị bỏ.
- Mỗi chữ Hán lấy một lần, theo thứ tự. Chữ Latin, số, dấu câu bị bỏ.

| Khoá | Ý nghĩa |
|---|---|
| `truong_nguon` | Danh sách trường nguồn; lấy trường đầu tiên có chữ. |
| `truong_dich` | Danh sách trường đích; điền trường đầu tiên mà note có. |
| `bo_qua` | Các chữ không làm ảnh, ví dụ `"一二三"`. |
| `kich_thuoc` | Cạnh GIF tính bằng pixel, 100–600 (mặc định 300). |
| `ms_moi_net` | Thời gian vẽ một nét, 100–5000 ms (mặc định 600). Mỗi khung dài 40 ms. |
| `ms_giu_cuoi` | Thời gian giữ khung cuối (đủ nét), 500–10000 ms (mặc định 2000). |
| `ghi_de_gif` | Ô *Tạo lại GIF đã có*: `true` thì tạo lại và ghi đè GIF đã có. |
| `chi_dien_trong` | Ô *Chỉ điền khi … đang trống*: `true` thì giữ nguyên trường đích đã có nội dung khác (ví dụ ảnh dán tay từ web). |
| `phim_tat` | Phím tắt mở cửa sổ trong Browser; `""` là không dùng phím tắt. |

Hai ô tích trong cửa sổ tự lưu vào đây.

Dữ liệu nét: Make Me a Hanzi (https://github.com/skishore/makemeahanzi), giấy phép Arphic Public
License.
