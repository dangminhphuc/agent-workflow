"""The loop as plain text, for an agent this engine has no adapter for (spec SP24 §4): `aw adapter text`.

Only words. No hook stands behind them, so what the guard refuses to Claude Code this agent can do; the text says so
to the person, and the checks of the engine stay what they are.
"""

from __future__ import annotations

from aw.adapters.claude import _JUDGE, _LOOP_OF_THE_AGENT


def _words(text: str, *changes: "tuple[str, str]") -> str:
    said = text.split("\n---\n\n", 1)[-1]
    for old, new in changes:
        assert old in said, old
        said = said.replace(old, new)
    return said


LOOP = _words(
    _LOOP_OF_THE_AGENT,
    (
        "4. `session`: dừng. Bảo người mở phiên mới ở worktree này rồi gõ `/aw-judge` ở đó. Không tự chấm thứ phiên này đã viết.",
        "4. `session`: dừng. Bảo người mở phiên mới ở worktree này rồi đưa cho nó những gì `python3 aw/aw.py adapter text --judge` in ra."
        " Không tự chấm thứ phiên này đã viết.",
    ),
    ("- Đọc file bằng tool đọc của harness; chạy", "- Chạy"),
    ("- Mỗi lần gọi `Bash` một lệnh đơn", "- Mỗi lần gọi shell một lệnh đơn"),
    (
        "- Không sửa `.claude/`, `aw/`, `docs/aw/`.\n- Một lời từ chối của hook là chỉ dẫn: làm theo, đừng tìm đường khác.\n",
        "- Không sửa `aw/`, `docs/aw/`, `.aw/`; ngoại lệ là file mà gói bảo viết, như nháp trong `.aw/draft/`.\n"
        "- Một lời từ chối của engine là chỉ dẫn: làm theo, đừng tìm đường khác.\n"
        "- Giữa chừng người muốn đổi ý, cho dừng hay huỷ việc: bảo họ gõ `python3 aw/aw.py say \"<lời>\"` ở terminal, rồi chạy `next`.\n"
        "- Lệnh ghi “(chỉ người)” trong `python3 aw/aw.py --help` là của người: không chạy, không trả lời câu hỏi của chúng thay người.\n",
    ),
)

JUDGE = _words(
    _JUDGE,
    (
        "“Đã lưu kết quả chấm. Quay lại phiên trước rồi gõ\n   `/aw tiếp`; đóng phiên này được rồi.”",
        "“Đã lưu kết quả chấm. Quay lại phiên trước và\n   bảo nó làm tiếp; đóng phiên này được rồi.”",
    ),
    ("bảo người mở một phiên mới rồi gõ lại lệnh này ở đó", "bảo người mở một phiên mới rồi đưa lại lời này ở đó"),
    ("Mỗi lần gọi `Bash` một lệnh đơn; đọc file bằng tool đọc.", "Mỗi lần gọi shell một lệnh đơn."),
)
