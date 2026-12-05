**tag_jp_vn** / **tag_vn_jp**: tag của 2 loại thẻ (mặc định `JP_VN` và `VN_JP`).

**dieu_kien**: điều kiện chọn thẻ gốc, viết theo cú pháp tìm kiếm của Anki.
Mặc định `(rated:1:1 or rated:1:2)` = hôm nay bấm Again hoặc Hard.

**truong_ghep**: tên các trường dùng để ghép cặp. Hai thẻ là một cặp khi có ít nhất
một trường trùng nhau, và không trường nào cả hai cùng có dữ liệu mà lại khác nhau.
Trường có `[sound:...]` được so theo tên file.

**chieu**: chiều tìm lần trước (`jp_vn` hoặc `vn_jp`), add-on tự lưu.

**on_dieu_kien**: điều kiện của tab "Đã ôn hôm nay", mặc định `rated:1`.

**thu_muc_xuat**: thư mục ghi file xuất (trống = Desktop).

**nhom_xuat**: các khoảng [từ, đến, tên file] theo **tieu_chi_xuat**; `null` ở "đến" = không giới hạn.
Mặc định 0–9 → `0.txt`, 10–19 → `10.txt`, từ 20 → `20.txt`.

**tieu_chi_xuat**: chia file theo `reps` (tổng số lần ôn), `again_hom_nay` (số lần bấm Again hôm nay,
tức rated:1:1) hoặc `again_tong` (số lần bấm Again từ trước tới nay). Note có nhiều thẻ thì lấy thẻ có số lớn nhất.

**tuy_chon_xuat**: các ô tích giống hộp Export của Anki (html, tags, deck, notetype, guid).

Dùng: menu **JP_VN** trên thanh menu chính. Mọi thứ trên chỉnh ngay trong cửa sổ, lần sau tự nhớ.
