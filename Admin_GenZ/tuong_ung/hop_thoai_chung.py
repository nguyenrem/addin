"""Hàm dùng chung cho các tab."""

import html
import re
import time
from collections import Counter, defaultdict
from typing import NamedTuple

import aqt
from anki.collection import OpChanges
from anki.decks import DeckId
from anki.utils import ids2str, is_win
from aqt import mw
from aqt.operations import CollectionOp
from aqt.qt import (
    QByteArray,
    QComboBox,
    QCursor,
    QDataStream,
    QHeaderView,
    QLineEdit,
    QStyledItemDelegate,
    QTableWidget,
    QToolTip,
    Qt,
    qconnect,
)
from aqt.utils import tooltip

from .. import chung
from .loai import cac_loai, loai_cua_the, ord_theo_kieu, thoat  # noqa: F401  (cac_loai: các phần khác nhập từ đây)

_RE_THE = re.compile(r"<[^>]*>")
_RE_RATED = re.compile(r"rated:(\d+)", re.I)
_RE_PROP_RATED = re.compile(r"prop:rated(>=|<=|!=|=|>|<)(-?\d+)", re.I)
_KHOA_COT = "jp_vn_cot_{}"  # khoá lưu độ rộng cột trong profile
# Mẫu điều kiện (tab Tìm tương ứng, Tìm + Tạo (Nghe); ChonDieuKien): (tên, câu tìm của Anki); "" = tất cả thẻ
DIEU_KIEN_SAN = [
    ("Again/Hard hôm nay", "(rated:1:1 or rated:1:2)"),
    ("Again hôm nay", "rated:1:1"),
    ("Đã ôn hôm nay", "rated:1"),
    ("Again/Hard hôm qua", "(prop:rated=-1:1 or prop:rated=-1:2)"),
    ("Again hôm qua", "prop:rated=-1:1"),
    ("Đã ôn hôm qua", "prop:rated=-1"),
    ("Again/Hard 7 ngày qua", "(rated:7:1 or rated:7:2)"),
    ("Đã từng ôn (mọi lúc)", "-is:new"),
    ("Tất cả thẻ", ""),
]
TU_GO = "Tự gõ điều kiện"
_RE_KHOANG_TRANG = re.compile(r"\s+")


# loại gốc "Mọi loại" (ô "Từ thẻ"; lưu ở tim_goc, moi_goc): mỗi loại là gốc, tìm / kèm thẻ tương ứng ở các loại đang
# tích khác nó
MOI_LOAI = "*"


def chia_theo_tach(ids, loai_cua, tach):
    """Chia ids (thẻ hoặc note) theo cách tách [[loại]]: [(các loại của phần, [id có loại thuộc phần đó])], giữ thứ
    tự; id không thuộc loại nào vào phần đầu (không bỏ sót). Bỏ phần rỗng."""
    phan = [[] for _ in tach]
    for i in ids:
        l = loai_cua.get(i)
        phan[next((k for k, p in enumerate(tach) if l in p), 0)].append(i)
    return [(p, ds) for p, ds in zip(tach, phan) if ds]


class ChonDieuKien(QComboBox):
    """Ô chọn mẫu điều kiện (san: [(tên, câu tìm)], mặc định DIEU_KIEN_SAN; + "Tự gõ điều kiện") gắn với ô gõ `o_dk`:
    chọn mẫu thì điền câu tìm vào ô gõ rồi gọi khi_chon() (tìm / lọc lại); chọn "Tự gõ" thì đưa con trỏ vào ô gõ; gõ
    tay thì ô chọn tự theo (câu trùng mẫu nào thì mẫu đó, không thì "Tự gõ")."""

    def __init__(self, o_dk, khi_chon, san=DIEU_KIEN_SAN):
        super().__init__()
        self.o_dk, self.khi_chon, self.san = o_dk, khi_chon, list(san)
        self.addItems([ten for ten, _ in self.san] + [TU_GO])
        self.theo(o_dk.text())
        qconnect(self.activated, self._chon)
        qconnect(o_dk.textEdited, self.theo)

    def _chon(self, i):
        if i < len(self.san):
            self.o_dk.setText(self.san[i][1])
            self.khi_chon()
        else:
            self.o_dk.setFocus()

    def theo(self, chu):
        """Chọn mẫu theo câu tìm `chu` (không gọi khi_chon)."""
        san = [dk for _, dk in self.san]
        self.blockSignals(True)
        self.setCurrentIndex(san.index(chu.strip()) if chu.strip() in san else len(san))
        self.blockSignals(False)


def chu_thuan(noi_dung):
    # sfld của note có trường sắp xếp toàn chữ số: Anki lưu dạng số nguyên
    noi_dung = "" if noi_dung is None else str(noi_dung)
    text = html.unescape(_RE_THE.sub(" ", noi_dung).replace("&nbsp;", " "))
    return _RE_KHOANG_TRANG.sub(" ", text).strip()


def khoang_ngay(dieu_kien):
    """Khoảng ngày mà các điều kiện rated trong `dieu_kien` nhắc tới, dạng (a, b): các lần bấm từ đầu ngày
    a - 1 ngày trước tới hết ngày b ngày trước (0 = hôm nay), giống cách Anki tính:
    rated:N -> (N, 0); prop:rated=-1 (hôm qua) -> (2, 1); prop:rated=-K -> (K + 1, K);
    prop:rated>-K -> (K, 0); prop:rated>=-K -> (K + 1, 0). Nhiều điều kiện thì lấy khoảng bao hết.
    None = không có rated (hoặc chỉ có dạng không chặn đầu như prop:rated<-K): tính mọi lúc."""
    dk = dieu_kien or ""
    cac = [(min(max(int(n), 1), 365), 0) for n in _RE_RATED.findall(dk)]
    for dau, so in _RE_PROP_RATED.findall(dk):
        k = -int(so)
        if k < 0:  # prop:rated=1: Anki báo lỗi
            continue
        if dau == "=":
            cac.append((k + 1, k))
        elif dau == ">" and k:
            cac.append((k, 0))
        elif dau == ">=":
            cac.append((k + 1, 0))
    if not cac:
        return None
    return max(a for a, _ in cac), min(b for _, b in cac)


def chu_ngay(khoang, ngan=False):
    """Chữ cho khoảng ngày (khoang_ngay): "hôm nay", "hôm qua", "trong 7 ngày qua" (ngan: "7 ngày"),
    "3 ngày trước"; None = "mọi lúc"."""
    if khoang is None:
        return "mọi lúc"
    a, b = khoang
    if a - b == 1:
        return {0: "hôm nay", 1: "hôm qua"}.get(b, f"{b} ngày trước")
    if b == 0:
        return f"{a} ngày" if ngan else f"trong {a} ngày qua"
    return f"{b}–{a - 1} ngày trước" if ngan else f"từ {a - 1} đến {b} ngày trước"


def _moc(khoang):
    """(từ, đến) theo ms (id của revlog) của khoảng ngày; đến None = không chặn."""
    if khoang is None:
        return 0, None
    a, b = khoang
    cuoi_ngay = mw.col.sched.day_cutoff  # hết hôm nay
    return (cuoi_ngay - 86400 * a) * 1000, ((cuoi_ngay - 86400 * b) * 1000 if b else None)


def lan_bam_cuoi(khoang, cids):
    """{cid: id revlog (ms)} lần bấm cuối của mỗi thẻ `cids` trong khoảng ngày `khoang` (khoang_ngay; None = mọi lúc);
    thẻ chưa bấm lần nào trong khoảng thì không có."""
    if not cids:
        return {}
    tu, den = _moc(khoang)
    return dict(mw.col.db.all(
        f"select cid, max(id) from revlog where cid in {ids2str(cids)} and id >= ?"
        f"{'' if den is None else ' and id < ?'} and ease > 0 group by cid",
        *([tu] if den is None else [tu, den]),
    ))


CONG_THUC = "Again + 0.5 × Hard, +1 nếu lần bấm cuối vẫn là Again (chưa nhớ ra)"


class Diem(NamedTuple):
    """Điểm vấp của một note: càng cao = càng chưa thuộc = cần nghe lại nhiều hơn.

    Mỗi lần quên (Again) +1, mỗi lần nhớ chật vật (Hard) +0.5, Good/Easy +0.
    Thẻ mà lần bấm cuối vẫn là Again (chưa nhớ ra) +1: coi như còn nợ một lần quên."""

    again: int = 0
    hard: int = 0
    chua_nho: int = 0  # số thẻ của note có lần bấm cuối là Again

    @property
    def diem(self):
        return self.again + 0.5 * self.hard + self.chua_nho

    def giai_thich(self):
        phan = [f"Again {self.again}", f"Hard {self.hard} × 0.5"]
        if self.chua_nho:
            phan.append(f"chưa nhớ ra {self.chua_nho}")
        return " + ".join(phan) + f" = {self.diem:g}"


