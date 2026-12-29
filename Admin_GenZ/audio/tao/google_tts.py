"""Google Cloud Text-to-Speech qua REST: khoá service account, làm sạch chữ, SSML, gọi API.

Quy tắc giống tính năng "Tạo Audio" của TextToImageWebAPI (GoogleSpeechService.cs): bỏ HTML và kí hiệu trình bày,
đoạn tiếng Nhật / không phải tiếng Nhật bọc <lang>, nghỉ 200ms đầu, prosody rate, khoảng lặng cuối, MP3 22050 Hz,
thử lại 3 lần (chờ 2s rồi 4s). SSML viết liền một dòng: Google tính tiền theo mọi kí tự gửi đi, kể cả khoảng trắng.

Anki không kèm thư viện mã hoá nên chữ ký RS256 của JWT (đổi khoá lấy access token) tính bằng Python thuần.
File này không dùng aqt: chạy được ngoài Anki (test).
"""

import base64
import hashlib
import html
import json
import os
import re
import threading
import time

import requests

URL_TONG_HOP = "https://texttospeech.googleapis.com/v1/text:synthesize"
URL_GIONG = "https://texttospeech.googleapis.com/v1/voices"
URL_TOKEN = "https://oauth2.googleapis.com/token"
PHAM_VI = "https://www.googleapis.com/auth/cloud-platform"
MA_NGON_NGU = {"english": "en-US", "japanese": "ja-JP", "vietnamese": "vi-VN", "chinese": "cmn-CN"}
TEN_NGON_NGU = {"english": "Tiếng Anh", "japanese": "Tiếng Nhật", "vietnamese": "Tiếng Việt", "chinese": "Tiếng Trung"}
GIONG_MAC_DINH = {
    "english": "en-US-Standard-C",
    "japanese": "ja-JP-Standard-A",
    "vietnamese": "vi-VN-Standard-A",
    "chinese": "cmn-CN-Standard-A",
}
GIOI_HAN_BYTE = 5000  # Google từ chối input dài hơn 5000 byte
SO_LAN_THU = 3
CHO_THU_LAI = 2.0  # giây chờ trước lần thử lại đầu, sau đó gấp đôi

# ---------- làm sạch chữ, SSML ----------

_RE_SOUND = re.compile(r"\[sound:[^\]]*\]")
_RE_BR = re.compile(r"<br\s*/?>", re.IGNORECASE)
_RE_KHOI = re.compile(r"</?(?:div|p|li|tr|td|h[1-6])\b[^>]*>", re.IGNORECASE)  # thẻ khối: chữ hai bên không dính
_RE_THE = re.compile(r"<[^>]+>")
_RE_FURI = re.compile(r"([\u3005\u3040-\u30ff\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff])\[[^\[\]]*\]")  # 漢字[かな]
_RE_FURI_DOC = re.compile(r" ?([^ >]+?)\[(.+?)\]")  # như bộ lọc kana: của Anki: " 漢字[かな]" -> "かな"
_RE_KY_HIEU = re.compile(
    "[\u301c\uff5e\u3014\u3015\u3010\u3011\u300e\u300f\u300c\u300d\u300a\u300b\u3008\u3009\u30fb\u2026]"
)  # 〜～〔〕【】『』「」《》〈〉・…
_RE_VI_DU = re.compile("\u4f8b[\uff1a:\uff09)]\\s*")  # 例： 例) ở đầu cụm
_RE_NHIEU_TRANG = re.compile(r"\s{2,}")
_NHAT = "\u3040-\u30ff\u4e00-\u9fff"
_RE_CO_NHAT = re.compile(f"[{_NHAT}]")
_RE_CO_LATIN = re.compile("[a-zA-Z\u00c0-\u024f]")
_DAU_NHAT = "\u3000-\u303f\uff01-\uffef"
_RE_DOAN_NHAT = re.compile(f"[{_NHAT}{_DAU_NHAT}]+(?:[\\s{_NHAT}{_DAU_NHAT}]*[{_NHAT}])*")


