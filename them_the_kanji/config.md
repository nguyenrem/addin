Cửa sổ **Thẻ kanji** cho kiểu note `Japanese_JP-KJ`: thêm note cho kanji còn thiếu, điền trường `Expression` dạng
furigana `漢[かん]` và bộ thủ (`Radical`). Mở: menu **JP_VN** > **Thẻ kanji: thêm note, điền Expression, bộ thủ**.
**Không tự chạy** khi mở Anki: chỉ ghi khi bấm **Ghi**.

**Bảng**: mỗi chữ kanji một dòng: ✓ | Chữ | Note | Expression hiện tại | Expression mới | Bộ thủ | Trạng thái.
- Chữ lấy từ tên file trong collection.media (file tên đúng một chữ Hán, vd `漢.gif`, `漢.svg` của tao_gif_kanji;
  bỏ `漢_zh.gif`, `漢_tw.gif`, `漢字.gif`, kana, `々`, bộ thủ `⺉`…) và từ note đã có (chữ kanji đầu tiên của `Japan`).
- Note: `JP_KJ ✓` có note, `✓×2` hai note, `＋` chưa có (Ghi thêm note: `Japan` = chữ, `Expression`, bộ thủ, tag,
  bộ thẻ), `＋tag` note thiếu tag (Ghi gắn), `–` chữ trong `bo_qua`.
- Bộ thủ: vd `＋ 水 Thủy (85)` (＋ = Ghi điền), `–` = không có dữ liệu.
- **Hiện**: Cần làm / Mọi chữ | ＋ Thiếu note / tag, Sẽ điền, Sẽ sửa, Không có cách đọc, ＋ Bộ thủ, Không có bộ thủ,
  ✓ Đã đúng | ✎ Chọn tay, Đang tích. **Tìm**: lọc theo chữ, Expression, cách đọc, âm On / Kun, bộ thủ.
- Bấm tiêu đề ✓: tích / bỏ tích mọi dòng đang hiện. Dòng có việc được tích sẵn.
- Phím trong bảng: `1`–`9` chọn cách đọc thứ n, `Space` tích / bỏ tích các dòng đang chọn, `Delete` về đề xuất.
  Nhấp đúp: gõ tay.
- Khung phải: furigana xem trước, GIF nét (nếu có), âm On / Kun (KANJIDIC2, chỉ để chọn cách đọc), bộ thủ, các cách
  đọc (★ = đề xuất), ô gõ tay, ↺ Đề xuất.
- Ô **Ghi** (tự lưu): `Expression + bộ thủ` (mặc định) | `chỉ Expression` | `chỉ bộ thủ` (chỉ điền bộ thủ cho note
  đã có: không đổi Expression, không thêm note / tag).
- **Ghi N dòng → M note**: làm việc của các dòng đã tích, một bước hoàn tác (Edit > Undo).

**Bộ thủ** (trường `Radical`):
- Bộ Khang Hy (214 bộ) của chữ theo KANJIDIC2, dạng `dang_bo`, mặc định `{bo} {ten} ({so})`: `海` → `水 Thủy (85)`,
  `語` → `言 Ngôn (149)`, `書` → `曰 Viết (73)`. Tên Hán-Việt: âm "vietnam" của chính chữ bộ trong KANJIDIC2.
- Chữ bộ là dạng gốc (`水`), không phải dạng biến thể khi làm bộ (`氵`): muốn `氵` thì sửa tay trong Browser.
- Ghi điền **ô đang trống**; ô đã có giữ nguyên. 6414 / 6419 chữ có bộ; thiếu `㔾 仝 喻 𠂊 𧒑`.
- Kiểu note không có trường `Radical` thì bỏ qua (dòng thông tin trên bảng có báo).

**Expression mới**:
- **Thẻ kanji** (`Japan` một chữ): cách đọc khi chữ **đứng một mình**, nối bằng `・`, theo âm On / Kun của KANJIDIC2:
  - **âm Kun đứng một mình** = âm Kun không có `.` (cần okurigana: `お.りる` = 降りる) và không có `-` (tiền / hậu
    tố): `海[うみ]`, `人[ひと]`, `上[うえ・かみ]`, `生[き・なま]`;
  - âm chỉ là âm có `.` viết liền bị bỏ (`生`: `うまれ` = `う.まれ`);
  - chữ không có âm Kun đứng một mình: **mọi âm On**, hiragana: `降[こう・ご]`, `書[しょ]`, `漢[かん]`,
    `行[こう・ぎょう・あん]`;
  - ngoại lệ: chữ đứng một mình đọc âm On mà KANJIDIC2 có âm Kun, vd `本` → `本[もと]` (hay dùng `ほん`): bấm nút
    cách đọc ở khung phải hoặc gõ tay;
  - quy tắc `giu`: Expression đã có `[ ]` thì giữ (vd âm add-on Tìm tương ứng điền theo từ khi tạo bộ thẻ lọc:
    `随[ずい]`, `生[せい・う]`); chỉ Expression trống, hoặc quy tắc `lai`, mới theo dạng này;
  - khung phải: nút 1 ★ = đề xuất, rồi đủ âm On, từng âm Kun đứng một mình, cách của pykakasi;
  - chữ KANJIDIC2 không có (bộ thủ, chữ mở rộng): như dưới (pykakasi).
