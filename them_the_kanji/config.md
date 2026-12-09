Cửa sổ **Thẻ kanji** cho kiểu note `Japanese_JP-KJ`, `Japanese_VN-KJ`: thêm note cho kanji còn thiếu, điền trường
`Expression` dạng furigana `漢[かん]`, đủ âm On / Kun (`Onyomi` / `Kunyomi`) và bộ thủ (`Radical`). Mở: menu **JP_VN** >
**Thẻ kanji: thêm note, điền Expression, âm On/Kun, bộ**. Cửa sổ thứ hai: **Thẻ Cloze âm Kun** (xem dưới). **Không tự
chạy** khi mở Anki: chỉ ghi khi bấm **Ghi**.

**Bảng**: mỗi chữ kanji một dòng: ✓ | Chữ | Note | Expression hiện tại | Expression mới | Âm On / Kun · Bộ | Trạng thái.
- Chữ lấy từ tên file trong collection.media (file tên đúng một chữ Hán, vd `漢.gif`, `漢.svg` của tao_gif_kanji;
  bỏ `漢_zh.gif`, `漢_tw.gif`, `漢字.gif`, kana, `々`, bộ thủ `⺉`…) và từ note đã có (chữ kanji đầu tiên của `Japan`).
- Note: `JP_KJ ✓` có note, `✓×2` hai note, `＋` chưa có (Ghi thêm note: `Japan` = chữ, `Expression`, âm On / Kun,
  bộ thủ, tag, bộ thẻ), `＋tag` note thiếu tag (Ghi gắn), `–` chữ trong `bo_qua`.
- Âm On / Kun · Bộ: số âm thẻ sẽ hiện và bộ thủ, vd `＋ On 2 · Kun 3 · 水` (＋ = Ghi điền), `–` = không có dữ liệu;
  rê chuột: đủ các âm, tên bộ.
- **Hiện**: Cần làm / Mọi chữ | ＋ Thiếu note / tag, Sẽ điền, Sẽ sửa, Không có cách đọc, ＋ Âm On/Kun, bộ, Không có
  âm On/Kun, ✓ Đã đúng | ✎ Chọn tay, Đang tích. **Tìm**: lọc theo chữ, Expression, cách đọc, âm On / Kun.
- Bấm tiêu đề ✓: tích / bỏ tích mọi dòng đang hiện. Dòng có việc được tích sẵn (trừ dòng không có cách đọc mà cũng
  không có âm để điền).
- Phím trong bảng: `1`–`9` chọn cách đọc thứ n, `Space` tích / bỏ tích các dòng đang chọn, `Delete` về đề xuất.
  Nhấp đúp: gõ tay.
- Khung phải: furigana xem trước, GIF nét (nếu có), âm On / Kun như trên thẻ, bộ thủ, các cách đọc (★ = cách pykakasi
  chọn), ô gõ tay, ↺ Đề xuất.
- Ô **Ghi** (tự lưu): `Expression + âm On/Kun, bộ` (mặc định) | `chỉ Expression` | `chỉ âm On/Kun, bộ` (chỉ điền âm,
  bộ thủ cho note đã có: không đổi Expression, không thêm note / tag).
- **Ghi N dòng → M note**: làm việc của các dòng đã tích, một bước hoàn tác (Edit > Undo). Add-on Đồng bộ thẻ tương
  ứng thấy JP_KJ và VN_KJ cùng giá trị nên không báo lệch.

**Âm On / Kun** (am.py, dữ liệu `am_on_kun.tsv` từ KANJIDIC2):
- Mẫu thẻ có sẵn khối Âm On / Kun: JP-KJ mặt sau, VN-KJ mặt trước. Khối này đọc `Onyomi` / `Kunyomi`, hiện **đủ mọi
  âm**, đánh số. Trường trống thì khối không hiện.
- Ghi điền **ô đang trống**; ô đã có giữ nguyên, note kia của cùng chữ lấy cùng giá trị đó.
- Dạng: On katakana, Kun hiragana, nối bằng `、`. Trong Kun, phần sau `.` là okurigana (`い.きる` = 生きる, chữ nhạt),
  `-` là tiền / hậu tố. Vd `人`: On `ジン、ニン`, Kun `ひと、-り、-と`.
- KANJIDIC2 có âm của 6401 / 6419 chữ của JP-KJ. Thiếu 18 chữ, phần lớn là bộ thủ và chữ giản thể (`亻`, `艹`, `关`, `𠂊`…):
  "Không có âm On/Kun", gõ tay trong Browser nếu cần.
