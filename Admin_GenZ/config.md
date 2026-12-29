# Admin_GenZ

Các add-on JP_VN gộp làm một. Config chia theo phần: mỗi khoá ngoài cùng là một phần (`tuong_ung`, `claude`…), khoá
bên trong như config của add-on cũ. Thiếu khoá nào thì lấy mặc định (Restore Defaults: cả config về mặc định).

**Menu Admin_GenZ** (thanh menu chính, trước Help):

- Tạo thẻ: Sinh thẻ... · Phân loại tag từ vựng (漢字 / 単文 / 長文)... · Điền thẻ bằng Claude... · Thẻ kanji: thêm note, điền Expression · Tạo audio...
- Ôn tập: Tạo bộ thẻ lọc... · Cập nhật nhóm câu của bộ thẻ lọc... · Liên kết ngữ pháp... · Tiếng ngắt giữa các từ
  (thẻ kanji) › (Im lặng / Chuông nhẹ / Tinh cao, ngắn / Trầm ấm)
- Kiểm tra: Kiểm tra thiếu / trùng... · Lọc note trùng... ·
  Âm thanh bằng Audacity › (thẻ đang hiện / cả bộ; như Anki phát / theo trường…)
- Dọn dẹp: Xoá audio không dùng...
- Cài đặt… (hộp này)

Ngay sau menu: nút **Ghi âm** (add-on Trình sửa âm thanh nhanh: ghi đè âm thanh của thẻ đang ôn, Ctrl+R) và **Luyện nói** (nghe âm mẫu của thẻ, nói theo, chấm ngữ điệu + nhịp trên máy, Y). **Browser**: menu Admin_GenZ (cũng ở chuột phải > Admin_GenZ): Sinh thẻ cho
note đã chọn · Phân loại tag note đã chọn · Sửa dấu cách furigana note đã chọn · Làm trống trường của note đã chọn... · Điền thẻ bằng Claude... · Tạo audio... · GIF nét chữ... | Tạo bộ JP_KJ từ note đã chọn · Liên kết ngữ
pháp... | Mở âm thanh thẻ đã chọn bằng Audacity · … theo trường…; nút Sinh thẻ, Sửa furigana, Làm trống trường trên thanh menu. **Trình sửa thẻ**: nút loa (Tạo audio), nút GIF.

Dữ liệu riêng: `Admin_GenZ/user_files/<phần>/` (giọng đã tải, bộ đếm Google TTS, báo cáo gộp kiểu note).

## `tuong_ung`: Tìm tương ứng, bộ thẻ lọc, Sinh thẻ, thẻ kanji ✎ KJ, liên kết ngữ pháp

**kieu_note_tu** (một tên hoặc danh sách; mặc định `["Japanese_JP-VN", "Japanese_Sentence"]`): các kiểu note từ, cùng cấu
trúc: `Japanese_JP-VN` chứa từ (漢字), `Japanese_Sentence` chứa câu (単文 / 長文; bản sao của `Japanese_JP-VN`). Thẻ
của mọi kiểu note từ tính như nhau. Một note = một câu, 3 loại thẻ (card type): `JP_VN` (thẻ
chính, luôn có), `VN_JP`, `JP_LS`; mỗi thẻ lịch ôn riêng. Trường `VN_JP` / `JP_LS` (trường điều khiển) có dữ liệu thì
note có thẻ loại đó (Sinh thẻ điền `1`). Note **trong hệ thống** = có dữ liệu ở `VN_JP` hoặc `JP_LS`, không mang tag
**gm_tag_vd** (câu ví dụ ngữ pháp `EX_GM`: có thẻ VN_JP / JP_LS nhưng chỉ tab Ngữ pháp dùng); thẻ tương ứng = thẻ
cùng note. Note của kiểu đó ngoài hệ thống (vd mới nhập, chỉ có thẻ JP_VN) không thuộc loại nào cho tới khi Sinh
thẻ.

**tag_jp_vn** / **tag_vn_jp** / **tag_jp_ls**: tên 3 loại thẻ (mặc định `JP_VN`, `VN_JP`, `JP_LS`) = tên loại thẻ của
**kieu_note_tu**, cũng là tag của note mới nhập chưa Sinh thẻ. Để trống `tag_jp_ls` thì bỏ loại JP_LS ở mọi tab.

**tag_jp_kj** (mặc định `JP_KJ`): tag thẻ kanji, mỗi note một chữ kanji duy nhất. Thẻ kanji **luôn là một bộ thẻ
lọc riêng**, không chung bộ với loại từ nào. Chọn kèm hay không ở ô tách cạnh nút "Tạo bộ thẻ lọc…" của 2 tab Tạo
thẻ mới, Tìm tương ứng (`moi_tach`, `tim_tach`): mỗi cách chia các loại từ có 2 lựa
chọn, không kèm hoặc kèm `| JP_KJ` (một bộ nữa), vd `JP_VN | VN_JP + JP_LS`, `JP_VN | VN_JP + JP_LS | JP_KJ`; gộp:
`JP_VN + VN_JP + JP_LS`, `JP_VN + VN_JP + JP_LS | JP_KJ`.
Kèm = lấy mọi chữ kanji (không trùng) trong các từ đơn đã chọn, mọi loại (JP_VN, VN_JP, JP_LS; không cần có thẻ
JP_VN), rồi thẻ JP_KJ của các chữ đó thành bộ riêng. **JP-KJ chỉ lấy từ đơn** (note mang tag **tag_cau_don**, mặc định
`漢字`; note không có tag từ / câu thì phân loại theo chữ như Chia nhóm câu): chữ của bộ thẻ kanji, Expression / Note_
(✎ KJ), nhóm liên quan, nhóm đang ôn đọc lại từ Note_ (cả Note_ điền trước khi có luật này), Sinh thẻ kanji, Bộ JP_KJ
từ danh sách (note từ, dòng dán khớp note; chữ kanji gõ thẳng vào ô vẫn lấy) đều bỏ câu (`単文`, `長文`). Tab Tạo thẻ mới (cả Bộ JP_KJ từ danh sách): thẻ kanji cũng phải
thoả ô Điều kiện (như thẻ từ, vd Mới hoặc đến hạn `(is:new or is:due)`: bỏ thẻ kanji đã học mà chưa đến hạn); tab Tìm tương ứng: mọi thẻ kanji,
mới hay đã học. Cả hai: trừ thẻ suspend/bury. Rê
chuột lên một lựa chọn: các bộ sẽ tạo. Ô ✎ KJ ghi khi bấm Build bộ thẻ kanji.
Dòng tổng ghi vd `Sẽ lấy 266 thẻ + 110 thẻ JP_KJ (120 chữ kanji, chưa có thẻ: 10 JP_KJ) … vào 3 bộ: JP+VN+LS 266,
JP_1 110, JP_2 110`; rê chuột lên dòng đó xem mọi chữ chưa có thẻ. Tab Tìm tương ứng (ô tách gộp thẻ từ): mục menu ghi thêm số thẻ kanji sau `|`
(bộ riêng), vd `Thẻ JP_VN gốc (40 note | 52 JP_KJ)`. Tab Tìm + Tạo (Nghe): thẻ JP_KJ khớp điều kiện cũng thành bộ
riêng (`1. JP_KJ::JP_1_22:00` và bộ đôi `1. JP_KJ::JP_2_22:00`). Để trống tag thì bỏ hẳn loại đó (ô
tách không có lựa chọn kèm loại đó).

**Hai loại thẻ kanji** — kiểu note `Japanese_JP-KJ` có hai loại thẻ, cùng mặt trước / mặt sau: `JP-KJ_1` (chế độ 1:
chữ của thẻ ẩn, nhớ mặt chữ) và `JP-KJ_2` (chế độ 2: nhìn chữ, cách đọc ẩn), mỗi loại lịch ôn riêng; mẫu thẻ đọc tên
loại thẻ để biết chế độ (không còn nút 1 / 2, Ctrl + B). Chọn, đếm, tính điểm thẻ kanji (cả 3 tab, Bộ JP_KJ từ danh
sách) chỉ theo thẻ `JP-KJ_1`, như trước khi tách. Bấm Build bộ `JP_1_<giờ>` thì add-on tự tạo bộ đôi
`JP_2_<giờ>` cạnh nó: thẻ JP-KJ_2 của đúng các note trong bộ đó (đang ở bộ thẻ lọc khác thì về deck gốc
trước; suspend / bury thì không vào), tuỳ chọn chép từ bộ JP_1, cùng thứ tự (sau khi xếp số nét); một bước
Edit > Undo. Bộ `KJ_…`, `JP-KJ_1_…` của bản trước vẫn được nhận (Xoá bộ thẻ lọc, Cập nhật nhóm câu).
Mỗi deck chứa kanji (vd `JP_KJ`, `JP_KJ-Pick`) chỉ một bộ JP-KJ_1 + một bộ JP-KJ_2: tạo bộ kanji lần nữa (tab nào cũng
vậy) thì không mở hộp Build mà gộp vào bộ có sẵn cũ nhất (tạo trước): thẻ còn trong các bộ giữ thứ tự, thẻ mới xếp sau
(rồi xếp số nét như sau khi Build), thẻ JP-KJ_2 của các note mới vào bộ JP-KJ_2; các bộ JP-KJ thừa cùng deck chứa: thẻ
còn trong đó gộp vào, bộ xoá. Thẻ đã học xong (đã về deck gốc) không kéo lại. Tooltip báo số thẻ thêm, bộ đã xoá; một
bước Edit > Undo (Gộp bộ thẻ kanji).

**Loại thẻ JP-VN_2** — kiểu note từ (`Japanese_JP-VN`, `Japanese_Sentence`) có thêm loại thẻ `JP-VN_2` (nạp một lần
bằng add-on `nap_mau_vn2`): mặt trước như JP_VN nhưng ẩn chữ Hán của một từ chọn ngẫu nhiên, hiện cách đọc (gõ đúng
thì hiện lại; không có bảng Từ liên quan; ảnh nét chữ ẩn sẵn cả trên điện thoại), mặt sau như JP_VN; dữ liệu chung
note, lịch ôn riêng. Là thẻ phụ như JP-KJ_2: không phải loại thẻ từ, không tự chọn / đếm / tính điểm (tab Nghe bỏ
qua). Bộ có loại JP (vd `JP_<giờ>`, `JP+VN_<giờ>`; mọi tab, cả tab Câu, tự build lúc 0:00; bộ `EX` của tab Ngữ pháp
vào cặp riêng, xem tab Ngữ pháp) nằm trong deck thường `JP_1+JP_2` ở chỗ của nó, loại `JP` thành `JP_1` (chế độ cũ), vd
`2. 漢字_語彙::JP_1+JP_2::JP_1_08:30`; bấm Build xong thì add-on tự tạo bộ đôi `JP_2_<giờ>` cạnh nó (chế độ mới):
thẻ JP-VN_2 của đúng các note có thẻ JP_VN trong bộ đó, như bộ JP_2 của bộ thẻ kanji (đang ở bộ thẻ lọc khác thì
về deck gốc trước; suspend / bury không vào; tuỳ chọn chép từ bộ JP_1, cùng thứ tự, cùng tab; một bước Edit >
Undo). Cặp này không phải bộ thẻ kanji (không gộp vào cặp cũ). Xoá hết bộ trong `JP_1+JP_2` thì deck đó cũng xoá
(như deck gom `VN+LS`). Dòng tổng ghi `JP_1 50, JP_2 50`.
Config cũ có ô tích `moi_kanji` (…) được tự chuyển vào `moi_tach` (…); ô tách cũ có JP_KJ chung bộ với loại từ
(`[["JP_VN", "JP_KJ"], ["VN_JP", "JP_LS"]]`) được tự tách thành bộ riêng (`[["JP_VN"], ["VN_JP", "JP_LS"], ["JP_KJ"]]`).
Thẻ VN_KJ đã bỏ: config cũ có `tag_vn_kj` thì khoá đó và tag `VN_KJ` trong các ô tách được tự xoá.

**truong_tu** (mặc định `Japan`): trường chứa từ tiếng Nhật của thẻ JP_VN / VN_JP / JP_LS, lấy chữ kanji từ đây
(kiểu note không có trường này thì lấy trường sắp xếp, vd `V-辞` của `Japanese_VB`). Luật chung mọi phần đọc chữ của
note (thẻ kanji, ✎ KJ, Sinh thẻ, GIF nét chữ): trường theo tên trong config; kiểu note không có trường đó thì trường
sắp xếp của kiểu note.

**truong_kanji**: trường chứa chữ kanji của note JP_KJ (lấy chữ kanji đầu tiên trong trường). Để trống = tự dò:
trường đầu tiên chỉ chứa đúng một chữ kanji, không có thì chữ kanji đầu tiên của trường sắp xếp. Note không nhận ra
chữ thì được đếm trong gợi ý của dòng tổng.

