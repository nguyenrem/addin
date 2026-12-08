Cửa sổ **Thẻ kanji** cho kiểu note `Japanese_JP-KJ`, `Japanese_VN-KJ`: thêm note cho kanji còn thiếu, điền trường
`Expression` dạng furigana `漢[かん]` và đủ âm On / Kun (`Onyomi` / `Kunyomi`). Mở: menu **JP_VN** > **Thẻ kanji: thêm
note, điền Expression, âm On/Kun**. **Không tự chạy** khi mở Anki: chỉ ghi khi bấm **Ghi**.

**Bảng**: mỗi chữ kanji một dòng: ✓ | Chữ | Note | Expression hiện tại | Expression mới | Âm On / Kun | Trạng thái.
- Chữ lấy từ tên file trong collection.media (file tên đúng một chữ Hán, vd `漢.gif`, `漢.svg` của tao_gif_kanji;
  bỏ `漢_zh.gif`, `漢_tw.gif`, `漢字.gif`, kana, `々`, bộ thủ `⺉`…) và từ note đã có (chữ kanji đầu tiên của `Japan`).
- Note: `JP_KJ ✓` có note, `✓×2` hai note, `＋` chưa có (Ghi thêm note: `Japan` = chữ, `Expression`, âm On / Kun,
  tag, bộ), `＋tag` note thiếu tag (Ghi gắn), `–` chữ trong `bo_qua`.
- Âm On / Kun: số âm thẻ sẽ hiện, vd `＋ On 2 · Kun 3` (＋ = Ghi điền), `–` = không có dữ liệu; rê chuột: đủ các âm.
- **Hiện**: Cần làm / Mọi chữ | ＋ Thiếu note / tag, Sẽ điền, Sẽ sửa, Không có cách đọc, ＋ Âm On/Kun, Không có âm
  On/Kun, ✓ Đã đúng | ✎ Chọn tay, Đang tích. **Tìm**: lọc theo chữ, Expression, cách đọc, âm On / Kun.
- Bấm tiêu đề ✓: tích / bỏ tích mọi dòng đang hiện. Dòng có việc được tích sẵn (trừ dòng không có cách đọc mà cũng
  không có âm để điền).
- Phím trong bảng: `1`–`9` chọn cách đọc thứ n, `Space` tích / bỏ tích các dòng đang chọn, `Delete` về đề xuất.
  Nhấp đúp: gõ tay.
- Khung phải: furigana xem trước, GIF nét (nếu có), âm On / Kun như trên thẻ, các cách đọc (★ = cách pykakasi
  chọn), ô gõ tay, ↺ Đề xuất.
- Ô **Ghi** (tự lưu): `Expression + âm On/Kun` (mặc định) | `chỉ Expression` | `chỉ âm On/Kun` (chỉ điền âm cho note
  đã có: không đổi Expression, không thêm note / tag).
- **Ghi N dòng → M note**: làm việc của các dòng đã tích, một bước hoàn tác (Edit > Undo). Add-on Đồng bộ thẻ tương
  ứng thấy JP_KJ và VN_KJ cùng giá trị nên không báo lệch.

**Âm On / Kun** (am.py, dữ liệu `am_on_kun.tsv` từ KANJIDIC2):
- Mẫu thẻ có sẵn khối Âm On / Kun: JP-KJ mặt sau, VN-KJ mặt trước. Khối này đọc `Onyomi` / `Kunyomi`, hiện **đủ mọi
  âm**, đánh số. Trường trống thì khối không hiện.
- Ghi điền **ô đang trống**; ô đã có giữ nguyên, note kia của cùng chữ lấy cùng giá trị đó.
- Dạng: On katakana, Kun hiragana, nối bằng `、`. Trong Kun, phần sau `.` là okurigana (`い.きる` = 生きる, chữ nhạt),
  `-` là tiền / hậu tố. Vd `人`: On `ジン、ニン`, Kun `ひと、-り、-と`.
- KANJIDIC2 có 6401 / 6419 chữ của JP-KJ. Thiếu 18 chữ, phần lớn là bộ thủ và chữ giản thể (`亻`, `艹`, `关`, `𠂊`…):
  "Không có âm On/Kun", gõ tay trong Browser nếu cần.
