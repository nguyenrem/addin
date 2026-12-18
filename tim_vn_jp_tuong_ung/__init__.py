"""Add-on: tìm thẻ tương ứng giữa JP_VN, VN_JP và JP_LS.

Menu JP_VN (thanh menu chính) > "Tạo bộ thẻ lọc..." mở cửa sổ 3 tab:
- Tạo thẻ mới: chọn số thẻ theo tag N2–N5 × JP_VN/VN_JP/JP_LS (mọi deck), gom vào một bộ thẻ lọc; hàng "Từ thẻ
  [loại] → kèm thẻ tương ứng" như tab Tìm tương ứng, vd từ thẻ JP_VN kèm VN_JP + JP_LS của chính các câu đó.
- Tìm tương ứng: chọn loại gốc (vd JP_VN, hoặc Mọi loại), các loại cần tìm (mặc định mọi loại khác),
  các ô điều kiện (ô chọn mẫu điền sẵn câu tìm: mặc định Again/Hard hôm nay; có hôm qua, 7 ngày, đã từng ôn), điểm quên
  trong một khoảng; xem từng cặp, mở trong Browser, tạo bộ thẻ lọc.
- Tìm + Tạo (Nghe): lọc thẻ theo điều kiện (mẫu như tab Tìm tương ứng, mặc định đã ôn hôm nay), tạo bộ thẻ lọc, xuất
  .txt theo điểm quên (xem hop_thoai_chung.Diem).
2 tab đầu: ô tách bộ thẻ lọc có cả lựa chọn kèm kanji, vd JP_VN | VN_JP + JP_LS | JP_KJ: thẻ JP_KJ của mọi chữ
kanji trong các thẻ đã chọn luôn là một bộ thẻ lọc riêng (tab Nghe: thẻ JP_KJ khớp điều kiện cũng thành bộ riêng).
Ô "✎ KJ" cạnh đó: bấm Build bộ thẻ kanji xong thì điền Expression
(âm của chữ trong các từ đã chọn, vd 随分[ずいぶん] -> 随[ずい]) và Note_ (Expression các từ, thêm nhóm liên quan:
các từ khác có chữ đó đã học; số từ, cách chọn: ôn nhiều / ngẫu nhiên / xoay vòng / quên nhiều, phủ âm ở nút "★")
của thẻ JP_KJ (kanji.py). Tab Tạo thẻ mới còn có "Bộ JP_KJ từ danh sách" (dan_kanji): dán từ vựng / chữ kanji (hoặc
Browser > chuột phải > "Tạo bộ JP_KJ từ note đã chọn") -> bộ thẻ kanji riêng của mọi chữ trong đó. Bộ có thẻ kanji:
Build xong thì chữ nhiều nét ra trước (so_net; lệnh tay: bánh răng của bộ thẻ lọc ở danh sách deck, hoặc nút "Xếp
theo số nét" cạnh Rebuild / Empty ở màn hình của bộ).
Tab nào cũng có nút "Xoá bộ thẻ lọc…" (xoa_bo_loc): xoá các bộ thẻ lọc add-on đã tạo, thẻ về lại deck gốc.
Nhóm câu (nhom_cau): thẻ JP_VN / VN_JP / JP_LS chia tiếp 2 deck chứa trong deck_bo_loc, "漢字_語彙" (từ, câu đơn;
tag 漢字, 語彙) và "長文" (câu ghép; tag 長文; không có tag: đoán theo chữ), trong mỗi deck vẫn tách như ô tách; bộ thẻ
kanji trong deck chứa "JP_KJ" (kanji_deck). Tên bộ thẻ lọc: <loại>_<nhiệm vụ>_<giờ>, vd 漢字_語彙::JP_Mới_08:30,
長文::VN+LS_Mới_08:30, JP_KJ::KJ_Mới_08:30. Gắn tag sau khi tạo, bộ tạo bằng bản trước: JP_VN > "Cập nhật nhóm câu
của bộ thẻ lọc..." (hoặc nút trong hộp Xoá) đưa thẻ về đúng nhóm, bộ về đúng tên, đúng deck chứa.
Thẻ JP_KJ: bấm một dòng của Note_ (từ có chữ kanji) thì mẫu thẻ gửi pycmd("kjtu:<nid>") -> cửa sổ Preview hiện thẻ
gốc (xem_the_goc); Shift + bấm: pycmd("kjtu:b:<nid>") -> mở Browser tìm thẻ gốc. Mặt trước: pycmd("kjtu:j:<nid>", cb)
-> trả trường của note gốc, mẫu thẻ tự hiện khung xem trước (chỉ phần tiếng Nhật, chữ của thẻ ẩn).
Nút "Sinh thẻ" (thanh menu chính, ngay sau menu JP_VN; sinh_the): thêm note JP_VN / VN_JP / JP_LS còn thiếu của mỗi
câu (chép từ note có sẵn của câu) và note JP_KJ cho chữ kanji chưa có thẻ, xem trước rồi mới ghi, một bước hoàn tác.
Browser có nút "Sinh thẻ" như thế (thanh menu, trước Help; chuột phải > "Sinh thẻ cho note đã chọn"): chỉ các câu có
note đang chọn.
Liên kết ngữ pháp (hop_lien_ket, ngu_phap): nối câu ví dụ với điểm ngữ pháp (note Japanese_GM) bằng tay, ghi vào Note_
của note ngữ pháp. Mở từ Browser > chuột phải, màn ôn > chuột phải, menu JP_VN > "Liên kết ngữ pháp...".
Tag và trường ghép chỉnh ở Tools > Add-ons > (chọn add-on) > Config.
"""

