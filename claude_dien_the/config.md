**Đăng nhập**: không cần sửa gì ở đây. Mở cửa sổ "Điền thẻ bằng Claude...", bấm **Đăng nhập** ở dòng đầu:
trình duyệt mở trang Claude Console, đăng nhập rồi bấm Authorize là xong (add-on dùng CLI chính thức
`ant` trong thư mục bin). Bấm Chạy khi chưa đăng nhập thì add-on tự mở bước này.

**api_key**: chỉ dùng nếu không muốn đăng nhập bằng trình duyệt; nhập qua nút "Dùng API key…" cho tiện.
Key tạo ở https://platform.claude.com/settings/keys, lưu dạng chữ thường trong meta.json: đừng chia sẻ file đó.

**model**: mặc định `claude-opus-5-5`. Rẻ hơn: `claude-sonnet-5-5` hoặc `claude-haiku-5-5`. Đổi được ngay trong cửa sổ.

**effort**: `low` / `medium` / `high` / `xhigh` / `max`. Cao hơn = phân tích kỹ hơn, chậm và tốn token hơn.

**so_luong_song_song**: số thẻ gửi Claude cùng lúc (1–20). Chọn 20 thẻ và đặt 20 thì cả 20 chạy một lượt. Gặp lỗi 429 (vượt giới hạn tốc độ của tài khoản) thì giảm xuống.

**chi_dien_truong_trong**: `true` = chỉ điền trường đang trống, không ghi đè nội dung đã có.

**phim_tat**: phím tắt mở cửa sổ trong Browser, vd `Ctrl+Alt+L`. Để trống = không dùng phím tắt.

**truong**: các cặp [tên trường, cột tương ứng trong prompt]. Thứ tự ở đây là thứ tự hiện trong cửa sổ.

**truong_chon**: các trường được tích sẵn (add-on tự lưu lựa chọn lần trước). Để trống = tích hết.

Prompt sửa trong tab "Prompt" của cửa sổ; bấm "Lưu prompt" là ghi thẳng vào `prompt.md` (bấm Chạy cũng tự lưu).

Đổi phim_tat thì mở lại Browser để có hiệu lực.