- `theo_tu.py`: tách âm từng chữ trong từ theo KANJIDIC2 (`独学[どくがく]` → `独[どく] 学[がく]`), dùng bởi add-on Tìm
  tương ứng (ô `✎ KJ`) để điền Expression / Note_ của thẻ kanji theo các từ trong bộ thẻ lọc.
- Còn lại (từ nhiều chữ, chữ không có âm): furigana.py, như **Python Fill > Furigana** của TextToImageWebAPI
  (`language_tools.py`):
- Chưa có `[ ]`: furigana pykakasi từ `Japan` → `漢[かん]`; câu dài: `高[たか]いビルが 多[おお]くなって 木[き]が 少[すく]なくなりました`.
- Đã có `[ ]` (ô **quy_tac**): `giu` (mặc định, như code cũ) = giữ, chỉ sửa dấu cách; `lai` = điền lại từ `Japan`.
- **Dấu cách** (như code cũ, cả ô gõ tay):
  - một dấu cách trước mỗi cụm `kanji[…]` đứng sau chữ khác (kana, `]`, chữ Latinh, dấu câu);
  - không thêm ở đầu chuỗi, không chen giữa hai kanji;
  - thiếu dấu cách thì Anki đặt furigana lên cả `お茶`;
  - vd `お茶[ちゃ]` → `お 茶[ちゃ]`, `前[まえ]の日[ひ]` → `前[まえ]の 日[ひ]`, `日本[にほん]語[ご]` → `日本[にほん] 語[ご]`, `漢[かん]` giữ nguyên;
  - thẻ kanji (`Japan` một chữ) → `漢[かん]` / `降[こう・ご]`, không có dấu cách;
  - dòng chỉ khác dấu cách: "Sẽ sửa dấu cách".
- pykakasi (như code cũ) lấy cách đầu trong từ điển của nó, có khi không phải cách hay dùng. Đổi: chọn dòng, bấm nút
  cách đọc ở khung phải hoặc phím 1–9.
- Không có cách đọc mà dòng vẫn được tích để điền bộ thủ: Ghi không đổi `Expression` của note đã có.
- Khác code cũ: chữ kanji một mình (không có kana) code cũ coi là tiếng Trung → pinyin; ở đây luôn là furigana.
- pykakasi không biết chữ mở rộng (`𠂊`, `㐬`…) → "Không có cách đọc", gõ tay.

| Khoá | Ý nghĩa |
|---|---|
| `quy_tac` | `giu` / `lai`, chọn ở cửa sổ (tự lưu). |
| `ghi` | `ca` (Expression + bộ thủ) / `expr` (chỉ Expression) / `bo` (chỉ bộ thủ), chọn ở cửa sổ (tự lưu). |
| `truong_expression` | Trường nhận furigana (mặc định `Expression`). |
| `truong_bo` | Trường nhận bộ thủ (mặc định `Radical`); kiểu note không có thì bỏ qua. |
| `dang_bo` | Dạng bộ thủ: `{bo}` chữ bộ, `{ten}` tên Hán-Việt, `{so}` số bộ 1–214. Mặc định `{bo} {ten} ({so})`; vd `{bo}` chỉ ghi chữ bộ. Chỉ áp cho ô còn trống. |
| `bo_qua` | Chữ không thêm note, vd `"𠂊𠆢"` (xoá note của chữ đó mà không muốn nó được thêm lại). |
| `loai` | Mỗi dòng một kiểu note: `kieu_note`, `truong` (trường chứa chữ, `Japan`), `tag` (gắn vào note mới / note thiếu tag; add-on Tìm tương ứng tìm thẻ kanji theo tag này), `bo` (bộ của note mới, chưa có thì tạo). |

Bản cũ: thẻ VN_KJ, điền âm On / Kun (`Onyomi` / `Kunyomi`) và thẻ Cloze âm Kun đã bỏ. Config cũ còn dòng `loai` của
`Japanese_VN-KJ`, các khoá `truong_on`, `truong_kun`, `truong_nghia`, `kun_…` thì tự bỏ; `ghi` = `am` thành `bo`.

Dữ liệu `am_on_kun.tsv`, `bo_thu.tsv`: KANJIDIC2 bản 2026-12-08, (c) Electronic Dictionary Research and Development
Group, giấy phép CC BY-SA 4.0 (https://www.edrdg.org/edrdg/licence.html); chỉ giữ âm On / Kun (`ja_on`, `ja_kun`), số
bộ (`rad_value` classical) và tên Hán-Việt của 214 bộ (`vietnam`). Tạo lại từ
bản mới: `python -I tools/tao_am_on_kun.py kanjidic2.xml.gz`.
Thư viện kèm trong `vendor/`: pykakasi 2.3.0 (GPLv3+), jaconv, deprecated, wrapt.
