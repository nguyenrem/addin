Cửa sổ **Thẻ kanji** cho kiểu note `Japanese_JP-KJ`, `Japanese_VN-KJ`: thêm note cho kanji còn thiếu và điền trường
`Expression` dạng furigana `漢[かん]`. Mở: menu **JP_VN** > **Thẻ kanji: thêm note, điền Expression**.
**Không tự chạy** khi mở Anki: chỉ ghi khi bấm **Ghi**.

**Bảng**: mỗi chữ kanji một dòng: ✓ | Chữ | Note | Expression hiện tại | Expression mới | Trạng thái.
- Chữ lấy từ tên file trong collection.media (file tên đúng một chữ Hán, vd `漢.gif`, `漢.svg` của tao_gif_kanji;
  bỏ `漢_zh.gif`, `漢_tw.gif`, `漢字.gif`, kana, `々`, bộ thủ `⺉`…) và từ note đã có (chữ kanji đầu tiên của `Japan`).
- Note: `JP_KJ ✓` có note, `✓×2` hai note, `＋` chưa có (Ghi thêm note: `Japan` = chữ, `Expression`, tag, bộ),
  `＋tag` note thiếu tag (Ghi gắn), `–` chữ trong `bo_qua`.
- **Hiện**: Cần làm / Mọi chữ | ＋ Thiếu note / tag, Sẽ điền, Sẽ sửa, Không có cách đọc, ✓ Đã đúng | ✎ Chọn tay,
  Đang tích. **Tìm**: lọc theo chữ, Expression, cách đọc.
- Bấm tiêu đề ✓: tích / bỏ tích mọi dòng đang hiện. Dòng có việc được tích sẵn (trừ dòng không có cách đọc).
- Phím trong bảng: `1`–`9` chọn cách đọc thứ n, `Space` tích / bỏ tích các dòng đang chọn, `Delete` về đề xuất.
  Nhấp đúp: gõ tay.
- Khung phải: furigana xem trước, GIF nét (nếu có), các cách đọc (★ = cách pykakasi chọn), ô gõ tay, ↺ Đề xuất.
- **Ghi N dòng → M note**: mọi note của các chữ đã tích nhận `Expression` mới, một bước hoàn tác (Edit > Undo).
  Add-on Đồng bộ thẻ tương ứng thấy JP_KJ và VN_KJ cùng giá trị nên không báo lệch.

**Expression mới** (furigana.py), như **Python Fill > Furigana** của TextToImageWebAPI (`language_tools.py`):
- Chưa có `[ ]`: furigana pykakasi từ `Japan` → `漢[かん]`; câu dài: `高[たか]いビルが 多[おお]くなって 木[き]が 少[すく]なくなりました`.
- Đã có `[ ]` (ô **quy_tac**): `giu` (mặc định, như code cũ) = giữ, chỉ sửa dấu cách; `lai` = điền lại từ `Japan`.
- **Dấu cách** (như code cũ, cả ô gõ tay): một dấu cách trước mỗi cụm `kanji[…]` đứng sau chữ khác (kana, `]`,
  chữ Latinh, dấu câu); không thêm ở đầu chuỗi, không chen giữa hai kanji. Thiếu dấu cách thì Anki đặt furigana lên
  cả `お茶`. Vd `お茶[ちゃ]` → `お 茶[ちゃ]`, `前[まえ]の日[ひ]` → `前[まえ]の 日[ひ]`, `日本[にほん]語[ご]` → `日本[にほん] 語[ご]`,
  `漢[かん]` giữ nguyên. Thẻ kanji (`Japan` một chữ) → `漢[かん]`, không có dấu cách. Chỉ khác dấu cách: "Sẽ sửa dấu cách".
- Mỗi chữ có nhiều cách đọc (`人`: にん / ひと / じん), `Expression` chỉ ghi một. pykakasi (như code cũ) lấy cách đầu
  trong từ điển của nó, có khi không phải cách hay dùng: `人[にん]`, `生[なま]`, `書[かき]`, `行[ぎょう]`. Đổi: chọn dòng,
  bấm nút cách đọc ở khung phải hoặc phím 1–9 (★ = cách pykakasi chọn).
- Khác code cũ: chữ kanji một mình (không có kana) code cũ coi là tiếng Trung → pinyin; ở đây luôn là furigana.
- pykakasi không biết chữ mở rộng (`𠂊`, `㐬`…) → "Không có cách đọc", gõ tay.

| Khoá | Ý nghĩa |
|---|---|
| `quy_tac` | `giu` / `lai`, chọn ở cửa sổ (tự lưu). |
| `truong_expression` | Trường nhận furigana (mặc định `Expression`). |
| `bo_qua` | Chữ không thêm note, vd `"𠂊𠆢"` (xoá note của chữ đó mà không muốn nó được thêm lại). |
| `loai` | Mỗi dòng một kiểu note: `kieu_note`, `truong` (trường chứa chữ, `Japan`), `tag` (gắn vào note mới / note thiếu tag; add-on Tìm tương ứng tìm thẻ kanji theo tag này), `bo` (bộ của note mới, chưa có thì tạo). |

Thư viện kèm trong `vendor/`: pykakasi 2.3.0 (GPLv3+), jaconv, deprecated, wrapt.
