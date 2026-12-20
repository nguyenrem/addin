"""Gọi Claude (SDK `anthropic`, cài sẵn trong thư mục vendor) để điền trường cho một thẻ.

Không dùng giao diện; hàm `dien_mot_the` chạy được trong luồng phụ.
"""

import json
import os
import re
import sys
import time

_VENDOR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor")
if _VENDOR not in sys.path:
    sys.path.append(_VENDOR)  # để cuối: thư viện có sẵn của Anki vẫn được ưu tiên

import anthropic  # noqa: E402

MAX_TOKENS = 128000  # mức trần của model: không cắt phần suy nghĩ
BETA_FALLBACK = "server-side-fallback-2026-07-01"
# Model có fallback phía server khi bị bộ lọc an toàn từ chối (Haiku 5.5 không có).
MODEL_CO_FALLBACK = {
    "claude-fable-5-2",
    "claude-fable-5-1",
    "claude-opus-5-5",
    "claude-opus-5",
    "claude-sonnet-5-5",
}

# Model mặc định ẩn chữ suy nghĩ: xin bản tóm tắt để hiện cho người dùng xem.
MODEL_TOM_TAT_SUY_NGHI = MODEL_CO_FALLBACK

_RE_MEDIA = re.compile(r"\[sound:[^\]]*\]|<img[^>]*>", re.IGNORECASE)


class LoiClaude(Exception):
    """Lỗi đã có lời giải thích tiếng Việt.

    `dung_het`: lỗi sẽ lặp lại với mọi thẻ, nên dừng cả lượt chạy.
    `can_key`: lỗi do thiếu / sai thông tin đăng nhập API.
    """

    def __init__(self, thong_bao, dung_het=False, can_key=False, usage=None):
        super().__init__(thong_bao)
        self.dung_het = dung_het
        self.can_key = can_key
        self.usage = usage  # token đã tốn (nếu API đã trả lời một phần)


def tao_client(api_key="", **them):
    """Client dùng chung cho cả lượt chạy. Không có `api_key` thì SDK tự tìm
    ANTHROPIC_API_KEY hoặc phiên đăng nhập `ant auth login`."""
    tham_so = {"max_retries": 4, **them}
    if api_key:
        tham_so["api_key"] = api_key
    return anthropic.Anthropic(**tham_so)


def nguon_dang_nhap(api_key=""):
    """Thông tin đăng nhập SDK sẽ dùng, không gọi mạng: "key" (api_key trong Config),
    "env" (biến môi trường), "profile" (đã đăng nhập bằng `ant auth login`) hoặc None."""
    if api_key:
        return "key"
    if os.environ.get("ANTHROPIC_API_KEY") or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return "env"
    try:
        client = anthropic.Anthropic(max_retries=0)
    except Exception:
        return None
    try:
        return "profile" if client.credentials is not None else None
    finally:
        client.close()


def kiem_tra_tai_khoan(api_key=""):
    """Gọi models.list (miễn phí) để chắc thông tin đăng nhập dùng được.

    Trả (True, "") hoặc (False, lý do). Có gọi mạng: chạy ở luồng phụ."""
    try:
        client = tao_client(api_key, max_retries=1)
        try:
            client.models.list(limit=1)
        finally:
            client.close()
    except anthropic.AuthenticationError:
        return False, "bị từ chối (401): đăng nhập lại hoặc đổi key"
    except anthropic.PermissionDeniedError:
        return False, "không có quyền (403)"
    except anthropic.APIConnectionError:
        return False, "không kết nối được tới API"
    except anthropic.APIStatusError as e:
        return False, f"lỗi API {e.status_code}"
    except anthropic.AnthropicError as e:
        return False, f"phiên đăng nhập lỗi: {e}"
    except TypeError as e:
        if "authentication method" not in str(e):
            raise
        return False, "chưa đăng nhập"
    return True, ""


