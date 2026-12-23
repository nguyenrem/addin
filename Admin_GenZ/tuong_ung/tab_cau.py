"""Tab Câu của cửa sổ Tạo bộ thẻ lọc: như tab Tạo thẻ mới (cùng các dòng cấp moi_dong, kèm thẻ tương ứng, ô tách
theo loại, kèm thẻ kanji, ✎ KJ) nhưng chỉ lấy thẻ của note câu (tag tag_cau_ghep, mặc định 単文, 長文; tab Tạo thẻ
mới thì bỏ các note đó), và mỗi tag câu một bộ riêng trong deck chứa câu (nhom_cau.NhomCauTach), vd
Daily_JP::復習::Filter::単文_長文::単文::JP_Câu_08:30, …::単文_長文::長文::JP_Câu_08:30. Ô "聴解 / Video lên trước"
(cau_uu_tien, cau_uu_tien_tag): thẻ của câu nghe / có video được chọn trước, thiếu mới lấy câu khác. Config: các khoá
cau_* như moi_* của tab Tạo thẻ mới."""

from .hop_thoai_chung import VIEC_CAU
from .loai import thoat
from .nhom_cau import NhomCauTach
from .tab_the_moi import TabTheMoi


class TabCau(TabTheMoi):
    TIEN_TO = "cau"
    VIEC = VIEC_CAU
    UU_TIEN = True
    CO_DAN = False  # bộ JP_KJ từ danh sách: ở tab Tạo thẻ mới

    def _nhom_cau(self, c):
        return NhomCauTach(c)

    def _loc(self):
        """Chỉ thẻ của note mang một tag câu; không có tag câu nào trong config: không thẻ nào."""
        tags = self.nhom_cau.tag_ghep
        return "(" + " OR ".join(f'"tag:{thoat(t)}"' for t in tags) + ")" if tags else "-deck:*"
