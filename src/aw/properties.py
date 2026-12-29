"""Properties of requirements (spec SP21): what must hold for every input, not for one example, and the test of it.

A requirement may state one in its field `Property`. The engine carries the sentence to whoever needs it: the person who
approves the requirement, the agent that plans and writes the test, the agent that reviews. It names no tool and checks
no test for being of that kind: it cannot tell.
"""

from __future__ import annotations

from typing import Dict, List, Sequence, Tuple

from aw.checks import Context
from aw.checks.require import REQUIREMENTS_FILE
from aw.formats.requirements import NONE
from aw.judge import _clean
from aw.pointers import split_list
from aw.tasks import items

FIELD = "Property"

# for the agent that writes the requirements
WHEN = (
    "",
    "## Tính chất",
    "Yêu cầu nào đúng với **mọi** đầu vào chứ không riêng vài ví dụ thì thêm trường `%s`: một câu “với mọi …, …” mà máy kiểm được" % FIELD,
    "bằng dữ liệu sinh ngẫu nhiên. Hay gặp: ghi rồi đọc lại ra đúng thứ đã ghi; làm hai lần như làm một lần; đổi thứ tự không đổi",
    "kết quả; tổng không đổi; không bao giờ vượt một giới hạn. Nguồn không nói thì đừng tự nghĩ ra: ghi `Q-n`. Không có thì bỏ hẳn",
    "trường này; ví dụ ở `### Criteria` vẫn cần.",
)
_HOW = (
    "- Sinh nhiều đầu vào ngẫu nhiên, kể cả ở biên (rỗng, một phần tử, giá trị giới hạn), và kiểm tính chất trên từng đầu vào.",
    "- **Cố định hạt giống và số lượt sinh:** engine chạy lại test nhiều lần và so các lượt; test lúc đạt lúc không sẽ chặn việc.",
    "- Bắt được phản ví dụ thì chép đúng đầu vào đó thành một test thường, rồi mới sửa mã.",
    "- Đừng chép lại cách tính của mã vào test: kiểm điều phải đúng, không phải tính lại lần nữa.",
    "- Dùng công cụ sinh dữ liệu mà repo đã có. Chưa có thì viết một vòng lặp với bộ sinh số ngẫu nhiên có hạt giống; thêm thư viện",
    "  là phụ thuộc mới, phải khai và có thể phải chờ người.",
)


def of(ctx: Context) -> Dict[str, str]:
    """Id of a requirement -> its property; only those that state one."""
    doc = ctx.parsed(REQUIREMENTS_FILE).doc
    found = [(i.id, i.fields.get(FIELD, "").strip()) for i in doc.items if i.id.startswith("REQ-")] if doc is not None else []
    return {ident: said for ident, said in found if said and said != NONE}


def _listed(found: Sequence[Tuple[str, str]]) -> List[str]:
    return ["- `%s`: %s" % (ident, _clean(said)) for ident, said in found]


def for_plan(ctx: Context) -> List[str]:
    """What the package of `breakdown` says of them."""
    found = sorted(of(ctx).items())
    if not found:
        return []
    return [
        "",
        "## Tính chất phải có test",
        *_listed(found),
        "Mỗi tính chất thuộc về task làm phần mã của nó: phần mô tả task nói test nào sinh dữ liệu để kiểm nó.",
    ]


def for_task(ctx: Context, task: str) -> List[str]:
    """What the package of `implement` says while `task` is open."""
    item = next((i for i in items(ctx) if i.id == task), None)
    served = split_list(item.fields.get("Serves", "")) if item is not None else []
    found = [(ident, said) for ident, said in sorted(of(ctx).items()) if ident in served]
    return ["", "## Tính chất phải có test", *_listed(found), *_HOW] if found else []


def for_review(ctx: Context) -> List[str]:
    """What the package of the review says of them; empty when no requirement states one."""
    found = sorted(of(ctx).items())
    if not found:
        return []
    return [
        "",
        "## Properties",
        "",
        "Các yêu cầu dưới đây nêu một điều phải đúng với mọi đầu vào. Với mỗi điều, tìm test sinh nhiều đầu vào để kiểm nó. Không có,",
        "test chỉ thử vài ví dụ, tính lại đúng cách của mã, hay để hạt giống trôi: nêu một phát hiện `should-fix`.",
        "",
        *_listed(found),
    ]
