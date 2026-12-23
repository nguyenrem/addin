"""Config của Admin_GenZ chia theo phần: config.json = {tên phần: {khoá: giá trị}}, vd "tuong_ung", "kanji", "gif_nhat".

Anki chỉ gộp config đã lưu với mặc định ở tầng ngoài cùng (cả một phần), nên cau_hinh tự gộp từng khoá: khoá mới thêm
vào config.json vẫn có dù phần đó đã lưu từ trước. Dữ liệu riêng của mỗi phần (ảnh chụp đồng bộ, bộ đếm audio…):
Admin_GenZ/user_files/<tên phần>/ (thu_muc_rieng)."""

import os

from aqt import mw

ADDON = __name__.split(".")[0]  # tên thư mục add-on, "Admin_GenZ"
_DOI = {}  # tên phần -> [hàm(config của phần)]: gọi khi lưu config ở Tools > Add-ons > Config


def cau_hinh(phan):
    """Config của phần `phan`: mặc định trong config.json, đè từng khoá bằng giá trị đã lưu."""
    am = mw.addonManager
    goc = (am.addonConfigDefaults(ADDON) or {}).get(phan) or {}
    luu = (am.getConfig(ADDON) or {}).get(phan) or {}
    c = dict(goc)
    c.update(luu)
    return c


def ghi_cau_hinh(phan, c):
    """Lưu config của phần `phan` (các phần khác giữ nguyên)."""
    conf = mw.addonManager.getConfig(ADDON) or {}
    conf[phan] = c
    mw.addonManager.writeConfig(ADDON, conf)


def ghi_ca_config(conf):
    """Lưu cả config Admin_GenZ ({phần: config}) rồi báo các phần như khi lưu ở Tools > Add-ons > Config."""
    mw.addonManager.writeConfig(ADDON, conf)
    _da_doi_config(conf)


def thu_muc_rieng(phan):
    """Thư mục dữ liệu riêng của phần `phan` (Admin_GenZ/user_files/<phan>), tạo nếu chưa có."""
    d = os.path.join(mw.addonManager.addonsFolder(ADDON), "user_files", phan)
    os.makedirs(d, exist_ok=True)
    return d


def khi_doi_config(phan, ham):
    """ham(config của phần) gọi sau khi lưu config ở Tools > Add-ons > Admin_GenZ > Config."""
    _DOI.setdefault(phan, []).append(ham)


def _da_doi_config(_conf):
    for phan, cac in _DOI.items():
        for ham in cac:
            ham(cau_hinh(phan))


mw.addonManager.setConfigUpdatedAction(ADDON, _da_doi_config)