def tinh_diem(khoang, cids=None, nids=None, theo_the=False):
    """{nid: Diem} từ các lần bấm (revlog) trong khoảng ngày `khoang` (khoang_ngay; None = mọi lúc),
    của các thẻ `cids` hoặc thẻ chính (loại thẻ đầu, vd JP-KJ_1) của các note `nids`. Note có nhiều thẻ thì cộng các thẻ.
    "Chưa nhớ ra" xét lần bấm cuối trong khoảng (vd hôm qua: cuối hôm qua vẫn Again).
    theo_the=True: trả {cid: Diem}, điểm riêng từng thẻ."""
    loc = f"r.cid in {ids2str(cids)}" if cids is not None else f"c.nid in {ids2str(nids)} and c.ord = 0"
    tu, den = _moc(khoang)
    gioi_han = [tu] if den is None else [tu, den]
    the = {}  # cid -> [nid, again, hard, nút bấm cuối]
    for nid, cid, ease in mw.col.db.all(
        "select c.nid, r.cid, r.ease from revlog r join cards c on c.id = r.cid "
        f"where r.id >= ?{'' if den is None else ' and r.id < ?'} and r.ease > 0 and {loc} order by r.id",
        *gioi_han,
    ):
        t = the.setdefault(cid, [nid, 0, 0, 0])
        if ease == 1:
            t[1] += 1
        elif ease == 2:
            t[2] += 1
        t[3] = ease
    kq = {}
    for cid, (nid, again, hard, cuoi) in the.items():
        khoa = cid if theo_the else nid
        d = kq.get(khoa, Diem())
        kq[khoa] = Diem(d.again + again, d.hard + hard, d.chua_nho + (1 if cuoi == 1 else 0))
    return kq


class CanGiua(QStyledItemDelegate):
    """Căn giữa chữ trong mọi ô, cả lúc đang sửa."""

    def initStyleOption(self, option, index):
        super().initStyleOption(option, index)
        option.displayAlignment = Qt.AlignmentFlag.AlignCenter

    def createEditor(self, parent, option, index):
        o = super().createEditor(parent, option, index)
        if isinstance(o, QLineEdit):
            o.setAlignment(Qt.AlignmentFlag.AlignCenter)
        return o


def cot_keo_duoc(bang, khoa, rong, gian_cot_cuoi=False):
    """Chuẩn chung của mọi bảng: nội dung căn giữa, mọi cột kéo giãn được. rong: độ rộng mặc định
    từng cột; độ rộng đã kéo lần trước (lưu bằng luu_cot) được nạp lại. gian_cot_cuoi: cột cuối tự
    lấp chỗ trống."""
    bang.setItemDelegate(CanGiua(bang))
    dau = bang.horizontalHeader()
    dau.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
    dau.setMinimumSectionSize(30)
    for cot, w in enumerate(rong):
        bang.setColumnWidth(cot, w)
    trang_thai = mw.pm.profile.get(_KHOA_COT.format(khoa))
    if trang_thai:
        so = _so_cot_da_luu(trang_thai)
        if so is None or so == dau.count():
            dau.restoreState(trang_thai)
            dau.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        else:
            # số cột khác lúc lưu (vd thêm loại JP_LS): restoreState của Qt thêm cột mới nhưng không cộng
            # vào tổng độ dài tiêu đề, bảng không vẽ các cột đó. Chỉ lấy lại độ rộng các cột cũ, đọc qua
            # một bảng tạm đúng số cột đã lưu; cột mới giữ độ rộng mặc định.
            tam = QTableWidget(0, so)
            tam.horizontalHeader().restoreState(trang_thai)
            for cot in range(min(so, dau.count())):
                tam.setColumnHidden(cot, False)  # cột đang ẩn: lấy độ rộng trước khi ẩn
                bang.setColumnWidth(cot, tam.columnWidth(cot))
            tam.deleteLater()
    dau.setStretchLastSection(gian_cot_cuoi)


def _so_cot_da_luu(trang_thai):
    """Số cột trong trạng thái tiêu đề đã lưu (QHeaderView.saveState); None nếu không đọc được.
    Đọc theo đúng thứ tự QHeaderViewPrivate::write của Qt."""
    try:
        s = QDataStream(QByteArray(trang_thai))
        s.setVersion(QDataStream.Version.Qt_5_0)
        if s.readInt32() != 0xFF or s.readInt32() != 0:  # dấu phiên bản của saveState
            return None
        for _ in range(3):  # hướng, chiều sắp xếp, cột sắp xếp
            s.readInt32()
        s.readBool()  # có hiện mũi tên sắp xếp
        for _ in range(2):  # visualIndices, logicalIndices: QList<int>
            s.skipRawData(4 * s.readUInt32())
        s.skipRawData((s.readUInt32() + 7) // 8)  # QBitArray các cột ẩn
        s.skipRawData(8 * s.readUInt32())  # QHash<int, int> độ rộng cột ẩn
        s.readInt32()  # tổng độ dài
        so = s.readInt32()
        return so if s.status() == QDataStream.Status.Ok and so >= 0 else None
    except Exception:
        return None


def luu_cot(bang, khoa):
    """Lưu độ rộng cột (và cột đang sắp xếp) vào profile; gọi khi đóng cửa sổ."""
    mw.pm.profile[_KHOA_COT.format(khoa)] = bang.horizontalHeader().saveState()


def vua_tieu_de(bang, *cot):
    """Nới các cột `cot` cho vừa chữ tiêu đề (khi chữ đổi, vd "Again hôm qua"); cột rộng hơn thì giữ."""
    dau = bang.horizontalHeader()
    for c in cot:
        can = dau.fontMetrics().horizontalAdvance(bang.horizontalHeaderItem(c).text()) + 24
        if bang.columnWidth(c) < can:
            bang.setColumnWidth(c, can)


VIEC_GM = "GM"  # tab Ngữ pháp (tab_ngu_phap): bộ điểm GM_1 / GM_2, câu ví dụ EX_1 / EX_2, VN, LS (kieu_cap)
VIEC_CHIA = "Chia"  # tab Chia thể (tab_chia_the): "VB_08:30" (gộp), "VB_て_08:30" (mỗi thể một bộ)
VIEC_CAU = "Câu"  # tab Câu (tab_cau): "5. 単文_長文::単文::JP_08:30", "5. 単文_長文::長文::JP_08:30"
# nhiệm vụ = tab tạo ra bộ thẻ lọc. Không có trong tên bộ (tên bản trước có: _RE_TEN_VIEC): add-on ghi nhớ riêng
# (ghi_tab: config bộ sưu tập KHOA_TAB, {did: nhiệm vụ}) cho hộp Xoá bộ thẻ lọc (tích sẵn bộ của tab), Cập nhật nhóm câu
VIEC = ("Mới", "Tìm", "Điểm", "Nghe", VIEC_GM, VIEC_CHIA, VIEC_CAU)
KHOA_TAB = "admin_genz_tab_bo_loc"
# tên bộ thẻ lọc (ten_bo_loc): <loại>_<giờ>, vd JP_08:30, JP_1_08:30, GM_08:30, VB_て_08:30; Anki thêm + khi trùng tên
_RE_TEN = re.compile(r"^(?P<loai>\S+?)_(?P<gio>\d{1,2}:\d{2})(?P<cong>\+*)$")
# tên bản trước: <loại>_<nhiệm vụ>_<giờ>, vd JP_Mới_08:30, JP-KJ_1_Câu_08:30, GM_08:30, EX_GM_08:30, ます→て_Chia_08:30
_RE_TEN_VIEC = re.compile(
    r"^(?:(?P<loai>\S+?)_)?(?P<viec>Mới|Tìm|Điểm|Nghe|GM|Chia|Câu)_(?P<gio>\d{1,2}:\d{2})(?P<cong>\+*)$"
)

# Note kanji có hai loại thẻ: JP-KJ_1 (chế độ 1; thẻ chính, ord 0: chọn, đếm, tính điểm như thẻ kanji trước khi tách)
# và JP-KJ_2 (chế độ 2, ord 1). Bộ thẻ lọc thẻ kanji tên "JP_1_<giờ>" chỉ lấy thẻ JP-KJ_1; bấm Build xong thì add-on tự
# tạo bộ đôi "JP_2_<giờ>" (tao_bo_doi) chứa thẻ JP-KJ_2.
KJ_1, KJ_2 = "JP-KJ_1", "JP-KJ_2"  # tên loại thẻ
TEN_KJ_1, TEN_KJ_2 = "JP_1", "JP_2"  # loại trong tên bộ thẻ kanji
LOAI_KJ = (TEN_KJ_1, TEN_KJ_2)
LOAI_GM, LOAI_EX, LOAI_VB = "GM", "EX", "VB"  # loại trong tên bộ: điểm ngữ pháp, câu ví dụ, chia thể
# Kiểu note từ (loai.py) có thêm loại thẻ JP-VN_2: mặt trước như JP_VN nhưng ẩn chữ Hán của một từ, mặt sau như JP_VN.
# Bộ thẻ lọc có loại JP (tên ngắn của loại JP_VN, vd "JP_08:30", "JP+VN_08:30"; la_bo_vn) nằm trong deck thường GOM_VN
# ở chỗ của nó, loại JP thành JP_1 (chế độ cũ; ten_cap), vd "2. 漢字_語彙::JP_1+JP_2::JP_1_08:30"; bấm Build xong
# thì add-on tự tạo bộ đôi "JP_2_<giờ>" (chế độ mới, tao_bo_doi) cạnh nó: thẻ JP-VN_2 của đúng các note có thẻ JP_VN
# trong bộ, cùng thứ tự. Cặp này tên như cặp kanji nhưng không phải bộ thẻ kanji (la_bo_kj_1: nằm trong GOM_VN).
# Thẻ JP-VN_2 là thẻ phụ như JP-KJ_2: không phải loại thẻ từ, không tự chọn (bo_the_phu).
# Tab Ngữ pháp cũng có cặp như vậy (trong deck chứa gm_deck; đánh số để cặp điểm đứng trước): bộ điểm GM trong
# GOM_GM: GM_1 (thẻ JP-GM_1, ord 0 của note ngữ pháp) + bộ đôi GM_2 (thẻ JP-GM_2: chiều ngược, mặt trước là nghĩa);
# bộ câu ví dụ EX trong GOM_EX: EX_1 (thẻ JP_VN của câu) + bộ đôi EX_2 (thẻ JP-VN_2), vd
# "4. 文法::1. GM_1+GM_2::GM_1_08:30", "4. 文法::2. EX_1+EX_2::EX_2_08:30". Thẻ JP-GM_2 cũng là thẻ phụ (bo_the_phu).
VN_2 = "JP-VN_2"  # tên loại thẻ
GM_1, GM_2 = "JP-GM_1", "JP-GM_2"  # tên loại thẻ của note ngữ pháp (gm_kieu_note)
DOI_KJ, DOI_VN, DOI_GM = "kj", "vn", "gm"  # kiểu bộ đôi: thẻ JP-KJ_2 của bộ JP_1 kanji, thẻ JP-VN_2, thẻ JP-GM_2
THE_DOI = {DOI_KJ: (KJ_1, KJ_2), DOI_VN: ("JP_VN", VN_2), DOI_GM: (GM_1, GM_2)}  # (loại thẻ gốc, loại thẻ đôi)
GOM_VN = f"{TEN_KJ_1}+{TEN_KJ_2}"  # deck thường chứa cặp bộ JP_1 / JP_2 của bộ JP
GOM_GM = f"1. {LOAI_GM}_1+{LOAI_GM}_2"  # deck thường chứa cặp bộ GM_1 / GM_2 của bộ điểm ngữ pháp
GOM_EX = f"2. {LOAI_EX}_1+{LOAI_EX}_2"  # deck thường chứa cặp bộ EX_1 / EX_2 của bộ câu ví dụ
CAP = {  # deck cặp -> (lá bộ gốc, lá bộ đôi, kiểu bộ đôi)
    GOM_VN: (TEN_KJ_1, TEN_KJ_2, DOI_VN),
    GOM_GM: (f"{LOAI_GM}_1", f"{LOAI_GM}_2", DOI_GM),
    GOM_EX: (f"{LOAI_EX}_1", f"{LOAI_EX}_2", DOI_VN),
}
_KJ_CU = {KJ_1: TEN_KJ_1, KJ_2: TEN_KJ_2, "KJ": TEN_KJ_1}  # loại kanji trong tên bản trước ("KJ": trước khi tách)
# tên kiểu cũ: "<nhiệm vụ> <loại, cấp, khoảng điểm, ngày…> HH:MM", vd "Mới JP N2-5 08:30", "Nghe hôm qua 22:00"
_RE_TEN_CU = re.compile(r"^(?P<viec>Mới|Tìm|Điểm|Nghe) (?:.* )?(?P<gio>\d{1,2}:\d{2})(?P<cong>\+*)$")
_RE_LOAI = re.compile(r"^[A-Z]{2,}(?:\+[A-Z]{2,})*$")  # tên ngắn các loại trong tên cũ, vd JP, VN+LS, KJ


def du_ba_nut(hop):
    """Thanh tiêu đề đủ 3 nút: thu nhỏ, phóng to, đóng. Gọi trong __init__, trước lần hiện đầu.

    Hộp có cha trên Windows không có nút ở thanh tác vụ: thu nhỏ thì co thành thanh tí hon ở góc dưới trái
    màn hình. Thêm WS_EX_APPWINDOW trước khi hiện ⇒ thu xuống thanh tác vụ như cửa sổ thường.
    """
    hop.setWindowFlags(hop.windowFlags() | Qt.WindowType.WindowMinMaxButtonsHint)
    if not is_win or hop.parent() is None:
        return
    import ctypes

    u = ctypes.WinDLL("user32")  # bản riêng: đặt argtypes không ảnh hưởng chỗ khác dùng windll.user32
    u.GetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int]
    u.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    u.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
    h = int(hop.winId())  # tạo cửa sổ ngay; sau đó không đổi cờ nữa: đổi cờ là tạo lại cửa sổ, mất kiểu này
    u.SetWindowLongPtrW(h, -20, u.GetWindowLongPtrW(h, -20) | 0x40000)  # GWL_EXSTYLE |= WS_EX_APPWINDOW


