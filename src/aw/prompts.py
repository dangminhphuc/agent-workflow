"""Spec SP5a §5.5: what the person is asked, in order, by each command that is theirs alone.

`aw show` prints these under each `lệnh:` line so the person knows what will be typed before running it.
The texts follow the `console.ask` / `console.read_all` calls of the commands; a test keeps them honest.
"""

from __future__ import annotations

import re
from typing import Dict, Tuple

from aw.approvals import PROMPT

YES = PROMPT

LINES = "> "  # a line asked again and again until a blank (or end) line

PROMPTS: Dict[str, Tuple[str, ...]] = {
    "approve": (YES,),
    "approve design": (PROMPT, YES),  # thật ra: từng DEC-… chưa giữ một lần, rồi một lần cho thiết kế
    "declaration approve": (YES,),
    "confirm": (YES,),
    "reject": (YES,),
    "set": (YES,),
    "answer": ("Câu trả lời của bạn (một dòng): ", "Khác giả định? (yes/no): ", YES),
    "choose": ("Phương án bạn chọn (<chữ>): ", "lý do> ", YES),
    "continue": ("Gõ yes để đặt lại bộ đếm lỗi, thôi chờ phiên khác và cho agent thử tiếp: ",),
    "accept": ("Tên người yêu cầu thay đổi: ", "Lời chấp nhận (dòng trống để kết thúc): ", YES),
    "comment": ("Dán một góp ý, rồi Ctrl-D (Windows: Ctrl-Z, Enter):",),
    "import": (YES,),
    "say": (YES,),
    # thật: nhiều dòng sau `> `, kết thúc bằng một dòng chỉ có `.`, không có lời hỏi yes
    "source add": ("Gõ lời của bạn, nhiều dòng được; kết thúc bằng một dòng chỉ có `.`",),
    # thật: ba phần hỏi liên tiếp, mỗi phần nhiều dòng sau `> ` đến dòng trống, không có lời hỏi yes
    "task record": ("Bạn đã kiểm gì", "Bạn thấy gì", "Vì sao không viết được test"),
    "read-sensitive": ("Tên người đã đọc mã trên: ", YES),
    "publish": ("Gõ yes để đẩy nhánh và mở PR: ",),
    "merge": ("Gõ yes để merge ngay, dưới tên bạn: ",),
    "rule add": (YES,),
    "rule drop": (YES,),
    "reopen": ("Bạn là người duyệt và muốn mở lại `<stage>`? Gõ yes (khác: ghi là agent xin): ",),
}

_COMMAND = re.compile(r"`aw ((?:source add|task record|rule add|rule drop|declaration approve|[a-z-]+))\b[^`]*`")


def annotate(text: str) -> str:
    """Add, after each line that names a person's command, one line listing what that command asks."""
    out = []
    for line in text.split("\n"):
        out.append(line)
        seen = []
        for found in _COMMAND.finditer(line):
            name = found.group(1)
            if name == "approve" and "design" in line and "approve design" not in seen:
                seen.append("approve design")
                out.append(
                    "  hỏi (`aw approve design`): 1. Gõ yes để ghi dấu — hỏi lại một lần cho từng DEC-… chưa giữ, "
                    "2. Gõ yes để ghi dấu — cho thiết kế"
                )
                continue
            if name in PROMPTS and name not in seen:
                seen.append(name)
                asks = "; ".join("%d. %s" % (n, p.strip().rstrip(":") or p) for n, p in enumerate(PROMPTS[name], 1))
                out.append("  hỏi (`aw %s`): %s" % (name, asks))
    return "\n".join(out)
