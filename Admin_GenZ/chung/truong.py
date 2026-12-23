"""Chọn trường của note theo tên trong config, chung mọi phần: kiểu note có trường tên đó (không phân biệt hoa thường)
thì dùng trường đó; không có trường nào trong các tên đã cho thì dùng trường sắp xếp (sort field) của kiểu note.
Nhờ vậy các chức năng đọc chữ của note (chữ kanji, cách đọc furigana, GIF nét chữ) chạy với mọi kiểu note, vd
Japanese_VB không có Japan / Expression: dùng trường sắp xếp V-辞 (会[あ]う)."""


def vi_tri(kieu, ten):
    """Vị trí trường `ten` (không phân biệt hoa thường) trong kiểu note `kieu` (dict); None nếu không có."""
    if not kieu or not ten:
        return None
    ten = ten.casefold()
    return next((i for i, f in enumerate(kieu["flds"]) if f["name"].casefold() == ten), None)


def vi_tri_sap_xep(kieu):
    """Vị trí trường sắp xếp của kiểu note (ngoài khoảng: trường đầu); None nếu kiểu note không có trường nào."""
    if not kieu or not kieu["flds"]:
        return None
    i = kieu.get("sortf") or 0
    return i if 0 <= i < len(kieu["flds"]) else 0


def vi_tri_nguon(kieu, cac_ten):
    """Vị trí các trường nguồn của kiểu note, theo thứ tự `cac_ten` (bỏ tên kiểu note không có); không có trường nào
    trong đó: [trường sắp xếp]; [] nếu kiểu note không có trường nào."""
    if isinstance(cac_ten, str):
        cac_ten = [cac_ten]
    ds = list(dict.fromkeys(i for i in (vi_tri(kieu, t) for t in cac_ten) if i is not None))
    if ds:
        return ds
    i = vi_tri_sap_xep(kieu)
    return [] if i is None else [i]


def ten_nguon(kieu, cac_ten):
    """Tên (đúng như trong kiểu note) các trường nguồn (vi_tri_nguon)."""
    return [kieu["flds"][i]["name"] for i in vi_tri_nguon(kieu, cac_ten)]