def ten_bo_loc(loai):
    """Tên bộ thẻ lọc: <các loại>_<giờ tạo>, vd "JP_08:30", "VN+LS_08:30", "JP_1_22:00" (bộ thẻ kanji), "GM_08:30",
    "EX_08:30" (tab Ngữ pháp), "VB_て_08:30" (tab Chia thể); loai: tên ngắn các loại trong bộ (ten_loai), có thể kèm
    deck gom ở đầu (ten_gom, vd "VN+LS::VN" -> "VN+LS::VN_08:30"), "" = Khác. Tab tạo bộ không có trong tên:
    tao_nhieu_bo_loc(viec=) ghi nhớ (ghi_tab)."""
    return f"{loai or 'Khác'}{time.strftime('_%H:%M')}"


def _loai_moi(loai, viec):
    """Loại theo quy tắc hiện tại của loại trong tên bản trước: kanji JP-KJ_1 -> JP_1, JP-KJ_2 -> JP_2, KJ -> JP_1; tab
    Ngữ pháp: bộ điểm "" -> GM, EX giữ; tab Chia thể: VB, một thể (bỏ thể hỏi, vd ます→て) VB_て; không có loại: nhiệm
    vụ (vd "Nghe hôm qua 22:00" -> Nghe)."""
    if viec == VIEC_GM:
        return loai or LOAI_GM
    if viec == VIEC_CHIA:
        the = loai.rsplit("→", 1)[-1]
        return f"{LOAI_VB}_{the}" if the and "+" not in the and not the.endswith("thể") else LOAI_VB
    return _KJ_CU.get(loai, loai) or viec


def doc_ten_bo_loc(ten):
    """(loại, nhiệm vụ, giờ + dấu + Anki thêm khi trùng tên) của tên bộ thẻ lọc add-on đặt: tên hiện tại (ten_bo_loc,
    nhiệm vụ "") hoặc tên bản trước có nhiệm vụ ("JP_Mới_08:30"; kiểu cũ hơn "Mới JP N2-5 08:30": loại là chữ đầu tiên
    dạng JP / VN+LS / KJ), loại đọc theo quy tắc hiện tại (_loai_moi, vd "JP-KJ_1_Câu_08:30" -> JP_1); None nếu không
    phải tên add-on đặt."""
    m = _RE_TEN_VIEC.match(ten)
    if m:
        return _loai_moi(m["loai"] or "", m["viec"]), m["viec"], m["gio"] + m["cong"]
    m = _RE_TEN.match(ten)
    if m:
        return m["loai"], "", m["gio"] + m["cong"]
    m = _RE_TEN_CU.match(ten)
    if not m:
        return None
    loai = next((p for p in ten.split()[1:-1] if _RE_LOAI.match(p)), "")
    return _loai_moi(loai, m["viec"]), m["viec"], m["gio"] + m["cong"]


def ten_chuan(ten):
    """Tên theo quy tắc hiện tại của một tên bộ thẻ lọc add-on đặt (tên bản trước bỏ nhiệm vụ), vd "JP_Mới_08:30" ->
    "JP_08:30", "Mới JP N2-5 08:30" -> "JP_08:30", "JP-KJ_2_Câu_08:30" -> "JP_2_08:30"; không phải tên add-on đặt: giữ
    nguyên."""
    doc = doc_ten_bo_loc(ten)
    return ten if doc is None else f"{doc[0]}_{doc[2]}"


def tab_cua(col):
    """{did: nhiệm vụ (VIEC)} các bộ thẻ lọc add-on đã ghi nhớ tab tạo ra (ghi_tab)."""
    d = col.get_config(KHOA_TAB, None) or {}
    return {int(k): v for k, v in d.items() if str(k).isdigit()} if isinstance(d, dict) else {}


def ghi_tab(col, did, viec):
    """Ghi nhớ tab `viec` (VIEC) đã tạo bộ thẻ lọc `did` (config bộ sưu tập KHOA_TAB, đồng bộ cùng bộ sưu tập); bỏ các
    bộ không còn. did / viec trống: không ghi."""
    if not did or not viec:
        return
    d = {str(k): v for k, v in tab_cua(col).items() if col.decks.name_if_exists(DeckId(k))}
    d[str(did)] = viec
    col.set_config(KHOA_TAB, d)


def chep_tab(col, tu, den):
    """Bộ `den` (vd bộ đôi JP_2) cùng tab với bộ `tu`."""
    ghi_tab(col, den, tab_cua(col).get(tu, ""))


def ten_loai(loai, cac_loai):
    """Tên ngắn các loại cho tên bộ lọc, nối bằng +: JP_VN -> JP, VN_JP -> VN, JP_LS -> LS.
    Lấy phần đầu của tag; trùng tên của loại đứng trước thì lấy phần sau; vẫn trùng thì giữ cả tag.
    cac_loai: mọi loại theo thứ tự config (cac_loai(c)), để tên ngắn của mỗi loại luôn như nhau."""
    ngan, da_dung = {}, set()
    for l in cac_loai:
        ngan[l] = next((p for p in l.split("_") if p and p not in da_dung), l)
        da_dung.add(ngan[l])
    return "+".join(ngan[l] for l in cac_loai if l in loai)


def deck_gom(tach, cac_loai):
    """Deck gom của các phần tách: {frozenset(phần): tên ngắn nhóm, vd "VN+LS"}. Mỗi nhóm của config gom_deck (mặc
    định [[VN_JP, JP_LS]]) mà ô tách chia thành ≥ 2 bộ chỉ gồm loại của nhóm (vd JP_VN | VN_JP | JP_LS): các bộ đó nằm
    chung một deck thường tên nhóm, vd "2. 漢字_語彙::VN+LS::VN_08:30", "2. 漢字_語彙::VN+LS::LS_08:30". Nhóm gộp một
    bộ (VN+LS_08:30), phần lẫn loại ngoài nhóm (JP_VN + VN_JP | JP_LS): không gom."""
    kq = {}
    for nhom in chung.cau_hinh("tuong_ung").get("gom_deck") or []:
        nhom = {l for l in nhom if l in cac_loai}
        cham = [frozenset(p) for p in tach or [] if nhom & set(p)]
        if len(cham) > 1 and all(p <= nhom for p in cham):
            kq.update(dict.fromkeys(cham, ten_loai(nhom, cac_loai)))
    return kq


