"""Tìm thẻ tương ứng giữa JP_VN, VN_JP và JP_LS: ba loại thẻ của một note từ (loai.py), thẻ tương ứng = thẻ cùng note.

Menu Admin_GenZ > Ôn tập > "Tự build bộ thẻ lọc mỗi ngày" (tu_build): sang ngày mới (0:00 khi Anki đặt ngày mới bắt
đầu lúc 0:00) tự xoá rồi tạo lại các bộ của tab Tạo thẻ mới / Câu / Ngữ pháp / Chia thể theo cài đặt đã lưu, rồi Sync.
Menu Admin_GenZ > Ôn tập > "Tạo bộ thẻ lọc..." mở cửa sổ 6 tab:
- Tạo thẻ mới: chọn số thẻ từ (không lấy câu 単文 / 長文) theo tag N2–N5 × JP_VN/VN_JP/JP_LS (mọi deck), gom vào
  một bộ thẻ lọc; hàng "Từ thẻ [loại] → kèm thẻ tương ứng" như tab Tìm tương ứng, vd từ thẻ JP_VN kèm VN_JP + JP_LS
  của chính các câu đó.
- Câu (tab_cau): như Tạo thẻ mới, chỉ lấy câu (tag 単文 / 長文), mỗi tag một bộ, vd 5. 単文_長文::単文::JP_08:30;
  ô "Ưu tiên tag:" (gõ tag, vd 聴解 Video: câu mang tag lấy trước); không kèm thẻ kanji (JP-KJ chỉ lấy từ đơn).
- Tìm tương ứng: chọn loại gốc (vd JP_VN, hoặc Mọi loại), các loại cần tìm (mặc định mọi loại khác),
  các ô điều kiện (ô chọn mẫu điền sẵn câu tìm: mặc định Again/Hard hôm nay; có hôm qua, 7 ngày, đã từng ôn), điểm quên
  trong một khoảng; xem từng cặp, mở trong Browser, tạo bộ thẻ lọc.
- Tìm + Tạo (Nghe): lọc thẻ theo điều kiện (mẫu như tab Tìm tương ứng, mặc định đã ôn hôm nay), tạo bộ thẻ lọc, xuất
  .txt theo điểm quên (xem hop_thoai_chung.Diem).
- Ngữ pháp (tab_ngu_phap): n điểm ngữ pháp (note gm_kieu_note) một bộ thẻ lọc, n câu ví dụ đã liên kết của chính
  các điểm đó (chia đều mỗi điểm một câu) một bộ riêng, trong deck chứa gm_deck, vd 4. 文法::GM_08:30, 4. 文法::EX_08:30.
- Chia thể (tab_chia_the; mở thẳng: Admin_GenZ > Ôn tập > "Ôn chia thể động từ..."): thẻ chia thể động từ (note
  chia_kieu_note, mỗi thể một loại thẻ V-辞, V-ます … V-使役受身), hỏi từ một thể bất kỳ (hoặc ngẫu nhiên) ra các thể
  đã tích, theo cấp (tag VB::N5…), gộp một bộ hoặc mỗi thể một bộ, trong deck chứa chia_deck, vd
  3. 動詞_活用::VB_08:30, 3. 動詞_活用::VB_て_08:30 (mỗi thể một bộ); Build xong ghi thể hỏi vào trường Thể gốc của note.
3 tab đầu: ô tách bộ thẻ lọc có cả lựa chọn kèm kanji, vd JP_VN | VN_JP + JP_LS | JP_KJ: thẻ JP_KJ của mọi chữ
kanji trong các thẻ đã chọn luôn là một bộ thẻ lọc riêng (tab Nghe: thẻ JP_KJ khớp điều kiện cũng thành bộ riêng).
Ô "✎ KJ" cạnh đó: bấm Build bộ thẻ kanji xong thì điền Expression
(âm của chữ trong các từ đã chọn, vd 随分[ずいぶん] -> 随[ずい]) và Note_ (Expression các từ, thêm nhóm liên quan:
các từ khác có chữ đó đã học; số từ, cách chọn: ôn nhiều / ngẫu nhiên / xoay vòng / quên nhiều, phủ âm ở nút "★")
của thẻ JP_KJ (kanji.py). Tab Tạo thẻ mới còn có "Bộ JP_KJ từ danh sách" (dan_kanji): dán từ vựng / chữ kanji (hoặc
Browser > Admin_GenZ > "Tạo bộ JP_KJ từ note đã chọn") -> bộ thẻ kanji riêng của mọi chữ trong đó. Bộ có thẻ kanji:
Build xong thì chữ nhiều nét ra trước (so_net; lệnh tay: bánh răng của bộ thẻ lọc ở danh sách deck, hoặc nút "Xếp
theo số nét" cạnh Rebuild / Empty ở màn hình của bộ).
Tab nào cũng có nút "Xoá bộ thẻ lọc…" (xoa_bo_loc): xoá các bộ thẻ lọc add-on đã tạo, thẻ về lại deck gốc.
Nhóm câu (nhom_cau): thẻ JP_VN / VN_JP / JP_LS chia tiếp 2 deck chứa trong deck_bo_loc, "2. 漢字_語彙" (từ đơn; tag
漢字) và "5. 単文_長文" (câu đơn, câu dài; tag 単文, 長文; không có tag: phân loại theo chữ), trong mỗi deck vẫn tách
như ô tách; bộ thẻ kanji trong deck chứa "1. JP_KJ" (kanji_deck; bộ từ danh sách: 1. JP_KJ::JP_KJ-Pick). Số đầu tên:
thứ tự deck chứa (1. JP_KJ, 2. 漢字_語彙, 3. 動詞_活用, 4. 文法, 5. 単文_長文). Tên bộ thẻ lọc: <loại>_<giờ>, vd
2. 漢字_語彙::JP_08:30, 5. 単文_長文::VN+LS_08:30, 1. JP_KJ::JP_1_08:30; tab tạo bộ không có trong tên, add-on ghi nhớ
(hop_thoai_chung.ghi_tab). Gắn tag sau khi tạo, bộ tạo bằng bản trước: Admin_GenZ > Ôn tập >
"Cập nhật nhóm câu của bộ thẻ lọc..." (hoặc nút trong hộp Xoá) đưa thẻ về đúng nhóm, bộ về đúng tên, đúng deck chứa.
Thẻ JP_KJ: bấm một dòng của Note_ (từ có chữ kanji) thì mẫu thẻ gửi pycmd("kjtu:<nid>") -> cửa sổ Preview hiện thẻ
gốc (xem_the_goc); Shift + bấm: pycmd("kjtu:b:<nid>") -> mở Browser tìm thẻ gốc. Mặt trước: pycmd("kjtu:j:<nid>", cb)
-> trả trường của note gốc, mẫu thẻ tự hiện khung xem trước (chỉ phần tiếng Nhật, chữ của thẻ ẩn).
Admin_GenZ > Tạo thẻ > "Sinh thẻ..." (sinh_the): thêm thẻ VN_JP / JP_LS còn thiếu của mỗi note từ (cả note mới
nhập tag JP_VN) và note JP_KJ cho chữ kanji chưa có thẻ, xem trước rồi mới ghi, một bước hoàn tác.
Browser có nút "Sinh thẻ" như thế (thanh menu, sau menu Admin_GenZ; Admin_GenZ > "Sinh thẻ cho note đã chọn"): chỉ
các câu có note đang chọn; chữ kanji lấy ở mọi note đang chọn, kiểu nào cũng được (vd Japanese_VB: trường sắp xếp V-辞).
Liên kết ngữ pháp (hop_lien_ket, ngu_phap): nối câu ví dụ với điểm ngữ pháp (note Japanese_GM) bằng tay, ghi vào Note_
của note ngữ pháp. Mở từ Browser > Admin_GenZ, màn ôn > chuột phải, menu Admin_GenZ > Ôn tập > "Liên kết
ngữ pháp...". Câu gồm note từ và note mang tag gm_tag_vd (EX_GM: câu ví dụ nhập sẵn). Ghép hàng loạt: Admin_GenZ > Ôn
tập > "Ghép câu ví dụ ngữ pháp theo tag..." (trường Tag của note ngữ pháp = T <-> tag câu EX_GM::…::T-<cột>).
Từ liên quan trên thẻ từ (tu_lien_quan): mỗi từ đơn, mỗi chữ kanji vài từ đơn khác có chữ đó (chọn như ★), ghi vào
trường Tu_KJ; tự làm mới mỗi lần bộ thẻ lọc có thẻ JP_VN / VN_JP / JP_LS được Build / Rebuild trên máy tính (số từ: nút
"◇ JP_VN" ở các tab; 0 = tắt), hoặc bấm "◇ Cập nhật gợi ý" ở màn hình bộ thẻ lọc. Mẫu thẻ (JP_VN hai mặt, VN_JP / JP_LS
mặt sau) bấm ô như thẻ JP_KJ. Chữ kanji không có từ đơn nào khác để gợi ý: tự ghi vào danh sách, menu
Admin_GenZ > Ôn tập > "Chữ kanji chưa có từ gợi ý...".
Trình phát có thanh chạy (thanh_nghe) ở mọi mặt thẻ từ / GM / kanji có âm thanh (nhiều từ: thanh chia đoạn): mẫu tự
phát trường data-truong; add-on ghi nội dung trường vào thẻ, cho tự phát, phím R / F5 nghe lại.
Điểm ngữ pháp trên thẻ câu (ngu_phap_nguoc): mặt sau JP_VN / VN_JP / JP_LS hiện các điểm ngữ pháp có câu đó trong
khối gm-vd (chiều ngược của bảng Ví dụ thẻ GM), bấm mở điểm như ô từ liên quan; máy tính: add-on ghi data-gm lúc
hiện thẻ, AnkiDroid: mẫu tự tìm. Không ghi gì vào note.
Ngữ cảnh câu nghe (ngu_canh): mặt sau thẻ câu 単文 / 長文 mang tag 聴解 / Video hiện n câu trước + n câu sau cùng nhóm
(mondai = tag con, vd 聴解::2026-05-23::01; xếp theo tên file Audio_JP, vd JP-06-01-2026_190.mp3; câu đầu / cuối nhóm
chỉ có một phía; chưa có nhóm: cùng ngày ghi), nghe từng câu / cả đoạn; thông số trên div của mẫu. n: nút Ngữ cảnh ở
tab Câu (cau_ngc_so, mặc định 3), Build ghi vào mẫu thẻ.
Tiếng ngắt giữa các âm Audio_JP / Audio_VN của thẻ kanji (tieng_ngat): menu Admin_GenZ > Ôn tập > "Tiếng ngắt giữa các
từ (thẻ kanji)": im lặng hoặc một tiếng tinh.
Config: phần "tuong_ung" (mặc định và giải thích từng khoá: config.json, config.md của Admin_GenZ).
"""