from aqt import gui_hooks, mw
from aqt.qt import QAction, QMenu, qconnect

_KHONG_TAG_CAP = '-"tag:N2" -"tag:N3" -"tag:N4" -"tag:N5"'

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
# ô tách mặc định: thẻ từ gộp một bộ, thẻ JP_KJ một bộ riêng
_TACH_MAC_DINH = (("JP_VN", "VN_JP", "JP_LS"), ("JP_KJ",))

_MAC_DINH = {
    "tag_jp_vn": "JP_VN",
    "tag_vn_jp": "VN_JP",
    "tag_jp_ls": "JP_LS",  # để trống = bỏ loại này
    # thẻ kanji (mỗi note một chữ kanji): kèm thẻ kanji của các chữ trong các thẻ từ đã chọn, luôn một bộ thẻ lọc
    # riêng (chọn ở ô tách, vd JP_VN | VN_JP + JP_LS | JP_KJ); để trống = không có lựa chọn kèm loại này
    "tag_jp_kj": "JP_KJ",
    "truong_tu": "Japan",  # trường chứa từ tiếng Nhật của thẻ JP_VN / VN_JP / JP_LS: lấy chữ kanji từ đây
    # trường chứa chữ kanji của note JP_KJ; "" = tự dò (trường đầu tiên chỉ có một chữ kanji, không thì
    # trường sắp xếp)
    "truong_kanji": "",
    # điền thẻ kanji theo từ (ô ✎ KJ): trường có furigana của thẻ từ; Expression / Note_ của note kanji; dạng
    # khối từ trong Note_: "ruby" (<ruby>, mẫu thẻ hiện {{Note_}} thô) hoặc "goc" (chép nguyên chữ furigana)
    "truong_doc_tu": "Expression",
    "kj_expression": "Expression",
    "kj_note": "Note_",
    "kj_note_dang": "ruby",
    # âm thanh tiếng Nhật / tiếng Việt của các từ đang ôn (ghi cùng Note_, theo thứ tự ô trên thẻ): tên trường, cùng
    # tên ở note từ và note kanji; "" = không ghi trường đó
    "kj_audio_jp": "Audio_JP",
    "kj_audio_vn": "Audio_VN",
    # câu dài hơn n chữ trong Note_: chỉ lấy đoạn ngắn có chữ kanji (vế có chữ, rồi các cụm quanh chữ), tối
    # đa n chữ; 0 = chép nguyên câu (khoá cũ kj_note_cat bỏ)
    "kj_note_ngan": 10,
    # Note_ thẻ kanji thêm nhóm "Đã học nhiều": n từ có chữ đó học nhiều lần nhất (cả bộ sưu tập, ngoài các từ đang ôn);
    # 0 = tắt. Ô "★ học nhiều" cạnh ô ✎ KJ, chung 2 tab
    "kj_hoc_nhieu": 5,
    "kj_lien_quan": "on_nhieu",
    "kj_phu_am": False,
    "kj_uu_tien_co": [],  # nhóm liên quan: từ có thẻ mang các cờ này (1..7) lấy trước hết; [] = tắt
    # bộ thẻ lọc có thẻ kanji: bấm Build xong thì xếp theo số nét, nhiều nét trước (so_net)
    "kj_xep_net": True,
    "dieu_kien": "(rated:1:1 or rated:1:2)",
    "dieu_kien_them": [],  # tab Tìm tương ứng: các ô điều kiện thêm, [["and" / "or", điều kiện]]
    "truong_ghep": ["Audio_EN", "Audio_JP", "Audio_VN", "MP4"],
    # tab Tìm tương ứng: loại gốc ("*" = Mọi loại); trống = lấy theo khoá cũ "chieu" (jp_vn / vn_jp)
    "tim_goc": "",
    "tim_tach": [list(p) for p in _TACH_MAC_DINH],  # tab Tìm tương ứng: như moi_tach
    "tim_dien_kj": "ca",  # ô ✎ KJ: ca / expr / note / khong (kanji.DIEN_KJ)
    # tab Tìm tương ứng: khoảng điểm [tim_diem_tu, tim_diem_den] của thẻ gốc (None = 0 / không giới hạn)
    "tim_diem_tu": None,
    "tim_diem_den": None,
    # deck chứa mọi bộ thẻ lọc add-on tạo ra (tên đầy đủ "<deck>::<tên bộ lọc>"); "" = ngoài cùng
    "deck_bo_loc": "Daily_JP::復習::Filter",
    # nhóm câu (nhom_cau.py): bộ thẻ từ chia tiếp 2 nhóm, mỗi nhóm một deck chứa trong deck_bo_loc: [đơn = từ đơn lẻ,
    # câu đơn; ghép = câu ghép, câu dài]; [] = không chia. Nhóm của note: tag_cau_ghep > tag_cau_don > đoán theo chữ
    # (ghép khi từ cau_ghep_chu chữ, hoặc 2 câu, hoặc câu nối bằng 、 sau て/で, たら, ので, が…)
    "nhom_cau_deck": ["漢字_語彙", "長文"],
    "kanji_deck": "JP_KJ",  # deck chứa các bộ thẻ kanji trong deck_bo_loc; "" = ngoài cùng
    "tag_cau_don": ["漢字", "語彙"],
    "tag_cau_ghep": ["長文"],
    "cau_ghep_chu": 20,
    "on_dieu_kien": "rated:1",
    "thu_muc_xuat": "",
    "nhom_xuat": [list(d) for d in _KHOANG_MOI],
    "tuy_chon_xuat": {"html": True, "tags": True, "deck": False, "notetype": False, "guid": False},
    "moi_dieu_kien": "is:new",
    "moi_thu_tu": "due",
    # hàng "Từ thẻ [loại ▾] → kèm thẻ tương ứng: ☑ …" (như tab Tìm tương ứng): loại gốc bảng chọn thẻ ("*" = Mọi loại:
    # chọn chung mọi loại; "" = lấy theo khoá cũ moi_loai), và các loại kèm: mỗi thẻ đã chọn kèm thẻ cùng câu của các
    # loại này khác loại của nó, vd moi_goc "JP_VN" + moi_kem ["VN_JP", "JP_LS"]; [] = không kèm
    "moi_goc": "",
    "moi_kem": [],
    # [khoá, câu tìm]: mỗi dòng của tab Tạo thẻ mới (luôn kèm thêm điều kiện loại: JP_VN, VN_JP hoặc JP_LS)
    "moi_dong": [
        ["N2", '"tag:N2"'],
        ["N3", '"tag:N3"'],
        ["N2-N3 khác", '"deck:Daily_JP::復習::漢字::N2-N3" ' + _KHONG_TAG_CAP],
        ["N4", '"tag:N4"'],
        ["N5", '"tag:N5"'],
        ["N4-N5 khác", '"deck:Daily_JP::復習::漢字::N4-N5" ' + _KHONG_TAG_CAP],
    ],
    # khoá dòng -> số thẻ lấy, chọn chung trong các loại đang tích (config cũ {loại: số} được cộng lại)
    "moi_so_luong": {},
    "moi_lay_het": [],  # các dòng đang tích lấy hết: mọi thẻ của dòng, bỏ qua số
    # ô tách: mỗi phần một bộ thẻ lọc, gồm các loại từ; tag kanji kèm theo là một phần riêng, vd
    # [["JP_VN"], ["VN_JP", "JP_LS"], ["JP_KJ"]]; một phần = gộp một bộ; [] = gộp một bộ, không kèm kanji
    "moi_tach": [list(p) for p in _TACH_MAC_DINH],
    "moi_dien_kj": "ca",  # như tim_dien_kj
    # nút Sinh thẻ (sinh_the.py): {tag: deck} deck của note mới loại đó; không ghi = như các câu đủ loại đang xếp (vd
    # câu có JP_VN ở N2-N3 thì VN_JP vào N2-N3, JP_LS vào Japanese_LS), vd {"JP_LS": "Daily_JP::復習::Japanese_LS"}
    "sinh_the_deck": {},
    "sinh_the_bo_tag": ["leech", "marked"],  # tag không chép sang note mới
    # liên kết ngữ pháp (ngu_phap.py, hop_lien_ket.py): kiểu note ngữ pháp (mỗi note một điểm), trường chứa các câu ví dụ
    # đã liên kết (khối <div class="gm-vd"> add-on ghi; chữ tự ghi ngoài khối giữ nguyên)
    "gm_kieu_note": "Japanese_GM",
    "gm_truong_vd": "Note_",
}