def ten_gom(gom, phan, ten):
    """Tên loại `ten` của bộ phần tách `phan` kèm deck gom (deck_gom) ở đầu, vd "VN+LS::VN"; không gom: giữ nguyên."""
    cha = gom.get(frozenset(phan))
    return f"{cha}::{ten}" if cha and ten else ten


def ten_cac_gom():
    """Tên các deck gom có thể có: tên ngắn mỗi nhóm gom_deck và các deck cặp (CAP), vd {"VN+LS", "JP_1+JP_2",
    "1. GM_1+GM_2", "2. EX_1+EX_2"}."""
    cac = cac_loai(chung.cau_hinh("tuong_ung"))
    return ({ten_loai(nhom, cac) for nhom in chung.cau_hinh("tuong_ung").get("gom_deck") or []} - {""}) | set(CAP)


def gom_trong(col, xoa):
    """[DeckId] deck gom (deck thường tên ten_cac_gom, ở tầng nào trong deck_bo_loc cũng được, vd trong deck chứa hai
    tầng của tab Câu) sẽ trống khi xoá các bộ `xoa`: không có thẻ, có deck con và mọi deck con đều trong `xoa`."""
    cha, ten_gom_ = deck_cha(), {t.casefold() for t in ten_cac_gom()}
    tien_to, xoa = (f"{cha}::" if cha else "").casefold(), set(xoa)
    ds = col.decks.all_names_and_ids(include_filtered=True)
    kq = []
    for d in ds:
        ten = d.name.casefold()
        if not ten.startswith(tien_to) or ten.rsplit("::", 1)[-1] not in ten_gom_:
            continue
        if col.decks.is_filtered(d.id):
            continue
        con = [x.id for x in ds if x.name.casefold().startswith(ten + "::")]
        if con and all(x in xoa for x in con) and not col.decks.card_count(DeckId(d.id), include_subdecks=False):
            kq.append(DeckId(d.id))
    return kq


def ten_loai_the(cids, cac_loai):
    """Tên ngắn các loại từ có trong các thẻ `cids` (ten_loai), vd "JP+VN+LS"; không có thẻ từ: ""."""
    if not cids:
        return ""
    return ten_loai(set(loai_cua_the(cids, cac_loai).values()), cac_loai)


def mo_browser(nids):
    """Mở Browser với các note `nids`."""
    browser = aqt.dialogs.open("Browser", mw)
    browser.search_for("nid:" + ",".join(str(n) for n in nids))
    return browser


def mo_browser_the(cids):
    """Mở Browser với các thẻ `cids`."""
    browser = aqt.dialogs.open("Browser", mw)
    browser.search_for("cid:" + ",".join(str(n) for n in cids))
    return browser


MAU_CANH = "#e53935"  # chữ đỏ của câu cảnh báo
MAU_CANH_NHAT = "#888"  # câu báo xám (vd thẻ kanji không thoả điều kiện)


def canh_bao(chu, khoa, mau=MAU_CANH):
    """Câu cảnh báo `chu` (HTML) bấm được: liên kết tới `khoa`; nhãn đã noi_canh_bao thì bấm là mở Browser các thẻ
    của khoá đó."""
    return f"<a href='{html.escape(khoa, quote=True)}' style='color:{mau}'>{chu}</a>"


def noi_canh_bao(nhan, canh):
    """Nhãn `nhan` (QLabel): bấm câu cảnh báo (canh_bao) là mở Browser đúng các thẻ bị cảnh báo. canh(): {khoá: [cid]
    hoặc hàm trả [cid] (chỉ tính khi bấm)} của các câu đang hiện; rê chuột vào câu: gợi ý."""
    nhan.setTextInteractionFlags(nhan.textInteractionFlags() | Qt.TextInteractionFlag.LinksAccessibleByMouse)
    nhan.setOpenExternalLinks(False)

    def bam(khoa):
        cids = canh().get(khoa)
        cids = cids() if callable(cids) else cids
        if cids:
            mo_browser_the(cids)
        else:
            tooltip("Không có thẻ nào để xem.", parent=nhan)

    def re_chuot(khoa):
        if khoa:
            QToolTip.showText(QCursor.pos(), "Bấm: xem các thẻ này trong Browser", nhan)
        else:
            QToolTip.hideText()

    qconnect(nhan.linkActivated, bam)
    qconnect(nhan.linkHovered, re_chuot)


def deck_cha():
    """Deck chứa mọi bộ thẻ lọc add-on tạo ra (config deck_bo_loc), "" = ngoài cùng.
    Nhận cả cách viết của ô tìm kiếm, vd deck:"Daily_JP::復習::Filter"."""
    cha = (chung.cau_hinh("tuong_ung").get("deck_bo_loc") or "").strip()
    if cha.lower().startswith("deck:"):
        cha = cha[5:]
    return cha.strip().strip('"').strip().strip(":").strip()


def _hop_loc_dang_mo():
    """Hộp tạo / sửa bộ thẻ lọc của Anki đang mở. Anki chỉ cho một hộp: mở nữa thì nó ghi câu tìm mới
    vào hộp đang mở (có thể là hộp đang sửa một bộ có sẵn)."""
    o = getattr(aqt.dialogs, "_dialogs", {}).get("FilteredDeckConfigDialog")
    return bool(o and o[1])


# đang tự build (tu_build): "xong" = hàm gọi khi chuỗi tạo bộ (tao_nhieu_bo_loc) của một tab xong, "nhan" = tab đã
# gọi tao_nhieu_bo_loc. Trống: chạy tay, như thường
_TU_DONG = {}


def bat_tu_dong(xong, cua_so=None):
    """Từ giờ tới tat_tu_dong: tạo bộ thẻ lọc không mở hộp Build của Anki (bộ tạo thẳng, tuỳ chọn như hộp để mặc
    định), bộ không tạo được thì làm bộ sau; chuỗi bộ của tab xong thì gọi xong(). cua_so: cửa sổ (ẩn) đang tự build:
    cửa sổ khác gọi tao_nhieu_bo_loc lúc này thì bị từ chối (không lẫn vào chuỗi tự build)."""
    _TU_DONG.clear()
    _TU_DONG["xong"] = xong
    _TU_DONG["cua_so"] = cua_so


def tat_tu_dong():
    _TU_DONG.clear()


def da_nhan_tu_dong():
    """Tab đã gọi tao_nhieu_bo_loc từ lần bat_tu_dong gần nhất (không: tab không có gì để tạo, xong() sẽ không gọi)."""
    return bool(_TU_DONG.get("nhan"))


def tao_nhieu_bo_loc(cac_bo, parent=None, viec=""):
    """Tạo lần lượt các bộ thẻ lọc [(câu tìm, tên gợi ý[, khi_tao])] qua hộp của Anki: bấm Build ở hộp của bộ trước
    thì hộp của bộ sau mới mở. Huỷ một hộp thì dừng, báo các bộ chưa tạo. Tên gợi ý (sau deck_cha) có thể kèm deck chứa
    của nhóm câu / kanji, vd "2. 漢字_語彙::JP_08:30" (nhom_cau). khi_tao(): gọi sau khi bộ đó đã tạo (vd điền thẻ kanji
    theo từ, kanji.ham_dien); None = không. viec: tab tạo (VIEC), ghi nhớ cho mỗi bộ đã tạo (ghi_tab). Tự build
    (bat_tu_dong): không mở hộp, bộ không tạo được thì làm bộ sau, hết thì gọi xong()."""
    cua_so = _TU_DONG.get("cua_so")
    if cua_so is not None and parent is not None and parent.window() is not cua_so:
        tooltip("Đang tự build bộ thẻ lọc: đợi xong (góc dưới báo) rồi tạo lại.", period=6000, parent=chung.song(parent))
        return
    if _TU_DONG:
        _TU_DONG["nhan"] = True
    if not cac_bo:
        if _TU_DONG:
            _TU_DONG["xong"]()
        return
    (tim, ten, *khi_tao), con_lai = cac_bo[0], list(cac_bo[1:])

    def tiep(da_tao):
        if da_tao or _TU_DONG:
            tao_nhieu_bo_loc(con_lai, parent, viec)
        else:
            ds = ", ".join(f"<b>{html.escape(b[1])}</b>" for b in con_lai)
            tooltip(f"Đã huỷ, chưa tạo: {ds}", period=6000, parent=chung.song(parent))

    mo_tao_bo_loc(tim, ten, parent=parent, tiep=tiep if con_lai or _TU_DONG else None,
                  khi_tao=(khi_tao or [None])[0], viec=viec)


def la_bo_kj_1(ten):
    """Tên (gợi ý, có thể kèm deck chứa) là của bộ thẻ JP-KJ_1: loại trong tên lá là TEN_KJ_1 (JP_1), không nằm trong
    deck cặp (CAP)."""
    doc = doc_ten_bo_loc(ten.rsplit("::", 1)[-1])
    return bool(doc) and doc[0] == TEN_KJ_1 and not trong_cap(ten)


def _ngan_vn(c=None):
    """Tên ngắn của loại JP_VN trong tên bộ thẻ lọc (ten_loai, vd "JP"); config không có loại đó: ""."""
    c = c if c is not None else chung.cau_hinh("tuong_ung")
    return ten_loai([c.get("tag_jp_vn") or "JP_VN"], cac_loai(c))


