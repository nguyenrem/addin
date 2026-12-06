**tag_jp_vn** / **tag_vn_jp** / **tag_jp_ls**: tag của 3 loại thẻ cần đối chiếu với nhau (mặc định `JP_VN`,
`VN_JP`, `JP_LS`). Để trống `tag_jp_ls` thì chỉ đối chiếu JP_VN với VN_JP.

Mỗi tag có một tab "thiếu": thẻ không có thẻ tương ứng ở ít nhất một tag khác, cột **Thiếu** ghi tag đó;
và một tab "trùng": các nhóm thẻ trùng nhau trong tag.

**truong_ghep**: tên các trường dùng để ghép cặp. Hai thẻ là một cặp (hoặc là bản trùng,
nếu cùng tag) khi có ít nhất một trường trùng nhau, và không trường nào cả hai cùng có
dữ liệu mà lại khác nhau. Trường có `[sound:...]` được so theo tên file.

**truong_hien_thi**: các trường hiện thành cột trong cửa sổ.

Đổi tag thì khởi động lại Anki để tên trong menu JP_VN cập nhật.
