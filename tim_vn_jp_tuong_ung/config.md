**tag_jp_vn** / **tag_vn_jp** / **tag_jp_ls**: tag của 3 loại thẻ (mặc định `JP_VN`, `VN_JP`, `JP_LS`).
Để trống `tag_jp_ls` thì bỏ loại JP_LS ở mọi tab.

**dieu_kien**: ô điều kiện đầu của tab "Tìm + Tạo" (chọn thẻ gốc), viết theo cú pháp tìm kiếm của Anki.
Mặc định `(rated:1:1 or rated:1:2)` = hôm nay bấm Again hoặc Hard. Mẫu "Tất cả thẻ" = để trống = mọi thẻ của
loại gốc, không lọc gì.

**dieu_kien_them**: các ô điều kiện thêm (nút "+ Thêm điều kiện"), mỗi ô `["and" hoặc "or", điều kiện]`, vd
`[["and", "tag:N2"], ["or", "rated:1:1"]]`. Gộp từ trên xuống, mỗi ô nối với cả phần phía trên nó:
`((ô đầu) and (tag:N2)) or (rated:1:1)`. Ô trống bị bỏ qua; add-on tự lưu.

**truong_ghep**: tên các trường dùng để ghép cặp. Hai thẻ là một cặp khi có ít nhất
một trường trùng nhau, và không trường nào cả hai cùng có dữ liệu mà lại khác nhau.
Trường có `[sound:...]` được so theo tên file.

**tim_goc**: tab "Tìm + Tạo": loại gốc lần trước, vd `"JP_VN"`, hoặc `"*"` = **Mọi loại**; add-on tự lưu
(thay khoá cũ `chieu`). Các loại cần tìm mặc định là mọi loại còn lại (đổi loại gốc thì tích lại cả).
Mọi loại: thẻ thoả điều kiện của mọi loại, mỗi thẻ tìm thẻ tương ứng ở các loại đang tích khác loại của nó, gộp
chung (JP_VN → VN_JP + JP_LS, VN_JP → JP_VN + JP_LS, JP_LS → JP_VN + VN_JP); vd điều kiện "Đã ôn hôm nay" rồi
Tạo bộ thẻ lọc > "Thẻ JP_VN + VN_JP + JP_LS tương ứng" = mặt kia của mọi thẻ đã ôn hôm nay, trong một bộ lọc.
Menu "Tạo bộ thẻ lọc…" luôn theo đúng loại gốc / các loại đang tích: từng loại tương ứng, tất cả, thẻ gốc,
thẻ gốc kèm thẻ tương ứng, thẻ gốc không có cặp, theo điểm.

**moi_dieu_kien**: điều kiện của tab "Thẻ Mới", mặc định `is:new`.

**moi_thu_tu**: chọn thẻ nào trước: `due` (thứ tự trong deck), `cu` (thêm vào trước), `ngau_nhien`.

**moi_loai**: các ô tích "Loại" của tab "Thẻ Mới": `[]` = mọi loại, hoặc vd `["JP_VN", "JP_LS"]`
(chỉ lấy các loại đó, cột loại khác bị ẩn).

**moi_dong**: các dòng của tab "Thẻ Mới", mỗi dòng `[khoá, câu tìm]`. Mặc định: N2, N3, N4, N5
(theo tag, mọi deck) và "N2-N3 khác" / "N4-N5 khác" (thẻ trong deck đó không có
tag N2..N5). Mỗi dòng luôn được tách thành các cột JP_VN, VN_JP, JP_LS. Thêm dòng (vd `["N1", "\"tag:N1\""]`) tuỳ ý.
Thẻ JP_LS nằm chung một deck nên không khớp các dòng theo deck: thẻ JP_LS thuộc một dòng khi chính nó khớp, hoặc
thẻ JP_VN tương ứng của nó (ghép theo **truong_ghep**) khớp câu tìm của dòng.

**moi_so_luong**: số thẻ lấy theo khoá dòng và loại, vd `{"N2": {"JP_VN": 0, "VN_JP": 10, "JP_LS": 5}}`; add-on tự lưu.
Thẻ đã thuộc dòng trên thì dòng dưới không lấy lại; tất cả gom vào một bộ thẻ lọc.