def cap_doi(kieu=DOI_VN, col=None, c=None):
    """{mid: (ord thẻ gốc, ord thẻ đôi)} các kiểu note có cả hai loại thẻ của bộ đôi `kieu` (THE_DOI): DOI_VN: kiểu note
    từ có JP_VN (tag_jp_vn) và JP-VN_2; DOI_GM: kiểu note ngữ pháp (gm_kieu_note) có JP-GM_1 và JP-GM_2. Chưa nạp mẫu:
    {}."""
    c = c if c is not None else chung.cau_hinh("tuong_ung")
    col = col if col is not None else mw.col
    if kieu == DOI_GM:
        from .ngu_phap import KIEU_NOTE

        m = col.models.by_name((c.get("gm_kieu_note") or KIEU_NOTE).strip())
        o = {t["name"]: t["ord"] for t in m["tmpls"]} if m else {}
        return {m["id"]: (o[GM_1], o[GM_2])} if GM_1 in o and GM_2 in o else {}
    vn = c.get("tag_jp_vn") or "JP_VN"
    return {mid: (o[vn], o[VN_2]) for mid, o in ord_theo_kieu(c, col).items() if vn in o and VN_2 in o}


def _cap_cua(ten):
    """Deck cặp (khoá của CAP) mà bộ `ten` (tên đầy đủ hoặc sau deck_cha) nằm thẳng trong; không: ""."""
    phan = ten.split("::")
    return next((k for k in CAP if len(phan) > 1 and phan[-2].casefold() == k.casefold()), "")


def trong_cap(ten):
    """Tên (đầy đủ hoặc sau deck_cha) là của bộ nằm thẳng trong một deck cặp (CAP: JP_1+JP_2, 1. GM_1+GM_2,
    2. EX_1+EX_2)."""
    return bool(_cap_cua(ten))


def _loai_la(ten):
    """Loại trong tên lá (doc_ten_bo_loc; tên chưa có giờ: cả tên lá), vd "JP" của "2. 漢字_語彙::JP_08:30"."""
    la = ten.rsplit("::", 1)[-1]
    doc = doc_ten_bo_loc(la)
    return doc[0] if doc else la


def _co_jp(loai):
    """Loại (vd JP, JP+VN) có tên ngắn của loại JP_VN."""
    ngan = _ngan_vn()
    return bool(ngan) and ngan in loai.split("+")


def _cap_moi(loai):
    """Deck cặp (CAP) của bộ loại `loai` chưa vào cặp: có loại JP (_co_jp, vd JP, JP+VN) -> GOM_VN, điểm ngữ pháp
    (LOAI_GM) -> GOM_GM, câu ví dụ (LOAI_EX) -> GOM_EX; loại khác: ""."""
    return GOM_VN if _co_jp(loai) else {LOAI_GM: GOM_GM, LOAI_EX: GOM_EX}.get(loai, "")


def kieu_cap(ten):
    """Kiểu bộ đôi (DOI_VN / DOI_GM) của bộ `ten` (gợi ý, có thể kèm deck chứa; có giờ hoặc chưa) thuộc một cặp: loại
    trong tên lá có deck cặp (_cap_moi: JP, JP+VN, GM, EX) hay là lá bộ gốc trong deck cặp (vd JP_1, GM_1, EX_1), và
    kiểu note đã có loại thẻ đôi (cap_doi); không: ""."""
    loai, cap = _loai_la(ten), _cap_cua(ten)
    if not cap:
        cap = _cap_moi(loai)
    elif loai != CAP[cap][0] and _cap_moi(loai) != cap:
        cap = ""  # lá bộ đôi (JP_2…) hay lá lạ trong deck cặp
    kieu = CAP[cap][2] if cap else ""
    return kieu if kieu and cap_doi(kieu) else ""


def la_bo_vn(ten):
    """Bộ `ten` thuộc cặp có bộ đôi thẻ JP-VN_2 (kieu_cap DOI_VN: bộ JP, bộ câu ví dụ EX)."""
    return kieu_cap(ten) == DOI_VN


def ten_cap(ten):
    """Tên bộ thuộc cặp (_cap_moi: JP, GM, EX) trong deck cặp của nó ở cùng chỗ (lá một loại -> lá bộ gốc của cặp:
    JP -> JP_1, GM -> GM_1, EX -> EX_1; loại ghép giữ), vd "2. 漢字_語彙::JP_08:30" -> "2. 漢字_語彙::JP_1+JP_2::JP_1_08:30",
    "JP+VN_08:30" -> "JP_1+JP_2::JP+VN_08:30", "4. 文法::EX_08:30" -> "4. 文法::2. EX_1+EX_2::EX_1_08:30", tên chưa có
    giờ "GM" -> "1. GM_1+GM_2::GM_1". Đã trong deck cặp, loại khác: giữ nguyên. Không xét cap_doi (gọi sau kieu_cap)."""
    cap = "" if trong_cap(ten) else _cap_moi(_loai_la(ten))
    if not cap:
        return ten
    dau, _, la = ten.rpartition("::")
    doc = doc_ten_bo_loc(la)
    loai = (doc[0] if doc else la)
    loai = CAP[cap][0] if "+" not in loai else loai
    la = f"{cap}::{loai}_{doc[2]}" if doc else f"{cap}::{loai}"
    return f"{dau}::{la}" if dau else la


def nhan_bo(ten):
    """Tên lá hiện ở dòng tổng của bộ sẽ tạo `ten` (chưa có giờ, có thể kèm deck gom), vd "VN" của "VN+LS::VN", "JP_1"
    của bộ JP, "GM_1" của bộ GM (kieu_cap: ten_cap)."""
    return (ten_cap(ten) if kieu_cap(ten) else ten).rsplit("::", 1)[-1]


def the_doi(cids, kieu=DOI_VN):
    """[cid] thẻ đôi (cap_doi: JP-VN_2 / JP-GM_2) cùng note với các thẻ gốc (JP_VN / JP-GM_1) trong `cids`, không
    suspend / bury, theo thứ tự cids."""
    if not cids:
        return []
    doi = {}
    for mid, (o1, o2) in cap_doi(kieu).items():
        doi.update(mw.col.db.all(
            "select c1.id, c2.id from cards c1 join notes n on n.id = c1.nid join cards c2 on c2.nid = c1.nid"
            f" and c2.ord = ? and c2.queue >= 0 where c1.id in {ids2str(cids)} and n.mid = ? and c1.ord = ?",
            o2, mid, o1))
    return [doi[c] for c in cids if c in doi]


def so_the_doi(cids, kieu=DOI_KJ):
    """Số thẻ sẽ vào bộ đôi của các thẻ `cids` (thẻ cùng note, không suspend / bury): DOI_KJ: thẻ JP-KJ_2 (ord 1)
    của thẻ JP-KJ_1 (ord 0); DOI_VN / DOI_GM: thẻ đôi của thẻ gốc (the_doi)."""
    if not cids:
        return 0
    if kieu != DOI_KJ:
        return len(the_doi(cids, kieu))
    return mw.col.db.scalar(
        "select count() from cards where ord = 1 and queue >= 0 and nid in "
        f"(select nid from cards where id in {ids2str(cids)} and ord = 0)"
    )


def bo_the_phu(tim, kj):
    """Câu tìm `tim` bỏ các thẻ phụ: của note kanji (tag `kj`; mọi loại thẻ trừ loại đầu, vd JP-KJ_2: chọn, đếm,
    tính điểm thẻ kanji chỉ theo thẻ JP-KJ_1), thẻ JP-VN_2 (của note từ, theo thẻ JP_VN) và JP-GM_2 (của note ngữ
    pháp, theo thẻ JP-GM_1). tim trống = mọi thẻ."""
    bo = ([f'-("tag:{kj}" -card:1)'] if kj else []) + [f'-"card:{thoat(VN_2)}"', f'-"card:{thoat(GM_2)}"']
    return f"({tim}) {' '.join(bo)}" if tim.strip() else " ".join(bo)


