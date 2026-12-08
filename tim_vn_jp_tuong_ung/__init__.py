"""Add-on: tìm thẻ tương ứng giữa JP_VN, VN_JP và JP_LS.

Menu JP_VN (thanh menu chính) > "Tạo bộ thẻ lọc..." mở cửa sổ 4 tab:
- Tạo thẻ mới: chọn số thẻ theo tag N2–N5 × JP_VN/VN_JP/JP_LS (mọi deck), gom vào một bộ thẻ lọc.
- Tìm tương ứng: chọn loại gốc (vd JP_VN, hoặc Mọi loại), các loại cần tìm (mặc định mọi loại khác) và
  các ô điều kiện (mặc định Again/Hard hôm nay; có mẫu hôm qua); xem từng cặp, mở trong Browser, tạo bộ thẻ lọc.
- Tìm theo điểm: như Tạo thẻ mới, nhưng lấy thẻ đã ôn hôm nay / hôm qua / N ngày qua có điểm quên trong một khoảng.
- Tìm + Tạo (Nghe): lọc thẻ đã ôn hôm nay, tạo bộ thẻ lọc, xuất .txt theo điểm quên (xem hop_thoai_chung.Diem).
3 tab đầu có ô "Kèm JP_KJ", "Kèm VN_KJ" (kanji): bộ thẻ lọc có thẻ JP_VN / VN_JP thì kèm thẻ JP_KJ / VN_KJ của mọi
chữ kanji trong các thẻ đã chọn.
Tab nào cũng có nút "Xoá bộ thẻ lọc…" (xoa_bo_loc): xoá các bộ thẻ lọc add-on đã tạo, thẻ về lại deck gốc.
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

_MAC_DINH = {
    "tag_jp_vn": "JP_VN",
    "tag_vn_jp": "VN_JP",
    "tag_jp_ls": "JP_LS",  # để trống = bỏ loại này
    # thẻ kanji (mỗi note một chữ kanji), đi cặp với JP_VN: kèm vào bộ thẻ lọc có thẻ JP_VN; để trống = không kèm
    "tag_jp_kj": "JP_KJ",
    "tag_vn_kj": "VN_KJ",  # như tag_jp_kj, đi cặp với VN_JP: kèm vào bộ thẻ lọc có thẻ VN_JP
    "truong_tu": "Japan",  # trường chứa từ tiếng Nhật của thẻ JP_VN / VN_JP / JP_LS: lấy chữ kanji từ đây
    # trường chứa chữ kanji của note JP_KJ / VN_KJ; "" = tự dò (trường đầu tiên chỉ có một chữ kanji, không thì
    # trường sắp xếp)
    "truong_kanji": "",
    "dieu_kien": "(rated:1:1 or rated:1:2)",
    "dieu_kien_them": [],  # tab Tìm tương ứng: các ô điều kiện thêm, [["and" / "or", điều kiện]]
    "truong_ghep": ["Audio_EN", "Audio_JP", "Audio_VN", "MP4"],
    # tab Tìm tương ứng: loại gốc ("*" = Mọi loại); trống = lấy theo khoá cũ "chieu" (jp_vn / vn_jp)
    "tim_goc": "",
    "tim_tach": [],  # tab Tìm tương ứng: tách bộ thẻ lọc theo loại, như moi_tach
    "tim_kanji": True,  # tab Tìm tương ứng: ô "Kèm JP_KJ", như moi_kanji
    "tim_kanji_vn": True,  # tab Tìm tương ứng: ô "Kèm VN_KJ", như moi_kanji_vn
    # deck chứa mọi bộ thẻ lọc add-on tạo ra (tên đầy đủ "<deck>::<tên bộ lọc>"); "" = ngoài cùng
    "deck_bo_loc": "Daily_JP::復習::Filter",
    "on_dieu_kien": "rated:1",
    "thu_muc_xuat": "",
    "nhom_xuat": [list(d) for d in _KHOANG_MOI],
    "tuy_chon_xuat": {"html": True, "tags": True, "deck": False, "notetype": False, "guid": False},
    "moi_dieu_kien": "is:new",
    "moi_thu_tu": "due",
    "moi_loai": [],  # các loại hiện; [] = mọi loại (JP_VN, VN_JP, JP_LS); vd ["JP_VN", "JP_LS"]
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
    # tách thẻ đã chọn thành nhiều bộ thẻ lọc theo loại, vd [["JP_VN"], ["VN_JP", "JP_LS"]]; [] = gộp một bộ
    "moi_tach": [],
    # ô "Kèm JP_KJ": thêm thẻ JP_KJ của mọi chữ kanji trong các thẻ đã chọn vào bộ có thẻ JP_VN
    "moi_kanji": True,
    "moi_kanji_vn": True,  # ô "Kèm VN_KJ": như moi_kanji, thẻ VN_KJ vào bộ có thẻ VN_JP
    # tab "Tìm theo điểm": cùng các dòng moi_dong, thẻ đã ôn hôm nay / hôm qua / trong diem_ngay ngày qua,
    # điểm trong [diem_tu, diem_den]. diem_thoi_gian: "hom_nay" / "hom_qua" / "n_ngay"; "" = theo diem_ngay
    # (config cũ: 1 = hôm nay, hơn 1 = N ngày qua)
    "diem_thoi_gian": "",
    "diem_ngay": 1,
    "diem_dieu_kien": "",
    "diem_tu": None,
    "diem_den": None,  # None = không giới hạn
    "diem_thu_tu": "diem",
    "diem_loai": [],
    "diem_so_luong": {},
    "diem_lay_het": [],
    "diem_tach": [],  # như moi_tach
    "diem_kanji": True,  # như moi_kanji
    "diem_kanji_vn": True,  # như moi_kanji_vn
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
    khoảng gợi ý của cách tính điểm cũ đổi sang khoảng mới (giữ tên file)."""
    conf.pop("moi_so_luong_suspend", None)
    doi = lambda k: k.replace(" không tag cấp", " khác")
    conf["moi_dong"] = [[doi(k), tim] for k, tim in conf["moi_dong"]]
    conf["moi_so_luong"] = {doi(k): v for k, v in conf["moi_so_luong"].items()}
    # không để khoá này trong config mặc định: thiếu khoá = config của cách tính cũ
    if conf.get("cach_tinh_diem", 1) < 2:
        nhom = conf.get("nhom_xuat") or []
        if [[d[0], d[1]] for d in nhom] == _KHOANG_CU:
            conf["nhom_xuat"] = [[moi[0], moi[1], cu[2], moi[3]] for cu, moi in zip(nhom, _KHOANG_MOI)]
        conf["cach_tinh_diem"] = 2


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


def _dong():
    import sys

    hop_thoai = sys.modules.get(__name__ + ".hop_thoai")
    if hop_thoai is not None:
        hop_thoai.dong()


def _them_menu():
    menu = _menu_rieng()
    if menu.actions():
        menu.addSeparator()
    action = QAction("Tạo bộ thẻ lọc...", mw)
    qconnect(action.triggered, _mo)
    menu.addAction(action)


_them_menu()
gui_hooks.profile_will_close.append(_dong)