**moi_lay_het**: các ô đang tích lấy hết (cột ô tích cạnh cột Lấy: lấy mọi thẻ của ô, bỏ qua số),
vd `{"N5": ["JP_VN", "VN_JP"]}`; add-on tự lưu. Ô tích trên tiêu đề cột đó = tích / bỏ cả cột.

**diem_…**: tab "Theo điểm" (cùng các dòng `moi_dong`, cũng gom vào một bộ thẻ lọc), add-on tự lưu:
`diem_ngay` = lấy thẻ đã ôn trong chừng ấy ngày (1 = hôm nay, như `rated:1`), điểm cũng tính trong chừng ấy ngày;
`diem_dieu_kien` = điều kiện thêm (không bắt buộc); `diem_tu` / `diem_den` = khoảng điểm (`null` = 0 / không giới hạn),
điểm tính riêng từng thẻ theo công thức ở **nhom_xuat**; `diem_thu_tu`: `diem` (điểm cao trước) hoặc như `moi_thu_tu`;
`diem_loai`, `diem_so_luong`, `diem_lay_het`: như `moi_loai`, `moi_so_luong`, `moi_lay_het` (dòng của JP_LS cũng theo thẻ JP_VN tương ứng). Nút chọn nhanh khoảng điểm lấy từ **nhom_xuat**.

**on_dieu_kien**: điều kiện của tab "Nghe", mặc định `rated:1`.

**thu_muc_xuat**: thư mục ghi file xuất (trống = Desktop).

**nhom_xuat**: các khoảng [từ, đến, tên file, ý nghĩa] theo điểm của note (cộng các thẻ cùng note);
`null` ở "đến" = không giới hạn. Khoảng tính cả hai đầu, nhận số lẻ.

Điểm = số lần Again + 0.5 × số lần Hard, +1 nếu lần bấm cuối hôm nay vẫn là Again (chưa nhớ ra).
Ví dụ: chỉ Hard = 0.5; Again rồi Easy = 1; Again rồi thôi = 2; Again, Again = 3; Again ×4 = 5.
Điểm càng cao = hôm nay quên càng nhiều = càng chưa thuộc. Mặc định (cũng là nút "Khoảng gợi ý"):
0–1 → `0.txt`, 1.5–2 → `1.txt`, 2.5–4 → `2.txt`, từ 4.5 → `3.txt`.

**cach_tinh_diem**: add-on tự đặt; dùng để đổi khoảng của cách tính cũ `(Again + Hard) / 2` sang khoảng mới.

**tuy_chon_xuat**: các ô tích giống hộp Export của Anki (html, tags, deck, notetype, guid).

Tên bộ thẻ lọc tạo ra = tác vụ + loại (JP = JP_VN, VN = VN_JP, LS = JP_LS) + cấp / khoảng điểm + giờ tạo, vd
`Mới JP N2-3 08:30`, `Mới JP+LS N4-5 08:35`, `Điểm ≥3 VN N4-5 21:10`, `Nghe 22:00`, `Tìm VN 22:05`, `Tìm VN+LS 22:05`,
`Tìm JP gốc 0-2 22:06`. Tìm từ Mọi loại thì có chữ `chéo`: `Tìm chéo JP+VN+LS 22:07` (thẻ tương ứng),
`Tìm chéo JP+VN+LS kèm gốc 22:07`; chỉ thẻ gốc: `Tìm JP+VN+LS gốc 22:07`.
Khoảng điểm trùng một khoảng chia file (nút chọn nhanh) thì kèm tên file: `Điểm 2.txt 2.5-4 JP N2-5`;
mọi điểm: `Điểm tất cả …`. Mọi ô có lấy đều tích lấy hết thì thêm `hết`: `Mới JP N2-5 hết 08:31`.

Dùng: menu **JP_VN** > "Thẻ mới / Tìm + Tạo / Theo điểm / Nghe..." (4 tab). Mọi thứ trên chỉnh ngay trong cửa sổ, lần sau tự nhớ.