def mo_tao_bo_loc(tim, ten_goi_y, parent=None, tiep=None, khi_tao=None, viec=""):
    """Tạo bộ thẻ lọc từ câu tìm kiếm `tim`, đặt trong deck_cha(); tạo xong thì các deck cha xoè ra (xoe_cha).

    Thẻ đang nằm trong bộ thẻ lọc khác sẽ bị Anki bỏ qua, nên LUÔN đưa chúng về deck
    gốc trước (một bước Edit > Undo), rồi mới mở hộp tạo bộ thẻ lọc của Anki, điền sẵn
    tìm kiếm, tên gợi ý (sau tên deck cha) và giới hạn đủ lấy hết thẻ.
    tiep(da_tao): gọi khi hộp đóng, True nếu đã bấm Build (bộ đã tạo), False nếu huỷ.
    khi_tao(): gọi khi đã bấm Build (trước tiep), vd điền thẻ kanji theo từ. viec: tab tạo (VIEC): ghi nhớ (ghi_tab).
    Bộ JP_1 (la_bo_kj_1): chỉ lấy thẻ loại đầu (card:1); Build xong thì tạo bộ đôi JP_2 (tao_bo_doi); bộ thuộc cặp
    (kieu_cap: bộ có loại JP, bộ điểm GM, bộ câu ví dụ EX): nằm trong deck cặp của nó (ten_cap), Build xong thì tạo bộ
    đôi JP_2 / GM_2 / EX_2 (thẻ JP-VN_2 / JP-GM_2). Deck chứa đã có bộ JP_1 (bo_kj_cung_cho, vd bộ của tab Tạo thẻ
    mới, giờ tạo bộ của tab Câu): không mở hộp, gộp vào bộ cũ nhất (gop_bo_kj): mỗi deck chứa chỉ một bộ JP_1 và một
    bộ JP_2.
    """
    parent = chung.song(parent)
    doi = DOI_KJ if la_bo_kj_1(ten_goi_y) else kieu_cap(ten_goi_y)  # kiểu bộ đôi sẽ tạo
    if doi == DOI_KJ:
        tim = f"({tim}) card:1"
    elif doi:
        ten_goi_y = ten_cap(ten_goi_y)
    if _hop_loc_dang_mo() and not _TU_DONG:
        tooltip("Hộp tạo bộ thẻ lọc của Anki đang mở: bấm Build hoặc đóng nó trước.", parent=parent)
        return
    cids = mw.col.find_cards(tim)
    if not cids:
        tooltip("Không có thẻ nào.", parent=parent)
        if _TU_DONG and tiep:
            tiep(False)
        return
    if doi == DOI_KJ:
        cu1, cu2 = bo_kj_cung_cho(ten_goi_y)
        if cu1:
            gop_bo_kj(tim, cu1, cu2, parent=parent, tiep=tiep, khi_tao=khi_tao)  # bộ giữ lại: giữ tab của nó
            return
    # thẻ đang bị bộ thẻ lọc khác giữ: did = bộ lọc, odid = deck gốc
    bi_giu = mw.col.db.all(f"select id, did, odid from cards where odid != 0 and id in {ids2str(cids)}")
    bi_khoa = mw.col.db.scalar(f"select count() from cards where odid = 0 and queue < 0 and id in {ids2str(cids)}")
    ghi_chu_khoa = f"<br>{bi_khoa} thẻ đang bị suspend/bury sẽ không vào bộ lọc." if bi_khoa else ""

    if not bi_giu:
        if ghi_chu_khoa:
            tooltip(ghi_chu_khoa[4:], period=5000, parent=parent)
        _mo_hop_loc(tim, ten_goi_y, len(cids), tiep, khi_tao, doi, parent, viec)
        return

    theo_bo_loc = Counter(did for _, did, _ in bi_giu)
    ds = "<br>".join(
        f"• {html.escape(mw.col.decks.name_if_exists(DeckId(did)) or str(did))}: {n} thẻ"
        for did, n in theo_bo_loc.most_common()
    )
    theo_deck_goc = defaultdict(list)
    for cid, _, odid in bi_giu:
        theo_deck_goc[odid].append(cid)

    def dua_ve(col):
        pos = col.add_custom_undo_entry("Đưa thẻ về deck gốc")
        for odid, ids in theo_deck_goc.items():
            col.set_deck(ids, DeckId(odid))  # set_deck tự gỡ thẻ khỏi bộ lọc, trả lại hạn ôn cũ
        return col.merge_undo_entries(pos)

    def xong(_):
        tooltip(
            f"Đã đưa <b>{len(bi_giu)} thẻ</b> từ bộ thẻ lọc khác về deck gốc:<br>{ds}{ghi_chu_khoa}",
            period=8000,
            parent=chung.song(parent),
        )
        _mo_hop_loc(tim, ten_goi_y, len(cids), tiep, khi_tao, doi, parent, viec)

    op = CollectionOp(parent, dua_ve).success(xong)
    if _TU_DONG and tiep:
        op = op.failure(lambda _e: tiep(False))
    op.run_in_background()


def xoe_cha(dids):
    """Mọi deck cha của các bộ `dids` vừa tạo (deck chứa nhóm câu / kanji, deck gom VN+LS, deck cặp JP_1+JP_2,
    deck_bo_loc và các tầng trên) xoè ra ở danh sách deck, không gộp, để thấy ngay các bộ đó. Anki không ghi xoè / gộp
    vào Edit > Undo. Đang ở danh sách deck: vẽ lại. Lỗi: bỏ qua (chỉ là hiển thị, không làm dừng việc tạo bộ)."""
    from anki.decks import DeckCollapseScope

    try:
        doi = False
        for did in {d for d in dids if d}:
            if not mw.col.decks.name_if_exists(DeckId(did)):
                continue
            for p in mw.col.decks.parents(DeckId(did)):
                if p.get("collapsed"):
                    mw.col.decks.set_collapsed(DeckId(p["id"]), False, DeckCollapseScope.REVIEWER)
                    doi = True
        if doi and getattr(mw, "state", "") == "deckBrowser" and getattr(mw, "deckBrowser", None) is not None:
            mw.deckBrowser.refresh()
    except Exception:  # noqa: BLE001
        pass


def _ve_cua_so(w):
    """Đưa cửa sổ chứa `w` (vd hộp Tạo bộ thẻ lọc) lên trước, nhận bàn phím: hộp Build của Anki thuộc cửa sổ chính,
    đóng hộp đó thì Windows chuyển sang cửa sổ chính."""
    if not chung.con_song(w):
        return
    w = w.window()
    if w.isVisible() and w is not mw:
        w.raise_()
        w.activateWindow()


def _mo_hop_loc(tim, ten_goi_y, so_the, tiep=None, khi_tao=None, doi="", noi_mo=None, viec=""):
    """Mở hộp Build của Anki (mo_tao_bo_loc). doi: kiểu bộ đôi tạo sau khi Build (DOI_KJ / DOI_VN / DOI_GM, "" = không). noi_mo: widget đã mở hộp: hộp đóng (Build / huỷ) thì cửa sổ của nó nhận
    lại bàn phím (_ve_cua_so). viec: tab tạo, ghi nhớ cho bộ vừa Build (ghi_tab). Tự build (bat_tu_dong): không mở
    hộp, tạo thẳng bộ như hộp để mặc định (một câu tìm, tên, giới hạn đủ lấy hết thẻ)."""
    from aqt import gui_hooks

    def sau_xep():
        if khi_tao:
            khi_tao()
        if tiep:
            tiep(True)

    # Build xong (hộp đã đóng hẳn, để hộp kế tiếp mở được): bộ có thẻ kanji thì xếp theo số nét (config kj_xep_net),
    # bộ JP_1 / bộ JP thì tạo bộ đôi JP_2 (thẻ JP-KJ_2 / JP-VN_2) theo thứ tự đã xếp, rồi khi_tao, tiep
    def da_tao(did):
        c = chung.cau_hinh("tuong_ung")
        if mw.col is None:
            return
        if did:
            ghi_tab(mw.col, did, viec)
            xoe_cha([did])  # bộ đôi cùng deck cha
        sau = (lambda: tao_bo_doi(did, xong=sau_xep, kieu=doi)) if doi and did else sau_xep
        if did and c.get("kj_xep_net", True):
            from .so_net import xep_bo

            xep_bo(did, c, xong=sau, bao="khong" if khi_tao else "da_xep")
        else:
            sau()

    if _TU_DONG:
        cha = deck_cha()
        ten = f"{cha}::{ten_goi_y}" if cha else ten_goi_y

        def build(col):
            bo = col.sched.get_or_create_filtered_deck(DeckId(0))
            bo.name = ten
            tim_ = bo.config.search_terms
            del tim_[1:]  # hộp Build: ô lọc thứ hai mặc định tắt
            tim_[0].search = tim
            tim_[0].limit = max(tim_[0].limit, so_the)
            return col.sched.add_or_update_filtered_deck(bo)

        def loi(e):
            tooltip(f"Tạo bộ {html.escape(ten_goi_y)}: lỗi {html.escape(str(e))}", period=7000)
            if tiep:
                tiep(False)

        CollectionOp(mw, build).success(lambda kq: da_tao(kq.id)).failure(loi).run_in_background()
        return

    def da_nap(hop, deck):
        gui_hooks.filtered_deck_dialog_did_load_deck.remove(da_nap)
        if deck.id:  # đang sửa bộ có sẵn thì không đụng
            return
        cha = deck_cha()
        ten = f"{cha}::{ten_goi_y}" if cha else ten_goi_y
        o = hop.form.name
        o.setText(ten)
        hop.form.limit.setValue(max(hop.form.limit.value(), so_the))
        o.setFocus()
        # chọn sẵn tên của bộ (sau deck cha và deck chứa nhóm câu): gõ đè chỉ đổi tên, bộ lọc vẫn nằm đúng chỗ
        dau = ten.rfind("::") + 2 if "::" in ten else 0
        o.setSelection(dau, len(ten) - dau)
        # id của bộ vừa Build (Anki gọi hook này ngay trước khi đóng hộp): để xếp thẻ kanji theo số nét (so_net)
        moi = {}

        def da_luu(h, _bo, did):
            if h is hop:
                moi["did"] = did

        def bo_hook(*_):
            try:
                gui_hooks.filtered_deck_dialog_did_add_or_update_deck.remove(da_luu)
            except ValueError:
                pass

        gui_hooks.filtered_deck_dialog_did_add_or_update_deck.append(da_luu)
        qconnect(hop.finished, bo_hook)
        qconnect(hop.finished, lambda *_: mw.progress.single_shot(0, lambda: _ve_cua_so(noi_mo)))
        # Build thành công: Anki gọi QDialog.accept sau khi đã đánh dấu hộp đóng; Cancel / nút X: reject
        qconnect(hop.accepted, lambda: mw.progress.single_shot(0, lambda: da_tao(moi.get("did"))))
        if tiep:
            qconnect(hop.rejected, lambda: mw.progress.single_shot(0, lambda: tiep(False)))

    gui_hooks.filtered_deck_dialog_did_load_deck.append(da_nap)
    try:
        aqt.dialogs.open("FilteredDeckConfigDialog", mw, search=tim)
    except Exception:
        try:
            gui_hooks.filtered_deck_dialog_did_load_deck.remove(da_nap)
        except ValueError:
            pass
        raise