import sys

from aqt import gui_hooks, mw
from aqt.qt import QAction, qconnect

from .. import chung
from . import ds_kanji, ngu_canh, ngu_phap_nguoc, thanh_nghe, tieng_ngat, tu_build
from .tu_lien_quan import MENU_DS, mo_ds, nut_duoi, theo_doi_bo_loc

PHAN = "tuong_ung"

# Khoảng chia file theo điểm (Again + 0.5 × Hard, +1 nếu cuối ngày vẫn chưa nhớ ra).
# Giữ giống KHOANG_GOI_Y trong tab_on_hom_nay.py.
_KHOANG_MOI = [
    [0, 1, "0.txt", "Gần thuộc: chỉ Hard, hoặc quên 1 lần rồi nhớ ra"],
    [1.5, 2, "1.txt", "Quên 1 lần chưa nhớ ra, hoặc quên 2 lần rồi nhớ ra"],
    [2.5, 4, "2.txt", "Quên 2–4 lần"],
    [4.5, None, "3.txt", "Quên nhiều lần: chưa thuộc"],
]
# Khoảng gợi ý của cách tính cũ (Again + Hard) / 2
_KHOANG_CU = [[0, 0.5], [1, 1.5], [2, 3.5], [4, None]]
def _cau_hinh():
    conf = chung.cau_hinh(PHAN)
    _doi_ten_cu(conf)
    return conf


