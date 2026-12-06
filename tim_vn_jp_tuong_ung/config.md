**tag_jp_vn** / **tag_vn_jp**: tag của 2 loại thẻ (mặc định `JP_VN` và `VN_JP`).

**dieu_kien**: điều kiện chọn thẻ gốc, viết theo cú pháp tìm kiếm của Anki.
Mặc định `(rated:1:1 or rated:1:2)` = hôm nay bấm Again hoặc Hard.

**truong_ghep**: tên các trường dùng để ghép cặp. Hai thẻ là một cặp khi có ít nhất
một trường trùng nhau, và không trường nào cả hai cùng có dữ liệu mà lại khác nhau.
Trường có `[sound:...]` được so theo tên file.

**chieu**: chiều tìm lần trước (`jp_vn` hoặc `vn_jp`), add-on tự lưu.

**moi_dieu_kien**: điều kiện của tab "Thẻ Mới", mặc định `is:new`.

**moi_thu_tu**: chọn thẻ nào trước: `due` (thứ tự trong deck), `cu` (thêm vào trước), `ngau_nhien`.

**moi_dong**: các dòng của tab "Thẻ Mới", mỗi dòng `[khoá, câu tìm]`. Mặc định: N2, N3, N4, N5
(theo tag, mọi deck) và "N2-N3 không tag cấp" / "N4-N5 không tag cấp" (thẻ trong deck đó không có
tag N2..N5). Mỗi dòng luôn được tách thành 2 cột JP_VN và VN_JP. Thêm dòng (vd `["N1", "\"tag:N1\""]`) tuỳ ý.

**moi_so_luong**: số thẻ lấy theo khoá dòng và loại, vd `{"N2": {"JP_VN": 0, "VN_JP": 10}}`; add-on tự lưu.
Thẻ đã thuộc dòng trên thì dòng dưới không lấy lại; tất cả gom vào một bộ thẻ lọc.

**moi_so_luong_suspend**: như trên nhưng cho bảng thẻ suspend (ưu tiên): các thẻ được chọn
được bỏ suspend rồi gom vào một bộ thẻ lọc riêng (tên bắt đầu bằng "Suspend").

**on_dieu_kien**: điều kiện của tab "Nghe", mặc định `rated:1`.

**thu_muc_xuat**: thư mục ghi file xuất (trống = Desktop).

**nhom_xuat**: các khoảng [từ, đến, tên file, ý nghĩa] theo điểm = (rated:1:1 + rated:1:2) / 2 của note (cộng các thẻ cùng note); `null` ở "đến" = không giới hạn.
Khoảng tính cả hai đầu, nhận số lẻ. Mặc định (cũng là nút "Khoảng gợi ý"):
0–0.5 → `0.txt`, 1–1.5 → `1.txt`, 2–3.5 → `2.txt`, từ 4 → `3.txt`.
Điểm càng cao = hôm nay vấp càng nhiều = càng chưa thuộc.

**tuy_chon_xuat**: các ô tích giống hộp Export của Anki (html, tags, deck, notetype, guid).

Dùng: menu **JP_VN** > "Thẻ mới / Nghe / Tìm thẻ tương ứng..." (3 tab). Mọi thứ trên chỉnh ngay trong cửa sổ, lần sau tự nhớ.