def ten_bo_doi(ten, kieu=DOI_KJ):
    """Tên đầy đủ của bộ đôi theo tên đầy đủ của bộ gốc (cả tên bản trước, vd JP-KJ_1_Mới_08:30): cùng deck chứa,
    "JP_2_<giờ>". DOI_KJ: của bộ JP_1; DOI_VN / DOI_GM: của bộ trong deck cặp (CAP; tên chưa vào deck cặp thì
    ten_cap trước): lá bộ đôi của cặp đó, vd "…::JP_1+JP_2::JP_1_08:30" / "…::JP_1+JP_2::JP+VN_08:30" ->
    "…::JP_1+JP_2::JP_2_08:30", "…::1. GM_1+GM_2::GM_1_08:30" -> "…::1. GM_1+GM_2::GM_2_08:30". Tên chưa có giờ (chú
    thích trước khi tạo): JP_2 / GM_2 / EX_2; tên lá đã sửa tay, không đọc được: thêm " (JP_2)"."""
    if kieu != DOI_KJ:
        ten = ten_cap(ten)
    dau, _, la = ten.rpartition("::")
    doc = doc_ten_bo_loc(la)
    cap = _cap_cua(ten) if kieu != DOI_KJ else ""
    la_goc, la_doi = CAP[cap][:2] if cap else (TEN_KJ_1, TEN_KJ_2)

    def goc(loai):
        return loai == la_goc or bool(cap) and _cap_moi(loai) == cap

    if doc and goc(doc[0]):
        la = f"{la_doi}_{doc[2]}"
    elif not doc and goc(la):  # tên chưa có giờ (chú thích trước khi tạo)
        la = la_doi
    else:
        la = f"{la} ({la_doi})"
    return f"{dau}::{la}" if dau else la


def _chuan_day(ten):
    """Tên đầy đủ, tên lá theo quy tắc hiện tại (ten_chuan), không phân biệt hoa thường."""
    dau, _, la = ten.rpartition("::")
    return f"{dau}::{ten_chuan(la)}".casefold()


def thu_tu_doi(the1, the2):
    """[(cid, due mới)] để các thẻ the2 [(cid, nid, type, queue, due)] (bộ đôi) theo thứ tự của note ở the1 [(nid, type,
    queue, due)] (bộ JP_1 như Anki cho ra: thẻ học dở trước, theo giờ hẹn, rồi theo vị trí): chia lại các vị trí đang
    có của the2 (so_net.co_vi_tri; thẻ học dở không có vị trí: để yên). Note không có ở the1: sau cùng."""
    from .so_net import co_vi_tri

    hang = {}
    for nid, *_ in sorted(the1, key=lambda t: (co_vi_tri(t[1], t[2]), t[3])):
        hang.setdefault(nid, len(hang))
    co = [t for t in the2 if co_vi_tri(t[2], t[3])]
    vi_tri = sorted(t[4] for t in co)
    xep = sorted(co, key=lambda t: (hang.get(t[1], len(hang)), t[0]))
    return [(t[0], v) for t, v in zip(xep, vi_tri) if t[4] != v]


def _ten_doi(ten, kieu):
    """Tên bộ đôi của bộ gốc `ten` trong câu báo / Edit > Undo: DOI_KJ: "JP_2"; khác: lá bộ đôi của deck cặp kèm loại
    thẻ đôi, vd "JP_2 (JP-VN_2)", "GM_2 (JP-GM_2)", "EX_2 (JP-VN_2)"."""
    if kieu == DOI_KJ:
        return TEN_KJ_2
    cap = _cap_cua(ten)
    return f"{CAP[cap][1] if cap else TEN_KJ_2} ({THE_DOI[kieu][1]})"


def _the_doi(col, did1, kieu):
    """[(cid, odid)] thẻ đôi của các thẻ gốc trong bộ `did1` và số thẻ gốc: DOI_KJ: JP-KJ_2 (ord 1) của JP-KJ_1
    (ord 0); DOI_VN / DOI_GM: JP-VN_2 của JP_VN / JP-GM_2 của JP-GM_1 cùng note (cap_doi, theo kiểu note)."""
    if kieu == DOI_KJ:
        return col.db.all(
            "select c2.id, c2.odid from cards c1 join cards c2 on c2.nid = c1.nid and c2.ord = 1"
            " where c1.did = ? and c1.ord = 0", did1,
        ), col.db.scalar("select count() from cards where did = ?", did1)
    phu, so = [], 0
    for mid, (o1, o2) in cap_doi(kieu, col).items():
        phu += col.db.all(
            "select c2.id, c2.odid from cards c1 join notes n on n.id = c1.nid join cards c2 on c2.nid = c1.nid"
            " and c2.ord = ? where c1.did = ? and n.mid = ? and c1.ord = ?", o2, did1, mid, o1,
        )
        so += col.db.scalar("select count() from cards c join notes n on n.id = c.nid where c.did = ? and n.mid = ?"
                            " and c.ord = ?", did1, mid, o1)
    return phu, so


def tao_bo_theo(col, did1, cids, ten):
    """Bộ thẻ lọc tên đầy đủ `ten` chứa các thẻ `cids`, đi theo bộ `did1`: bộ đôi (_tao_doi), bộ thẻ tương ứng của bộ
    câu ví dụ có sẵn. Thẻ đang ở bộ thẻ lọc khác về deck gốc trước; suspend / bury thì không vào; tuỳ chọn chép từ bộ
    did1 (dời lịch, thứ tự, xem trước…), cùng tab, thẻ theo thứ tự note ở bộ did1 (thu_tu_doi). Gọi trong một
    CollectionOp. Trả (did bộ mới, 0 = không thẻ nào vào: không tạo; số thẻ đã đưa về deck gốc)."""
    ve = defaultdict(list)
    for cid, odid in col.db.all(f"select id, odid from cards where odid != 0 and id in {ids2str(cids)}"):
        ve[odid].append(cid)
    for odid, ids in ve.items():
        col.set_deck(ids, DeckId(odid))
    lay = col.find_cards(f"cid:{','.join(map(str, cids))} -is:suspended -is:buried") if cids else []
    if not lay:
        return 0, sum(map(len, ve.values()))
    bo1 = col.sched.get_or_create_filtered_deck(DeckId(did1))
    bo = col.sched.get_or_create_filtered_deck(DeckId(0))
    bo.config.CopyFrom(bo1.config)
    bo.name = ten
    tim = bo.config.search_terms
    if not tim:
        tim.add()
    del tim[1:]
    tim[0].search = "cid:" + ",".join(map(str, lay))
    tim[0].limit = max(tim[0].limit, len(lay))
    did2 = col.sched.add_or_update_filtered_deck(bo).id
    chep_tab(col, did1, did2)
    doi = thu_tu_doi(col.db.all("select nid, type, queue, due from cards where did = ?", did1),
                     col.db.all("select id, nid, type, queue, due from cards where did = ?", did2))
    cac = []
    for cid, due in doi:
        the = col.get_card(cid)
        the.due = due
        cac.append(the)
    if cac:
        col.update_cards(cac)
    return did2, sum(map(len, ve.values()))


def _tao_doi(col, did1, kq, kieu=DOI_KJ):
    """Tạo bộ đôi kiểu `kieu` của bộ `did1` (tao_bo_doi; tao_bo_theo), một bước hoàn tác; ghi số thẻ, tên vào kq để
    báo. Không có thẻ đôi: không đổi gì, không thêm bước hoàn tác."""
    phu, kq["so_1"] = _the_doi(col, did1, kieu)
    kq["phu"] = len(phu)
    if not phu:
        return OpChanges()
    ten = col.decks.name(DeckId(did1))
    pos = col.add_custom_undo_entry(f"Tạo bộ {_ten_doi(ten, kieu)}")
    did2, kq["ve"] = tao_bo_theo(col, did1, [c for c, _ in phu], ten_bo_doi(ten, kieu))
    if did2:
        kq["ten"] = col.decks.name(DeckId(did2))
        kq["so_2"] = col.db.scalar("select count() from cards where did = ?", did2)
    return col.merge_undo_entries(pos)


TEN_GOP = "Gộp bộ thẻ kanji"


def bo_kj_cung_cho(ten_goi_y):
    """([did] bộ JP_1, [did] bộ JP_2): bộ thẻ lọc add-on đặt tên (doc_ten_bo_loc) cùng deck chứa với bộ sẽ tạo
    `ten_goi_y` (tên sau deck_cha, vd "1. JP_KJ::JP_1_08:30"), cũ trước (id deck = lúc tạo); bộ đôi của bộ JP_1
    cũ nhất (ten_bo_doi) đứng đầu danh sách JP_2."""
    cha = deck_cha()
    cho = (f"{cha}::{ten_goi_y}" if cha else ten_goi_y).rpartition("::")[0].casefold()
    kj1, kj2 = [], []
    for d in mw.col.decks.all_names_and_ids():
        dau, _, la = d.name.rpartition("::")
        doc = doc_ten_bo_loc(la) if dau.casefold() == cho else None
        if doc and doc[0] in LOAI_KJ and mw.col.decks.is_filtered(DeckId(d.id)):
            (kj1 if doc[0] == TEN_KJ_1 else kj2).append((d.id, d.name))
    kj1.sort()
    doi = _chuan_day(ten_bo_doi(kj1[0][1])) if kj1 else ""
    kj2.sort(key=lambda x: (_chuan_day(x[1]) != doi, x[0]))
    return [i for i, _ in kj1], [i for i, _ in kj2]