def _cau_hinh():
    conf = dict(_MAC_DINH)
    conf.update(mw.addonManager.getConfig(__name__) or {})
    _doi_ten_cu(conf)
    if isinstance(conf["truong_ghep"], str):
        conf["truong_ghep"] = [conf["truong_ghep"]]
    return conf


def _doi_ten_cu(conf):
    """Config cũ: dòng "… không tag cấp" giờ tên "… khác"; bảng suspend đã bỏ;
    khoảng gợi ý của cách tính điểm cũ đổi sang khoảng mới (giữ tên file); thẻ VN_KJ đã bỏ; deck chứa nhóm câu mặc
    định của các bản trước (nhom_cau.MAC_DINH_CU, vd "1 Từ, câu đơn", "漢字,語彙") đổi sang mặc định mới; ô tích "Loại"
    cũ của tab Tạo thẻ mới (moi_loai) nay là ô "Từ thẻ" (moi_goc): đúng một loại thì loại đó, không thì Mọi loại; tab
    Tìm theo điểm đã gộp vào Tìm tương ứng (hàng điểm, khoá tim_diem_…): bỏ các khoá diem_… của nó; ô Đã ôn / Bấm của
    bản trước đổi lại thành điều kiện (_hang_loc_sang_dk)."""
    conf.pop("moi_so_luong_suspend", None)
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