def tao_system(prompt, truong):
    """Prompt của người dùng + phần add-on cần: cột nào là trường nào, trả lời ra sao."""
    cot = "\n".join(f"- {ten}: cột «{mo_ta}»" for ten, mo_ta in truong)
    return f"""{prompt.strip()}

[TRƯỜNG CỦA THẺ ANKI]
Mỗi cột ở trên ứng với một trường của thẻ:
{cot}

[CÁCH TRẢ LỜI]
- Trả về một object JSON, khoá là tên trường.
- Chỉ điền các trường được yêu cầu trong tin nhắn; các khoá khác để chuỗi rỗng "".
- Giá trị được ghi thẳng vào trường Anki: dùng được HTML như <br>; không dùng Markdown, không bọc dấu nháy ngược.
- Các trường đã có nội dung là căn cứ để điền; giữ nhất quán với chúng."""


def tao_schema(truong):
    """JSON schema cho đầu ra: mỗi trường được chọn là một chuỗi."""
    return {
        "type": "object",
        "properties": {
            ten: {"type": "string", "description": f"Cột «{mo_ta}»"}
            for ten, mo_ta in truong
        },
        "required": [ten for ten, _ in truong],
        "additionalProperties": False,
    }


def tao_tin_nhan(noi_dung, truong, can_dien, yeu_cau_them=""):
    """Tin nhắn cho một thẻ: nội dung hiện có (bỏ media) và các trường cần điền."""
    dong = []
    for ten, mo_ta in truong:
        if ten in noi_dung:
            gia_tri = _RE_MEDIA.sub("", noi_dung[ten]).strip()
            dong.append(f"{ten} ({mo_ta}): {gia_tri or '(trống)'}")
    phan = [
        "Nội dung hiện có của thẻ:",
        "<the>",
        *dong,
        "</the>",
        "",
        "Cần điền các trường: " + ", ".join(can_dien) + ".",
    ]
    if yeu_cau_them.strip():
        phan.append("Yêu cầu thêm: " + yeu_cau_them.strip())
    return "\n".join(phan)