def _dung_lai(col, did, cids, mau=0):
    """Dựng lại bộ thẻ lọc `did` với đúng các thẻ `cids`, xếp theo thứ tự đó (chia lại các vị trí đang có; thẻ học dở
    theo giờ hẹn: để yên). did 0: tạo bộ mới, tuỳ chọn chép từ bộ `mau`, tên bộ đôi của nó. Trả id bộ."""
    from .so_net import co_vi_tri

    bo = col.sched.get_or_create_filtered_deck(DeckId(did))
    if not did:
        goc = col.sched.get_or_create_filtered_deck(DeckId(mau))
        bo.config.CopyFrom(goc.config)
        bo.name = ten_bo_doi(goc.name)
    tim = bo.config.search_terms
    if not tim:
        tim.add()
    del tim[1:]
    tim[0].search = "cid:" + ",".join(map(str, cids))
    tim[0].limit = max(tim[0].limit, len(cids))
    moi = not did
    did = col.sched.add_or_update_filtered_deck(bo).id
    if moi:
        chep_tab(col, mau, did)
    hang = {c: i for i, c in enumerate(cids)}
    co = [t for t in col.db.all("select id, type, queue, due from cards where did = ?", did) if co_vi_tri(t[1], t[2])]
    vi_tri = sorted(t[3] for t in co)
    cac = []
    for t, v in zip(sorted(co, key=lambda t: (hang.get(t[0], len(hang)), t[0])), vi_tri):
        if t[3] != v:
            the = col.get_card(t[0])
            the.due = v
            cac.append(the)
    if cac:
        col.update_cards(cac)
    return did


def _gop_kj(col, tim, cu1, cu2, kq):
    """Gộp thẻ của câu tìm `tim` (thẻ JP-KJ_1) vào bộ JP_1 cũ nhất cu1[0], thẻ JP-KJ_2 của các note mới vào bộ
    JP_2 cu2[0] (chưa có: tạo bộ đôi, cùng tab: chep_tab); các bộ JP_1 / JP_2 khác cùng deck chứa: thẻ còn trong đó gộp vào hai bộ
    này, bộ xoá. Thẻ đang trong bộ giữ thứ tự, thẻ mới xếp sau; thẻ mới đang ở bộ thẻ lọc khác về deck gốc trước. Một
    bước hoàn tác TEN_GOP; ghi kq để báo."""
    pos = col.add_custom_undo_entry(TEN_GOP)
    gop = set(cu1) | set(cu2)

    def dang(dids):  # thẻ đang trong các bộ: bộ cũ trước, trong bộ theo thứ tự ra
        return [c for did in dids for c in col.db.list("select id from cards where did = ? order by due, id", did)]

    dang1, dang2 = dang(cu1), dang(cu2)
    co1, co2 = set(dang1), set(dang2)
    moi1 = [c for c in col.find_cards(tim) if c not in co1]
    nids = col.db.list(f"select distinct nid from cards where id in {ids2str(moi1)}") if moi1 else []
    moi2 = [c for c in col.db.list(f"select id from cards where ord = 1 and queue >= 0 and nid in {ids2str(nids)}")
            if c not in co2] if nids else []
    ve = defaultdict(list)
    for cid, did, odid in col.db.all(f"select id, did, odid from cards where odid != 0 and id in {ids2str(moi1 + moi2)}"):
        if did not in gop:
            ve[odid].append(cid)
    for odid, ids in ve.items():
        col.set_deck(ids, DeckId(odid))  # set_deck tự gỡ thẻ khỏi bộ lọc, trả lại hạn ôn cũ
    thua = cu1[1:] + cu2[1:]
    kq["xoa"] = [col.decks.name(DeckId(d)).rsplit("::", 1)[-1] for d in thua]
    if thua:
        col.decks.remove([DeckId(d) for d in thua])  # thẻ về deck gốc, rồi vào hai bộ giữ lại
    kq["did1"] = _dung_lai(col, cu1[0], dang1 + moi1)
    kq["did2"] = _dung_lai(col, cu2[0] if cu2 else 0, dang2 + moi2, mau=cu1[0]) if dang2 or moi2 else 0
    kq.update(them1=len(moi1), them2=len(moi2), ve=sum(map(len, ve.values())))
    return col.merge_undo_entries(pos)


def _xep_doi(col, did1, did2):
    """Thẻ bộ JP_2 `did2` theo thứ tự note của bộ JP_1 `did1` (thu_tu_doi)."""
    from .so_net import ghi_vi_tri

    doi = thu_tu_doi(col.db.all("select nid, type, queue, due from cards where did = ?", did1),
                     col.db.all("select id, nid, type, queue, due from cards where did = ?", did2))
    return ghi_vi_tri(col, doi, f"Xếp bộ {TEN_KJ_2}") if doi else OpChanges()


def gop_bo_kj(tim, cu1, cu2, parent=None, tiep=None, khi_tao=None):
    """Gộp thay cho tạo bộ JP_1 mới (mo_tao_bo_loc; _gop_kj), rồi như sau khi Build: xếp số nét (kj_xep_net),
    bộ JP_2 theo thứ tự bộ JP_1, khi_tao(), tiep(True). Lỗi: báo, tiep(False)."""
    kq = {}
    cha = parent or mw

    def bao():
        ten = mw.col.decks.name(DeckId(kq["did1"])).rsplit("::", 1)[-1]
        chu = f"Gộp vào bộ có sẵn <b>{html.escape(ten)}</b>: +{kq['them1']} thẻ {KJ_1}"
        if kq["did2"]:
            ten2 = mw.col.decks.name(DeckId(kq["did2"])).rsplit("::", 1)[-1]
            chu += f", <b>{html.escape(ten2)}</b>: +{kq['them2']} thẻ {KJ_2}"
        chu += "."
        if kq["xoa"]:
            chu += "<br>Gộp và xoá bộ thừa: " + ", ".join(html.escape(t) for t in kq["xoa"]) + "."
        if kq["ve"]:
            chu += f"<br>Đã đưa {kq['ve']} thẻ từ bộ thẻ lọc khác về deck gốc."
        tooltip(chu + "<br>Hoàn tác: Edit > Undo.", period=8000, parent=chung.song(cha))

    def het(*_):
        bao()
        if khi_tao:
            khi_tao()
        if tiep:
            tiep(True)

    def sau_xep():
        if kq["did2"]:
            CollectionOp(cha, lambda col: _xep_doi(col, kq["did1"], kq["did2"])).success(het).failure(
                lambda _e: het()).run_in_background()
        else:
            het()

    def xong(_):
        xoe_cha([kq["did1"], kq["did2"]])
        c = chung.cau_hinh("tuong_ung")
        if c.get("kj_xep_net", True):
            from .so_net import xep_bo

            xep_bo(kq["did1"], c, xong=sau_xep, bao="khong")
        else:
            sau_xep()

    def loi(e):
        tooltip(f"{TEN_GOP}: lỗi {html.escape(str(e))}", period=7000, parent=chung.song(cha))
        if tiep:
            tiep(False)

    CollectionOp(cha, lambda col: _gop_kj(col, tim, cu1, cu2, kq)).success(xong).failure(loi).run_in_background()


def tao_bo_doi(did1, xong=None, parent=None, kieu=DOI_KJ):
    """Bộ đôi JP_2 của bộ `did1` vừa Build: DOI_KJ: của bộ JP_1, thẻ JP-KJ_2 (ord 1); DOI_VN / DOI_GM: của bộ trong
    deck cặp CAP (bộ đôi JP_2 / GM_2 / EX_2), thẻ JP-VN_2 / JP-GM_2 (_the_doi). Thẻ đôi của đúng các note có thẻ
    gốc trong bộ đó (thẻ đang ở bộ thẻ lọc khác về deck gốc trước; suspend / bury thì không vào), tuỳ chọn chép từ bộ
    đó, cùng thứ tự (thu_tu_doi), tên ten_bo_doi. Một bước hoàn tác. Bộ JP không có thẻ JP_VN (vd chỉ có thẻ VN_JP):
    không tạo, không báo. xong(): gọi sau cùng, kể cả khi không tạo được hay lỗi."""
    kq = {}
    cha = parent or mw
    goc, phu = THE_DOI[kieu]
    ten_doi = _ten_doi(mw.col.decks.name_if_exists(DeckId(did1)) or "", kieu)

    def bao(_):
        if not kq.get("phu"):
            chu = "" if kieu != DOI_KJ else (
                f"Chưa tạo bộ {ten_doi}: note kanji chưa có loại thẻ {phu} (nạp mẫu thẻ JP-KJ trước).")
        elif not kq.get("ten"):
            chu = f"Chưa tạo bộ {ten_doi}: mọi thẻ {phu} của các note này đang suspend / bury."
        else:
            la = kq["ten"].rsplit("::", 1)[-1]
            chu = (f"Đã tạo bộ <b>{html.escape(la)}</b>: {kq['so_2']} thẻ, cùng note, cùng thứ tự với "
                   f"{kq['so_1']} thẻ {goc}.")
            if kq["so_2"] < kq["phu"]:
                chu += f"<br>{kq['phu'] - kq['so_2']} thẻ {phu} đang suspend / bury: không vào bộ."
            if kq["ve"]:
                chu += f"<br>Đã đưa {kq['ve']} thẻ {phu} từ bộ thẻ lọc khác về deck gốc."
            chu += "<br>Hoàn tác: Edit > Undo."
        if chu:
            tooltip(chu, period=7000, parent=chung.song(cha))
        if xong:
            xong()

    def loi(e):
        tooltip(f"Tạo bộ {ten_doi}: lỗi {html.escape(str(e))}", period=7000, parent=chung.song(cha))
        if xong:
            xong()

    CollectionOp(cha, lambda col: _tao_doi(col, did1, kq, kieu)).success(bao).failure(loi).run_in_background()
