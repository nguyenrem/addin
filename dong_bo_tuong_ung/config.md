**Đồng bộ thẻ tương ứng**: các note trong một nhóm có nội dung giống nhau, chỉ khác kiểu note.
Sửa một note thì trường vừa sửa (và tag) được chép sang các note cùng nhóm.

- Sửa ở đâu cũng được: editor (Browser, Add, Edit khi ôn), Find and Replace, import CSV, add-on khác.
- Chép xong gộp vào cùng bước hoàn tác với lần sửa: Ctrl+Z hoàn tác cả nhóm.
- Chỉ chép trường vừa đổi. Trường lệch từ trước để nguyên; sửa ở menu JP_VN > Đồng bộ thẻ tương ứng.
- Nhiều note cùng sửa một trường thành nội dung khác nhau (vd import CSV sửa cả JP_VN lẫn VN_JP):
  lấy note sửa sau cùng, có báo.

**Import CSV đã sửa**

- Xuất: File > Export > Notes in Plain Text, tích "Include unique identifier" (GUID).
- Nhập: File > Import, chọn **Existing notes: Update**.
  - Để "Duplicate": Anki tạo note mới, note cũ không đổi. Add-on báo "note mới trùng" và không ghép.
  - Để "Preserve": Anki không sửa gì.
- Sau khi import, các note tương ứng của note vừa sửa tự cập nhật.

**Các khoá**

- `tu_dong`: `true` = tự đồng bộ khi sửa. Bật tắt nhanh ở menu JP_VN > Tự đồng bộ khi sửa.
  Bật lại thì những sửa lúc tắt không lan; chúng hiện là chỗ lệch trong hộp thoại.
- `nhom`: mỗi dòng một nhóm.
  - `tags`: các tag loại; mỗi nhóm một note mỗi tag. Thứ tự tag = thứ tự ưu tiên khi hai note sửa cùng giây.
  - `truong_ghep`: trường để ghép các note thành nhóm, giống add-on Tìm tương ứng.
    Hai note ghép được khi chung ít nhất một trường ghép và không trường ghép nào lệch.
    Media so theo tên file.
  - Nhóm đã ghép thì nhớ theo id note: sửa cả trường ghép (vd Audio_JP) vẫn lan đúng.
  - Note mới (thêm, import) tự ghép vào nhóm còn thiếu tag của nó.
  - Note mới trùng note đã có cùng tag thì đứng riêng, có báo.
- `dong_bo_tag`: `true` = đồng bộ cả tag. Không bao giờ chép các tag trong `tags` của các nhóm (và tag con).
- `tag_rieng`: tag không chép (mặc định `leech`, `marked`: của riêng từng note).
- `truong_bo_qua`: tên các trường không chép, vd `["Note_"]`.

**Hộp thoại** (menu JP_VN > Đồng bộ thẻ tương ứng)

- Mỗi dòng: một trường đang khác nhau giữa các note cùng nhóm.
- Bấm ô để lấy bản đó (xanh), hoặc chọn ở ô "Lấy bản" rồi Áp:
  - JP_VN / VN_JP / ...: lấy bản của note đó.
  - Không rỗng: chỉ một bản có nội dung, các bản kia trống.
  - Sửa sau cùng: note sửa gần nhất.
  - Đa số: bản nhiều note giống nhất.
- Mở hộp thoại thì các dòng "Không rỗng" được chọn sẵn.
- Ghi: chép bản đã chọn sang các note còn lại, một bước hoàn tác.

Ảnh chụp nội dung lần đồng bộ gần nhất lưu ở `user_files/<tên hồ sơ>.json`.
Xoá file này thì lần mở sau add-on chụp lại từ đầu, không chép gì.