def _doi_ten_cu(conf):
    """Config cũ: dòng "… không tag cấp" giờ tên "… khác"; bảng suspend đã bỏ;
    khoảng gợi ý của cách tính điểm cũ đổi sang khoảng mới (giữ tên file); thẻ VN_KJ đã bỏ; deck chứa nhóm câu mặc
    định của các bản trước (nhom_cau.MAC_DINH_CU, vd "1 Từ, câu đơn", "漢字,語彙", "長文") đổi sang mặc định mới; ô tích "Loại"
    cũ của tab Tạo thẻ mới (moi_loai) nay là ô "Từ thẻ" (moi_goc): đúng một loại thì loại đó, không thì Mọi loại; tab
    Tìm theo điểm đã gộp vào Tìm tương ứng (hàng điểm, khoá tim_diem_…): bỏ các khoá diem_… của nó; ô Đã ôn / Bấm của
    bản trước đổi lại thành điều kiện (_hang_loc_sang_dk); khoá của bản trước khi gộp ba kiểu note từ (truong_ghep: ghép
    cặp giữa các note; sinh_the_bo_tag: tag không chép sang note mới) đã bỏ; kj_uu_tien_jp_vn (ưu tiên từ có thẻ JP_VN)
    nay là kj_uu_tien_he_thong (ưu tiên từ có VN_JP / JP_LS)."""
    for k in ("moi_so_luong_suspend", "truong_ghep", "sinh_the_bo_tag"):
        conf.pop(k, None)
    cu = conf.pop("kj_uu_tien_jp_vn", None)
    if cu is not None:
        conf["kj_uu_tien_he_thong"] = bool(cu)
    for k in [k for k in conf if k.startswith("diem_")]:
        del conf[k]
    _hang_loc_sang_dk(conf)
    cu = conf.pop("moi_loai", None)
    if not conf.get("moi_goc"):
        cu = [cu] if isinstance(cu, str) and cu else cu if isinstance(cu, list) else []
        conf["moi_goc"] = cu[0] if len(cu) == 1 else "*"
    from .nhom_cau import DECK_MAC_DINH, MAC_DINH_CU

    if conf.get("nhom_cau_deck") in MAC_DINH_CU:
        conf["nhom_cau_deck"] = list(DECK_MAC_DINH)
    doi = lambda k: k.replace(" không tag cấp", " khác")
    conf["moi_dong"] = [[doi(k), tim] for k, tim in conf["moi_dong"]]
    conf["moi_so_luong"] = {doi(k): v for k, v in conf["moi_so_luong"].items()}
    # không để khoá này trong config mặc định: thiếu khoá = config của cách tính cũ
    if conf.get("cach_tinh_diem", 1) < 2:
        nhom = conf.get("nhom_xuat") or []
        if [[d[0], d[1]] for d in nhom] == _KHOANG_CU:
            conf["nhom_xuat"] = [[moi[0], moi[1], cu[2], moi[3]] for cu, moi in zip(nhom, _KHOANG_MOI)]
        conf["cach_tinh_diem"] = 2
    _kanji_vao_tach(conf)
    _bo_vn_kj(conf)
    _kanji_rieng(conf)