def dien_mot_the(client, model, effort, system, schema, tin_nhan, can_dien, dung, tien_do=None):
    """Gọi Claude cho một thẻ.

    Trả về ({trường: nội dung mới}, usage), hoặc None nếu `dung` được bật giữa chừng.
    Lỗi được đổi thành LoiClaude.
    `tien_do(giai_doan, ky_tu_nghi, ky_tu_viet, chu_nghi_moi)` được gọi (ở luồng này) khi có
    dữ liệu mới; `chu_nghi_moi` là đoạn suy nghĩ (bản tóm tắt) nhận thêm từ lần gọi trước.
    """
    if dung.is_set():
        return None
    tham_so = {
        "model": model,
        "max_tokens": MAX_TOKENS,
        "system": [
            {"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}
        ],
        "messages": [{"role": "user", "content": tin_nhan}],
        "output_config": {
            "effort": effort,
            "format": {"type": "json_schema", "schema": schema},
        },
    }
    if model in MODEL_TOM_TAT_SUY_NGHI:
        tham_so["thinking"] = {"type": "adaptive", "display": "summarized"}
    if model in MODEL_CO_FALLBACK:
        tham_so["betas"] = [BETA_FALLBACK]
        tham_so["fallbacks"] = "default"

    bao = tien_do or (lambda *a: None)
    giai_doan, nghi, viet, lan_bao, moi = "đang kết nối", 0, 0, 0.0, []
    bao(giai_doan, nghi, viet, "")
    try:
        with client.beta.messages.stream(**tham_so) as stream:
            for ev in stream:
                if dung.is_set():
                    return None  # thoát khối with sẽ đóng kết nối
                loai = ev.type
                if loai == "message_start":
                    giai_doan = "chờ Claude"
                elif loai == "content_block_start":
                    giai_doan = {
                        "thinking": "đang suy nghĩ",
                        "redacted_thinking": "đang suy nghĩ",
                        "text": "đang viết",
                        "fallback": "chuyển sang model dự phòng",
                    }.get(ev.content_block.type, giai_doan)
                elif loai == "thinking":
                    nghi += len(ev.thinking)
                    moi.append(ev.thinking)
                elif loai == "text":
                    viet += len(ev.text)
                bay_gio = time.monotonic()
                if loai == "content_block_start" or bay_gio - lan_bao > 0.4:
                    lan_bao = bay_gio
                    bao(giai_doan, nghi, viet, "".join(moi))
                    moi.clear()
            if moi:
                bao(giai_doan, nghi, viet, "".join(moi))
            msg = stream.get_final_message()
    except anthropic.AuthenticationError as e:
        raise LoiClaude(
            "API key sai hoặc phiên đăng nhập đã hết hạn (401).",
            dung_het=True,
            can_key=True,
        ) from e
    except anthropic.PermissionDeniedError as e:
        raise LoiClaude(
            f"Không có quyền dùng model «{model}» (403): {e.message}", dung_het=True
        ) from e
    except anthropic.NotFoundError as e:
        raise LoiClaude(
            f"Không tìm thấy model «{model}» (404). Kiểm tra tên model.", dung_het=True
        ) from e
    except anthropic.PaymentRequiredError as e:
        raise LoiClaude(
            "Tài khoản API hết credit (402). Nạp thêm ở platform.claude.com > Billing.",
            dung_het=True,
        ) from e
    except anthropic.RateLimitError as e:
        raise LoiClaude(
            "Vượt giới hạn tốc độ (429) dù đã thử lại. Giảm số luồng song song rồi chạy lại."
        ) from e
    except anthropic.BadRequestError as e:
        if "credit balance" in str(e.message).lower():
            raise LoiClaude(
                "Tài khoản API hết credit. Nạp thêm ở platform.claude.com > Billing.",
                dung_het=True,
            ) from e
        raise LoiClaude(f"Yêu cầu không hợp lệ (400): {e.message}", dung_het=True) from e
    except anthropic.APIStatusError as e:
        raise LoiClaude(f"Lỗi API {e.status_code}: {e.message}") from e
    except anthropic.APIConnectionError as e:
        raise LoiClaude("Không kết nối được tới API (mạng hoặc hết thời gian chờ).") from e
    except anthropic.CredentialsError as e:  # phiên `ant auth login` hỏng / hết hạn
        raise LoiClaude(f"Lỗi đăng nhập API: {e}", dung_het=True, can_key=True) from e
    except anthropic.AnthropicError as e:
        raise LoiClaude(f"Lỗi SDK: {e}", dung_het=True) from e
    except TypeError as e:  # SDK báo thiếu thông tin đăng nhập bằng TypeError
        if "authentication method" not in str(e):
            raise
        raise LoiClaude(
            "Chưa có API key hoặc phiên đăng nhập.", dung_het=True, can_key=True
        ) from e

    if msg.stop_reason == "refusal":
        loai = getattr(msg.stop_details, "category", None) if msg.stop_details else None
        raise LoiClaude(f"Claude từ chối trả lời ({loai or 'không rõ lý do'}).", usage=msg.usage)
    if msg.stop_reason == "max_tokens":
        raise LoiClaude(
            f"Claude dùng hết {MAX_TOKENS:,} token (phần lớn để suy nghĩ) trước khi trả lời xong."
            " Chọn effort thấp hơn (medium hoặc low).",
            usage=msg.usage,
        )

    # Nếu có fallback, lấy phần trả lời sau khối fallback cuối cùng.
    khoi = msg.content
    sau_fallback = 1 + max((i for i, b in enumerate(khoi) if b.type == "fallback"), default=-1)
    van_ban = "".join(b.text for b in khoi[sau_fallback:] if b.type == "text")
    try:
        du_lieu = json.loads(van_ban)
    except ValueError as e:
        raise LoiClaude("Claude trả về không đúng định dạng JSON.", usage=msg.usage) from e
    if not isinstance(du_lieu, dict):
        raise LoiClaude("Claude trả về không đúng định dạng JSON.", usage=msg.usage)
    ket_qua = {ten: str(du_lieu.get(ten) or "").strip() for ten in can_dien}
    return ket_qua, msg.usage