- Styling của mẫu thẻ chưa có CSS cho khối này (`.kj-reads`…) thì Ghi thêm một đoạn CSS vào cuối Styling:
  - nhãn On đỏ, Kun xanh, số nhỏ, okurigana nhạt;
  - chỉ thêm 1 lần, cùng bước hoàn tác, không cần đồng bộ toàn bộ;
  - sửa tuỳ ý; còn `.kj-reads` thì không thêm lại.

**Bộ thủ** (trường `Radical`, cả JP-KJ và VN-KJ):
- Bộ Khang Hy (214 bộ) của chữ theo KANJIDIC2, dạng `dang_bo`, mặc định `{bo} {ten} ({so})`: `海` → `水 Thủy (85)`,
  `語` → `言 Ngôn (149)`, `書` → `曰 Viết (73)`. Tên Hán-Việt: âm "vietnam" của chính chữ bộ trong KANJIDIC2.
- Chữ bộ là dạng gốc (`水`), không phải dạng biến thể khi làm bộ (`氵`): muốn `氵` thì sửa tay một note, add-on Đồng bộ
  thẻ tương ứng chép sang note kia.
- Điền như âm On / Kun: chỉ ô trống, cả hai note cùng giá trị, cùng nút Ghi. 6414 / 6419 chữ có bộ; thiếu
  `㔾 仝 喻 𠂊 𧒑`.

**Thẻ Cloze âm Kun** (menu **JP_VN** > **Thẻ Cloze âm Kun: mỗi âm Kun một thẻ con**, kun_cloze.py):
- Mỗi chữ kanji một note kiểu `Japanese_KJ-Kun` (Cloze; chưa có thì Ghi tạo, không cần đồng bộ toàn bộ), mỗi âm Kun có
  `.` (okurigana) hoặc `-` (tiền / hậu tố) **một thẻ con**:
  - mặt trước `与[...]える`, `〜書[...]き`, `何[...]〜`; mặt sau `与[あた]える` + khối On / Kun / Bộ (âm đang hỏi tô nền);
  - các âm cho cùng một mặt trước gộp một thẻ: `止[と・とど・や]める` (không bao giờ hai thẻ cùng câu hỏi mà khác
    đáp án); âm trùng khi bỏ `.` (`-が.き` / `-がき`, `う.まれる` / `うま.れる`) chỉ một thẻ.
- Âm Kun, On, bộ thủ, `Mean_VN` chép từ note JP-KJ / VN-KJ (trống thì KANJIDIC2). Trường `Note_` để ghi chú riêng,
  add-on không ghi đè.
- Bảng: ✓ | Chữ | Thẻ con | Số thẻ | Trạng thái (＋ Thêm note / Sẽ cập nhật / ✓ Đã đúng / Không có thẻ con). Khung
  phải: từng thẻ con `cN · mặt trước ⇒ mặt sau · âm gốc`.
- Ô **Lấy** (tự lưu): `âm Kun có . / -` (mặc định) | `mọi âm Kun` (thêm `人[...]` cho `ひと`…). Ô **Bộ**: bộ thẻ cho note
  mới (mặc định `Kanji::KJ_Kun`, chưa có thì tạo).
- Ghi lại sau khi âm Kun đổi: dòng đã có **giữ số cN** (thẻ con giữ lịch ôn), dòng mới lấy số tiếp theo; dòng mất thì
  thẻ con đó thành thẻ rỗng (Tools > Empty Cards để xoá). Một bước hoàn tác.
- Số liệu (bản sao collection 2026-12-09): 2887 chữ có âm Kun `.` / `-` → 2887 note, 5003 thẻ con.

