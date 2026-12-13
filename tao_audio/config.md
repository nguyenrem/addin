**khoa_google**: đường dẫn file khoá service account (JSON) của Google Cloud. Để trống = dùng hồ sơ Google đang chọn
của TextToImageWebAPI (`%APPDATA%\TextToImageWebAPI\settings.json`). Chọn file ngay trong cửa sổ bằng nút
"Chọn file khoá…". Đừng chia sẻ file khoá.

**giong**: giọng đọc theo ngôn ngữ (`english`, `japanese`, `vietnamese`, `chinese`). Đổi được trong cửa sổ; bấm
"Tải danh sách giọng" để lấy đủ giọng của Google. Giọng Standard rẻ nhất (4 triệu kí tự miễn phí mỗi tháng).

**khoang_lang**: số giây im lặng cuối mỗi file (như web app, mặc định 1.0). **toc_do**: tốc độ đọc 0.5–2.0.

**song_song**: số file gọi Google cùng lúc. **request_moi_phut**: trần số lần gọi mỗi phút (hạn mức của Google);
gặp lỗi 429 thì giảm.

**phim_tat**: phím tắt mở cửa sổ trong Browser, vd `Ctrl+Alt+A`. Để trống = không dùng. Đổi thì mở lại Browser.

**kieu_note**: trường audio của từng kiểu note.
- `ten`: tên kiểu note (một hoặc danh sách); `tien_to`: tiền tố tên file mới (`JP`, `EN`…).
- `truong`: mỗi dòng `audio` = trường ghi `[sound:]`, `nguon` = trường lấy chữ để đọc, `ngon_ngu` = giọng nào đọc,
  `so` = phần số trong tên file:
  - `le`: số lẻ của note, vd `JP-13-12-2026_001.mp3`
  - `chan`: số chẵn (= lẻ + 1), vd `JP-13-12-2026_002.mp3`
  - `le-1`, `le-2`…: bám số lẻ, vd `JP-13-12-2026_001-1.mp3`; `chan-1`… bám số chẵn.

Tên file: `{tiền tố}-{dd-MM-yyyy}_{số}.mp3`, mỗi note một cặp số. Note đã có `[sound:]` đúng mẫu ở một trường audio
thì trường còn trống dùng lại cặp số đó; note chưa có thì lấy cặp số mới theo ngày chọn trong cửa sổ (bỏ qua số đã có
trong media, trong note khác hoặc trong Output Folder của web app — `audioOutputFolder` ở settings.json). File cùng
tên đã có trong media thì không gọi Google, chỉ ghi vào trường. Chỉ ghi vào trường đang trống: trường đã có nội dung
(kể cả ảnh) giữ nguyên.

**bo_chon**: các trường audio đang bỏ tích (`kiểu note::trường`), add-on tự lưu.

Nút loa trên thanh công cụ trình sửa note (Add / Browser / Edit): tạo ngay cho note đang mở, dùng giọng, khoảng lặng,
tốc độ và các trường đang tích đã lưu; note chưa có số thì lấy cặp số mới của hôm nay. Cửa sổ Add: chỉ điền vào
trường, bấm Add mới lưu note.

Kí tự đã gửi Google trong tháng: `user_files/su_dung.json` (con số của web app tính riêng).
