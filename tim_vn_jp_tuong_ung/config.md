**tag_jp_vn** / **tag_vn_jp**: tag của 2 loại thẻ (mặc định `JP_VN` và `VN_JP`).

**dieu_kien**: điều kiện chọn thẻ gốc, viết theo cú pháp tìm kiếm của Anki.
Mặc định `(rated:1:1 or rated:1:2)` = hôm nay bấm Again hoặc Hard.

**truong_ghep**: tên các trường dùng để ghép cặp. Hai thẻ là một cặp khi có ít nhất
một trường trùng nhau, và không trường nào cả hai cùng có dữ liệu mà lại khác nhau.
Trường có `[sound:...]` được so theo tên file.

**chieu**: chiều tìm lần trước (`jp_vn` hoặc `vn_jp`), add-on tự lưu.

**on_dieu_kien**: điều kiện của tab "Đã ôn hôm nay", mặc định `rated:1`.

**thu_muc_xuat**: thư mục ghi file xuất (trống = Desktop).

**nhom_xuat**: các khoảng [từ, đến, tên file] theo điểm = (rated:1:1 + rated:1:2) / 2 của note (cộng các thẻ cùng note); `null` ở "đến" = không giới hạn.
Khoảng tính cả hai đầu, nhận số lẻ. Mặc định (cũng là nút "Khoảng gợi ý"):
0 → `0.txt`, 0.5 → `1.txt`, 1–1.5 → `2.txt`, 2–3.5 → `3.txt`, từ 4 → `4.txt`.
Điểm càng cao = hôm nay vấp càng nhiều = càng chưa thuộc.

**tuy_chon_xuat**: các ô tích giống hộp Export của Anki (html, tags, deck, notetype, guid).

Dùng: menu **JP_VN** > "Tìm thẻ tương ứng / Thẻ đã ôn hôm nay..." (2 tab). Mọi thứ trên chỉnh ngay trong cửa sổ, lần sau tự nhớ.