def _hang_loc_sang_dk(conf):
    """Bản trước có ô Đã ôn / Bấm ở tab Tìm tương ứng (tim_thoi_gian, tim_ngay, tim_bam); nay chỉ còn ô điều kiện có
    mẫu chọn (dieu_kien): đổi lại thành câu tìm như các mẫu, vd hôm nay + có Again hoặc Hard -> (rated:1:1 or rated:1:2),
    hôm qua -> prop:rated=-1, 5 ngày + có Again -> rated:5:1, mọi lúc -> -is:new (nút bấm của mọi lúc không có cú pháp
    tìm: bỏ). Ô điều kiện đang là một mẫu (hay trống) thì thay bằng câu này, câu tự gõ thì nối bằng và."""
    tg, n, bam = (conf.pop(k, None) for k in ("tim_thoi_gian", "tim_ngay", "tim_bam"))
    goc = {"hom_nay": "rated:1", "hom_qua": "prop:rated=-1", "n_ngay": f"rated:{n or 7}"}.get(tg)
    if goc:
        cau = {"again": f"{goc}:1", "again_hard": f"({goc}:1 or {goc}:2)"}.get(bam, goc)
    elif tg == "moi_luc":
        cau = "-is:new"
    else:
        return
    from .hop_thoai_chung import DIEU_KIEN_SAN

    dk = (conf.get("dieu_kien") or "").strip()
    conf["dieu_kien"] = cau if dk in [d for _, d in DIEU_KIEN_SAN] else f"{cau} ({dk})"