**Expression mới**:
- **Thẻ kanji** (`Japan` một chữ): cách đọc khi chữ **đứng một mình**, nối bằng `・`:
  - **âm Kun đứng một mình** = âm Kun không có `.` (cần okurigana: `お.りる` = 降りる, đã có thẻ Cloze âm Kun) và
    không có `-` (tiền / hậu tố): `海[うみ]`, `人[ひと]`, `上[うえ・かみ]`, `生[き・なま]`;
  - âm chỉ là âm có `.` viết liền bị bỏ (`生`: `うまれ` = `う.まれ`);
  - chữ không có âm Kun đứng một mình: **mọi âm On**, hiragana: `降[こう・ご]`, `書[しょ]`, `漢[かん]`,
    `行[こう・ぎょう・あん]`;
  - âm lấy từ `Onyomi` / `Kunyomi` của note (trống thì KANJIDIC2);
  - ngoại lệ: chữ đứng một mình đọc âm On mà KANJIDIC2 có âm Kun, vd `本` → `本[もと]` (hay dùng `ほん`): bấm nút
    cách đọc ở khung phải hoặc gõ tay;
  - áp cho cả quy tắc `giu`: Expression cũ khác dạng này (vd `降[こう]`, `人[にん]`) → "Sẽ sửa";
  - khung phải: nút 1 ★ = đề xuất, rồi đủ âm On, từng âm Kun đứng một mình, cách của pykakasi;
  - chữ không có cả hai (bộ thủ, chữ mở rộng): như dưới (pykakasi).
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
- Chữ không có âm On: `Expression` một cách đọc (furigana trên chữ); đủ các âm Kun nằm ở khối Âm On / Kun.
  - pykakasi (như code cũ) lấy cách đầu trong từ điển của nó, có khi không phải cách hay dùng.
  - Đổi: chọn dòng, bấm nút cách đọc ở khung phải hoặc phím 1–9.
  - Không có cách đọc mà dòng vẫn được tích để điền âm: Ghi không đổi `Expression` của note đã có.
- Khác code cũ: chữ kanji một mình (không có kana) code cũ coi là tiếng Trung → pinyin; ở đây luôn là furigana.
- pykakasi không biết chữ mở rộng (`𠂊`, `㐬`…) → "Không có cách đọc", gõ tay.

| Khoá | Ý nghĩa |
|---|---|
| `quy_tac` | `giu` / `lai`, chọn ở cửa sổ (tự lưu). |
| `ghi` | `ca` (Expression + âm On/Kun, bộ) / `expr` (chỉ Expression) / `am` (chỉ âm On/Kun, bộ), chọn ở cửa sổ (tự lưu). |
| `truong_expression` | Trường nhận furigana (mặc định `Expression`). |
| `truong_on`, `truong_kun` | Trường nhận âm On / Kun (mặc định `Onyomi`, `Kunyomi`); kiểu note không có thì bỏ qua. |
| `truong_bo` | Trường nhận bộ thủ (mặc định `Radical`); kiểu note không có thì bỏ qua. |
| `dang_bo` | Dạng bộ thủ: `{bo}` chữ bộ, `{ten}` tên Hán-Việt, `{so}` số bộ 1–214. Mặc định `{bo} {ten} ({so})`; vd `{bo}` chỉ ghi chữ bộ. Chỉ áp cho ô còn trống. |
| `truong_nghia` | Trường nghĩa chép sang thẻ Cloze âm Kun (mặc định `Mean_VN`). |
| `kun_lay` | `dau` (âm Kun có . / -) / `tat_ca` (mọi âm Kun), chọn ở cửa sổ Thẻ Cloze âm Kun (tự lưu). |
| `kun_bo` | Bộ thẻ của note Cloze âm Kun mới, chọn ở cửa sổ (tự lưu). |
| `kun_tag` | Tag của note Cloze âm Kun mới (mặc định `KJ_KUN`). |
| `kun_kieu_note` | Tên kiểu note Cloze âm Kun (mặc định `Japanese_KJ-Kun`). |
| `bo_qua` | Chữ không thêm note, vd `"𠂊𠆢"` (xoá note của chữ đó mà không muốn nó được thêm lại). |
| `loai` | Mỗi dòng một kiểu note: `kieu_note`, `truong` (trường chứa chữ, `Japan`), `tag` (gắn vào note mới / note thiếu tag; add-on Tìm tương ứng tìm thẻ kanji theo tag này), `bo` (bộ của note mới, chưa có thì tạo). |

Dữ liệu `am_on_kun.tsv`, `bo_thu.tsv`: KANJIDIC2 bản 2026-12-08, (c) Electronic Dictionary Research and Development
Group, giấy phép CC BY-SA 4.0 (https://www.edrdg.org/edrdg/licence.html); chỉ giữ âm On / Kun (`ja_on`, `ja_kun`), số
bộ (`rad_value` classical) và tên Hán-Việt của 214 bộ (`vietnam`). Tạo lại từ
bản mới: `python -I tools/tao_am_on_kun.py kanjidic2.xml.gz`.
Thư viện kèm trong `vendor/`: pykakasi 2.3.0 (GPLv3+), jaconv, deprecated, wrapt.
