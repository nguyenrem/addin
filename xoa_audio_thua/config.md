**duoi_audio**: các đuôi file tính là audio. Mặc định `mp3, m4a, wav, ogg, oga, opus, flac, aac, amr, spx, wma, aif, aiff`.
Video (`mp4`, `webm`…) không có trong danh sách nên không bao giờ bị xoá; muốn xoá cả video thừa thì thêm đuôi vào đây.

Dùng: menu **JP_VN** > "Xoá audio không dùng...". Cửa sổ quét thư mục `collection.media`, liệt kê các file audio mà:
- không trường nào của note nào nhắc tới tên file: `[sound:tên file]`, `src=` / `data=` / `href=` của thẻ HTML (cả
  `<audio>`, giải mã `&amp;`, `%20`), `url(…)`, hay tên file audio đứng trơn (bắt rộng hơn Tools › Check Media của Anki),
- mẫu thẻ / CSS của các kiểu note cũng không nhắc tới,
- tên không bắt đầu bằng `_` (Anki coi file `_…` là của mẫu thẻ, luôn giữ).
So tên không phân biệt hoa thường, dạng NFC: thà sót còn hơn xoá nhầm.

Mọi file tích sẵn; bỏ tích file muốn giữ, bấm đúp / "Nghe thử" để nghe trước. Bấm tiêu đề cột để sắp xếp.
Nên đồng bộ mọi máy trước (note mới trên điện thoại chưa đồng bộ thì máy tính chưa thấy).
"Xoá … vào thùng rác…" hỏi lại rồi quét lại lần nữa (file vừa được note dùng thì bỏ qua), chuyển file vào thùng rác
media của Anki. Khôi phục: Tools › Check Media › Restore Deleted; Empty Trash mới xoá hẳn. Lần đồng bộ sau xoá các file
đó cả trên AnkiWeb và điện thoại.