def _menu_rieng():
    """Menu "JP_VN" trên thanh menu chính, dùng chung với các add-on JP_VN khác."""
    menu = getattr(mw, "_menu_jp_vn", None)
    if menu is None:
        menu = QMenu("&JP_VN", mw)
        mw.form.menubar.insertMenu(mw.form.menuHelp.menuAction(), menu)
        mw._menu_jp_vn = menu
    return menu


def _luu_cau_hinh(conf):
    mw.addonManager.writeConfig(__name__, conf)


def _mo():
    if mw.col is None:
        return
    from . import hop_thoai

    hop_thoai.mo(_cau_hinh(), _luu_cau_hinh)


def _bo_kanji(browser):
    """Browser > chuột phải > "Tạo bộ JP_KJ từ note đã chọn": mở tab Tạo thẻ mới, thêm các note đó vào ô Bộ JP_KJ từ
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
    """Browser: nút "Sinh thẻ" bấm thẳng trên thanh menu (trước Help), như trên thanh menu chính."""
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


def _browser_chuot_phai(browser, menu):
    menu.addSeparator()
    qconnect(menu.addAction("Sinh thẻ cho note đã chọn").triggered, lambda: _sinh_the(browser))
    qconnect(menu.addAction("Tạo bộ JP_KJ từ note đã chọn").triggered, lambda: _bo_kanji(browser))
    qconnect(menu.addAction("Liên kết ngữ pháp...").triggered, lambda: _lien_ket(browser.selected_notes(), browser))


def _on_chuot_phai(reviewer, menu):
    """Màn ôn > chuột phải > "Liên kết ngữ pháp...": câu (hoặc điểm ngữ pháp) đang ôn."""
    card = reviewer.card
    if card is not None:
        menu.addSeparator()
        qconnect(menu.addAction("Liên kết ngữ pháp...").triggered, lambda: _lien_ket([card.nid], mw))


def _them_menu():
    menu = _menu_rieng()
    if menu.actions():
        menu.addSeparator()
    for chu, ham in (("Tạo bộ thẻ lọc...", _mo), ("Cập nhật nhóm câu của bộ thẻ lọc...", _cap_nhat_nhom),
                     ("Liên kết ngữ pháp...", lambda: _lien_ket())):
        action = QAction(chu, mw)
        qconnect(action.triggered, ham)
        menu.addAction(action)
    # nút bấm thẳng trên thanh menu chính, ngay sau menu JP_VN (không phải thanh Decks / Add / Browse… phía dưới)
    thanh = mw.form.menubar
    cac = thanh.actions()
    i = next((i for i, a in enumerate(cac) if a is menu.menuAction()), len(cac) - 1)
    nut = QAction("Sinh thẻ", mw)
    qconnect(nut.triggered, lambda: _sinh_the())
    thanh.insertAction(cac[i + 1] if i + 1 < len(cac) else None, nut)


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
gui_hooks.browser_will_show_context_menu.append(_browser_chuot_phai)
gui_hooks.reviewer_will_show_context_menu.append(_on_chuot_phai)
gui_hooks.deck_browser_will_show_options_menu.append(_menu_bo)
gui_hooks.overview_will_render_bottom.append(_nut_duoi)