**Điền thẻ kanji theo từ** — ô `✎ KJ` cạnh ô tách của 2 tab (`moi_dien_kj`, `tim_dien_kj`, add-on
tự lưu): `ca` = Expression + Note_ (mặc định), `expr`, `note`, `khong`. Tắt khi ô tách không kèm JP_KJ hoặc
phần Thẻ kanji (có dữ liệu âm KANJIDIC2) không nạp được. Bấm Build ở hộp tạo bộ xong mới ghi (huỷ =
không ghi), một bước hoàn tác `Điền thẻ kanji theo từ`; dòng tổng / chú thích mục menu ghi trước số note sẽ đổi.
Từ = mọi thẻ từ đã chọn (tab Tìm: mọi note sẽ vào bộ), không tính note kanji.
- **Expression** (`kj_expression`) = âm của chữ trong các từ (các từ đã chọn trước, rồi các từ của nhóm "Đã học
  nhiều" bên dưới: đủ âm của cả hai nhóm trên thẻ), tách từ furigana của trường `truong_doc_tu` của
  thẻ từ (mặc định `Expression`; kiểu note không có thì trường từ ở trên, vd `会[あ]う`) theo âm KANJIDIC2: `随[ずい] 分[ぶん]` hay `随分[ずいぶん]` -> `随[ずい]`; nhiều âm
  nối `・` (không trùng, theo thứ tự từ): `生[せい・う]`; âm chỉ có ở các từ "Đã học nhiều" là **phần mở rộng**, đứng
  sau `｜`, nhiều âm cũng nối `・`: hôm nay 2 âm つ, ちゃく, đã học nhiều thêm き → `着[つ・ちゃく｜き]` (không có âm
  nào của từ đang ôn: `着[｜き]`); okurigana bỏ: `始[はじ]まる` -> `始[はじ]`; biến âm đưa về
  âm gốc: `一緒[いっしょ]` -> `一[いち]`, `友達[ともだち]` -> `達[たち]`, `日本[にほん]` -> `日[にち]`.
  Tách hỏng thì thử ghép: chữ / số / kana đứng trước (lỗi dữ liệu, có trong chú thích để sửa note từ:
  `30 分[さんじゅっぷん]` -> `三十分` -> `分[ふん]`, `お 正月[おしょうがつ]` -> `正[しょう]`), okurigana đứng ngoài mà
  KANJIDIC2 ghi liền (`其[そ]の` -> `其[その]`, `訳[わ]け` -> `訳[わけ]`), cụm một chữ sát cụm khác
  (`大[おと] 人[な]しい` -> `大人[おとな]`). Vẫn không tách được (熟字訓 今日, 大人, 部屋; 当て字 檸檬[レモン]…) thì
  **để nguyên cụm**, sau âm riêng, ngăn bằng `、 `: `今[こん]、 今日[きょう]`, `部[ぶ]、 部屋[へや]`. Chỉ hiện âm
  gặp trong các từ, **không lấy âm từ điển**: chữ không có âm riêng nào (chỉ có cụm để nguyên, hay không có furigana
  trong từ nào) thì chỉ chữ, không cách đọc: `叔、 叔父[おじ]、 叔母[おば]` (thẻ hiện `叔`), `西、 西瓜[すいか]`; `叔`.
- **Note_** (`kj_note`) = Expression của các từ có chữ đó (thẻ từ không có Expression: trường `truong_tu`), mỗi từ
  một dòng, không trùng, trong khối `<div class="kj-tu">`. `kj_note_dang`: `ruby` (mặc định, furigana thành `<ruby>` vì mẫu thẻ JP_KJ hiện
  `{{Note_}}` thô) hoặc `goc` (chép nguyên `随[ずい] 分[ぶん]`).
- **Audio_JP / Audio_VN** (`kj_audio_jp` / `kj_audio_vn`, tên trường, cùng tên ở note từ và note kanji; `""` = không
  ghi trường đó; ghi cùng Note_: ô ✎ KJ `ca` / `note`) = âm thanh tiếng Nhật / tiếng Việt của **các từ đang ôn**
  (khối đầu của Note_; chữ không có từ đang ôn: của nhóm liên quan), lấy ở trường cùng tên của note từ, **đúng thứ tự ô trên
  thẻ**: trái sang phải, trên xuống dưới, kể cả cách xếp ô đặc biệt (đọc theo cụm, rồi biến âm, đứng đầu khối);
  ô gộp nhiều note (JP_VN + VN_JP của cùng một từ): note đầu tiên có âm thanh; tệp đã có thì không lặp lại. Mẫu thẻ
  JP_KJ: thẻ JP-KJ_1 mặt trước phát Audio_JP, mặt sau Audio_VN; thẻ JP-KJ_2 ngược lại, mặt trước Audio_VN, mặt sau
  Audio_JP (trình phát có thanh chạy, mỗi từ một đoạn, bấm đoạn nghe từ đó). Âm của mỗi ô bọc
  trong `<span data-nid>` như dòng Note_: mẫu thẻ tô đoạn theo màu ô (màu âm, đỏ nhạt / cam của ô đặc biệt).
  Giữa hai âm liền nhau: **tiếng ngắt** `_kj_ngat.wav` (1 giây; add-on tự ghi vào media; trình phát phát nó nhưng
  không thành đoạn) để ngắt từng từ.
- **Tiếng ngắt** (`kj_tieng_ngat`, mặc định `im`): `im` (im lặng) · `chuong` (chuông nhẹ) · `tinh` (tinh cao, ngắn) ·
  `tram` (trầm ấm); tiếng tinh do add-on tự tạo, 0,3 giây im rồi tiếng tinh, cả file 1 giây. Chọn: menu **Admin_GenZ** >
  Ôn tập > `Tiếng ngắt giữa các từ (thẻ kanji)`, chọn là phát thử. Đổi tiếng chỉ ghi lại file `_kj_ngat.wav`: mọi thẻ
  kanji đổi theo, không sửa note; đồng bộ media mang file mới sang điện thoại. Note của bản trước (ngắt bằng
  `_kj_im.wav`): chọn tiếng (khác Im lặng) thì hỏi đổi luôn, một bước Edit > Undo; không đổi thì note đổi dần khi ✎ KJ
  ghi lại. `_kj_im.wav` giữ nguyên, luôn im lặng (note bản trước còn dùng). Trình phát của thẻ kanji phát tiếng ngắt
  giữa hai từ nhưng không tính là một đoạn.
- **Làm trống rồi ghi mới**: trường được ghi (Expression, Note_, Audio_JP / Audio_VN theo ô ✎ KJ) không giữ gì của nội dung cũ (âm cũ,
  chữ tự gõ trong Note_). Mọi thẻ kanji trong bộ thẻ lọc đều được ghi; chữ không có từ đang ôn (bộ JP_KJ từ danh
  sách, dưới) thì Note_ chỉ có nhóm liên quan, âm của nhóm đó là âm chính của Expression (không có `｜`).
- **Câu trong Note_: đoạn gợi ý ngắn** (`kj_note_ngan`, mặc định `10`; thay khoá cũ `kj_note_cat`): Expression của
  từ dài hơn n chữ (không tính cách đọc, dấu cách) thì chỉ lấy **đoạn ngắn có chữ kanji đó**, tối đa n chữ, không
  phải cả câu. `0` = chép nguyên câu.
  - trước hết lấy vế có chữ: cắt ở `、 。 ， ！ ？ ； ： …`, xuống dòng; không cắt trong `[ ]`, không cắt `7,600円`,
    `10:30`; vế đầu tiên có chữ; bỏ ngoặc lẻ ở hai đầu vế (`「こっちへ来て！」と言いました` → thẻ 来: `こっちへ来て`),
    bỏ dấu câu cuối, thẻ HTML;
  - vế còn dài hơn n chữ: chỉ các **cụm quanh chữ** (cụm = phần chữ Hán / katakana cùng hiragana theo sau; chữ không
    phải hiragana đứng sau hiragana mở cụm mới; dấu cách không ngăn cụm; okurigana lẻ trong từ ghép như `食べ物`,
    `乗り場` không ngăn; `お` / `ご` đi theo chữ sau: `お客様`): cụm có chữ, rồi thêm cụm sau, cụm trước xen kẽ khi
    còn vừa n chữ. Cụm có chữ dài quá mà ngay sau phần chữ Hán là trợ từ `を が は に で と も へ や の` thì cắt sau
    trợ từ (`練習をするのにすごく…` → `練習を`); cụm sau dài quá cũng lấy phần đầu tới trợ từ (`日本の` + `食べ物は`).
    Vd `ちょっと 僕[ぼく]がアルバイトしてるコンビニで 急[きゅう]に2 人[り]も 辞[や]めちゃったんだ` → thẻ 急:
    `コンビニで 急[きゅう]に2 人[り]も`; `…このヘルメットだとちょっと 寒[さむ]いです。` → thẻ 寒: `寒[さむ]いです`;
  - không cắt trong cụm furigana; furigana dính chữ đứng trước (`やマンガでは時々[ときどき]`) tách như hiện trên thẻ;
  - từ / câu ngắn (≤ n chữ) giữ nguyên; hai câu cho ra cùng đoạn: một dòng; cụm có chữ dài hơn n chữ mà không cắt
    được ở trợ từ thì giữ cả cụm.
- **Bấm một dòng Note_ → xem trước thẻ gốc**: mỗi dòng mang `data-nid` = note của từ đó (nhiều note cùng câu: gộp
  `nid:1,2`). Anki máy tính: bấm → cửa sổ Preview của Anki hiện thẻ gốc (đúng mẫu thẻ; nút < > lật mặt, sang thẻ
  khác; bấm dòng khác thì đổi thẻ trong cùng cửa sổ); Shift + bấm → Browser tìm `nid:…`. AnkiDroid: chạm → khung xem
  trước trong thẻ (Expression, cách đọc + nghe, nghĩa VI / EN, Note_; `ankiSearchCardWithCallback`), nút "Mở Card
  Browser"; nút gạt nhỏ giữa đầu khung = nút đảo trái / phải của thẻ. AnkiDroid chặn mặc định, không hỏi: bật Cài đặt › Tuỳ chọn nâng cao › Bảo mật › "Globally allow
  dangerous JavaScript APIs" (cho mọi thẻ / mẫu thẻ đọc và sửa bộ sưu tập; chỉ bật khi tin mọi mẫu thẻ đang có).
  Nút "Mở Card Browser" tìm trong mọi bộ thẻ (`ankiSearchCard` của AnkiDroid chỉ tìm trong bộ thẻ Browser đang chọn):
  mẫu thẻ mở CardBrowser bằng intent kèm `all_decks`, cần bật thêm "Allow cards to launch other apps" cùng mục Bảo
  mật (thẻ mở được app khác); chưa bật thì khung báo cách bật + nút mở kiểu cũ. iPhone / AnkiWeb: không bấm được.
  Dòng cũ (lọc trước khi có tính năng này) chưa có nid: lọc lại ✎ KJ.
- **Ô đặc biệt (đứng đầu nhóm, hai nhóm riêng)**: luôn đứng trước là từ đọc chữ đó theo cụm (**nền đỏ nhạt**; 熟字訓 /
  当て字, vd `八百屋[やおや]`, `二十日[はつか]`, `今日[きょう]` trên thẻ 日; dòng Note_ có `data-cum="1"`; Note_ cũ chưa
  có: mẫu thẻ dò theo các cụm sau `、` của Expression; từ có cả hai loại: nhóm này). Sau là từ có chữ đó **bị biến âm**
  (**nền cam**): 連濁 (`友達` だち ← たち), âm ngắt (`一緒` いっ ← いち, `学校` がっ ← がく, `八百` はっ ← はち), 半濁音,
  cắt âm cuối (`日本` に ← にち), 連声 (dòng có `data-bien="いっ:いち"` = âm trong từ:âm gốc; rê chuột lên ô xem);
  okurigana viết gộp trong furigana (`割引` わり) không phải biến âm.
- **Số lần ôn** của mỗi từ (cả hai nhóm, cộng các thẻ JP_VN / VN_JP / JP_LS của từ đó, tính lúc lọc): dòng có
  `data-on="12"`, mẫu thẻ hiện số rất nhỏ, xám nhạt ở góc trên bên phải ô; từ chưa ôn lần nào thì không có số.
- **Nhóm liên quan** (nút `★` cạnh ô ✎ KJ, chung cả 2 tab, add-on tự lưu; bấm nút: menu chỉnh cả bốn khoá dưới):
  Note_ thêm khối thứ hai `<div class="kj-tu kj-tu-nhieu">` = các từ khác có chữ đó **đã học**, trong cả bộ sưu tập
  (khác các từ ở trên: chỉ là các từ của bộ thẻ lọc, vd ôn hôm nay).
  - `kj_hoc_nhieu` (mặc định `5`, `0` = tắt): tối đa số từ mỗi chữ;
  - `kj_lien_quan` (mặc định `on_nhieu`): cách chọn. `on_nhieu` = ôn nhiều nhất; `ngau_nhien` = ngẫu nhiên, đổi mỗi
    lần điền; `xoay_vong` = theo thứ tự ôn nhiều, bắt đầu ngay sau từ cuối cùng của lần trước (đọc ở khối cũ trong
    Note_), hết thì quay lại đầu: lọc nhiều lần lần lượt thấy mọi từ; `quen_nhieu` = bấm Again nhiều nhất (bằng nhau:
    ôn nhiều). Bằng nhau thì từ có trước;
  - `kj_phu_am` (mặc định `false`): phủ âm, mỗi âm của chữ chưa có ở các từ đang ôn lấy một từ đọc âm đó trước
    (theo cách chọn trên), rồi mới lấy thêm cho đủ số. Có ưu tiên (hai khoá dưới) thì phủ âm trong từng hạng;
  - `kj_uu_tien_he_thong` (mặc định `true`; ô "Ưu tiên từ có VN_JP / JP_LS = 1" của nút `★`; bản trước:
    `kj_uu_tien_jp_vn`, tự đổi): điều kiện phụ. Nhìn kiểu note từ (`kieu_note_tu`) và trường, không nhìn tag. Hạng ưu
    tiên của từ (xét mọi note của từ, học hay chưa): **VN_JP hoặc JP_LS = 1 và mang cờ đã chọn** (`kj_uu_tien_co`; thẻ
    nào của note đó mang cờ cũng được) > **VN_JP hoặc JP_LS = 1** > còn lại (từ có cờ mà không có VN_JP / JP_LS cũng
    ở đây). Tắt khoá này: chỉ theo cờ, có cờ > còn lại. Lấy hết hạng trước rồi mới tới hạng sau; trong mỗi hạng: phủ âm (nếu bật), rồi theo cách chọn. Từ chưa học
    (chỉ lấy thêm cho đủ) vẫn sau mọi từ đã học, trừ khi có cờ;
  - `kj_uu_tien_co` (mặc định `[]` = tắt; vd `[7]` = cờ tím, `flag:7`; chọn ở menu con "Ưu tiên từ có cờ" của nút
    `★`, được nhiều cờ): điều kiện phụ. Vẫn lọc từ như cũ (các dòng dưới), rồi trong các từ lọc được, từ có thẻ (không
    suspend) mang một trong các cờ đó lấy trước, theo cách chọn (bật `kj_uu_tien_he_thong`: chỉ tính cờ ở từ có VN_JP /
    JP_LS = 1);
    sau đó mới tới từ khác (âm của các từ đã lấy tính là đã có khi phủ âm), cho đủ. Không thêm từ nào ngoài các từ
    lọc được (vd từ chưa học có cờ vẫn không lấy). Tên cờ trên nút: tên riêng đặt trong Anki (Browser > Flag > Rename), không có thì đỏ / cam / xanh lá / xanh dương / hồng /
    ngọc / tím;
  - từ = các note cùng chữ (mỗi note 3 thẻ JP_VN, VN_JP, JP_LS), số lần ôn / Again của mọi thẻ cộng lại (mọi lần
    bấm trả lời, kể cả lúc học mới; đổi lịch tay không tính);
  - không lấy: từ đã có ở nhóm trên, từ mới hoàn toàn (chưa ôn lần nào), từ mọi thẻ đều suspend, note kanji; note
    từ = note thuộc **kieu_note_tu** (kể cả note ngoài hệ thống);
  - chữ không có từ đang ôn (bộ JP_KJ từ danh sách): nhóm này luôn có (`kj_hoc_nhieu` = 0 thì vẫn lấy 5 từ), thiếu
    từ đã học thì thêm từ chưa học (note tạo trước trước; ngẫu nhiên / xoay vòng như trên), Audio_JP / Audio_VN lấy
    âm của nhóm này;
  - câu: chỉ đoạn ngắn có chữ, như trên (`kj_note_ngan`); bấm dòng cũng mở thẻ gốc;
  - không chữ nào khác để lấy (chữ chỉ có ở các từ đang ôn / từ mới) thì không có khối này.
- **Từ liên quan trên thẻ từ** (`tuong_ung/tu_lien_quan.py`; nút `◇ JP_VN` ở cả 3 tab, add-on tự lưu): mỗi từ
  đơn (tag `tag_cau_don`, mặc định `漢字`; không có tag từ / câu thì phân loại theo chữ, như nhóm câu) có thẻ JP_VN /
  VN_JP / JP_LS, mỗi chữ kanji của nó vài **từ đơn** khác có chữ đó, ghi vào trường `vn_lq_truong` của note từ. Mẫu
  thẻ hiện thành bảng (JP_VN hai mặt, VN_JP / JP_LS mặt sau; máy tính mặt sau: bảng thế chỗ chữ preview; không
  có từ nào thì giữ preview): mỗi chữ một hàng ô, bấm ô xem thẻ gốc như Note_ thẻ JP_KJ
  (máy tính: cửa sổ Preview, Shift + bấm: Browser; AnkiDroid: khung xem trước trong thẻ).
  - `vn_lq_so` (mặc định `3`, tối đa `20`, `0` = tắt): số từ mỗi chữ;
  - `vn_lq_truong` (mặc định `Tu_KJ`): tên trường. Kiểu note từ chưa có trường này thì không ghi (báo);
  - chọn từ như nhóm liên quan `★` ở trên (`kj_lien_quan`, `kj_phu_am`, `kj_uu_tien_he_thong`, `kj_uu_tien_co`): từ
    đã học trước, thiếu thì thêm từ chưa học; không lấy chính từ đó (mọi note cùng chữ), không lặp một từ ở hai chữ,
    chỉ lấy note mang tag từ đơn;
  - khi ghi: **mỗi lần Build / Rebuild** một bộ thẻ lọc có thẻ JP_VN / VN_JP / JP_LS trên máy tính (bộ add-on tạo ở cả 3 tab, hộp
    bộ thẻ lọc của Anki, nút Rebuild, Cập nhật nhóm câu…) thì làm mới từ liên quan của các từ đơn trong bộ đó (tạo
    nhiều bộ liền: làm một lần, sau bộ cuối). Chỉ tự động, không có mục menu. Rebuild trên AnkiDroid không làm mới
    (Rebuild lại trên máy tính). Mỗi lần ghi làm trống trường rồi ghi mới, một bước hoàn tác;
  - dạng trường: mỗi chữ `<div class="vn-kj" data-chu="生">` + khối `<div class="kj-tu">` như Note_ thẻ kanji (mỗi
    từ một dòng `<span data-nid data-am data-on …>`); chữ không có từ nào thì không có khối.
- **Trình phát có thanh chạy** (`tuong_ung/thanh_nghe.py`): mẫu thẻ có thanh chạy thay nút phát ở mọi mặt có một
  âm thanh: thẻ từ (JP_LS mặt trước: Audio_JP, 3 lượt; JP_VN / VN_JP mặt sau: Audio_JP; VN_JP mặt trước, JP_LS mặt
  sau: Audio_VN), GM (mặt trước Audio_GM, mặt sau Audio_Explain; cờ: nghe lại) và thẻ kanji (JP-KJ_1 / JP-KJ_2,
  Audio_JP / Audio_VN nhiều từ: thanh chia đoạn mỗi từ một đoạn màu theo ô Note_, bấm đoạn nghe từ đó, tiếng ngắt giữa
  các từ không thành đoạn). Tự phát (mặc định 1 lượt, mọi file của trường, vd hai giọng), nút dừng / phát, bấm hoặc
  kéo trên thanh để tua, "Lượt k/n" / "từ k/n"; phát xong bấm nút hoặc phím R / F5 / Ctrl+R: nghe lại 1 lượt. Nút đảo chiều (điện thoại) đưa nút
  ▶ sang phải. Có MP4: JP_VN / VN_JP mặt sau trên điện thoại để video tự phát thay (âm thanh cắt từ video); JP_LS mặt
  sau chờ video xong mới phát Audio_VN. Mặt đó không còn thẻ âm thanh của Anki cho trường này: máy tính, add-on ghi
  tên file vào thẻ lúc hiện và cho tự phát kể cả khi bộ thẻ tắt tự phát âm thanh; AnkiDroid: mẫu tự lấy trường qua API
  (bật `Globally allow dangerous JavaScript APIs`); reviewer cũ của AnkiDroid chỉ cho tự phát khi bộ thẻ bật tự phát
  âm thanh (thẻ nghe JP_LS: nhắc bấm ▶).
- **Bộ JP_KJ từ danh sách** (tab Tạo thẻ mới, dưới bảng): dán từ vựng / câu (mỗi dòng một từ) hoặc chữ kanji vào ô,
  hoặc trong Browser > Admin_GenZ > `Tạo bộ JP_KJ từ note đã chọn` (mở tab này, thêm các note đó) -> nút `Tạo bộ
  JP_KJ…` tạo một bộ thẻ lọc riêng gồm thẻ kanji của mọi chữ kanji trong đó, chỉ thẻ thoả ô Điều kiện của tab (lần
  Đếm lại gần nhất, như bảng; chữ có thẻ mà không thẻ nào thoả: ghi xám ở dòng tóm tắt) (`1. JP_KJ::JP_KJ-Pick::JP_1_08:30`,
  bộ đôi `JP_2_08:30`), rồi ✎ KJ như
  trên (theo ô ✎ KJ của tab, kể cả khi ô tắt vì ô tách không kèm thẻ kanji). Nhóm đang ôn của mỗi thẻ kanji = note
  từ khớp một dòng dán (so trường `truong_tu` / `truong_doc_tu`, bỏ furigana `[..]`, thẻ HTML, dấu cách; cả dòng
  không khớp thì thử từng đoạn có chữ kanji, ngăn bởi `、・,;/` và dấu cách) + note từ chọn trong Browser; note
  kanji chọn trong Browser chỉ góp chữ của nó. Chữ không có từ đang ôn: xem nhóm liên quan ở trên. Dòng tóm tắt
  dưới ô: số chữ, số thẻ kanji, chữ chưa có thẻ (đỏ), số note từ đang ôn, số dòng khớp; rê chuột: các dòng không khớp.
  Trên thẻ: hai khối ngăn bằng một đường như viền ngoài của bảng (không có chữ tiêu đề); chữ các từ đang ôn to hơn
  một chút; ô đặc biệt (nền đỏ nhạt / cam) đứng đầu nhóm của từ đó.
  - Danh sách đã lưu (`tuong_ung/ds_kanji.py`, lưu ở config bộ sưu tập `admin_genz_ds_kanji`: đồng bộ AnkiWeb,
    máy khác cùng tài khoản cũng có; file cũ `user_files/tuong_ung/danh_sach_kanji.json` tự chuyển vào lúc mở
    profile rồi đổi tên thành `….da_chuyen`): nút `Lưu…` lưu
    nội dung ô thành danh sách có tên; mỗi lần bấm `Tạo bộ JP_KJ…` tự lưu các mục đã dùng vào lịch sử (tên = giờ,
    giữ 50 mục mới nhất; trùng một danh sách đã có thì chỉ đưa nó lên đầu). Nút `Đã lưu…`: ★ danh sách đã lưu, 🕘
    lịch sử (đặt tên thì thành danh sách đã lưu); sửa tên / nội dung (tự lưu), xoá; `Đưa cả danh sách vào ô` hoặc
    `Bốc ngẫu nhiên vào ô` N mục (mỗi dòng một mục; chọn nhiều danh sách: các mục chung, không trùng; nhớ N lần
    trước); tích `Thêm vào cuối ô` để giữ chữ đang có.
- **Nhiều nét trước** (`kj_xep_net`, mặc định `true`): bấm Build bộ thẻ lọc có thẻ kanji (mọi tab, cả Bộ JP_KJ từ
  danh sách) xong thì add-on xếp lại thứ tự: chữ nhiều nét ra trước; cùng số nét: thẻ mới (chưa ôn lần nào) trước,
  rồi giữ thứ tự Anki đã xếp (ô Order). Một bước hoàn tác. Bộ đôi JP-KJ_2 theo đúng thứ tự note của bộ JP-KJ_1. Lệnh tay (bộ có sẵn, hay sau khi bấm Rebuild / Empty +
  Rebuild của Anki: Anki xếp lại theo ô Order của nó, kể cả bấm trên điện thoại): danh sách deck > bánh răng của bộ
  thẻ lọc > `Xếp theo số nét (nhiều nét trước)`; hoặc bấm tên bộ > nút `Xếp theo số nét` ngay sau Rebuild / Empty
  ở hàng nút dưới (chỉ bộ có thẻ kanji). Số nét theo KANJIDIC2 (`so_net.tsv`, © EDRDG, CC BY-SA 4.0; tạo
  lại: `tools/tao_so_net.py`); chữ không có trong bảng xếp sau cùng. Chỉ đổi chỗ thẻ trong bộ lọc: Empty / xoá bộ
  lọc vẫn về lịch cũ; điện thoại đồng bộ xong cùng thứ tự. Anki vẫn cho thẻ đang học dở (learning) ra trước theo giờ
  hẹn, và xen kẽ thẻ mới với thẻ ôn: mỗi loại đúng thứ tự số nét, xen nhau.

**dieu_kien**: ô điều kiện đầu của tab "Tìm tương ứng" (chọn thẻ gốc), viết theo cú pháp tìm kiếm của Anki; ô chọn
mẫu bên trái điền sẵn câu tìm rồi tìm luôn (gõ tay thì ô chọn tự theo: trùng mẫu nào hiện mẫu đó, không thì "Tự gõ
điều kiện"). Mặc định `(rated:1:1 or rated:1:2)` = hôm nay bấm Again hoặc Hard. Mẫu "… hôm qua" dùng
`prop:rated=-1` (`prop:rated=-1:1` = hôm qua bấm Again, `prop:rated=-1:2` = Hard); "Đã từng ôn (mọi lúc)" =
`-is:new`; "Tất cả thẻ" = để trống = mọi thẻ của loại gốc. N ngày bất kỳ: gõ `rated:N` (`rated:N:1` = có Again).
Cột Again / Hard / Điểm đếm các lần bấm trong đúng khoảng ngày của rated trong điều kiện (hôm nay, hôm qua, 7 ngày
qua; không có rated = mọi lúc). Bản trước có ô `Đã ôn:` / `Bấm:` (khoá `tim_thoi_gian`, `tim_ngay`, `tim_bam`): tự
đổi lại thành câu tìm như các mẫu, vd hôm nay + có Again hoặc Hard -> `(rated:1:1 or rated:1:2)`.

**tim_diem_tu**, **tim_diem_den**: hàng `Điểm từ … đến …` của tab "Tìm tương ứng" (dưới các ô điều kiện; gộp từ tab
"Tìm theo điểm" cũ), add-on tự lưu: chỉ lấy thẻ gốc có Điểm (cột Điểm, của thẻ kanji nếu cao hơn)
trong khoảng đó, tính cả hai đầu (`null` = 0 / không giới hạn). Nút bên phải chọn nhanh các khoảng của **nhom_xuat**
và `Tất cả`, trong ngoặc = số thẻ gốc có điểm trong khoảng đó. Gõ xong (Enter / rời ô) thì tìm lại.
Dòng tóm tắt ghi vd `Lọc điểm 2–∞ (hôm nay): bỏ 12 thẻ gốc.` Config cũ có các khoá `diem_…` (tab Tìm theo
điểm) được tự xoá.
Chỉ ôn thẻ kanji (**tag_jp_kj**) vẫn tìm được, như tab Tìm + Tạo (Nghe): thẻ JP_KJ thoả điều kiện thay bằng các từ
nhóm "Đang ôn" trong Note_ (✎ KJ ghi), làm thẻ gốc thêm: một loại gốc thì lấy thẻ loại gốc của note từ đó,
"Mọi loại" thì mọi thẻ của note từ đó. Ô gốc ghi chữ kanji, vd `一月 (JP_KJ: 一)`;
Again / Hard / Điểm = của thẻ kanji (cao nhất) nếu cao hơn của chính từ đó; dòng tóm tắt ghi `Gồm 4 từ "Đang ôn" của
3 thẻ JP_KJ`. Để trống điều kiện thì mọi thẻ đã là gốc, không thêm.

**dieu_kien_them**: các ô điều kiện thêm (nút "+ Thêm điều kiện"), mỗi ô `["and" hoặc "or", điều kiện]`, vd
`[["and", "tag:N2"], ["or", "rated:1:1"]]`. Gộp từ trên xuống, mỗi ô nối với cả phần phía trên nó:
`((ô đầu) and (tag:N2)) or (rated:1:1)`. Ô trống bị bỏ qua; add-on tự lưu.

**tim_goc**: tab "Tìm tương ứng": loại gốc lần trước, vd `"JP_VN"`, hoặc `"*"` = **Mọi loại**; add-on tự lưu
(thay khoá cũ `chieu`). Các loại cần tìm mặc định là mọi loại còn lại (đổi loại gốc thì tích lại cả).
Mọi loại: thẻ thoả điều kiện của mọi loại, mỗi thẻ tìm thẻ tương ứng ở các loại đang tích khác loại của nó, gộp
chung (JP_VN → VN_JP + JP_LS, VN_JP → JP_VN + JP_LS, JP_LS → JP_VN + VN_JP); vd điều kiện "Đã ôn hôm nay" rồi
Tạo bộ thẻ lọc > "Thẻ JP_VN + VN_JP + JP_LS tương ứng" = mặt kia của mọi thẻ đã ôn hôm nay, trong một bộ lọc.
Menu "Tạo bộ thẻ lọc…" luôn theo đúng loại gốc / các loại đang tích: từng loại tương ứng, tất cả, thẻ gốc,
thẻ gốc kèm thẻ tương ứng, thẻ gốc không có cặp (khi **tim_tach** là gộp 1 bộ); lọc theo điểm ở hàng Điểm. Chữ mục menu luôn đủ,
không "…"; rê chuột vào một mục: tên và số thẻ từng loại của các bộ sẽ tạo, vd
`2. 漢字_語彙::JP+VN+LS: JP_VN 500 + VN_JP 480 + JP_LS 460 = 1440 thẻ` rồi `1. JP_KJ::JP_1: JP_KJ 540 thẻ`,
`1. JP_KJ::JP_2: JP_KJ 540 thẻ`.

**tim_tach**: ô tách cạnh nút "Tạo bộ thẻ lọc…" của tab "Tìm tương ứng", như **moi_tach** (cùng mặc định: mỗi loại
từ một bộ): tách thẻ từ theo loại (tag) thành nhiều bộ, kèm thẻ kanji thành bộ riêng. Thẻ từ đang tách (có `|` giữa các
loại từ) thì như tab Tạo thẻ mới: nút thường "Tạo N bộ thẻ lọc…" (không menu), bấm là tạo các bộ từ thẻ gốc + thẻ tương
ứng của mọi loại đã tìm, chia theo loại; dòng trên nút ghi số thẻ từng bộ, vd JP_VN gốc (hoặc Mọi loại), chọn
`JP_VN | VN_JP + JP_LS | JP_KJ`: `Sẽ lấy 21 thẻ + 20 thẻ JP_KJ (…) vào 4 bộ: JP 7, VN+LS 14, JP_1 20, JP_2 20`
= bộ thẻ gốc `JP_22:07`, bộ thẻ tương ứng `VN+LS_22:07`, bộ thẻ kanji `JP_1_22:07` và bộ đôi
`JP_2_22:07`; rê chuột lên dòng đó: tên và số thẻ từng loại của từng bộ (số thẻ không tính thẻ
suspend / bury; phần không có thẻ thì không tạo bộ). Muốn chỉ thẻ gốc, chỉ thẻ tương ứng, thẻ không có cặp, theo
điểm thì chọn lựa chọn thẻ từ gộp (chỉ có thể có `| JP_KJ`). Add-on tự lưu.

**moi_dieu_kien**: điều kiện của tab "Tạo thẻ mới", mặc định `is:new`. Tab này chỉ lấy từ: note mang tag câu
(**tag_cau_ghep**, mặc định `単文`, `長文`) để cho tab "Câu" (dưới).

**moi_thu_tu**: chọn thẻ nào trước: `due` (thứ tự trong deck), `cu` (thêm vào trước), `ngau_nhien`. Chỉ dùng khi
"Từ thẻ" là một loại (**moi_goc**); Mọi loại luôn bốc ngẫu nhiên (ô mờ đi).

**moi_goc**, **moi_kem**: hàng "Từ thẻ [loại ▾] → kèm thẻ tương ứng: ☑ …" của tab "Tạo thẻ mới", như tab Tìm tương
ứng; add-on tự lưu. **moi_goc**: loại gốc, bảng chỉ chọn (và chỉ hiện cột) thẻ loại này, vd `"JP_VN"`; `"*"` = Mọi
loại: bảng bốc ngẫu nhiên trong thẻ của mọi loại cho đủ số Lấy (thẻ mang tag ưu tiên vẫn trước), không kèm (ẩn các ô
tích); `""` = lấy theo khoá cũ `moi_loai` (đúng một loại thì loại đó, không thì Mọi
loại). **moi_kem**: các ô tích sau mũi tên: mỗi thẻ chọn trong bảng kèm thẻ cùng câu (cùng note, như
tab Tìm tương ứng) của các loại này khác loại của nó, mới hay đã học, trừ suspend/bury; `[]` = không kèm. Đổi loại
gốc thì tích lại mọi loại còn lại (như tab Tìm tương ứng). Vd từ thẻ `"JP_VN"`, kèm `["VN_JP", "JP_LS"]`, ô tách
`JP_VN | VN_JP + JP_LS | JP_KJ`: bảng chọn thẻ JP_VN (số Lấy như cũ, chỉ đếm thẻ JP_VN) vào bộ `JP_08:30`, thẻ
VN_JP, JP_LS của chính các câu đó vào bộ `VN+LS_08:30`, thẻ JP_KJ của mọi chữ kanji trong chúng vào
`JP_1_08:30` (và bộ đôi `JP_2_08:30`). Dòng tổng ghi
số thẻ tương ứng mỗi loại và số thẻ không có cặp (đỏ).

**moi_dong**: các dòng (nhóm) của tab "Tạo thẻ mới", mỗi dòng `[khoá, câu tìm]`. Mặc định: N2, N3, N4, N5
(theo tag, mọi deck) và "N2-N3 khác" / "N4-N5 khác" (thẻ trong deck đó không có
tag N2..N5). Các cột JP_VN, VN_JP, JP_LS ghi số thẻ có của từng loại (chỉ hiện cột của loại gốc, **moi_goc**), cột
Tổng (Mọi loại) cộng các loại.
Thêm dòng (vd `["N1", "\"tag:N1\""]`) tuỳ ý.
Thẻ JP_LS nằm chung một deck nên không khớp các dòng theo deck: thẻ JP_LS thuộc một dòng khi chính nó khớp, hoặc
thẻ JP_VN cùng note với nó khớp câu tìm của dòng.

**moi_so_luong**: số thẻ lấy của mỗi dòng (cột Lấy, ngay cạnh cột Nhóm), vd `{"N2": 30}` = lấy 30 thẻ loại gốc của
nhóm N2 (Mọi loại: bốc ngẫu nhiên chung mọi loại, số thẻ mỗi loại tuỳ lần bốc; dòng tổng ghi số thẻ mỗi loại đã
chọn);
thẻ kèm tương ứng (**moi_kem**) không tính vào số này.
Add-on tự lưu; config cũ lưu theo từng loại (`{"N2": {"JP_VN": 10, "VN_JP": 5}}`) được cộng lại thành một số.
Thẻ đã thuộc dòng trên thì dòng dưới không lấy lại; tất cả gom vào một bộ thẻ lọc.

**moi_lay_het**: các dòng đang tích lấy hết (ô tích cạnh cột Lấy: lấy mọi thẻ của nhóm, bỏ qua số), vd `["N5"]`;
add-on tự lưu. Ô tích trên tiêu đề cột đó = tích / bỏ mọi dòng.

**moi_tach**: ô tách cạnh nút "Tạo bộ thẻ lọc…" của tab "Tạo thẻ mới": mỗi phần một bộ, gồm các loại từ; thẻ
kanji kèm theo là một phần riêng, vd `[["JP_VN"], ["VN_JP", "JP_LS"], ["JP_KJ"]]` (ô tách ghi
`JP_VN | VN_JP + JP_LS | JP_KJ`); một phần loại từ = gộp mọi thẻ từ đã chọn vào một bộ, vd
`[["JP_VN", "VN_JP", "JP_LS"], ["JP_KJ"]]`: thẻ từ một bộ, thẻ kanji một bộ (mặc định
`[["JP_VN"], ["VN_JP"], ["JP_LS"], ["JP_KJ"]]`: mỗi loại từ một bộ, vd `JP_08:30`, `VN+LS::VN_08:30`,
`VN+LS::LS_08:30`); `[]` = gộp, không kèm kanji.
Thẻ vẫn chọn như khi gộp (số Lấy tính chung các loại bảng đang chọn), rồi chia theo loại (cả thẻ kèm tương ứng): thẻ JP_VN vào bộ thứ nhất,
thẻ VN_JP và JP_LS vào bộ thứ hai, nên số thẻ mỗi bộ tuỳ lần chọn (dòng tổng ghi rõ, vd `vào 2 bộ: JP 89, VN+LS 177`).
Nút thành "Tạo 2 bộ thẻ lọc…": bấm Build ở hộp của bộ thứ nhất thì hộp của bộ thứ hai tự mở; huỷ hộp thứ nhất thì
bộ thứ hai không tạo. Add-on tự lưu.

**Tab "Câu"** (`tuong_ung/tab_cau.py`): như tab "Tạo thẻ mới" nhưng chỉ lấy câu (note mang tag **tag_cau_ghep**,
mặc định `単文`, `長文`). Cùng các dòng (**moi_dong**); các khoá khác riêng của tab, đầu `cau_` thay `moi_`, cùng nghĩa,
cùng mặc định: **cau_dieu_kien**, **cau_thu_tu**, **cau_goc**, **cau_kem**, **cau_so_luong**, **cau_lay_het**,
**cau_tach**. Mỗi tag câu một bộ, trong deck chứa câu (**nhom_cau_deck** thứ hai), vd
`5. 単文_長文::単文::JP_08:30` và `5. 単文_長文::長文::JP_08:30` (câu có cả hai tag: `長文`). Không kèm thẻ kanji (JP-KJ chỉ lấy từ đơn): ô tách không có
`| JP_KJ`, không có ô ✎ KJ, khung "Bộ JP_KJ từ danh sách"; **cau_tach** cũ có phần `["JP_KJ"]` thì bỏ phần đó, giữ
cách chia loại. Cập nhật nhóm câu để yên các bộ này;
hộp Xoá bộ thẻ lọc ghi tab `Câu`.

Từ gợi ý trên thẻ câu, riêng của tab Câu (không theo tab Tạo thẻ mới): nút `◇ Câu` = **cau_vn_lq_so** (mặc định `1`,
tối đa `20`, `0` = tắt): mỗi chữ kanji của câu vài từ đơn có chữ đó, ghi vào trường `vn_lq_truong` của note câu, mẫu thẻ
hiện thành ô như thẻ từ; chỉ thẻ câu của các bộ tab Câu tạo, làm mới mỗi lần Build / Rebuild các bộ đó trên máy tính.
Nút `★` cạnh bên = cách chọn các từ đó, như ★ của tab Tạo thẻ mới (không có số từ: tab Câu không kèm thẻ kanji):
**cau_kj_lien_quan**, **cau_kj_phu_am**, **cau_kj_uu_tien_he_thong**, **cau_kj_uu_tien_co** (cùng nghĩa, cùng mặc định
với `kj_*`).

Ngữ cảnh câu nghe (mặt sau thẻ câu `単文` / `長文` mang tag `聴解` / `Video`): nút `Ngữ cảnh ±n câu` của tab Câu =
**cau_ngc_so** (mặc định `3`, `1`–`20`): số câu cùng mondai (tag con, vd `聴解::2026-05-23::01`) mỗi phía; câu đầu /
cuối nhóm chỉ có một phía, không lấy câu nhóm khác. Build ở tab Câu ghi số này vào `data-so` của mẫu thẻ (mọi thẻ câu
nghe theo, máy tính và AnkiDroid cùng số; chỉ sửa chữ của mẫu, đồng bộ như thường). Nạp lại mẫu thẻ thì về số của
mẫu tới lần Build sau.

Cặp JP_1 / JP_2 chung mọi tab: tab Câu, Ngữ pháp, Chia thể tạo xong thì thẻ JP-KJ_1 (thoả ô Điều kiện của tab) của các
chữ kanji trong các từ của các bộ vừa tạo gộp vào cặp JP_1 / JP_2 của deck chứa kanji (chưa có thì tạo cặp mới), như tab
Tạo thẻ mới. Từ = từ đơn của kiểu note từ (câu không lấy: JP-KJ chỉ lấy từ đơn) và động từ của **chia_kieu_note**;
điểm ngữ pháp, câu ví dụ không lấy. Thẻ kanji mới vào cặp được ✎ KJ theo **moi_dien_kj** với các từ đó; thẻ đã có
trong cặp giữ Note_ cũ.

**cau_uu_tien_tag** (ô "Ưu tiên tag:" ở hàng "Chọn thẻ nào trước": gõ tag, cách nhau bởi dấu cách hoặc dấu phẩy;
mặc định `["聴解", "Video"]`; trống: không ưu tiên): thẻ của câu mang tag đó (cả tag con) được chọn trước, tag đứng
trước ưu tiên hơn (theo **cau_thu_tu** trong từng phần), chưa đủ số thẻ mới lấy câu khác. Tag không có trong bộ sưu
tập: báo đỏ cạnh ô. Gõ xong Enter hoặc rời ô thì lưu và đếm lại. Áp dụng chung cho mọi loại đang tích của một nhóm (Mọi loại: thẻ mang tag của cả 3 loại bốc trước, rồi tới thẻ khác).

**Tab "Ngữ pháp"** (`tuong_ung/tab_ngu_phap.py`): điểm ngữ pháp (note **gm_kieu_note**) và câu ví dụ của chính các
điểm đó, mỗi thứ một cặp bộ thẻ lọc, cùng thẻ VN_JP / JP_LS của các câu ví dụ, trong deck chứa **gm_deck**, vd:
```
4. 文法
  1. GM_1+GM_2
    GM_1_08:30    điểm: thẻ JP-GM_1 (mặt trước mẫu ngữ pháp)
    GM_2_08:30    cùng điểm: thẻ JP-GM_2 (mặt trước nghĩa Việt)
  2. EX_1+EX_2
    EX_1_08:30    câu ví dụ: thẻ JP_VN
    EX_2_08:30    cùng câu: thẻ JP-VN_2
  VN+LS
    LS_08:30      thẻ JP_LS của các câu ví dụ
    VN_08:30      thẻ VN_JP của các câu ví dụ
```
(Anki xếp theo tên nên deck cặp có số đầu: GM trước EX.) **Loại thẻ JP-GM_2** (nạp một lần bằng add-on `nap_gm2`,
thẻ cũ `Card 1` thành `JP-GM_1`): mặt trước chỉ nghĩa Việt (`Mean_VI`), nhớ ra mẫu; mặt sau như JP-GM_1; dữ liệu
chung note, lịch ôn riêng; thẻ phụ như JP-VN_2: không tự chọn / đếm. Chưa có loại thẻ đôi (JP-GM_2 / JP-VN_2) thì
bộ đó một mình như trước (`4. 文法::GM_08:30`, `4. 文法::EX_08:30`).
Câu ví dụ = câu đã liên kết với điểm (khối trong **gm_truong_vd**, xem **Liên kết ngữ pháp** dưới), mỗi câu là thẻ
JP_VN của nó, theo thứ tự dòng; phải thoả ô Điều kiện như điểm, trừ suspend/bury. VN / LS: thẻ VN_JP / JP_LS của
đúng các câu đó, mới hay đã học, trừ suspend / bury; câu `EX_GM` cũng có (nạp một lần bằng `nap_gm2`: điền `1` vào
VN_JP / JP_LS còn trống; vẫn ngoài hệ thống); câu không có thẻ loại đó thì không có; bộ trống thì không tạo. Bấm Build ở hộp của bộ đầu thì hộp các bộ sau tự mở; bộ GM_2 / EX_2 tự tạo
cạnh bộ gốc như bộ JP_2 (thẻ JP-GM_2 / JP-VN_2 của đúng các note trong bộ gốc). Build xong, thẻ trong bộ xếp đúng
thứ tự: điểm theo thứ tự đã chọn, câu theo thứ tự điểm (câu của điểm đầu trước); bộ đôi, VN, LS cùng thứ tự đó
(Rebuild của Anki xếp lại theo ô Order của nó). Dòng tổng ghi vd `4 điểm ngữ pháp + 6 câu ví dụ + 12 thẻ tương ứng
(VN_JP 6, JP_LS 6) vào 6 bộ: GM_1 4, GM_2 4, EX_1 6, EX_2 6, VN 6, LS 6`. Xoá hết bộ trong một deck cặp / `VN+LS`
thì deck đó cũng xoá. Hộp Xoá bộ thẻ lọc ghi tab `Ngữ pháp`; Cập nhật nhóm câu để yên các bộ này. Add-on tự lưu:
- **gm_deck** (mặc định `4. 文法`): deck chứa trong **deck_bo_loc**; `""` = thẳng trong deck_bo_loc.
- **gm_dong**: các dòng (cấp), mỗi dòng `[khoá, câu tìm]`, mặc định N5…N1: `["N5", "\"tag:GM::N5\""]`… (tag con
  `GM::N5::N5-G001` cũng khớp).
- **gm_dieu_kien** (mặc định `is:new`), **gm_thu_tu** (mặc định `due`), **gm_so_luong**, **gm_lay_het**: như
  **moi_dieu_kien**, **moi_thu_tu**, **moi_so_luong**, **moi_lay_het** của tab Tạo thẻ mới.
- **gm_so_vd** (mặc định `0` = mọi câu): ô `Câu ví dụ`, tổng số câu: lấy vòng tròn (mỗi điểm một câu theo thứ tự
  điểm, rồi vòng sau) để điểm nào cũng có ví dụ; câu chung của nhiều điểm lấy một lần. Dòng tổng ghi vd
  `10 điểm ngữ pháp + 8 câu ví dụ (có 15, điểm có ví dụ: 8/10)`.

**Tab "Chia thể"** (`tuong_ung/tab_chia_the.py`; mở thẳng: menu **Admin_GenZ** > Ôn tập > "Ôn chia thể động từ..."):
thẻ chia thể động từ (note **chia_kieu_note**, mỗi thể một loại thẻ, tên loại = tên trường thể: `V-辞` (thể từ
điển), `V-ます`, `V-ない`, `V-て`, `V-た`, `V-可能形`, `V-意向形`, `V-ば`, `V-命令形`, `V-禁止形`, `V-受身`, `V-使役`,
`V-使役受身`; thể không dùng của một động từ thì không có thẻ). Ô `Hỏi từ thể`: mặt trước hiện động từ ở thể này (thể
bất kỳ, hoặc `Ngẫu nhiên`: mỗi ngày một thể); thể khác thể từ điển thì chỉ lấy động từ có dạng ở thể đó. Hàng `Trả lời
thể`: tích các thể đích muốn ôn (vd chỉ `て`; ô trùng thể hỏi bị khoá); bảng chỉ hiện cột các thể đang tích, mỗi dòng
một cấp, số `Lấy` chung các thể đang tích (chọn theo ô `Chọn thẻ nào trước`), ô tích lấy hết, thẻ suspend/bury không
tính. `Chọn thẻ nào trước` mặc định `Ngẫu nhiên` (`Hỏi từ thể` là `Ngẫu nhiên` thì luôn vậy, ô bị khoá): mỗi động từ một
thẻ, hết từ mới lấy thẻ thứ hai của từ, thẻ trong bộ trộn mọi cấp, vd lấy 30 thẻ được 30 từ; hai cách kia để các thể của
một từ liền nhau.
Ô `Mỗi thể một bộ`: tích thì mỗi thể một bộ thẻ lọc, không thì gộp một bộ. Bộ nằm trong deck chứa **chia_deck**,
tên `VB_<giờ>` (gộp), mỗi thể một bộ: `VB_<thể>_<giờ>`, vd `3. 動詞_活用::VB_08:30`, `3. 動詞_活用::VB_て_08:30`,
`3. 動詞_活用::VB_た_08:30` (thể hỏi không có trong tên). Build xong: thể hỏi được ghi vào trường
`Thể gốc` của note (mỗi thể đích một mục `đích:gốc`, vd `て:ます た:*`; thể từ điển: bỏ mục; một bước hoàn tác `Đặt thể
hỏi (Chia thể)`; một note chỉ giữ một thể hỏi cho mỗi thể đích, bộ tạo sau ghi đè), rồi thẻ xếp đúng thứ tự đã chọn.
Hộp Xoá bộ thẻ lọc ghi tab `Chia thể`; Cập nhật nhóm câu để yên các bộ này. Add-on tự lưu:
- **chia_kieu_note** (mặc định `Japanese_VB`): kiểu note động từ.
- **chia_tag** (mặc định `VB`): tag cấp `VB::N5`… dùng khi **chia_dong** trống.
- **chia_deck** (mặc định `3. 動詞_活用`): deck chứa trong **deck_bo_loc**; `""` = thẳng trong deck_bo_loc.
- **chia_dong**: các dòng (cấp), mỗi dòng `[khoá, câu tìm]`, mặc định N5…N1: `["N5", "\"tag:VB::N5\""]`…
- **chia_goc** (mặc định `辞書形`): ô `Hỏi từ thể`; `*` = ngẫu nhiên (chọn trong tab thì tự tích mọi thể đích, chọn thẻ
  ngẫu nhiên, gộp một bộ).
- **chia_the** (mặc định `["て"]`): các thể đích đang tích; **chia_tach** (mặc định `false`): ô `Mỗi thể một bộ`.
- **chia_dieu_kien** (mặc định `(is:new or is:due)`), **chia_thu_tu** (mặc định `ngau_nhien`), **chia_so_luong**,
  **chia_lay_het**: như **moi_dieu_kien**, **moi_thu_tu**, **moi_so_luong**, **moi_lay_het** của tab Tạo thẻ mới.

**on_dieu_kien**: điều kiện của tab "Tìm + Tạo (Nghe)", mặc định `rated:1`. Ô chọn mẫu bên trái giống tab Tìm tương ứng (Again/Hard, Again, Đã ôn × hôm nay / hôm qua, Again/Hard 7 ngày qua,
Đã từng ôn, Tất cả thẻ, Tự gõ điều kiện): chọn là
lọc luôn. Để trống = tất cả thẻ. Cột Again / Hard / Điểm đếm các lần bấm trong khoảng ngày của rated trong điều kiện;
không có rated (vd Tất cả thẻ) = mọi lúc.

**on_tach**: ô tách cạnh nút "Tạo bộ thẻ lọc…" của tab "Tìm + Tạo (Nghe)", như **moi_tach** nhưng chỉ chia loại từ
(thẻ kanji khớp điều kiện luôn một bộ riêng): mặc định `[["JP_VN"], ["VN_JP"], ["JP_LS"]]` = mỗi loại một bộ
(`JP_22:00`, `VN+LS::VN_22:00`, `VN+LS::LS_22:00`, trong deck chứa nhóm câu của thẻ); `[]` = gộp một bộ
(`JP+VN+LS_22:00`). Add-on tự lưu khi đổi ô.

**thu_muc_xuat**: thư mục ghi file xuất (trống = Desktop).

**nhom_xuat**: các khoảng [từ, đến, tên file, ý nghĩa] theo điểm của note (cộng các thẻ cùng note);
`null` ở "đến" = không giới hạn. Khoảng tính cả hai đầu, nhận số lẻ.

Điểm = số lần Again + 0.5 × số lần Hard, +1 nếu lần bấm cuối hôm nay vẫn là Again (chưa nhớ ra).
Ví dụ: chỉ Hard = 0.5; Again rồi Easy = 1; Again rồi thôi = 2; Again, Again = 3; Again ×4 = 5.
Điểm càng cao = hôm nay quên càng nhiều = càng chưa thuộc. Mặc định (cũng là nút "Khoảng gợi ý"):
0–1 → `0.txt`, 1.5–2 → `1.txt`, 2.5–4 → `2.txt`, từ 4.5 → `3.txt`.

Thẻ kanji (**tag_jp_kj**) không có audio nên không xuất note kanji mà xuất các note JP_VN của từ nhóm "Đang ôn" trong
Note_ (✎ KJ ghi; note từ, mọi loại thẻ của nó; nhóm "Đã học nhiều" không
lấy), vào file theo điểm thẻ kanji. Một note xuất từ nhiều dòng (dòng của nó, các thẻ kanji) vào file của điểm cao
nhất. Cột File của thẻ kanji: `2.txt ← 3 JP_VN` (rê chuột: các từ). Không có từ nào để xuất thay thì cột File ghi
`(không có từ JP_VN)` và dòng tóm tắt báo đỏ theo lý do: Note_ chưa có từ "Đang ôn" (chưa điền ✎ KJ); Note_ cũ chỉ ghi
câu, chưa có từ đơn (bấm ✎ KJ để điền lại); các từ không có thẻ JP_VN.

Thẻ chia thể (note **chia_kieu_note**, mặc định Japanese_VB) có âm riêng cho từng thể, nên không xuất cả note (13 âm)
mà mỗi thẻ đã lọc một dòng, cùng cột với note từ (Japanese_JP-VN): Audio_JP = âm mặt trước (thể hỏi), Audio_VN = âm mặt
sau (thể đích); Expression / Japan = dạng mặt trước, Mean_VI = dạng mặt sau · nghĩa, Image_JP-1; cột khác trống.
Thể hỏi đúng như mẫu thẻ chọn (trường Thể gốc; thể ngẫu nhiên `*`: theo ngày của lần bấm cuối trong khoảng tính điểm).
Cột File: `0.txt ← 2 thẻ` (rê chuột: từng thẻ, mặt trước → mặt sau). Thẻ thiếu một trong hai âm (trường Audio_<thể>
trống) không xuất: cột File `(thiếu âm)` nếu cả note không còn thẻ nào, dòng tóm tắt báo đỏ (bấm: xem các thẻ đó).

**cach_tinh_diem**: add-on tự đặt; dùng để đổi khoảng của cách tính cũ `(Again + Hard) / 2` sang khoảng mới.

**tuy_chon_xuat**: các ô tích giống hộp Export của Anki (html, tags, deck, notetype, guid).

**tu_build** (mặc định `true`), **tu_build_sync** (mặc định `true`): menu Admin_GenZ > Ôn tập > "Tự build bộ thẻ lọc
mỗi ngày" (ô tích Bật, Sync sau khi build; "Build lại ngay..."). Lúc Anki sang ngày mới (Preferences > Next day starts at;
đặt 0:00 thì đúng nửa đêm; Anki tắt lúc đó thì mở lên là build bù), các tab Tạo thẻ mới, Câu, Ngữ pháp, Chia thể đang có
bộ thẻ lọc thì: xoá các bộ cũ của tab đó (thẻ về deck gốc), tạo lại như bấm nút tạo của tab với cài đặt đã lưu (không
mở hộp Build; tên theo giờ build, vd `JP_00:00`), xong thì Sync (cần đã đăng nhập AnkiWeb). Đang ôn, có hộp đang mở,
cửa sổ Tạo bộ thẻ lọc đang mở: đợi, mỗi phút thử lại. Bộ của tab Tìm tương ứng / Nghe và bộ tự làm: để yên. Tab không
còn bộ nào (đã xoá hết): không tạo lại. Ngày đã build ghi trong bộ sưu tập (máy khác sync về không build lại).
Nút **Build toàn bộ** ở thanh dưới màn hình danh sách deck (sau Create Deck / Import File): bấm là xoá mọi bộ thẻ lọc
add-on đã tạo (như danh sách của hộp Xoá bộ thẻ lọc: mọi bộ trong **deck_bo_loc**, cả bộ tab Tìm tương ứng / Nghe —
các bộ này không tạo lại) rồi tạo lại cả 4 tab theo cài đặt đã lưu (cả tab đang không có bộ; tab không ra thẻ nào thì
bỏ qua); không hỏi, không cần ô Bật; xong Sync theo ô Sync sau khi build. Thẻ về deck gốc; Edit > Undo được bước xoá.
Đang ôn, có hộp đang mở: báo bận, không làm.
Lúc tự build / Build toàn bộ Anki không đứng màn hình: việc tìm, đếm thẻ chạy nền, góc dưới báo đang làm tới đâu
(xoá bộ cũ, tab 1/4…4/4, đợi Sync). Lúc đó mở cửa sổ Tạo bộ thẻ lọc bấm tạo thì bị từ chối: đợi báo xong rồi tạo lại.

**deck_bo_loc**: deck chứa mọi bộ thẻ lọc add-on tạo ra (mọi tab), mặc định `Daily_JP::復習::Filter`: hộp tạo bộ
thẻ lọc của Anki điền sẵn tên `Daily_JP::復習::Filter::<tên bộ lọc>`, chọn sẵn phần tên bộ lọc (gõ đè chỉ đổi phần
đó). Deck chưa có thì Anki tự tạo; deck này phải là deck thường, không phải bộ thẻ lọc. Để trống = tạo ở ngoài cùng.

Tên bộ thẻ lọc tạo ra = `<loại>_<giờ tạo>`: loại = tên ngắn các loại trong bộ (JP = JP_VN, VN = VN_JP,
LS = JP_LS, nối bằng `+`; bộ thẻ kanji: `JP_1`, bộ đôi của nó `JP_2`; bộ JP: `JP_1+JP_2::JP_1`, bộ đôi của nó `JP_1+JP_2::JP_2`; tab Ngữ pháp: `1. GM_1+GM_2::GM_1` điểm + bộ đôi
`1. GM_1+GM_2::GM_2`, `2. EX_1+EX_2::EX_1` câu ví dụ + bộ đôi `2. EX_1+EX_2::EX_2`, `VN+LS::VN`, `VN+LS::LS` (chưa
có loại thẻ đôi: `GM`, `EX`); tab Chia thể: `VB`, mỗi thể một bộ `VB_て`, `VB_た`…). Vd `JP+VN+LS_08:30`; tách JP_VN | VN_JP + JP_LS | JP_KJ:
`JP_08:30`, `VN+LS_08:30`, `JP_1_08:30` + `JP_2_08:30`; mỗi loại một bộ (mặc định): `JP_08:30`,
`VN+LS::VN_08:30`, `VN+LS::LS_08:30` (deck gom, **gom_deck**); `JP+VN_22:05` (tab Tìm, JP_VN gốc + VN_JP tương ứng, ô
tách gộp), `JP+VN+LS_22:00` (tab Nghe, ô tách gộp). Bộ tách theo ô tách ghi các loại của phần tách (vd `VN+LS` cả khi bộ chỉ có
thẻ VN_JP), nên các nhóm câu của một lần tạo cùng tên. Tab Nghe: thẻ không phải thẻ từ (vd ngữ pháp) thành bộ
`Khác_22:00`. Tạo 2 lần trong cùng một phút thì Anki thêm `+` vào tên trùng. Tạo bộ xong (cả gộp vào cặp JP_1 / JP_2
có sẵn) thì mọi deck cha của bộ (deck chứa, `VN+LS`, `JP_1+JP_2`, `1. GM_1+GM_2`, deck_bo_loc…) xoè ra ở danh sách deck: Anki tạo
deck cha mới ở trạng thái gộp.
Tên không ghi tab tạo ra bộ: add-on ghi nhớ lúc tạo (config bộ sưu tập `admin_genz_tab_bo_loc`, đồng bộ cùng bộ sưu
tập) cho hộp Xoá bộ thẻ lọc (cột Tab, tích sẵn bộ của tab đang mở) và Cập nhật nhóm câu. Bộ tên bản trước có nhiệm vụ
(`JP_Mới_08:30`, `JP-KJ_1_Câu_08:30`, `EX_GM_08:30`, `ます→て_Chia_08:30`) vẫn được nhận: tab đọc từ tên.

**gom_deck** (mặc định `[["VN_JP", "JP_LS"]]`): các loại của một nhóm mà ô tách (cả 3 tab) chia thành ≥ 2 bộ, mỗi bộ
chỉ gồm loại của nhóm, thì các bộ đó nằm chung một deck thường tên ngắn nhóm (deck gom), vd mặc định:
```
2. 漢字_語彙
  JP_20:19
  VN+LS
    LS_20:19
    VN_20:19
5. 単文_長文
  JP_20:19
  VN+LS
    …
```
(Anki xếp theo tên). Nhóm gộp một bộ (`VN+LS_20:19`) hoặc phần lẫn loại ngoài nhóm (`JP_VN + VN_JP | JP_LS`):
không gom. Xoá bộ thẻ lọc / Cập nhật nhóm câu xoá luôn deck gom không còn bộ nào, không có thẻ. `[]` = tắt.

**Thứ tự deck chứa**: Anki xếp deck cùng cấp theo tên (không kéo thả được), nên tên mặc định các deck chứa trong
**deck_bo_loc** có số đầu: `1. JP_KJ` (**kanji_deck**, trong đó `JP_KJ-Pick`), `2. 漢字_語彙`, `3. 動詞_活用`
(**chia_deck**), `4. 文法` (**gm_deck**), `5. 単文_長文` (**nhom_cau_deck**).

**nhom_cau_deck** (mặc định `["2. 漢字_語彙", "5. 単文_長文"]`): thẻ JP_VN / VN_JP / JP_LS (cả 3 tab) chia tiếp 2 nhóm,
mỗi nhóm một deck chứa trong **deck_bo_loc**: `2. 漢字_語彙` = chỉ từ đơn; `5. 単文_長文` = câu đơn, câu dài. Trong mỗi
deck chứa vẫn tách như ô tách, vd `Daily_JP::復習::Filter::2. 漢字_語彙::JP_08:30`,
`…::2. 漢字_語彙::VN+LS::VN_08:30` (deck gom), `…::5. 単文_長文::JP_08:30`, `…::5. 単文_長文::VN+LS::LS_08:30`. Thẻ không phải thẻ từ (tab Nghe, vd thẻ ngữ
pháp) nằm thẳng trong deck_bo_loc. `[]` = tắt. Config còn mặc định của bản trước (`["1 Từ, câu đơn", "2 Câu ghép"]`,
`["漢字,語彙", "長文"]`, `["漢字_語彙", "長文"]`) thì tự dùng mặc định mới; **Cập nhật nhóm câu** chuyển các bộ trong deck
chứa cũ `長文` sang `単文_長文`.

**kanji_deck** (mặc định `1. JP_KJ`): deck chứa các bộ thẻ kanji trong **deck_bo_loc**, vd `…::1. JP_KJ::JP_1_08:30`.

**kanji_pick_deck** (mặc định `JP_KJ-Pick`): deck chứa riêng các bộ thẻ kanji tạo từ "Bộ JP_KJ từ danh sách" (dán từ
vựng, hoặc chọn note trong Browser > "Tạo bộ JP_KJ từ note đã chọn"), nằm trong deck chứa kanji (**kanji_deck**), vd
`…::1. JP_KJ::JP_KJ-Pick::JP_1_22:37` và bộ đôi `…::1. JP_KJ::JP_KJ-Pick::JP_2_22:37` (**kanji_deck**
trống: `…::JP_KJ-Pick::…`). Cập nhật nhóm câu để yên các bộ trong đó. `""` = như bộ thẻ kanji khác (**kanji_deck**).
`""` = thẳng trong deck_bo_loc. Trùng tên một deck chứa nhóm câu thì bỏ (bộ thẻ kanji ra ngoài cùng).
Nhóm của một note, xét lần lượt:
1. có tag **tag_cau_ghep** (mặc định `["単文", "長文"]`) → câu (`単文_長文`);
2. có tag **tag_cau_don** (mặc định `["漢字"]`) → từ (`漢字_語彙`);
3. không có các tag đó: phân loại chữ trường **truong_tu** bằng phần **phan_loai**: từ đơn → từ; còn lại, hoặc không
   phân loại được (thiếu bộ tách từ, không có chữ Nhật) → câu. Deck từ chỉ có từ đơn.
Config còn mặc định cũ (`tag_cau_don` `["漢字", "語彙"]` / `["漢字", "単文"]`, `tag_cau_ghep` `["長文"]`) thì tự dùng
mặc định mới.

Note cùng câu (JP_VN, VN_JP, JP_LS cùng chữ ở truong_tu) luôn chung nhóm: gắn tag ở một note là đủ. Phần **phan_loai**
tự gắn 漢字 / 単文 / 長文 cho note từ vựng (`Japanese_JP-VN`, `Japanese_Sentence`); sửa tay thì đổi tag (tag con `単文::N4` cũng tính).

**Cập nhật nhóm câu** (menu **Admin_GenZ** > Ôn tập > "Cập nhật nhóm câu của bộ thẻ lọc...", hoặc nút trong hộp Xoá bộ thẻ lọc):
đưa các bộ thẻ lọc đã tạo về đúng quy tắc hiện tại, không phải xoá rồi tạo lại bộ. Hỏi trước, liệt kê việc sẽ làm:
- gắn tag sau khi đã tạo bộ (vd trên điện thoại, đồng bộ về máy): thẻ nằm sai nhóm chuyển sang bộ cùng tên ở deck
  chứa của nhóm kia (chưa có thì tạo, tuỳ chọn chép từ bộ cùng tên), bộ hết thẻ thì xoá;
- bộ tên kiểu cũ (`Mới JP N2-5 08:30`) và tên bản trước có nhiệm vụ (`JP_Mới_08:30`) đổi tên theo quy tắc trên
  (`JP_08:30`), ghi nhớ tab; các bộ cùng tab, loại, giờ là một họ; bộ trong deck chứa kiểu cũ (`1 Từ, câu đơn`, `2 Câu ghép`, `漢字,語彙`, `長文`) chuyển sang `漢字_語彙` /
  `単文_長文`, bộ thẻ kanji ngoài cùng vào `JP_KJ`; deck chứa kiểu cũ đã trống thì xoá;
- bộ tạo trước khi có nhóm câu (thẳng trong deck_bo_loc) được chia vào 2 deck chứa.
Thẻ không đổi lịch ôn; bộ tự đặt tên khác, deck ngoài deck_bo_loc không bị đụng. Hoàn tác: Edit > Undo.

**Xoá bộ thẻ lọc…** (nút ở cả 3 tab): liệt kê các bộ thẻ lọc trong **deck_bo_loc** (cả trong deck chứa nhóm câu / kanji, và
bộ thẻ lọc ở nơi khác có tên kiểu trên, vd tạo trước khi có deck_bo_loc), cột Tab = tab đã tạo, Số thẻ (0 = đã học
hết), Tạo lúc; các bộ của tab đang mở được tích sẵn. Xoá bộ thẻ lọc không mất thẻ: thẻ về lại deck gốc với hạn ôn cũ;
hoàn tác bằng Edit > Undo. Deck thường (vd deck chứa nhóm câu) không bao giờ bị liệt kê.

**Sinh thẻ** (Admin_GenZ > Tạo thẻ): thêm thẻ VN_JP / JP_LS còn thiếu của mỗi note từ (**kieu_note_tu**) và note
JP_KJ cho chữ kanji chưa có thẻ. Đủ cả thì chỉ báo; có việc thì mở hộp xem trước, tích chọn rồi bấm "Sinh …"; một bước
hoàn tác `Sinh thẻ` (Edit > Undo). Import câu mới: import vào **kieu_note_tu** (từ: `Japanese_JP-VN`, câu:
`Japanese_Sentence`), gắn tag `JP_VN`, rồi bấm Sinh thẻ.
- Browser: chọn thẻ rồi bấm nút **Sinh thẻ** trên thanh menu của Browser (sau menu Admin_GenZ), hoặc Admin_GenZ > "Sinh thẻ cho
  note đã chọn": chỉ các note đang chọn và chữ kanji của chúng (chưa chọn gì: cả bộ sưu tập).
- Note cần sinh: note trong hệ thống còn thiếu loại thẻ nào, và note của **kieu_note_tu** mang tag loại (`JP_VN`,
  `VN_JP`, `JP_LS`; vd note mới nhập). Sinh = điền `1` vào trường điều khiển của loại thiếu, Anki tự tạo thẻ; note vào
  hệ thống thì bỏ tag loại (cả tag con), tag khác giữ nguyên. Không thêm note nào: thẻ mới cùng note, cùng nội dung.
- Deck: **sinh_the_deck** `{loại: deck}` nếu có, vd `{"JP_LS": "Daily_JP::復習::Japanese_LS"}`; không ghi thì theo
  cách các note đủ loại đang xếp: thẻ có sẵn của note ở deck nào thì thẻ mới vào deck mà loại đó hay ở nhất trong các
  note đủ loại có thẻ cùng loại, cùng deck (vd JP_VN ở `N2-N3` -> VN_JP vào `N2-N3`, JP_LS vào `Japanese_LS`); không
  có note nào như thế thì deck nhiều thẻ nhất của loại đó. Vài thẻ lạc deck không làm đổi kết quả. Thẻ đang trong bộ
  thẻ lọc tính theo deck gốc. Cột "Sẽ thêm → deck" ghi trước deck của từng thẻ.
- Không sinh, chỉ báo (bấm để xem trong Browser): note kiểu khác mang tag loại (vd nhập nhầm vào kiểu note khác;
  nhập lại vào **kieu_note_tu** thì sinh được).
- Chữ kanji trong **truong_tu** của mọi câu chưa có note JP_KJ (Browser, note đã chọn: của mọi note đã chọn, kiểu
  nào cũng được, vd `Japanese_VB` lấy trường sắp xếp `V-辞`; cả bộ sưu tập: chỉ note từ): thêm bằng phần Thẻ kanji (Japan = chữ, deck, tag
  theo config phần `kanji`; chữ trong `bo_qua` của phần đó không thêm). Expression đề xuất theo âm KANJIDIC2 (âm
  Kun đứng một mình, không có thì âm On), nháy đúp ô để sửa. Phần Thẻ kanji không nạp được thì bỏ bước này.

**Liên kết ngữ pháp**: nối câu ví dụ (note từ) với điểm ngữ pháp bằng tay. Mở: Browser > chọn note >
Admin_GenZ > "Liên kết ngữ pháp..." (chọn note ngữ pháp: hiện các câu của nó), màn ôn > chuột phải, hoặc menu **Admin_GenZ**
> Ôn tập > "Liên kết ngữ pháp..." (các câu chưa liên kết).
Hai chiều: thẻ ngữ pháp có bảng Ví dụ (bấm câu: xem câu); mặt sau thẻ câu (JP_VN, VN_JP, JP_LS) có hàng **Ngữ pháp**:
các điểm nhận câu đó làm ví dụ (mẫu ngữ pháp, nghĩa, biến thể), bấm: xem điểm (máy tính: cửa sổ Preview, Shift + bấm:
Browser; AnkiDroid: khung xem trước, cần bật Globally allow dangerous JavaScript APIs). Máy tính: add-on ghi danh sách
lúc hiện thẻ (`tuong_ung/ngu_phap_nguoc.py`); AnkiDroid: mẫu tự tìm. Không ghi gì vào note câu.
- **gm_kieu_note** (mặc định `Japanese_GM`): kiểu note ngữ pháp, mỗi note một điểm (tên ở **truong_tu**, nghĩa ở
  `Mean_VI`).
- **gm_truong_vd** (mặc định `Note_`): add-on ghi các câu đã liên kết vào trường này của note ngữ pháp, khối
  `<div class="gm-vd">`, mỗi câu một dòng `<span data-nid="…" data-bt="biến thể">` (Expression của câu, furigana sẵn).
  Chữ tự ghi ngoài khối giữ nguyên. Không gắn tag, không sửa note câu.
- **gm_tag_vd** (mặc định `EX_GM`): note mang tag này (cả tag con) cũng là câu ví dụ, và luôn ngoài hệ thống
  (câu ví dụ ngữ pháp nhập sẵn: thẻ JP_VN, VN_JP, JP_LS của chúng chỉ tab Ngữ pháp dùng, tab khác bỏ qua); để trống
  thì chỉ note từ trong hệ thống.
- **gm_truong_tag** (mặc định `Tag`): trường mã của điểm ngữ pháp, vd `N3-G001`. Menu **Admin_GenZ** > Ôn tập >
  "Ghép câu ví dụ ngữ pháp theo tag...": mỗi note ngữ pháp có trường này = T nhận mọi câu mang tag
  `<gm_tag_vd>::…::T-<số cột Ví dụ><a, b…>` (vd `EX_GM::N3::N3-G001-2a`), xếp theo cột rồi a, b; câu đã liên kết giữ
  nguyên (cả biến thể), không bỏ liên kết nào; hỏi trước, một bước hoàn tác `Ghép câu ví dụ ngữ pháp theo tag`, xong
  báo note không có câu nào, câu không khớp note nào. Biến thể câu mới tự điền khi tên điểm có từ 2 biến thể gợi ý
  (luật dưới đây): biến thể có chữ cố định nằm trong câu (bỏ cách đọc, chỗ trống `N` `V-る`, chú thích trong ngoặc
  có chữ Latin), bỏ biến thể nằm gọn trong biến thể dài hơn cũng khớp (`でした` trong `じゃありませんでした`); còn
  một thì lấy, còn nhiều thì lấy biến thể thứ k nếu câu ở cột Ví dụ k và biến thể đó khớp; không thì để trống (sửa
  tay ở hộp Liên kết).
- Hộp: trái là các câu (Câu đã chọn / Câu chưa liên kết / Mọi câu, ô lọc), chọn nhiều; phải là các điểm đã liên kết
  với câu đang chọn (Bỏ liên kết), ô tìm điểm ngữ pháp, ô biến thể, nút Liên kết (câu đã liên kết: đổi biến thể).
  Bấm là ghi ngay, mỗi lần một bước hoàn tác `Liên kết ngữ pháp`. "Thêm điểm ngữ pháp..." mở cửa sổ Add với tên lấy
  từ ô tìm.
- Ô biến thể gõ tay được; danh sách gợi ý lấy từ tên điểm ngữ pháp theo luật dưới đây (bỏ cách đọc `[かな]`), rồi các
  biến thể đã dùng. Mẫu thẻ gạch chân, tô màu theo đúng luật và thứ tự này.
  - Mảnh: đoạn giữa các dấu `+` `/` và xuống dòng; `…` `〜` ở hai đầu mảnh bỏ qua. Chỗ trống: mảnh có chữ Latin ngoài
    ngoặc hoặc từ loại (`N`, `V-る`, `A-い`, `Naだ`, `辞書形`). Chữ cố định: mảnh chữ Nhật còn lại (`といい`, `から`).
  - Ngoặc có dấu ngăn `/ ・ 、 , ;` (mỗi phần tối đa 12 ký tự) là lựa chọn: `N + 中 (ちゅう / じゅう)` -> `ちゅう`,
    `じゅう`. Ngoặc khác là chú thích, giữ nguyên trong biến thể: `Adj(i)-くない`.
  - `/` ngoài ngoặc, hai mảnh hai bên cùng loại: chỉ chọn mảnh đó. `N + から / で + つくります` -> `から`, `で`;
    `別に + V-ない / Adj-くない / N + ではない` -> `V-ない`, `Adj-くない`, `N`.
  - Hai mảnh khác loại (một chỗ trống, một chữ cố định): chọn cả cụm, bỏ các mảnh chung ở đầu và cuối.
    `V-た + ことがある / V-る + ことがある` -> `V-た`, `V-る`.
  - Mỗi dòng cũng là một lựa chọn; dòng không có `/` lấy phần khác các dòng khác. Ba dòng `N/Naだ + といい`,
    `A-い + といい`, `V-る + といい` -> `N`, `Naだ`, `A-い`, `V-る`.
  - Chỉ một dòng, không lựa chọn: từng chỗ trống. `V-可能形 + ようになる` -> `V-可能形`; `まだ + …ていません` -> không có.
  - Mỗi biến thể tối đa 12 ký tự (không tính khoảng trắng, chú thích trong ngoặc); xếp theo thứ tự trong mẫu.

Dùng: menu **Admin_GenZ** > Ôn tập > "Tạo bộ thẻ lọc..." (5 tab: Tạo thẻ mới, Tìm tương ứng, Tìm + Tạo (Nghe), Ngữ pháp, Chia thể). Mọi thứ trên chỉnh ngay trong cửa sổ, lần sau tự nhớ.
Câu cảnh báo ở dòng tóm tắt các tab (chữ đỏ gạch chân, vd `2 thẻ không có cặp JP_LS`, `1 note kanji … không xuất`;
xám: chữ kanji có thẻ mà không thoả điều kiện) bấm được: mở Browser đúng các thẻ bị cảnh báo. Câu chỉ báo thiếu số
lượng (`thiếu 3`) hay tag không có thì không có thẻ để mở.

## `phan_loai`: Phân loại tag từ vựng (漢字 / 単文 / 長文)

Mỗi note các kiểu **kieu_note** (một tên hoặc danh sách; mặc định `["Japanese_JP-VN", "Japanese_Sentence"]`) và
**kieu_note_cau** (mặc định `Japanese_Sentence`: kiểu note chỉ chứa câu, không bao giờ nhận 漢字) mang đúng một tag phân loại:

- **tag_tu_don** (mặc định `漢字`): từ đơn: từ gốc, từ đã chia (割れます, 触って), từ ghép không trợ từ (研究室), て +
  động từ phụ (急いでいる), câu chào / cụm cố định (いらっしゃいませ), từ có trong JMdict dù có trợ từ (いつでも, 女の人),
  số đếm / giờ (四十二, 七時), katakana. Không phải: cụm có trợ từ (約束を破る), danh từ + です (学生です), mảnh ngữ pháp
  (ましょうか), cụm số lượng (水2杯).
- **tag_cau_dai** (mặc định `長文`): câu dài: từ hai câu có vị ngữ (。！？, xuống dòng), câu hai vế (nối bằng て, から,
  たら, ば, が, けど, ので, し, ながら, と…, 嫌いで、, 連用中止 開け、; vế có vị ngữ + 、: 疲れていないかどうか、…), hoặc có vị
  ngữ và dài từ **cau_dai_chu** (mặc định 25) chữ (không tính dấu câu, dấu cách; `0` = không xét độ dài). Không tính
  vế: てもいい, てはいけない, なければならない, について / として, liên từ đầu câu (だから, でも, なので).
- **tag_cau_don** (mặc định `単文`): còn lại: câu một vế (猫がいます, 待ってください), mảnh / mẫu ngữ pháp (〜なら).

Chữ để xét: trường `Japan` (chữ đọc TTS); `Japan` trống hoặc chỉ là cách đọc kana của `Expression` có kanji: `Expression`.
Không có chữ Nhật: để yên. **xoa_tag_nhat** (mặc định `true`): xoá các tag có chữ Nhật khác (文法, 語彙, 問題…), trừ
**giu_tag** (mặc định `["聴解"]`, cả tag con `聴解::…`); tag không có chữ Nhật (`JP_VN`, `N3`) giữ nguyên.

- **Tự động khi thêm note** (hộp Add, add-on khác, AnkiConnect): gắn tag ngay lúc thêm. Hộp Add giữ tag của note vừa
  thêm cho note sau (như mọi tag), nên hộp tag hiện tag phân loại của note trước; note sau vẫn được xét lại khi thêm.
- **Tự động sau mỗi lần đồng bộ**: note chưa có tag phân loại nào (vd thêm trên điện thoại) thì gắn, báo số note; nhiều
  hơn **tu_dong_toi_da** (mặc định 300) note thì chỉ báo, chạy tay.
- **Chạy tay**: menu **Admin_GenZ** > Tạo thẻ > "Phân loại tag từ vựng (漢字 / 単文 / 長文)..." (mọi note), Browser >
  Admin_GenZ > "Phân loại tag note đã chọn" (cả note đã có tag: vd sửa chữ xong). Hỏi trước, liệt kê số note đổi; Edit >
  Undo được. Note nhập từ file (.apkg / .csv) không qua hook: chạy tay.
- Muốn đổi tay một note: sửa tag sau khi thêm (tự động chỉ xét note mới / chưa có tag; chạy tay thì xét lại cả note đó).
- **bat** (mặc định `true`): `false` = tắt phần tự động (menu vẫn chạy).

Cần bộ tách từ (fugashi + unidic-lite, ~250 MB) và bảng JMdict trong `Admin_GenZ/phan_loai/thu_vien/` (không đưa lên git).
Máy mới thì cài (Python 3.13 như Anki):

```
py -3.13 -m pip install --target "%APPDATA%\Anki2\addons21\Admin_GenZ\phan_loai\thu_vien" fugashi unidic-lite
py -3.13 -I "%APPDATA%\Anki2\addons21\Admin_GenZ\tools\doc_jmdict.py" JMdict_e.gz "%APPDATA%\Anki2\addons21\Admin_GenZ\phan_loai\thu_vien\jmdict.tsv"
```

(`JMdict_e.gz`: tải ở trang JMdict của EDRDG, giấy phép CC BY-SA 4.0.) Thiếu thì phần tự động báo một lần mỗi phiên, note
vẫn được thêm.

## `sua_furigana`: Sửa furigana (thêm dấu cách trước cụm kanji[cách đọc])

Browser: chọn note (Ctrl+A: chọn hết) > nút **Sửa furigana** trên thanh menu (cũng ở menu Admin_GenZ, chuột phải). Sửa
ngay, không hỏi; chỉ thêm dấu cách, một bước Edit > Undo `Sửa furigana (thêm dấu cách)`.

- **truong** (mặc định `["Expression"]`): các trường thêm **mọi** dấu cách còn thiếu. Khung chữ của mẫu thẻ đặt furigana
  lên mọi chữ kể từ dấu cách gần nhất, nên thiếu là hiện sai:
  - sau kana, dấu câu: `あんなに練習[れんしゅう]` → `あんなに 練習[れんしゅう]`, `、下手[へた]` → `、 下手[へた]`, `お茶[ちゃ]` → `お 茶[ちゃ]`;
  - sát `]` của cụm trước: `六[ろく]時[じ]` → `六[ろく] 時[じ]`;
  - sau số, kanji không có furigana: `30分[ぷん]` → `30 分[ぷん]`, `毎日練習[れんしゅう]` → `毎日 練習[れんしゅう]`.
- **Mọi trường khác** (Note_, Explain, Ex_…): chỉ thêm ở chỗ đang hiện sai. Mẫu thẻ tự tách gốc bằng cách so kana, chỉ
  nhầm khi kana đứng trước tình cờ khớp cách đọc: `に人気[にんき]` hiện 人気 đọc んき → `に 人気[にんき]`.
- Cụm mà cách đọc phủ hết thì để liền: `母の日[ははのひ]`, `お茶[おちゃ]`, `3ヶ月[さんかげつ]`, `12時[じゅうにじ]`, `今日[きょう]`. Chỗ bắt đầu của
  cụm tìm theo âm KANJIDIC2 và từ điển pykakasi; từ không có trong đó thì so kana. Không chắc thì để yên.
- Không sửa dấu cách đứng sai chỗ (`15 分[じゅうごふん]`).
- **phim_tat** (mặc định trống): phím tắt trong Browser.

## `lam_trong`: Làm trống trường

Browser: chọn note (Ctrl+A: chọn hết) > nút **Làm trống trường** trên thanh menu (cũng ở menu Admin_GenZ, chuột phải).
Hộp hiện mọi trường của các note đó, số note có nội dung, một ví dụ: chọn một trường > **Làm trống …**. Một bước Edit >
Undo `Làm trống trường <tên>`.

- Nhiều kiểu note cùng lúc được: trường cùng tên tính chung, note không có trường đó thì để yên.
- Cảnh báo (vẫn xoá được): trường chính, vd `Japan` (chữ hiện trong Browser); trường mà thẻ cần ở mặt trước, vd `VN_JP`,
  `JP_LS`: thẻ còn đó nhưng trống, Tools > Empty Cards mới xoá thẻ.
- Chỉ xoá chữ trong trường. File âm thanh, ảnh vẫn còn trong thư mục media (dọn: Xoá audio không dùng, Tools > Check
  Media).
- **phim_tat** (mặc định trống): phím tắt trong Browser.

## `claude`: Điền thẻ bằng Claude

**Đăng nhập**: không cần sửa gì ở đây. Mở cửa sổ "Điền thẻ bằng Claude...", bấm **Đăng nhập** ở dòng đầu:
trình duyệt mở trang Claude Console, đăng nhập rồi bấm Authorize là xong (add-on dùng CLI chính thức
`ant` trong thư mục bin). Bấm Chạy khi chưa đăng nhập thì add-on tự mở bước này.

**api_key**: chỉ dùng nếu không muốn đăng nhập bằng trình duyệt; nhập qua nút "Dùng API key…" cho tiện.
Key tạo ở https://platform.claude.com/settings/keys, lưu dạng chữ thường trong meta.json: đừng chia sẻ file đó.

**model**: mặc định `claude-opus-5-5`. Rẻ hơn: `claude-sonnet-5-5` hoặc `claude-haiku-5-5`. Đổi được ngay trong cửa sổ.

**effort**: `low` / `medium` / `high` / `xhigh` / `max`. Cao hơn = phân tích kỹ hơn, chậm và tốn token hơn.

**so_luong_song_song**: số thẻ gửi Claude cùng lúc (1–20). Chọn 20 thẻ và đặt 20 thì cả 20 chạy một lượt. Gặp lỗi 429 (vượt giới hạn tốc độ của tài khoản) thì giảm xuống.

**chi_dien_truong_trong**: `true` = chỉ điền trường đang trống, không ghi đè nội dung đã có.

**phim_tat**: phím tắt mở cửa sổ trong Browser, vd `Ctrl+Alt+L`. Để trống = không dùng phím tắt.

**truong**: các cặp [tên trường, cột tương ứng trong prompt]. Thứ tự ở đây là thứ tự hiện trong cửa sổ.

**truong_chon**: các trường được tích sẵn (add-on tự lưu lựa chọn lần trước). Để trống = tích hết.

Prompt sửa trong tab "Prompt" của cửa sổ; bấm "Lưu prompt" là ghi thẳng vào `prompt.md` (bấm Chạy cũng tự lưu).

Đổi phim_tat thì mở lại Browser để có hiệu lực.

## `kanji`: Thẻ kanji JP_KJ (thêm note, điền Expression)

Cửa sổ **Thẻ kanji** cho kiểu note `Japanese_JP-KJ`: thêm note cho kanji còn thiếu, điền trường `Expression` dạng
furigana `漢[かん]`. Mở: menu **Admin_GenZ** > Tạo thẻ > **Thẻ kanji: thêm note, điền Expression**.
**Không tự chạy** khi mở Anki: chỉ ghi khi bấm **Ghi**.

**Bảng**: mỗi chữ kanji một dòng: ✓ | Chữ | Note | Expression hiện tại | Expression mới | Trạng thái.
- Chữ lấy từ tên file trong collection.media (file tên đúng một chữ Hán, vd `漢.gif`, `漢.svg` của phần GIF tiếng Nhật;
  bỏ `漢_zh.gif`, `漢_tw.gif`, `漢字.gif`, kana, `々`, bộ thủ `⺉`…) và từ note đã có (chữ kanji đầu tiên của `Japan`).
- Note: `JP_KJ ✓` có note, `✓×2` hai note, `＋` chưa có (Ghi thêm note: `Japan` = chữ, `Expression`, tag, bộ thẻ),
  `＋tag` note thiếu tag (Ghi gắn), `–` chữ trong `bo_qua`.
- **Hiện**: Cần làm / Mọi chữ | ＋ Thiếu note / tag, Sẽ điền, Sẽ sửa, Không có cách đọc, ✓ Đã đúng | ✎ Chọn tay,
  Đang tích. **Tìm**: lọc theo chữ, Expression, cách đọc, âm On / Kun.
- Bấm tiêu đề ✓: tích / bỏ tích mọi dòng đang hiện. Dòng có việc được tích sẵn.
- Phím trong bảng: `1`–`9` chọn cách đọc thứ n, `Space` tích / bỏ tích các dòng đang chọn, `Delete` về đề xuất.
  Nhấp đúp: gõ tay.
- Khung phải: furigana xem trước, GIF nét (nếu có), âm On / Kun (KANJIDIC2, chỉ để chọn cách đọc), các cách đọc
  (★ = đề xuất), ô gõ tay, ↺ Đề xuất.
- **Ghi N dòng → M note**: thêm note / tag còn thiếu, ghi Expression mới của các dòng đã tích, một bước hoàn tác
  (Edit > Undo).

**Expression mới**:
- **Thẻ kanji** (`Japan` một chữ): cách đọc khi chữ **đứng một mình**, nối bằng `・`, theo âm On / Kun của KANJIDIC2:
  - **âm Kun đứng một mình** = âm Kun không có `.` (cần okurigana: `お.りる` = 降りる) và không có `-` (tiền / hậu
    tố): `海[うみ]`, `人[ひと]`, `上[うえ・かみ]`, `生[き・なま]`;
  - âm chỉ là âm có `.` viết liền bị bỏ (`生`: `うまれ` = `う.まれ`);
  - chữ không có âm Kun đứng một mình: **mọi âm On**, hiragana: `降[こう・ご]`, `書[しょ]`, `漢[かん]`,
    `行[こう・ぎょう・あん]`;
  - ngoại lệ: chữ đứng một mình đọc âm On mà KANJIDIC2 có âm Kun, vd `本` → `本[もと]` (hay dùng `ほん`): bấm nút
    cách đọc ở khung phải hoặc gõ tay;
  - quy tắc `giu`: Expression đã có `[ ]` thì giữ (vd âm phần Tìm tương ứng (`tuong_ung`) điền theo từ khi tạo bộ thẻ lọc:
    `随[ずい]`, `生[せい・う]`); chỉ Expression trống, hoặc quy tắc `lai`, mới theo dạng này;
  - khung phải: nút 1 ★ = đề xuất, rồi đủ âm On, từng âm Kun đứng một mình, cách của pykakasi;
  - chữ KANJIDIC2 không có (bộ thủ, chữ mở rộng): như dưới (pykakasi).
- `theo_tu.py`: tách âm từng chữ trong từ theo KANJIDIC2 (`独学[どくがく]` → `独[どく] 学[がく]`), dùng bởi phần Tìm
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
- Không có cách đọc mà dòng vẫn được tích (thêm note / tag): Ghi không đổi `Expression` của note đã có.
- Khác code cũ: chữ kanji một mình (không có kana) code cũ coi là tiếng Trung → pinyin; ở đây luôn là furigana.
- pykakasi không biết chữ mở rộng (`𠂊`, `㐬`…) → "Không có cách đọc", gõ tay.

| Khoá | Ý nghĩa |
|---|---|
| `quy_tac` | `giu` / `lai`, chọn ở cửa sổ (tự lưu). |
| `truong_expression` | Trường nhận furigana (mặc định `Expression`). |
| `bo_qua` | Chữ không thêm note, vd `"𠂊𠆢"` (xoá note của chữ đó mà không muốn nó được thêm lại). |
| `loai` | Mỗi dòng một kiểu note: `kieu_note`, `truong` (trường chứa chữ, `Japan`), `tag` (gắn vào note mới / note thiếu tag; phần Tìm tương ứng (`tuong_ung`) tìm thẻ kanji theo tag này), `bo` (bộ của note mới, chưa có thì tạo). |

Bản cũ: thẻ VN_KJ, điền âm On / Kun (`Onyomi` / `Kunyomi`), thẻ Cloze âm Kun, điền bộ thủ (`Radical`) và ô **Ghi**
đã bỏ. Config cũ còn dòng `loai` của `Japanese_VN-KJ`, các khoá `truong_on`, `truong_kun`, `truong_nghia`, `kun_…`,
`truong_bo`, `dang_bo`, `ghi` thì tự bỏ.

Dữ liệu `am_on_kun.tsv`: KANJIDIC2 bản 2026-12-08, (c) Electronic Dictionary Research and Development Group, giấy phép
CC BY-SA 4.0 (https://www.edrdg.org/edrdg/licence.html); chỉ giữ âm On / Kun (`ja_on`, `ja_kun`). Tạo lại từ bản mới:
`python -I tools/tao_am_on_kun.py kanjidic2.xml.gz`.
Thư viện kèm trong `vendor/`: pykakasi 2.3.0 (GPLv3+), jaconv, deprecated, wrapt.

## `audio`: Tạo audio (Google TTS / bản sao file mẫu), đổi tên audio

**khoa_google**: đường dẫn file khoá service account (JSON) của Google Cloud. Để trống = dùng hồ sơ Google đang chọn
của TextToImageWebAPI (`%APPDATA%\TextToImageWebAPI\settings.json`). Chọn file ngay trong cửa sổ bằng nút
"Chọn file khoá…". Đừng chia sẻ file khoá.

**giong**: giọng đọc theo ngôn ngữ (`english`, `japanese`, `vietnamese`, `chinese`). Đổi được trong cửa sổ; bấm
"Tải danh sách giọng" để lấy đủ giọng của Google. Giọng Standard rẻ nhất (4 triệu kí tự miễn phí mỗi tháng).

**khoang_lang**: số giây im lặng cuối mỗi file (như web app, mặc định 1.0). **toc_do**: tốc độ đọc 0.5–2.0.

**song_song**: số file gọi Google cùng lúc. **request_moi_phut**: trần số lần gọi mỗi phút (hạn mức của Google);
gặp lỗi 429 thì giảm.

**phim_tat**: phím tắt mở cửa sổ trong Browser, vd `Ctrl+Alt+A`. Để trống = không dùng. Đổi thì mở lại Browser.

**kieu_note**: trường audio của từng kiểu note.
- `ten`: tên kiểu note (một hoặc danh sách); `tien_to`: tiền tố tên file mới (`JP`, `EN`…).
- `truong`: mỗi dòng `audio` = trường ghi `[sound:]`, `nguon` = trường lấy chữ để đọc, `ngon_ngu` = giọng nào đọc,
  `so` = phần số trong tên file:
  - `le`: số lẻ của note, vd `JP-13-12-2026_001.mp3`
  - `chan`: số chẵn (= lẻ + 1), vd `JP-13-12-2026_002.mp3`
  - `le-1`, `le-2`…: bám số lẻ, vd `JP-13-12-2026_001-1.mp3`; `chan-1`… bám số chẵn.
- `doc_kana: true` (tuỳ chọn): trường nguồn viết kiểu Expression (`漢字[かな]`) thì đọc theo phần trong ngoặc thay
  cho chữ Hán (như bộ lọc `kana:` của Anki), vd thẻ chia thể `行[い]って` đọc いって, không bị đoán thành おこなって.
  Không có = giữ chữ Hán, bỏ phần trong ngoặc. Japanese_VB: 13 trường `Audio_<thể>` ← `V-<thể>`, `Audio_辞` số chẵn,
  các thể còn lại `chan-1`…`chan-12` (ます, ない, て, た, 可能形, 意向形, ば, 命令形, 禁止形, 受身, 使役, 使役受身).

Tên file: `{tiền tố}-{dd-MM-yyyy}_{số}.mp3`, mỗi note một cặp số. Note đã có `[sound:]` đúng mẫu ở một trường audio
thì trường còn trống dùng lại cặp số đó; note chưa có thì lấy cặp số mới theo ngày chọn trong cửa sổ (bỏ qua số đã có
trong media, trong note khác hoặc trong Output Folder của web app — `audioOutputFolder` ở settings.json). File cùng
tên đã có trong media thì không gọi Google, chỉ ghi vào trường. Chỉ ghi vào trường đang trống: trường đã có nội dung
(kể cả ảnh) giữ nguyên.

**bo_chon**: các trường audio đang bỏ tích (`kiểu note::trường`), add-on tự lưu.

**cach_tao**: cách tạo, chọn ở đầu cửa sổ (add-on tự lưu): `google` (mặc định) đọc chữ của trường nguồn bằng Google
TTS; `sao_chep`: mỗi file mới là bản sao của **file_mau** (mặc định `ReName.mp3`, đặt sẵn trong thư mục media), tên
đúng quy tắc trên, chỉ trường trống có chữ ở trường nguồn; không gọi Google, không cần khoá. Nút loa trên trình sửa
dùng cách đang chọn.

Nút **Xoá audio…**: bỏ `[sound:]` ở các trường audio đang tích của các note đã chọn (một bước Edit > Undo). Nút
thùng rác cuối mỗi dòng trường: một lần bấm là xoá xong tạo lại luôn đúng trường đó, giữ tên file cũ (tích hay không,
ô Xoá xong tạo lại bật hay tắt; không hỏi, trừ lượt Google từ 200 file; thiếu khoá Google / file mẫu thì không xoá gì;
mờ khi trường không có audio). File
không còn note nào dùng chuyển vào thùng rác media của Anki (khôi phục: Tools > Check Media > Restore Deleted; không
bao giờ xoá **file_mau**). Ô **Xoá xong tạo lại** (**tao_lai_sau_xoa**, mặc định bật): xoá xong tạo lại ngay đúng các
trường vừa xoá, theo cách tạo đang chọn (note còn audio ở trường khác thì dùng lại cặp số đó, như trên; note bị xoá
hết audio thì dùng lại cặp số trước lúc xoá, khi cửa sổ Tạo audio còn mở, kể cả lúc bấm Tạo sau).

Tab **Đổi tên audio**: audio có sẵn mang tên lạ (vd `1600421700000.mp3`) ở các note đã chọn đổi thành đúng tên mà Tạo
audio sẽ đặt. Note đã có `[sound:]` đúng mẫu ở một trường audio thì theo cặp số đó (`Audio_EN` là
`JP-18-06-2026_391.mp3`: `Audio_JP` thành `JP-18-06-2026_392.mp3`), chưa có thì lấy cặp số mới theo Ngày, Số bắt đầu của
tab. Bảng hiện trước tên cũ, tên mới; bấm **Đổi tên** mới đổi.
- Một bước Edit > Undo trả lại cả tên trong trường lẫn tên file (Redo cũng vậy).
- Tên cũ không còn trường / mẫu thẻ nào dùng thì bỏ; còn chỗ khác dùng thì giữ cả file tên cũ. Nhiều note chung một
  file: mỗi note một bản theo số của nó. Tên mới đang là file không ai dùng: file đó vào thùng rác media, nhường tên.
- Để yên: tên đã đúng mẫu, kể cả lệch số của note (vd `…_014-1.mp3` ở `Audio_JP`: `…_014.mp3` có thể vẫn còn trong media
  và mới là âm đúng); file không có trong media (trừ khi file tên đúng có sẵn: chỉ sửa trường); tên đúng đang dùng ở chỗ
  khác; trường có nhiều file; file không phải `.mp3`; kiểu note chưa có trong **kieu_note**.

Nút loa trên thanh công cụ trình sửa note (Add / Browser / Edit): tạo ngay cho note đang mở, dùng giọng, khoảng lặng,
tốc độ và các trường đang tích đã lưu; note chưa có số thì lấy cặp số mới của hôm nay. Cửa sổ Add: chỉ điền vào
trường, bấm Add mới lưu note.

Kí tự đã gửi Google trong tháng: `Admin_GenZ/user_files/audio/su_dung.json` (con số của web app tính riêng).

## `gif_nhat`: GIF nét chữ: tiếng Nhật

**Tạo GIF nét kanji**: tạo GIF thứ tự nét cho kanji rồi điền vào `Image_JP-1`, giống dự án
TextToImageWebAPI.

**Mở cửa sổ "GIF kanji"**

- Một note: bấm nút **GIF kanji** bên phải nút *Preview* của trình sửa thẻ trong Browser. Cửa sổ
  Add / Edit cũng có nút này, nằm sau *Cards...*. Nút chỉ hiện khi note có trường `Image_JP-1`.
- Nhiều note: chọn các note trong Browser rồi bấm **Admin_GenZ > GIF nét chữ...**, hoặc chuột
  phải, hoặc phím tắt (mặc định `Ctrl+Alt+G`). Khi chọn từ 2 note trở lên, Browser ẩn trình sửa
  thẻ nên nút trong trình sửa thẻ không hiện.

**Trong cửa sổ**

- Bảng bên trái liệt kê các note: câu nguồn, kanji và trạng thái (*Sẽ điền*, *Sẽ ghi đè*, *Đã đúng*,
  *cần làm N kanji*…). Note có việc cần làm được tích sẵn. Bỏ tích note nào thì note đó không bị đụng.
- Khung bên phải hiện GIF động của từng kanji trong note đang chọn, cùng nội dung trường đích hiện
  tại và sau khi chạy.
- **Chạy** (hoặc Enter) làm hai bước:
  1. Tạo `漢.gif` còn thiếu trong `collection.media`, tải `漢.svg` còn thiếu từ KanjiVG. Bảng tự nhảy
     theo kanji đang làm (bỏ tích *Theo dõi kanji đang tạo* để tắt), GIF hiện ra ngay khi tạo xong.
  2. Điền trường đích của các note đã tích, tất cả trong một lần, hoàn tác được bằng Edit > Undo.
- **Dừng**: làm xong kanji đang dở rồi dừng. Note đã đủ ảnh vẫn được điền; note còn thiếu thì giữ
  nguyên và vẫn được tích để chạy lại.
- Kanji tải lỗi (mất mạng): note chứa kanji đó không được điền. Kanji KanjiVG không có: bỏ qua kanji
  đó, các kanji khác vẫn được điền.
- Việc tạo GIF chạy nền: trong lúc chờ vẫn ôn thẻ, sửa thẻ bình thường. Đóng cửa sổ khi đang chạy thì
  được hỏi lại; note chưa điền giữ nguyên.

**Cách lấy chữ**

- Lấy ở trường nguồn đầu tiên có nội dung: mặc định `Japan`, trống thì `Expression`. Kiểu note không có trường
  nguồn nào (vd `Japanese_VB`): trường sắp xếp (`V-辞`).
- Thẻ HTML, furigana `漢字[かんじ]` và `[sound:…]` bị bỏ.
- Mỗi kanji lấy một lần, theo thứ tự. Kana và dấu câu bị bỏ, `々` vẫn giữ.
- Trường đích được ghi thành `<img src="漢.svg"><img src="漢.gif">…`.

| Khoá | Ý nghĩa |
|---|---|
| `truong_nguon` | Danh sách trường nguồn; lấy trường đầu tiên có chữ. |
| `truong_dich` | Trường được điền thẻ ảnh; có thể ghi danh sách, lấy trường đầu tiên mà note có. |
| `bo_qua` | Các kanji không làm ảnh (mặc định `一`, như dự án C#). |
| `kich_thuoc` | Cạnh GIF tính bằng pixel, 100–600 (mặc định 300). |
| `ms_moi_net` | Thời gian vẽ một nét, 100–5000 ms (mặc định 600). Mỗi khung dài 40 ms, nên mặc định một nét có 15 khung. |
| `ms_giu_cuoi` | Thời gian giữ khung cuối (đủ nét), 500–10000 ms (mặc định 2000). |
| `ghi_de_gif` | Ô *Tạo lại GIF đã có*: `true` thì tạo lại và ghi đè GIF đã có, ví dụ để đổi GIF cũ 150×150 sang kiểu mới. |
| `chi_dien_trong` | Ô *Chỉ điền khi … đang trống*: `true` thì giữ nguyên trường đích đã có nội dung khác. |
| `phim_tat` | Phím tắt mở cửa sổ trong Browser; `""` là không dùng phím tắt. Tránh `Ctrl+Shift+G`: Browser đã dùng cho *Grade Now*. |

Hai ô tích trong cửa sổ tự lưu vào đây.

Cùng bộ: `gif_trung` (tiếng Trung, `Image_ZH-1`, `Ctrl+Alt+H`) và `gif_dai_loan` (tiếng Đài Loan,
`Image_TW-1`, `Ctrl+Alt+W`). Ba phím tắt như nhau: các note chọn chia theo kiểu (trường đích), mỗi kiểu một
cửa sổ. Nút trong trình sửa thẻ là một nút, nhãn theo kiểu của note.

## `gif_trung`: GIF nét chữ: tiếng Trung

**Tạo GIF nét chữ Hán tiếng Trung**: tạo GIF thứ tự nét cho chữ Hán rồi điền vào `Image_ZH-1`
(note type không có trường đó thì điền `Image_ZH`). Cùng cách làm với tiếng Nhật (`gif_nhat`).

**Mở cửa sổ "GIF Trung"**

- Một note: bấm nút **GIF Trung** bên phải nút *Preview* của trình sửa thẻ (Browser, Add, Edit). Nút
  chỉ hiện khi note có trường `Image_ZH-1` hoặc `Image_ZH`.
- Nhiều note: chọn các note trong Browser rồi bấm **Admin_GenZ > GIF nét chữ...**, hoặc chuột phải, hoặc
  phím tắt (mặc định `Ctrl+Alt+H`).

**Trong cửa sổ**: giống tiếng Nhật. Bảng note bên trái (trạng thái *Sẽ điền*, *Sẽ ghi đè*,
*Đã đúng*…), GIF động từng chữ bên phải, **Chạy** để tạo file còn thiếu rồi điền tất cả note đã tích
trong một lần (hoàn tác bằng Edit > Undo), **Dừng** để dừng sau chữ đang làm.

**Nét chữ**

- Lấy từ Make Me a Hanzi (gói hanzi-writer-data trên jsDelivr): thứ tự nét chuẩn Trung Quốc đại lục,
  có cả giản thể lẫn phồn thể. Chữ không có trong dữ liệu thì bỏ qua, các chữ khác vẫn được điền.
- Nét được tô theo hình viền thật của chữ (kiểu bút lông): nét đang viết màu cam hiện dần dọc theo
  đường giữa nét, nét đã xong màu xám đậm, khung cuối đủ chữ.
- Mỗi chữ có hai file trong `collection.media`, đuôi `_zh` để không trùng file tiếng Nhật cùng chữ:
  - `这_zh.svg`: chữ tô đen với số thứ tự nét (như SVG KanjiVG), kèm dữ liệu nét để tạo lại GIF
    không cần mạng;
  - `这_zh.gif`: GIF thứ tự nét.
- Trường đích được ghi thành `<img src="这_zh.svg"><img src="这_zh.gif">…`.

**Cách lấy chữ**

- Lấy ở trường nguồn đầu tiên có nội dung (mặc định `Chinese`). Kiểu note không có trường nguồn nào: trường sắp xếp.
- Thẻ HTML, phần trong ngoặc vuông (`汉字[hàn zì]`, `[sound:…]`) bị bỏ.
- Mỗi chữ Hán lấy một lần, theo thứ tự. Chữ Latin, số, dấu câu bị bỏ.

| Khoá | Ý nghĩa |
|---|---|
| `truong_nguon` | Danh sách trường nguồn; lấy trường đầu tiên có chữ. |
| `truong_dich` | Danh sách trường đích; điền trường đầu tiên mà note có. |
| `bo_qua` | Các chữ không làm ảnh, ví dụ `"一二三"`. |
| `kich_thuoc` | Cạnh GIF tính bằng pixel, 100–600 (mặc định 300). |
| `ms_moi_net` | Thời gian vẽ một nét, 100–5000 ms (mặc định 600). Mỗi khung dài 40 ms. |
| `ms_giu_cuoi` | Thời gian giữ khung cuối (đủ nét), 500–10000 ms (mặc định 2000). |
| `ghi_de_gif` | Ô *Tạo lại GIF đã có*: `true` thì tạo lại và ghi đè GIF đã có. |
| `chi_dien_trong` | Ô *Chỉ điền khi … đang trống*: `true` thì giữ nguyên trường đích đã có nội dung khác (ví dụ ảnh dán tay từ web). |
| `phim_tat` | Phím tắt mở cửa sổ trong Browser; `""` là không dùng phím tắt. |

Hai ô tích trong cửa sổ tự lưu vào đây.

Dữ liệu nét: Make Me a Hanzi (https://github.com/skishore/makemeahanzi), giấy phép Arphic Public
License.

## `gif_dai_loan`: GIF nét chữ: tiếng Đài Loan

**Tạo GIF nét chữ Hán tiếng Đài Loan**: tạo GIF thứ tự nét cho chữ phồn thể theo chuẩn của Bộ Giáo
dục Đài Loan rồi điền vào `Image_TW-1` (note type không có trường đó thì điền `Image_TW`). Cùng cách
làm với tiếng Nhật (`gif_nhat`) và tiếng Trung (`gif_trung`).

**Mở cửa sổ "GIF Đài Loan"**

- Một note: bấm nút **GIF Đài Loan** bên phải nút *Preview* của trình sửa thẻ (Browser, Add, Edit).
  Nút chỉ hiện khi note có trường `Image_TW-1` hoặc `Image_TW`.
- Nhiều note: chọn các note trong Browser rồi bấm **Admin_GenZ > GIF nét chữ...**, hoặc chuột phải,
  hoặc phím tắt (mặc định `Ctrl+Alt+W`).

**Trong cửa sổ**: giống tiếng Nhật. Bảng note bên trái (trạng thái *Sẽ điền*, *Sẽ ghi đè*,
*Đã đúng*…), GIF động từng chữ bên phải, **Chạy** để tạo file còn thiếu rồi điền tất cả note đã tích
trong một lần (hoàn tác bằng Edit > Undo), **Dừng** để dừng sau chữ đang làm.

**Nét chữ**

- Lấy từ dữ liệu nét của Bộ Giáo dục Đài Loan (教育部「常用國字標準字體筆順學習網」), qua bản chép
  g0v/zh-stroke-data trên GitHub. Tự dạng và thứ tự nét theo chuẩn Đài Loan, có chữ khác chuẩn Trung
  Quốc đại lục (ví dụ 這: đại lục 10 nét, Đài Loan 11 nét). Chữ không có trong dữ liệu thì bỏ qua, các
  chữ khác vẫn được điền.
- Nét được tô theo hình viền thật của chữ (kiểu bút lông): nét đang viết màu cam hiện dần dọc theo
  đường giữa nét, nét đã xong màu xám đậm, khung cuối đủ chữ.
- Mỗi chữ có hai file trong `collection.media`, đuôi `_tw` để không trùng file tiếng Nhật / Trung
  cùng chữ:
  - `說_tw.svg`: chữ tô đen với số thứ tự nét (như SVG KanjiVG), kèm dữ liệu nét để tạo lại GIF
    không cần mạng;
  - `說_tw.gif`: GIF thứ tự nét.
- Trường đích được ghi thành `<img src="說_tw.svg"><img src="說_tw.gif">…`.

**Cách lấy chữ**

- Lấy ở trường nguồn đầu tiên có nội dung: mặc định `Taiwan`, rồi `Taiwanese`, `Traditional`. Đặt
  tên trường khác thì sửa `truong_nguon` / `truong_dich` bên dưới. Kiểu note không có trường nguồn nào: trường sắp xếp.
- Thẻ HTML, phần trong ngoặc vuông (`臺灣[tái wān]`, `[sound:…]`) bị bỏ.
- Mỗi chữ Hán lấy một lần, theo thứ tự. Chữ Latin, số, dấu câu, chú âm (ㄅㄆㄇ) bị bỏ.

| Khoá | Ý nghĩa |
|---|---|
| `truong_nguon` | Danh sách trường nguồn; lấy trường đầu tiên có chữ. |
| `truong_dich` | Danh sách trường đích; điền trường đầu tiên mà note có. |
| `bo_qua` | Các chữ không làm ảnh, ví dụ `"一二三"`. |
| `kich_thuoc` | Cạnh GIF tính bằng pixel, 100–600 (mặc định 300). |
| `ms_moi_net` | Thời gian vẽ một nét, 100–5000 ms (mặc định 600). Mỗi khung dài 40 ms. |
| `ms_giu_cuoi` | Thời gian giữ khung cuối (đủ nét), 500–10000 ms (mặc định 2000). |
| `ghi_de_gif` | Ô *Tạo lại GIF đã có*: `true` thì tạo lại và ghi đè GIF đã có. |
| `chi_dien_trong` | Ô *Chỉ điền khi … đang trống*: `true` thì giữ nguyên trường đích đã có nội dung khác. |
| `phim_tat` | Phím tắt mở cửa sổ trong Browser; `""` là không dùng phím tắt. |

Hai ô tích trong cửa sổ tự lưu vào đây.

Dữ liệu nét © Bộ Giáo dục Đài Loan (https://stroke-order.learningweb.moe.edu.tw), dùng cho việc học
cá nhân.

## `thieu_trung`: Kiểm tra thiếu / trùng

**tag_jp_vn** / **tag_vn_jp** / **tag_jp_ls**: 3 loại thẻ cần đối chiếu với nhau (mặc định `JP_VN`, `VN_JP`,
`JP_LS`). Để trống `tag_jp_ls` thì chỉ đối chiếu JP_VN với VN_JP. Note của một loại: note từ trong hệ thống có thẻ loại
đó (như phần `tuong_ung`), hoặc note mang tag đó (chưa Sinh thẻ).

Mỗi loại có một tab "thiếu": note không có thẻ ở ít nhất một loại khác, cột **Thiếu** ghi loại đó (Sinh thẻ thêm thẻ
còn thiếu); và một tab "trùng": các nhóm note trùng nhau trong loại.

**truong_ghep**: tên các trường để tìm bản trùng. Hai note khác nhau cùng loại là bản trùng khi có ít nhất một trường
trùng nhau, và không trường nào cả hai cùng có dữ liệu mà lại khác nhau. Trường có `[sound:...]` được so theo tên file.

**truong_hien_thi**: các trường hiện thành cột trong cửa sổ.

Dùng: menu **Admin_GenZ** > Kiểm tra > "Kiểm tra thiếu / trùng...".

## `xoa_audio`: Xoá audio không dùng

**duoi_audio**: các đuôi file tính là audio. Mặc định `mp3, m4a, wav, ogg, oga, opus, flac, aac, amr, spx, wma, aif, aiff`.
Video (`mp4`, `webm`…) không có trong danh sách nên không bao giờ bị xoá; muốn xoá cả video thừa thì thêm đuôi vào đây.

Dùng: menu **Admin_GenZ** > Dọn dẹp > "Xoá audio không dùng...". Cửa sổ quét thư mục `collection.media`, liệt kê các file audio mà:
- không trường nào của note nào nhắc tới tên file: `[sound:tên file]`, `src=` / `data=` / `href=` của thẻ HTML (cả
  `<audio>`, giải mã `&amp;`, `%20`), `url(…)`, hay tên file audio đứng trơn (bắt rộng hơn Tools › Check Media của Anki),
- mẫu thẻ / CSS của các kiểu note cũng không nhắc tới,
- tên không bắt đầu bằng `_` (Anki coi file `_…` là của mẫu thẻ, luôn giữ).
So tên không phân biệt hoa thường, dạng NFC: thà sót còn hơn xoá nhầm.

Mọi file tích sẵn; bỏ tích file muốn giữ, bấm đúp / "Nghe thử" để nghe trước. Bấm tiêu đề cột để sắp xếp.
Nên đồng bộ mọi máy trước (note mới trên điện thoại chưa đồng bộ thì máy tính chưa thấy).
"Xoá … vào thùng rác…" hỏi lại rồi quét lại lần nữa (file vừa được note dùng thì bỏ qua), chuyển file vào thùng rác
media của Anki. Khôi phục: Tools › Check Media › Restore Deleted; Empty Trash mới xoá hẳn. Lần đồng bộ sau xoá các file
đó cả trên AnkiWeb và điện thoại.

## `mp4`: Không tự phát video (MP4)

**Không tự phát video**: Anki máy tính tự phát mọi âm thanh trên mặt thẻ, kể cả video (MP4). Add-on bỏ video khỏi
lần tự phát ở các mặt thẻ chọn. Bấm nút phát hoặc phím R vẫn xem được.

- `kieu_note`: các kiểu note áp dụng: `"Kiểu note"` (mọi loại thẻ của nó) hoặc `"Kiểu note::Loại thẻ"` (chỉ loại thẻ
  đó), vd `"Japanese_JP-VN::JP_VN"`.
- `mat`: mặt thẻ không tự phát video: `"truoc"` (mặt trước), `"sau"` (mặt sau), hoặc cả hai.
- `duoi_video`: đuôi file tính là video.

Mặc định: cả hai mặt, thẻ JP_VN và VN_JP. Mặt sau JP_VN / VN_JP đặt video đứng đầu thứ tự phát (để điện thoại phát video ngay),
nên máy tính cần bỏ video khỏi tự phát mặt sau, chỉ phát Audio_JP như cũ.

Chỉ tác dụng trên Anki máy tính. Điện thoại (AnkiDroid) do template của thẻ xử lý.

## `audacity`: Mở âm thanh của thẻ bằng Audacity

Mở âm thanh của thẻ trong **một** cửa sổ Audacity: mỗi file một track, nối đuôi nhau theo thứ tự thẻ (mặt trước rồi
mặt sau, như Anki phát; file trùng chỉ lấy một lần). Chỉ đọc file trong collection.media, không sửa gì.

Mỗi lệnh có bản **"… theo trường…"**: hộp liệt kê các trường có âm thanh của các thẻ đó (kèm số file), tích trường
muốn lấy (vd chỉ `Audio_JP`) rồi "Mở bằng Audacity"; bấm đúp một trường = chỉ trường đó, mở luôn. Lựa chọn được nhớ.

- **Thẻ đang hiện**: Admin_GenZ › Kiểm tra › Âm thanh bằng Audacity, chuột phải khi ôn (cùng menu con), cửa sổ
  Preview (nút "Audacity").
- **Cả bộ**: bộ đang học (cùng các chỗ trên, nút "Âm thanh (Audacity)" ở hàng nút dưới màn hình bộ, bánh răng
  của bộ ở danh sách deck). Trong Preview: bộ của thẻ đang xem. Bộ thẻ lọc: theo thứ tự trong bộ.
- **Thẻ đã chọn**: Browser › Admin_GenZ.

Chỉ đo được độ dài mp3 / wav; video và định dạng khác bỏ qua (báo số file). Quá 300 file thì hỏi lại.

- `duong_dan`: đường dẫn Audacity.exe. Trống: tự tìm (Program Files, rồi PATH).
- `phim_the`: phím tắt "thẻ đang hiện" (cửa sổ chính, Preview). Mặc định `Ctrl+Alt+U`.
- `phim_bo`: phím tắt "cả bộ" (cửa sổ chính, Preview) và "thẻ đã chọn" (Browser). Mặc định `Ctrl+Alt+Shift+U`.
- `phim_the_truong`, `phim_bo_truong`: như trên, bản "theo trường…". Mặc định `Ctrl+Alt+J`, `Ctrl+Alt+Shift+J`.
- `truong`: các trường chọn lần trước trong hộp "theo trường…" (tự lưu).
  (`Ctrl+Alt+A` / `Ctrl+Alt+Shift+A` của Browser là Select All / Remove Tags.)

Đổi phím tắt: mở lại Anki (Browser: mở lại Browser).
