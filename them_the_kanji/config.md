Thêm toàn bộ kanji có trong collection.media vào kiểu note `Japanese_JP-KJ`, `Japanese_VN-KJ`: mỗi chữ một note,
chỉ điền trường `Japan`. Chữ lấy từ tên file: file tên đúng một chữ Hán, vd `漢.gif`, `漢.svg` (của tao_gif_kanji)
→ `漢`. Bỏ: `漢_zh.gif`, `漢_tw.gif`, `漢字.gif`, kana, `々`, bộ thủ `⺉`…. Chữ đã có note (chữ kanji đầu tiên của
trường) thì bỏ qua → chạy lại chỉ thêm chữ mới. Note có sẵn của 2 kiểu note mà thiếu tag thì được gắn tag. Thêm cả
loạt là một bước, Edit > Undo bỏ được. Thứ tự học thẻ mới theo tùy chọn của bộ (Insertion order).

**tu_dong** (mặc định `true`): mỗi lần mở hồ sơ tự thêm chữ còn thiếu; chỉ báo khi có thêm hoặc có lỗi.
Chạy tay: menu **JP_VN** > **Thêm kanji vào JP_KJ / VN_KJ** (luôn báo kết quả).

**loai**: mỗi dòng một kiểu note nhận kanji:
- `kieu_note`: tên kiểu note;
- `truong`: trường điền chữ kanji (`Japan`); các trường khác để trống;
- `tag`: tag gắn vào note mới (`JP_KJ`, `VN_KJ`: add-on Tìm tương ứng tìm thẻ kanji theo tag này);
- `bo`: bộ của thẻ mới (`Kanji::JP_KJ`, `Kanji::VN_KJ`; chưa có thì tạo).

**bo_qua**: các chữ không thêm, vd `"𠂊𠆢"` (xoá note của chữ đó mà không muốn nó được thêm lại).