def lam_sach(noi_dung, kana=False):
    """Chữ để đọc từ nội dung trường (HTML của Anki). Furigana 漢字[かな]: giữ chữ Hán (mặc định) hay, kana=True,
    đọc theo phần trong ngoặc (trường viết kiểu Expression, vd thẻ chia thể 行[い]って: Google không đoán sai cách
    đọc chữ Hán như おこなって)."""
    chu = _RE_SOUND.sub(" ", noi_dung)
    chu = _RE_BR.sub(" ", chu)
    chu = _RE_KHOI.sub(" ", chu)
    chu = _RE_THE.sub("", chu)
    chu = html.unescape(chu).replace("\u00a0", " ")
    chu = _RE_FURI_DOC.sub(r"\2", chu) if kana else _RE_FURI.sub(r"\1", chu)
    chu = _RE_KY_HIEU.sub("", chu)
    chu = _RE_VI_DU.sub("", chu)
    return _RE_NHIEU_TRANG.sub(" ", chu).strip()


def _thoat(chu):
    """Như System.Security.SecurityElement.Escape."""
    return (chu.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;").replace("'", "&apos;"))


def ma_ngon_ngu_giong(giong):
    """ja-JP-Standard-A -> ja-JP; cmn-CN-Wavenet-B -> cmn-CN."""
    phan = (giong or "").split("-")
    return f"{phan[0]}-{phan[1]}" if len(phan) >= 2 else "en-US"


def _tron_ngon_ngu(chu, giong_nhat):
    """Chữ lẫn tiếng Nhật và chữ Latin: giọng Nhật đọc phần còn lại bằng vi-VN, giọng khác đọc phần Nhật bằng ja-JP."""
    ra, cuoi = [], 0
    for m in _RE_DOAN_NHAT.finditer(chu):
        if m.start() > cuoi:
            khac = chu[cuoi:m.start()].strip()
            if khac:
                ra.append(f"<lang xml:lang='vi-VN'>{_thoat(khac)}</lang> " if giong_nhat else _thoat(khac) + " ")
        nhat = m.group().strip()
        if nhat:
            ra.append(_thoat(nhat) + " " if giong_nhat else f"<lang xml:lang='ja-JP'>{_thoat(nhat)}</lang> ")
        cuoi = m.end()
    con = chu[cuoi:].strip()
    if con:
        ra.append(f"<lang xml:lang='vi-VN'>{_thoat(con)}</lang>" if giong_nhat else _thoat(con))
    return "".join(ra)


def tao_ssml(noi_dung, giong, khoang_lang=1.0, toc_do=1.0, kana=False):
    """SSML gửi Google; "" khi không còn chữ để đọc. kana: xem lam_sach."""
    chu = lam_sach(noi_dung, kana)
    if not chu:
        return ""
    if _RE_CO_NHAT.search(chu) and _RE_CO_LATIN.search(chu):
        trong = _tron_ngon_ngu(chu, ma_ngon_ngu_giong(giong).lower().startswith("ja"))
    else:
        trong = _thoat(chu)
    nhip = f"{toc_do:.2f}".rstrip("0").rstrip(".")
    lang = int(khoang_lang * 1000)
    return f"<speak><break time='200ms'/><prosody rate='{nhip}'>{trong}</prosody><break time='{lang}ms'/></speak>"


def hang_giong(giong):
    """Hạng giá suy từ tên giọng (như TtsUsageService.TierOf): ja-JP-Wavenet-B -> wavenet."""
    v = (giong or "").lower()
    if "studio" in v:
        return "studio"
    if "chirp" in v:
        return "chirp"
    if "neural2" in v or "polyglot" in v:
        return "neural2"
    if "wavenet" in v or "journey" in v:
        return "wavenet"
    return "standard"


MIEN_PHI_THANG = {"standard": 4_000_000, "wavenet": 1_000_000, "neural2": 1_000_000, "chirp": 1_000_000,
                  "studio": 100_000}

# ---------- khoá service account ----------


class LoiTTS(Exception):
    def __init__(self, thong_bao, tam_thoi=False, dung_het=False):
        super().__init__(thong_bao)
        self.tam_thoi = tam_thoi  # lỗi mạng / quá tải: thử lại được
        self.dung_het = dung_het  # khoá / quyền sai: file nào cũng sẽ lỗi, nên dừng cả lượt


class DaDung(LoiTTS):
    def __init__(self):
        super().__init__("Đã dừng.")


def cai_dat_web():
    """settings.json của TextToImageWebAPI (%APPDATA%\\TextToImageWebAPI\\settings.json); không đọc được thì {}."""
    p = os.path.join(os.environ.get("APPDATA", ""), "TextToImageWebAPI", "settings.json")
    try:
        with open(p, encoding="utf-8-sig") as f:
            s = json.load(f)
    except (OSError, ValueError):
        return {}
    return s if isinstance(s, dict) else {}


def tim_file_khoa(duong_dan=""):
    """(đường dẫn, mô tả nguồn) của file khoá: đường dẫn trong config, không có thì hồ sơ Google đang chọn của
    TextToImageWebAPI (settings.json, xem cai_dat_web). Không thấy: ("", "")."""
    if duong_dan:
        return duong_dan, "config"
    s = cai_dat_web()
    ds = [c for c in s.get("googleCredentials") or [] if isinstance(c, dict) and c.get("path")]
    dang_chon = str(s.get("activeGoogleCredential") or "").lower()
    ds.sort(key=lambda c: str(c.get("name") or "").lower() != dang_chon)
    for c in ds:
        if os.path.isfile(c["path"]):
            return c["path"], f"TextToImageWebAPI: {c.get('name') or '?'}"
    return "", ""


def _doc_der(b, i):
    """(tag, nội dung, vị trí kế tiếp) của phần tử DER bắt đầu tại i."""
    tag, n = b[i], b[i + 1]
    i += 2
    if n & 0x80:
        so_byte = n & 0x7F
        n = int.from_bytes(b[i:i + so_byte], "big")
        i += so_byte
    return tag, b[i:i + n], i + n


def _cac_phan(b):
    ra, i = [], 0
    while i < len(b):
        tag, nd, i = _doc_der(b, i)
        ra.append((tag, nd))
    return ra


def doc_khoa_rsa(pem):
    """(n, e, d, p, q, dp, dq, qinv) từ private key PEM (PKCS#8 hoặc PKCS#1)."""
    try:
        than = "".join(d.strip() for d in pem.strip().splitlines() if d.strip() and not d.startswith("-----"))
        _, nd, _ = _doc_der(base64.b64decode(than), 0)
        phan = _cac_phan(nd)
        if len(phan) >= 3 and phan[0][0] == 0x02 and phan[1][0] == 0x30 and phan[2][0] == 0x04:
            _, nd, _ = _doc_der(phan[2][1], 0)  # PKCS#8: RSAPrivateKey nằm trong OCTET STRING
            phan = _cac_phan(nd)
        so = [int.from_bytes(x, "big") for t, x in phan if t == 0x02]
        _, n, e, d, p, q, dp, dq, qinv = so[:9]
    except (ValueError, IndexError, TypeError):
        raise LoiTTS("Không đọc được private_key trong file khoá.") from None
    return n, e, d, p, q, dp, dq, qinv


_DIGEST_SHA256 = bytes.fromhex("3031300d060960864801650304020105000420")


def ky_rs256(khoa, du_lieu):
    """Chữ ký RSASSA-PKCS1-v1_5 SHA-256 (JWT RS256)."""
    n, e, d, p, q, dp, dq, qinv = khoa
    k = (n.bit_length() + 7) // 8
    t = _DIGEST_SHA256 + hashlib.sha256(du_lieu).digest()
    m = int.from_bytes(b"\x00\x01" + b"\xff" * (k - len(t) - 3) + b"\x00" + t, "big")
    s1, s2 = pow(m, dp, p), pow(m, dq, q)
    s = s2 + q * ((qinv * (s1 - s2)) % p)
    if pow(s, e, n) != m:  # phòng sai số CRT: tính thẳng
        s = pow(m, d, n)
    return s.to_bytes(k, "big")


def _b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode("ascii")


def _ly_do(r):
    """Câu lỗi Google trả về (JSON error.message), không có thì mã HTTP."""
    try:
        j = r.json()
        loi = j.get("error")
        if isinstance(loi, dict):
            return str(loi.get("message") or loi.get("status") or r.status_code)
        return str(j.get("error_description") or loi or r.status_code)
    except ValueError:
        return (r.text or "").strip()[:200] or str(r.status_code)


class KhoaGoogle:
    """File khoá service account (JSON) và access token (giữ đến gần hết hạn)."""

    def __init__(self, duong_dan):
        try:
            with open(duong_dan, encoding="utf-8-sig") as f:
                d = json.load(f)
        except OSError as e:
            raise LoiTTS(f"Không mở được file khoá: {e.strerror or e}") from None
        except ValueError:
            raise LoiTTS("File khoá không phải JSON.") from None
        if not isinstance(d, dict) or d.get("type") != "service_account" or not d.get("private_key") \
                or not d.get("client_email"):
            raise LoiTTS("File khoá không phải khoá service account của Google Cloud.")
        self.duong_dan = duong_dan
        self.du_an = str(d.get("project_id") or "")
        self._email = d["client_email"]
        self._uri = d.get("token_uri") or URL_TOKEN
        self._kid = d.get("private_key_id")
        self._rsa = doc_khoa_rsa(d["private_key"])
        self._token, self._het_han = None, 0.0
        self._khoa = threading.Lock()

    def jwt(self, bay_gio=None):
        bay_gio = int(bay_gio or time.time())
        dau = {"alg": "RS256", "typ": "JWT"}
        if self._kid:
            dau["kid"] = self._kid
        than = {"iss": self._email, "scope": PHAM_VI, "aud": self._uri, "iat": bay_gio, "exp": bay_gio + 3600}
        phan = _b64u(json.dumps(dau, separators=(",", ":")).encode()) + "." + \
            _b64u(json.dumps(than, separators=(",", ":")).encode())
        return phan + "." + _b64u(ky_rs256(self._rsa, phan.encode("ascii")))

    def token(self, phien, lam_moi=False):
        with self._khoa:
            if not lam_moi and self._token and time.time() < self._het_han - 300:
                return self._token
            try:
                r = phien.post(self._uri, timeout=30, data={
                    "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": self.jwt()})
            except requests.RequestException as e:
                raise LoiTTS(f"Lỗi mạng khi lấy token: {e}", tam_thoi=True) from None
            if r.status_code != 200:
                raise LoiTTS(f"Google từ chối khoá ({r.status_code}): {_ly_do(r)}", tam_thoi=r.status_code >= 500,
                             dung_het=r.status_code < 500)
            j = r.json()
            self._token = j["access_token"]
            self._het_han = time.time() + int(j.get("expires_in") or 3600)
            return self._token


# ---------- gọi API ----------


class _GioiHanTocDo:
    """Giãn các lượt gọi cho dưới hạn mức số request mỗi phút của Google."""

    def __init__(self, moi_phut):
        self._cach = 60.0 / moi_phut if moi_phut and moi_phut > 0 else 0.0
        self._ke_tiep = 0.0
        self._khoa = threading.Lock()

    def cho(self, dung=None):
        if not self._cach:
            return
        with self._khoa:
            luc = max(time.monotonic(), self._ke_tiep)
            self._ke_tiep = luc + self._cach
        tre = luc - time.monotonic()
        if tre > 0:
            if dung is not None:
                dung.wait(tre)
            else:
                time.sleep(tre)


class GoogleTTS:
    """Gọi Text-to-Speech; dùng được từ nhiều luồng cùng lúc (mỗi luồng một requests.Session)."""

    def __init__(self, khoa, moi_phut=900):
        self.khoa = khoa
        self._rieng = threading.local()
        self._nhip = _GioiHanTocDo(moi_phut)

    def _phien(self):
        p = getattr(self._rieng, "phien", None)
        if p is None:
            p = self._rieng.phien = requests.Session()
        return p

    def _goi(self, lam, dung=None):
        """lam(phien, token) -> requests.Response. Thử lại lỗi tạm thời (mạng, 429, 5xx); 401 thì lấy token mới."""
        cho, lam_moi = CHO_THU_LAI, False
        for lan in range(SO_LAN_THU):
            if dung is not None and dung.is_set():
                raise DaDung()
            phien = self._phien()
            try:
                token = self.khoa.token(phien, lam_moi)
                self._nhip.cho(dung)
                r = lam(phien, token)
                if r.status_code == 200:
                    return r
                lam_moi = r.status_code == 401
                loi = LoiTTS(f"Google trả lỗi {r.status_code}: {_ly_do(r)}",
                             tam_thoi=r.status_code in (401, 408, 429) or r.status_code >= 500,
                             dung_het=r.status_code in (401, 403))
            except requests.RequestException as e:
                loi = LoiTTS(f"Lỗi mạng: {e}", tam_thoi=True)
            except LoiTTS as e:
                loi = e
            if not loi.tam_thoi or lan == SO_LAN_THU - 1:
                raise loi
            if dung is not None:
                if dung.wait(cho):
                    raise DaDung()
            else:
                time.sleep(cho)
            cho *= 2
        raise LoiTTS("Không gọi được Google.")  # không tới đây

    def tong_hop(self, ssml, giong, dung=None):
        """MP3 (bytes) của SSML với giọng đã chọn."""
        if len(ssml.encode("utf-8")) > GIOI_HAN_BYTE:
            raise LoiTTS(f"Chữ quá dài (SSML {len(ssml.encode('utf-8'))} byte > {GIOI_HAN_BYTE}).")
        than = {
            "input": {"ssml": ssml},
            "voice": {"languageCode": ma_ngon_ngu_giong(giong), "name": giong},
            "audioConfig": {"audioEncoding": "MP3", "sampleRateHertz": 22050},
        }
        r = self._goi(lambda phien, token: phien.post(
            URL_TONG_HOP, json=than, timeout=60, headers={"Authorization": "Bearer " + token}), dung)
        try:
            du_lieu = base64.b64decode(r.json()["audioContent"])
        except (ValueError, KeyError, TypeError):
            raise LoiTTS("Google trả về dữ liệu không đọc được.") from None
        if not du_lieu:
            raise LoiTTS("Google trả về audio rỗng.")
        return du_lieu

    def danh_sach_giong(self, ma):
        """[(tên giọng, "Nữ"/"Nam"/"?")] của mã ngôn ngữ (vd ja-JP), xếp theo tên."""
        r = self._goi(lambda phien, token: phien.get(
            URL_GIONG, params={"languageCode": ma}, timeout=30, headers={"Authorization": "Bearer " + token}))
        gioi = {"FEMALE": "Nữ", "MALE": "Nam"}
        ra = []
        for v in r.json().get("voices") or []:
            ten = v.get("name") or ""
            if ten.lower().startswith(ma.lower() + "-"):
                ra.append((ten, gioi.get(v.get("ssmlGender"), "?")))
        return sorted(set(ra))
