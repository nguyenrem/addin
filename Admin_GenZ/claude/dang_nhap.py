"""Đăng nhập Claude ngay trong Anki.

Hộp thoại chạy `ant auth login` (CLI chính thức của Anthropic, file bin/ant.exe) ở tiến trình
con. CLI tự mở trình duyệt; người dùng đăng nhập Claude Console rồi bấm Authorize; phiên đăng
nhập được lưu ở %APPDATA%\\Anthropic và SDK trong add-on tự dùng, không có key nào phải sao chép.
Nếu trình duyệt không mở được hoặc không quay về được máy này, trang đăng nhập hiện một mã:
dán mã vào ô trong hộp thoại, add-on chuyển thẳng vào stdin của CLI.
"""

import functools
import html
import os
import re
import subprocess
import threading
from urllib.parse import parse_qs, urlsplit

from aqt import mw
from aqt.qt import (
    QDesktopServices,
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QTimer,
    QUrl,
    QVBoxLayout,
    qconnect,
)
from aqt.utils import showWarning

from .hop_thoai import du_ba_nut

_THU_MUC = os.path.dirname(os.path.abspath(__file__))
ANT = os.path.join(_THU_MUC, "bin", "ant.exe" if os.name == "nt" else "ant")
_KHONG_CUA_SO = getattr(subprocess, "CREATE_NO_WINDOW", 0)  # không bật cửa sổ đen trên Windows
_RE_ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
_RE_URL = re.compile(r"https://\S+")
_CHO_MA_GIAY = 10  # gửi mã xong mà CLI chưa xong sau chừng này giây thì coi như mã không được nhận
_MAU_LOI = "#e53935"


def lenh_ant():
    """Lệnh gọi CLI `ant` (để dạng danh sách cho test thay được)."""
    return [ANT]


def co_ant():
    return os.path.isfile(ANT)


def _moi_truong():
    env = dict(os.environ)
    env["NO_COLOR"] = "1"
    return env


def _chu(b):
    """Byte output của CLI -> chữ: bỏ mã màu, xử lý \\r (CLI dùng để xoá dòng "Code: ")."""
    text = _RE_ANSI.sub("", b.decode("utf-8", "replace"))
    return "\n".join(d.rstrip("\r").split("\r")[-1] for d in text.split("\n"))


def _chay_lenh(*tham_so, timeout=60):
    p = subprocess.run(
        [*lenh_ant(), *tham_so],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        timeout=timeout,
        creationflags=_KHONG_CUA_SO,
        env=_moi_truong(),
    )
    return p.returncode, _chu(p.stdout)


def tom_tat_tai_khoan(dong):
    """'✓ Logged in to Org as a@b.com (profile "default").' -> 'a@b.com (Org)'.

    None nếu dòng không nói về đăng nhập; "" nếu có nhưng không rõ tài khoản."""
    m = re.search(r"Logged in (.*)$", dong)
    if not m:
        return None
    ai = re.sub(r'\s*\(profile "[^"]*"\)\.?\s*$', "", m.group(1)).strip().rstrip(".")
    if ai.startswith('as profile "'):
        return ""
    org = email = ""
    if ai.startswith("to "):
        ai = ai[3:]
        org, _, email = ai.rpartition(" as ") if " as " in ai else (ai, "", "")
    elif ai.startswith("as "):
        email = ai[3:]
    return f"{email} ({org})" if email and org else (email or org)


def ten_tai_khoan():
    """Tài khoản đang đăng nhập theo `ant auth status` (không gọi mạng); "" nếu không rõ."""
    if not co_ant():
        return ""
    try:
        _, out = _chay_lenh("auth", "status", timeout=20)
    except (OSError, subprocess.SubprocessError):
        return ""
    for dong in out.splitlines():
        ai = tom_tat_tai_khoan(dong)
        if ai:
            return ai
    return ""


def dang_xuat():
    """`ant auth logout`: thu hồi và xoá phiên đăng nhập. Trả (thành công, thông báo)."""
    ma, out = _chay_lenh("auth", "logout", timeout=60)
    dong = [d.strip() for d in out.splitlines() if d.strip()]
    return ma == 0, (dong[-1] if dong else "")


def dang_nhap(parent, ly_do=""):
    """Mở hộp thoại đăng nhập (chờ tới khi đóng). Trả (đã đăng nhập, tài khoản)."""
    if not co_ant():
        showWarning(
            f"Không thấy {ANT}.\n\nCài lại add-on, hoặc dùng API key "
            "(tạo ở https://platform.claude.com/settings/keys).",
            parent=parent,
        )
        return False, ""
    hop = HopThoaiDangNhap(parent, ly_do)
    xong = hop.exec() == QDialog.DialogCode.Accepted
    ai = hop.ai
    hop.deleteLater()
    return xong, ai


