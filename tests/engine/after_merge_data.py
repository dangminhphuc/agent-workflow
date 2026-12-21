"""What `docs/guide/sau-khi-merge.md` quotes from the engine, by where the run stands (spec SP9 §5: a guide page's
commands and messages are run again before it is merged).

The phrases are the engine's own words. A test says each phrase at the point of the run where the engine prints it
(`said`) and the page is read for the same phrases (`written`); both sides are compared without versions, commit ids,
times, the backslashes the CLI puts before `<` and backtick, and the difference between one space and a line break.
"""

from __future__ import annotations

import re
from pathlib import Path

PAGE = Path(__file__).resolve().parents[2] / "docs" / "guide" / "sau-khi-merge.md"

# `deploy`, before the merge
NOT_SET = "người quyết có phát hành không: chưa đặt `Release`"
SET_RELEASE = 'aw set head Release yes|"no: <lý do>"'
CONFIRM_YES = "người xác nhận đường lui của bản phát hành trước khi merge"
CONFIRM_NO = "người xác nhận “không phát hành” và `## Rollback` trước khi merge"
CONFIRM = "aw confirm rollback"
GATE_OPEN = "mọi điều kiện đã đạt: người merge bằng cách của bạn (git hay GitHub), đẩy lên `main`, rồi nhắn “tiếp”."
TARGET_MOVED = "nhánh đích `main` đã đi tiếp: chạy `aw sync`"
# `deploy`, after the merge
NO_RELEASE = "mọi stage đã xong"
NO_RELEASE_YET = "đã merge, chưa có kết quả phát hành: người phát hành (hay chờ hệ thống triển khai) rồi nhắn “tiếp”"
RELEASE_FAILED = "không đạt: người hoàn tác hoặc phát hành lại ở hệ thống triển khai, rồi nhắn “tiếp”"
RELEASE_UNASKED = "không lấy được kết quả phát hành; làm theo lời trên rồi nhắn “tiếp”"
# `operate`
OPERATE_BEGINS = "chưa có `operational-feedback`"
WINDOW = "người đặt độ dài khoảng theo dõi (`7d`, `12h`) rồi nhắn “tiếp”"
WINDOW_SET = "aw set head Window <n>d"
NEW_SIGNALS = "không dựng từ phiên bản hiện tại của `signals`; xét lại theo bản mới rồi lưu"
UNDECIDED = 'chờ người duyệt: aw set OPS-1 Decision new-work|"dismiss: <lý do>"'
WATCHING = "gọi `aw next` sau để lấy tín hiệu mới"
SIGNALS_UNASKED = "không lấy được tín hiệu; làm theo lời trên rồi nhắn “tiếp”"
NOTHING_REPORTED = (
    "hết khoảng theo dõi mà hệ thống giám sát chưa báo tín hiệu nào; người xem lệnh `signals` của lời khai rồi nhắn “tiếp”"
)
# the gate of the declaration
OTHER_ENGINE = "aw/repo.md khai engine phiên bản khác phiên bản đang chạy"
RUN_THE_DECLARED = "chạy đúng bản đã khai hoặc sửa mục `Engine`"
APPROVE_DECLARATION = "Người duyệt chạy `aw approve declaration` (trên nhánh đích) rồi merge"
PAST_GATE = (
    "cổng lời khai đóng vì `aw/repo.md` ở điểm xuất phát khai engine",
    "thay đổi của việc đã nằm trên nhánh đích",
    "nên máy chỉ chạy `deploy` và `operate` bằng lời khai đã duyệt ở điểm xuất phát, không chạy lại stage nào trước đó",
)


def same(text: str) -> str:
    """Engine output and page text made comparable (see the module docstring)."""
    text = text.replace("\\<", "<").replace("\\`", "`")
    text = re.sub(r"\d{4}-\d{2}-\d{2}(T\d{2}:\d{2}:\d{2}Z| \d{2}:\d{2} UTC)?", "<giờ>", text)
    text = re.sub(r"\b[0-9a-f]{12,40}\b", "<mã>", text)
    text = re.sub(r"\b\d+\.\d+\.\d+(?:\.\w+)?\b", "<phiên bản>", text)
    return re.sub(r"\s+", " ", text)


def said(output: str, *phrases: str) -> None:
    """The engine printed each phrase."""
    out = same(output)
    for phrase in phrases:
        assert same(phrase) in out, (phrase, output)


def written(*phrases: str) -> None:
    """The page quotes each phrase."""
    page = same(PAGE.read_text(encoding="utf-8"))
    for phrase in phrases:
        assert same(phrase) in page, phrase