- Styling của mẫu thẻ chưa có CSS cho khối này (`.kj-reads`…) thì Ghi thêm một đoạn CSS vào cuối Styling:
  - nhãn On đỏ, Kun xanh, số nhỏ, okurigana nhạt;
  - chỉ thêm 1 lần, cùng bước hoàn tác, không cần đồng bộ toàn bộ;
  - sửa tuỳ ý; còn `.kj-reads` thì không thêm lại.

**Expression mới** (furigana.py), như **Python Fill > Furigana** của TextToImageWebAPI (`language_tools.py`):
- Chưa có `[ ]`: furigana pykakasi từ `Japan` → `漢[かん]`; câu dài: `高[たか]いビルが 多[おお]くなって 木[き]が 少[すく]なくなりました`.
- Đã có `[ ]` (ô **quy_tac**): `giu` (mặc định, như code cũ) = giữ, chỉ sửa dấu cách; `lai` = điền lại từ `Japan`.
- **Dấu cách** (như code cũ, cả ô gõ tay):
  - một dấu cách trước mỗi cụm `kanji[…]` đứng sau chữ khác (kana, `]`, chữ Latinh, dấu câu);
  - không thêm ở đầu chuỗi, không chen giữa hai kanji;
  - thiếu dấu cách thì Anki đặt furigana lên cả `お茶`;
  - vd `お茶[ちゃ]` → `お 茶[ちゃ]`, `前[まえ]の日[ひ]` → `前[まえ]の 日[ひ]`, `日本[にほん]語[ご]` → `日本[にほん] 語[ご]`, `漢[かん]` giữ nguyên;
  - thẻ kanji (`Japan` một chữ) → `漢[かん]`, không có dấu cách;
  - dòng chỉ khác dấu cách: "Sẽ sửa dấu cách".
- `Expression` chỉ ghi một cách đọc (furigana trên chữ); đủ các âm nằm ở khối Âm On / Kun.
  - pykakasi (như code cũ) lấy cách đầu trong từ điển của nó, có khi không phải cách hay dùng: `人[にん]`, `生[なま]`,
    `書[かき]`, `行[ぎょう]`.
  - Đổi: chọn dòng, bấm nút cách đọc ở khung phải hoặc phím 1–9.
  - Không có cách đọc mà dòng vẫn được tích để điền âm: Ghi không đổi `Expression` của note đã có.
- Khác code cũ: chữ kanji một mình (không có kana) code cũ coi là tiếng Trung → pinyin; ở đây luôn là furigana.
- pykakasi không biết chữ mở rộng (`𠂊`, `㐬`…) → "Không có cách đọc", gõ tay.

| Khoá | Ý nghĩa |
|---|---|
| `quy_tac` | `giu` / `lai`, chọn ở cửa sổ (tự lưu). |
| `ghi` | `ca` (Expression + âm On/Kun) / `expr` (chỉ Expression) / `am` (chỉ âm On/Kun), chọn ở cửa sổ (tự lưu). |
| `truong_expression` | Trường nhận furigana (mặc định `Expression`). |
| `truong_on`, `truong_kun` | Trường nhận âm On / Kun (mặc định `Onyomi`, `Kunyomi`); kiểu note không có thì bỏ qua. |
| `bo_qua` | Chữ không thêm note, vd `"𠂊𠆢"` (xoá note của chữ đó mà không muốn nó được thêm lại). |
| `loai` | Mỗi dòng một kiểu note: `kieu_note`, `truong` (trường chứa chữ, `Japan`), `tag` (gắn vào note mới / note thiếu tag; add-on Tìm tương ứng tìm thẻ kanji theo tag này), `bo` (bộ của note mới, chưa có thì tạo). |

Dữ liệu `am_on_kun.tsv`: KANJIDIC2 bản 2026-12-08, (c) Electronic Dictionary Research and Development Group, giấy
phép CC BY-SA 4.0 (https://www.edrdg.org/edrdg/licence.html); chỉ giữ âm On / Kun (`ja_on`, `ja_kun`). Tạo lại từ
bản mới: `python -I tools/tao_am_on_kun.py kanjidic2.xml.gz`.
Thư viện kèm trong `vendor/`: pykakasi 2.3.0 (GPLv3+), jaconv, deprecated, wrapt.