def _kanji_vao_tach(conf):
    """Ô tích "Kèm JP_KJ" cũ (moi_kanji, tim_…; thiếu = bật) nay nằm trong ô tách (moi_tach…): tag kanji
    vào phần có JP_VN; tách cũ [] = gộp một bộ = một phần gồm mọi loại. Vd [["JP_VN"], ["VN_JP", "JP_LS"]] + ô bật
    -> [["JP_VN", "JP_KJ"], ["VN_JP", "JP_LS"]]. Ô "Kèm VN_KJ" cũ (moi_kanji_vn…) bỏ: thẻ VN_KJ không còn."""
    loai = list(dict.fromkeys(t for t in (conf.get(k) for k in ("tag_jp_vn", "tag_vn_jp", "tag_jp_ls")) if t))
    for tab in ("tim", "moi"):
        bat = [conf.pop(f"{tab}_{o}", None) for o in ("kanji", "kanji_vn")]
        if bat == [None, None]:
            continue
        tach = [list(p) for p in conf.get(f"{tab}_tach") or [] if isinstance(p, list)] or [list(loai)]
        kj, tu = (conf.get("tag_jp_kj") or "").strip(), conf.get("tag_jp_vn")
        if bat[0] is not False and kj and tu and kj != tu:
            for p in tach:
                if tu in p and kj not in p:
                    p.append(kj)
        conf[f"{tab}_tach"] = [] if tach == [loai] else tach


def _kanji_rieng(conf):
    """Thẻ kanji nay luôn là một bộ thẻ lọc riêng: ô tách cũ có tag kanji nằm chung phần với loại từ (vd
    [["JP_VN", "JP_KJ"], ["VN_JP", "JP_LS"]], [["JP_VN", "VN_JP", "JP_LS", "JP_KJ"]]) -> tag kanji thành phần riêng
    cuối cùng: [["JP_VN"], ["VN_JP", "JP_LS"], ["JP_KJ"]], [["JP_VN", "VN_JP", "JP_LS"], ["JP_KJ"]]."""
    kj = (conf.get("tag_jp_kj") or "").strip()
    if not kj:
        return
    for tab in ("tim", "moi"):
        tach = conf.get(f"{tab}_tach")
        if not isinstance(tach, list) or not any(isinstance(p, list) and kj in p and len(p) > 1 for p in tach):
            continue
        phan = [[l for l in p if l != kj] for p in tach if isinstance(p, list)]
        conf[f"{tab}_tach"] = [p for p in phan if p] + [[kj]]


def _bo_vn_kj(conf):
    """Thẻ VN_KJ đã bỏ: xoá khoá tag_vn_kj, bỏ tag đó (mặc định VN_KJ) khỏi các ô tách (tim_tach, moi_tach); phần
    tách thành rỗng thì bỏ. Vd [["JP_VN", "JP_KJ"], ["VN_JP", "JP_LS", "VN_KJ"]] ->
    [["JP_VN", "JP_KJ"], ["VN_JP", "JP_LS"]]."""
    vn_kj = (conf.pop("tag_vn_kj", None) or "").strip() or "VN_KJ"
    if vn_kj in (conf.get(k) for k in ("tag_jp_vn", "tag_vn_jp", "tag_jp_ls", "tag_jp_kj")):
        return
    for tab in ("tim", "moi"):
        tach = conf.get(f"{tab}_tach")
        if isinstance(tach, list):
            moi = [[l for l in p if l != vn_kj] if isinstance(p, list) else p for p in tach]
            conf[f"{tab}_tach"] = [p for p in moi if p]


