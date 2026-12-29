"""Tab Câu của cửa sổ Tạo bộ thẻ lọc: như tab Tạo thẻ mới (cùng các dòng cấp moi_dong, kèm thẻ tương ứng, ô tách
theo loại) nhưng không kèm thẻ kanji (JP-KJ chỉ lấy từ đơn: tab Tạo thẻ mới), chỉ lấy thẻ của note câu (tag tag_cau_ghep, mặc định 単文, 長文; tab Tạo thẻ
mới thì bỏ các note đó), và mỗi tag câu một bộ riêng trong deck chứa câu (nhom_cau.NhomCauTach), vd
Daily_JP::復習::Filter::5. 単文_長文::単文::JP_08:30, …::5. 単文_長文::長文::JP_08:30 (tab Câu ghi nhớ: ghi_tab). Ô "Ưu tiên tag:" (gõ tag,
cau_uu_tien_tag, mặc định 聴解 Video): thẻ của câu mang tag được chọn trước, tag đứng trước ưu tiên hơn, thiếu mới lấy
câu khác. Config: các khoá
cau_* như moi_* của tab Tạo thẻ mới.
Độc lập với tab Tạo thẻ mới (trừ các dòng cấp moi_dong): nút "◇ Câu" (cau_vn_lq_so) = số từ gợi ý mỗi chữ kanji trên
thẻ câu của các bộ tab này tạo (tu_lien_quan.chay_cau, mỗi lần Build / Rebuild), nút ★ cạnh bên = cách chọn các từ đó
(cau_kj_lien_quan, cau_kj_phu_am, cau_kj_uu_tien_he_thong, cau_kj_uu_tien_co); chưa đặt thì mặc định. Nút
"Ngữ cảnh ±n câu" (cau_ngc_so, ngu_canh.NutNguCanh) = số câu cùng mondai mỗi phía ở mặt sau thẻ câu nghe; Build
ghi số đó vào mẫu thẻ (mọi thẻ câu nghe theo, máy tính và AnkiDroid)."""

from .hop_thoai_chung import VIEC_CAU
from .loai import thoat
from .nhom_cau import NhomCauTach
from .tab_the_moi import TabTheMoi


class TabCau(TabTheMoi):
    TIEN_TO = "cau"
    VIEC = VIEC_CAU
    UU_TIEN = True
    CO_DAN = False  # bộ JP_KJ từ danh sách: ở tab Tạo thẻ mới
    CO_KANJI = False  # JP-KJ chỉ lấy từ đơn, câu không có
    GOI_Y_RIENG = True  # ★ / ◇ riêng: từ gợi ý trên thẻ câu (cau_vn_lq_so, cau_kj_*)
    NGU_CANH = True  # nút Ngữ cảnh ±n câu (cau_ngc_so)

    def _nhom_cau(self, c):
        return NhomCauTach(c)

    def _loc(self):
        """Chỉ thẻ của note mang một tag câu; không có tag câu nào trong config: không thẻ nào."""
        tags = self.nhom_cau.tag_ghep
        return "(" + " OR ".join(f'"tag:{thoat(t)}"' for t in tags) + ")" if tags else "-deck:*"