class _TrangThai:
    def __init__(self):
        self.da_dong = False


def _doc(proc, tt, co_dong, xong):
    """Luồng phụ: đọc output của CLI từng dòng, gửi về luồng chính."""
    for b in iter(proc.stdout.readline, b""):
        if not tt.da_dong:
            mw.taskman.run_on_main(functools.partial(co_dong, proc, _chu(b)))
    ma = proc.wait()
    mw.taskman.run_on_main(functools.partial(xong, proc, ma))


def _giai_thich(nhat_ky):
    cuoi = "\n".join(d for d in nhat_ky[-3:] if d.strip())
    thuong = cuoi.lower()
    if "timed out" in thuong:
        return "Hết 5 phút chờ mà chưa bấm Authorize. Bấm Thử lại."
    if "access_denied" in thuong or "authorization failed" in thuong:
        return "Đăng nhập bị từ chối hoặc đã huỷ trong trình duyệt."
    return "Đăng nhập không thành công:\n" + (cuoi or "(CLI không in gì)")


class HopThoaiDangNhap(QDialog):
    def __init__(self, parent, ly_do=""):
        super().__init__(parent)
        du_ba_nut(self)
        self.tt = _TrangThai()
        self.proc = None
        self.url = ""
        self.ai = ""  # tài khoản vừa đăng nhập, vd 'a@b.com (Org)'
        self.nhat_ky = []
        self.loi_trinh_duyet = False
        self.setWindowTitle("Đăng nhập Claude")
        self.setMinimumWidth(560)

        tieu_de = QLabel(f"<b>{html.escape(ly_do or 'Đăng nhập Claude')}</b>")
        huong_dan = QLabel(
            "Trình duyệt sẽ mở trang đăng nhập <b>Claude Console</b>:<br>"
            "1. Đăng nhập (chưa có tài khoản thì tạo ngay ở đó).<br>"
            "2. Chọn tổ chức nếu được hỏi, rồi bấm <b>Authorize</b>.<br>"
            "Xong là cửa sổ này tự đóng."
        )
        ghi_chu = QLabel(
            "<small>Claude Console (platform.claude.com) tính phí API riêng,"
            " không dùng gói claude.ai.</small>"
        )
        self.ban = QProgressBar()
        self.ban.setRange(0, 0)
        self.ban.setTextVisible(False)
        self.trang_thai = QLabel()
        self.trang_thai.setWordWrap(True)
        self.lien_ket = QLabel()
        self.lien_ket.setWordWrap(True)
        qconnect(self.lien_ket.linkActivated, self._mo_trang)
        self.o_ma = QLineEdit()
        self.o_ma.setPlaceholderText("Mã trang đăng nhập hiện ra (chỉ khi trình duyệt không tự xong)")
        self.nut_gui_ma = QPushButton("Gửi mã")
        self.nut_chi_tiet = QPushButton("Chi tiết")
        self.nut_chi_tiet.setCheckable(True)
        self.chi_tiet = QPlainTextEdit()
        self.chi_tiet.setReadOnly(True)
        self.chi_tiet.setVisible(False)
        self.chi_tiet.setMaximumHeight(160)
        self.nut_thu_lai = QPushButton("Thử lại")
        self.nut_huy = QPushButton("Huỷ")
        for nut, ham in (
            (self.nut_gui_ma, self._gui_ma),
            (self.nut_thu_lai, self._bat_dau),
            (self.nut_huy, self.reject),
        ):
            nut.setAutoDefault(False)
            qconnect(nut.clicked, ham)
        qconnect(self.o_ma.returnPressed, self._gui_ma)
        qconnect(self.nut_chi_tiet.toggled, self.chi_tiet.setVisible)

        hang_ma = QHBoxLayout()
        hang_ma.addWidget(self.o_ma, 1)
        hang_ma.addWidget(self.nut_gui_ma)
        hang_nut = QHBoxLayout()
        hang_nut.addWidget(self.nut_chi_tiet)
        hang_nut.addStretch()
        hang_nut.addWidget(self.nut_thu_lai)
        hang_nut.addWidget(self.nut_huy)
        bo_cuc = QVBoxLayout(self)
        for w in (tieu_de, huong_dan, ghi_chu, self.ban, self.trang_thai, self.lien_ket):
            bo_cuc.addWidget(w)
        bo_cuc.addLayout(hang_ma)
        bo_cuc.addWidget(self.chi_tiet)
        bo_cuc.addLayout(hang_nut)
        self._bat_dau()

    # ---------- tiến trình ----------

    def _bat_dau(self):
        self._dung_tien_trinh()
        self.url, self.ai, self.nhat_ky, self.loi_trinh_duyet = "", "", [], False
        self.chi_tiet.clear()
        self.ban.setVisible(True)
        self.lien_ket.setVisible(False)
        self.o_ma.clear()
        self.o_ma.setEnabled(True)
        self.nut_gui_ma.setEnabled(True)
        self.nut_thu_lai.setVisible(False)
        self.nut_huy.setText("Huỷ")
        self._dat_trang_thai("Đang mở trình duyệt…")
        try:
            proc = subprocess.Popen(
                [*lenh_ant(), "auth", "login"],
                stdin=subprocess.PIPE,  # để mở: dùng khi phải dán mã
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                creationflags=_KHONG_CUA_SO,
                env=_moi_truong(),
            )
        except OSError as e:
            self._that_bai(f"Không chạy được {ANT}: {e}")
            return
        self.proc = proc
        threading.Thread(
            target=_doc, args=(proc, self.tt, self._co_dong, self._xong), daemon=True
        ).start()

    def _dung_tien_trinh(self):
        proc, self.proc = self.proc, None
        if proc is None:
            return
        if proc.poll() is None:
            proc.kill()
        try:
            proc.stdin.close()
        except OSError:
            pass

    def _co_dong(self, proc, chu):
        if self.tt.da_dong or proc is not self.proc:
            return
        for dong in chu.splitlines():
            dong = dong.rstrip()
            if not dong:
                continue
            self.nhat_ky.append(dong)
            self.chi_tiet.appendPlainText(dong)
            if "couldn't launch browser" in dong:
                self.loi_trinh_duyet = True
                self._dat_trang_thai(
                    "Không tự mở được trình duyệt: bấm «Mở trang đăng nhập» bên dưới.", loi=True
                )
            m = _RE_URL.search(dong)
            if m and "/oauth/authorize" in m.group(0) and not self.url:
                self.url = m.group(0)
                self.lien_ket.setText(
                    "Trình duyệt không mở, hoặc bấm Authorize xong mà cửa sổ này không đóng? "
                    f"<a href=\"{html.escape(self.url, quote=True)}\">Mở trang đăng nhập</a>"
                    " rồi dán mã trang đó hiện ra vào ô dưới."
                )
                self.lien_ket.setVisible(True)
                if self.loi_trinh_duyet:
                    self._mo_trang(self.url)
                else:
                    self._dat_trang_thai("Đang chờ bấm Authorize trong trình duyệt…")
            ai = tom_tat_tai_khoan(dong)
            if ai:
                self.ai = ai

    def _xong(self, proc, ma):
        if self.tt.da_dong or proc is not self.proc:
            return
        self.proc = None
        if ma == 0:
            self.accept()
        else:
            self._that_bai(_giai_thich(self.nhat_ky))

    def _that_bai(self, thong_bao):
        self.ban.setVisible(False)
        self.o_ma.setEnabled(False)
        self.nut_gui_ma.setEnabled(False)
        self.nut_thu_lai.setVisible(True)
        self.nut_huy.setText("Đóng")
        self._dat_trang_thai(thong_bao, loi=True)

    def _dat_trang_thai(self, chu, loi=False):
        chu = html.escape(chu).replace("\n", "<br>")
        self.trang_thai.setText(f"<span style='color:{_MAU_LOI}'>{chu}</span>" if loi else chu)

    # ---------- dán mã ----------

    def _mo_trang(self, url):
        QDesktopServices.openUrl(QUrl(url))

    def _gui_ma(self):
        ma = self.o_ma.text().strip()
        if not ma or self.proc is None:
            return
        _, co_state, state = ma.partition("#")
        mong = parse_qs(urlsplit(self.url).query).get("state", [""])[0] if self.url else ""
        if co_state and mong and state != mong:
            self._dat_trang_thai(
                "Mã này của một lần đăng nhập khác. Dùng mã từ link «Mở trang đăng nhập» ở trên.",
                loi=True,
            )
            return
        try:
            self.proc.stdin.write((ma + "\n").encode("utf-8"))
            self.proc.stdin.flush()
        except OSError:
            return
        self.o_ma.setEnabled(False)
        self.nut_gui_ma.setEnabled(False)
        self._dat_trang_thai("Đang kiểm tra mã…")
        QTimer.singleShot(_CHO_MA_GIAY * 1000, functools.partial(self._ma_khong_nhan, self.proc))

    def _ma_khong_nhan(self, proc):
        if self.tt.da_dong or proc is not self.proc:
            return
        self.nut_thu_lai.setVisible(True)
        self._dat_trang_thai(
            "Mã chưa được nhận (sai mã?). Vẫn có thể bấm Authorize trong trình duyệt,"
            " hoặc bấm Thử lại để bắt đầu lại.",
            loi=True,
        )

    # ---------- đóng ----------

    def done(self, r):
        self.tt.da_dong = True
        self._dung_tien_trinh()
        super().done(r)