def _luu_cau_hinh(conf):
    chung.ghi_cau_hinh(PHAN, conf)


def _cau_hinh_dang_dung():
    """Config đang dùng: của cửa sổ Tạo bộ thẻ lọc nếu đang mở (cửa sổ giữ dict riêng, lưu là đè cả phần: đổi config
    ngoài cửa sổ mà không đổi dict này thì lần lưu sau của cửa sổ đặt lại giá trị cũ)."""
    ht = sys.modules.get(__name__ + ".hop_thoai")
    hop = getattr(ht, "_dang_mo", None)
    return hop.c if hop is not None else _cau_hinh()


def _mo():
    if mw.col is None:
        return
    from . import hop_thoai

    hop_thoai.mo(_cau_hinh(), _luu_cau_hinh)


def _mo_chia():
    """Admin_GenZ > Ôn tập > "Ôn chia thể động từ...": cửa sổ Tạo bộ thẻ lọc, tab Chia thể."""
    if mw.col is None:
        return
    from . import hop_thoai

    hop_thoai.mo(_cau_hinh(), _luu_cau_hinh, hop_thoai.TAB_CHIA)


def _bo_kanji(browser):
    """Browser > Admin_GenZ > "Tạo bộ JP_KJ từ note đã chọn": mở tab Tạo thẻ mới, thêm các note đó vào ô Bộ JP_KJ từ
    danh sách (dan_kanji)."""
    if mw.col is None:
        return
    nids = browser.selected_notes()
    if not nids:
        from aqt.utils import tooltip

        tooltip("Chưa chọn note nào.", parent=browser)
        return
    from . import hop_thoai

    hop = hop_thoai.mo(_cau_hinh(), _luu_cau_hinh, hop_thoai.TAB_MOI)
    hop.tab_moi.dan.dat_note(nids)


def _dong():
    import sys

    for ten in ("hop_thoai", "hop_lien_ket"):
        m = sys.modules.get(f"{__name__}.{ten}")
        if m is not None:
            m.dong()


def _cap_nhat_nhom():
    if mw.col is None:
        return
    from .nhom_cau import cap_nhat

    cap_nhat(mw, _cau_hinh())


def _sinh_the(browser=None):
    """Nút Sinh thẻ: cửa sổ chính -> cả bộ sưu tập; Browser -> các note đang chọn (chưa chọn gì: cả bộ sưu tập)."""
    if mw.col is None:
        return
    from .sinh_the import mo

    mo(_cau_hinh(), browser, browser.selected_notes() if browser is not None else None)


def _browser_nut(browser):
    """Browser: nút "Sinh thẻ" bấm thẳng trên thanh menu (sau menu Admin_GenZ, trước Help), như trên thanh menu chính."""
    nut = QAction("Sinh thẻ", browser)
    qconnect(nut.triggered, lambda: _sinh_the(browser))
    tro_giup = getattr(browser.form, "menu_Help", None)
    browser.form.menubar.insertAction(tro_giup.menuAction() if tro_giup is not None else None, nut)


def _menu_bo(menu, did):
    """Danh sách deck > bánh răng của một bộ thẻ lọc: xếp thẻ kanji theo số nét (so_net), vd sau khi bấm Rebuild."""
    if mw.col is None:
        return
    bo = mw.col.decks.get(did, default=False)
    if not bo or not bo.get("dyn"):
        return
    from .so_net import XEP_TAY, xep_bo

    qconnect(menu.addAction(XEP_TAY).triggered, lambda: xep_bo(did, _cau_hinh()))


def _nut_duoi(xu_ly, links):
    """Màn hình của một bộ thẻ lọc có thẻ kanji (bấm tên bộ ở danh sách deck): nút "Xếp theo số nét" ngay sau Rebuild /
    Empty, như lệnh ở bánh răng (so_net)."""
    if mw.col is None:
        return xu_ly
    bo = mw.col.decks.current()
    from .so_net import LENH_NUT, XEP_NUT, co_the_kanji, xep_bo

    if not bo.get("dyn") or not co_the_kanji(bo["id"], _cau_hinh()):
        return xu_ly
    i = next((i + 1 for i, l in enumerate(links) if len(l) > 1 and l[1] == "empty"), len(links))
    links.insert(i, ["", LENH_NUT, XEP_NUT])

    def xu_ly_moi(url):
        if url == LENH_NUT:
            xep_bo(bo["id"], _cau_hinh())
            return False
        return xu_ly(url)

    return xu_ly_moi


def _lien_ket(chon=None, parent=None):
    """Hộp Liên kết ngữ pháp: chon = nid các note đang chọn (câu / note ngữ pháp); None = các câu chưa liên kết."""
    if mw.col is None:
        return
    from .hop_lien_ket import mo

    mo(_cau_hinh(), chon, parent)


def _ghep_tag():
    """Admin_GenZ > Ôn tập > "Ghép câu ví dụ ngữ pháp theo tag...": mọi note ngữ pháp nhận các câu mang tag gm_tag_vd
    khớp trường gm_truong_tag (ngu_phap.ghep_theo_tag), hỏi trước, một bước hoàn tác."""
    if mw.col is None:
        return
    from aqt.operations import CollectionOp
    from aqt.utils import askUser, showInfo, tooltip

    from . import ngu_phap

    c = _cau_hinh()
    kieu = c.get("gm_kieu_note") or ngu_phap.KIEU_NOTE
    if ngu_phap.kieu_gm(mw.col, c) is None:
        tooltip(f"Chưa có kiểu note {kieu} (config gm_kieu_note).")
        return
    tag, truong = ngu_phap.tag_vd(c), c.get("gm_truong_tag") or ngu_phap.TRUONG_TAG
    if not tag:
        tooltip("Config gm_tag_vd trống: không biết câu ví dụ mang tag nào.")
        return
    if not askUser(
        f"Ghép mọi note {kieu} với câu ví dụ theo tag?\n\nNote có trường {truong} = T (vd N3-G001) nhận các câu mang tag "
        f"{tag}::…::T-<số cột> (vd {tag}::N3::N3-G001-2a), biến thể tự điền. Câu đã liên kết giữ nguyên, không bỏ "
        f"liên kết nào. Một bước hoàn tác \"{ngu_phap.TEN_GHEP}\".",
        parent=mw,
    ):
        return
    CollectionOp(parent=mw, op=lambda col: ngu_phap.ghep_theo_tag(col, c)).success(
        lambda kq: showInfo(ngu_phap.bao_cao_ghep(kq), parent=mw, title=ngu_phap.TEN_GHEP)
    ).run_in_background()


def _on_chuot_phai(reviewer, menu):
    """Màn ôn > chuột phải > "Liên kết ngữ pháp...": câu (hoặc điểm ngữ pháp) đang ôn."""
    card = reviewer.card
    if card is not None:
        menu.addSeparator()
        qconnect(menu.addAction("Liên kết ngữ pháp...").triggered, lambda: _lien_ket([card.nid], mw))


def _them_menu():
    chung.them_menu("tao_the", "Sinh thẻ...", lambda: _sinh_the(), thu_tu=10)
    for i, (chu, ham) in enumerate((("Tạo bộ thẻ lọc...", _mo), ("Cập nhật nhóm câu của bộ thẻ lọc...", _cap_nhat_nhom),
                                    ("Liên kết ngữ pháp...", lambda: _lien_ket()))):
        chung.them_menu("on_tap", chu, ham, thu_tu=10 * (i + 1))
    chung.them_menu("on_tap", "Ôn chia thể động từ...", _mo_chia, thu_tu=15)
    a = chung.them_menu("on_tap", tu_build.MENU, lambda: None, thu_tu=12)
    a.setMenu(tu_build.menu(_cau_hinh_dang_dung, _luu_cau_hinh))
    chung.them_menu("on_tap", "Ghép câu ví dụ ngữ pháp theo tag...", _ghep_tag, thu_tu=35)
    chung.them_menu("on_tap", MENU_DS, mo_ds, thu_tu=37)
    a = chung.them_menu("on_tap", tieng_ngat.MENU, lambda: None, thu_tu=40)
    a.setMenu(tieng_ngat.menu(_cau_hinh_dang_dung, _luu_cau_hinh))
    chung.them_browser("Sinh thẻ cho note đã chọn", _sinh_the, thu_tu=10)
    chung.them_browser("Tạo bộ JP_KJ từ note đã chọn", _bo_kanji, thu_tu=10, nhom="on_tap")
    chung.them_browser("Liên kết ngữ pháp...", lambda b: _lien_ket(b.selected_notes(), b), thu_tu=20, nhom="on_tap")


def _mo_the_goc(handled, message, context):
    """Mẫu thẻ JP_KJ: bấm một dòng Note_ (<span data-nid> do ✎ KJ ghi) -> pycmd("kjtu:<nid>,<nid>") -> cửa sổ Preview
    hiện thẻ gốc (xem_the_goc); Shift + bấm -> pycmd("kjtu:b:<nid>,…") -> mở Browser tìm các note đó. Note đã bị
    xoá: báo, không mở. Mặt trước: pycmd("kjtu:j:<nid>,…", cb) -> trả [{noteId, fieldsData}] (cùng dạng AnkiDroid
    ankiSearchCard) theo thứ tự nid, note đã xoá thì bỏ; mẫu thẻ tự hiện khung xem trước (không lộ đáp án)."""
    if not isinstance(message, str) or not message.startswith("kjtu:"):
        return handled
    phan = message[5:]
    kieu = phan[0] if phan[1:2] == ":" and phan[:1] in ("b", "j") else ""
    nids = [int(n) for n in phan[2 if kieu else 0:].split(",") if n.strip().isdigit()]
    if mw.col is None or not nids:
        return (True, [] if kieu == "j" else None)
    if kieu == "j":
        ds = []
        for nid in dict.fromkeys(nids):
            try:
                ds.append({"noteId": nid, "fieldsData": dict(mw.col.get_note(nid).items())})
            except Exception:  # note đã bị xoá
                pass
        return (True, ds)
    mo_browser = kieu == "b"
    from anki.utils import ids2str
    from aqt.utils import tooltip

    con = mw.col.db.list(f"select id from notes where id in {ids2str(nids)}")
    if not con:
        tooltip("Note gốc của dòng này không còn (đã xoá).")
        return (True, None)
    con.sort(key=nids.index)
    if not mo_browser:
        try:
            from .xem_the_goc import xem

            if xem(con):
                return (True, None)
        except Exception:  # bản Anki khác không có Preview như mong đợi: mở Browser
            import traceback

            traceback.print_exc()
    import aqt

    aqt.dialogs.open("Browser", mw).search_for("nid:" + ",".join(str(n) for n in con))
    return (True, None)


_them_menu()
gui_hooks.profile_will_close.append(_dong)
gui_hooks.webview_did_receive_js_message.append(_mo_the_goc)
gui_hooks.browser_menus_did_init.append(_browser_nut)
gui_hooks.reviewer_will_show_context_menu.append(_on_chuot_phai)
gui_hooks.deck_browser_will_show_options_menu.append(_menu_bo)
gui_hooks.overview_will_render_bottom.append(_nut_duoi)
gui_hooks.overview_will_render_bottom.append(nut_duoi)  # "◇ Cập nhật gợi ý" (tu_lien_quan)
theo_doi_bo_loc()  # Build / Rebuild bộ thẻ lọc: làm mới từ liên quan của thẻ JP_VN
tu_build.cai(_cau_hinh, _luu_cau_hinh)  # sang ngày mới: tự build lại bộ thẻ lọc
ds_kanji.cai()  # danh sách kanji đã lưu: file cũ (chỉ máy này) -> config bộ sưu tập (đồng bộ)
thanh_nghe.cai_dat()  # trình phát có thanh chạy của mẫu: tên file, cho tự phát, chờ Anki phát xong, phím R / F5
ngu_phap_nguoc.cai_dat()  # thẻ câu: các điểm ngữ pháp nhận câu làm ví dụ (data-gm)
ngu_canh.cai_dat()  # thẻ câu nghe (聴解): các câu trước / sau cùng ngày (data-ngc)
