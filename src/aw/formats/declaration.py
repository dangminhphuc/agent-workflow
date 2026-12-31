"""`aw/repo.md`, the repo's declaration (spec SP3c §5.2): its sections and the engine's defaults (§5.4).

Every section is free text here, so that `none` and `default` can stand for any of them; what each one
may hold is checked by `aw.declaration`. All must be there, in this order.
"""

from __future__ import annotations

from typing import Dict, Tuple

from aw.formats.schema import FieldSpec, FileSpec, ProseSpec

PATH = "aw/repo.md"
FORMAT = "1"

SECTIONS: Tuple[str, ...] = (
    "Production code",
    "Sensitive code",
    "Fence files",
    "Commands",
    "Worktree setup",
    "Agent commands",
    "Pull request",
    "Agent tools",
    "Limits",
    "Inline suppressions",
    "PII masking",
    "Security scans",
    "Security catalogue",
    "Repository rules",
    "Conventions",
    "Stage documents",
    "Knowledge documents",
    "Extra sources",
    "Runbook",
    "Signature",
)
_WITH_SUBHEADINGS = ("Security scans", "Conventions")
# a file made before SP5a, D-225 or SP25 has none: it reads as an empty table, and as nothing to run
OPTIONAL_SECTIONS = ("Agent tools", "Worktree setup", "Pull request")

DECLARATION = FileSpec(
    kind="declaration",
    title="Repository declaration",
    head=(FieldSpec("Format"), FieldSpec("Engine")),
    sections=tuple(ProseSpec(name, required=name not in OPTIONAL_SECTIONS, subheadings=name in _WITH_SUBHEADINGS) for name in SECTIONS),
    ordered=True,
)

# --- columns of the tables -------------------------------------------------------------------------

COMMAND_COLUMNS = ("Stage", "Kind", "Command", "Report")
DISABLED_COLUMNS = ("Group", "Reason")
ADDED_COLUMNS = ("Name", "Command", "Report")
GROUP_COLUMNS = ("Group", "Command", "Report")
DEP_COLUMNS = ("Role", "Command", "Report")
GROUP_COMMAND_NAMES = ("sast", "sca", "iac", "container")
DEP_ROLES = ("list", "check")
CATALOGUE_COLUMNS = ("Category", "Question")
RULE_COLUMNS = ("Name", "Rule", "Command")
DOCUMENT_COLUMNS = ("Stage", "Path")
SOURCE_COLUMNS = ("Where", "Purpose")
AGENT_TOOL_COLUMNS = ("Stage", "Tool")
RUNBOOK_COLUMNS = ("Action", "When", "Command", "Target")
KEY_COLUMNS = ("Name", "Email", "Public key")

# --- closed sets -----------------------------------------------------------------------------------

# kind of command -> the stages it may be declared for (§5.3)
COMMAND_KINDS: Dict[str, Tuple[str, ...]] = {
    "test": ("implement",),
    "e2e": ("verify",),
    "performance": ("implement", "verify"),
    "mutation": ("implement",),
    "dast": ("verify",),
    "release": ("deploy",),
    "signals": ("operate",),
    "other": ("implement", "verify", "deploy"),
}
REQUIRED_KINDS = ("test", "e2e")
# kind -> endings its report may have; the other kinds need no report
REPORT_ENDINGS: Dict[str, Tuple[str, ...]] = {
    "test": (".xml",),
    "e2e": (".xml",),
    "performance": (".json",),
    "mutation": (".json",),
    "dast": (".sarif", ".json"),
    "signals": (".json",),
    "release": (".json",),
}
REPORT_REQUIRED = ("test", "performance", "mutation", "dast", "signals", "release")
AGENT_COMMANDS = ("Judge", "Judge isolated", "Review")
PULL_REQUEST = ("Open", "Merge")  # what the engine runs for the person, never the agent (spec SP25 §4, SP10 §5.6)
OPTIONAL_PULL_REQUEST = ("Merge",)  # a declaration of before SP10d has none: the person merges
MERGE_WITH_GIT = "git"  # the value of `Merge` that is no command
SCAN_GROUPS = ("secret", "sast", "sca", "iac", "container")  # of CAP-implement-05
SEVERITIES = ("critical", "high", "medium", "low")

# --- defaults (§5.4) -------------------------------------------------------------------------------

LIMITS: Dict[str, str] = {
    "Max files per task": "30",
    "Over-declare ratio": "10",
    "Blocking severity": "high",
    "Failure limit": "3",
    "Minimum package age": "14",
    "Minimum version age": "7",
}
# written in a file made before SP4d1 without them: they take their default
OPTIONAL_LIMITS = ("Minimum package age", "Minimum version age")
INLINE_SUPPRESSIONS: Tuple[str, ...] = (
    r"nosec",
    r"# noqa",
    r"type: ignore",
    r"eslint-disable",
    r"@ts-ignore",
    r"@ts-expect-error",
    r"@ts-nocheck",
    r"NOSONAR",
    r"nosemgrep",
    r"//nolint",
    r"#\[allow\(",
    r"@SuppressWarnings",
    r"gitleaks:allow",
    r"trivy:ignore",
    r"checkov:skip",
    r"hadolint ignore",
    r"\.only\(",
    r"\.skip\(",
    r"\bf(it|describe)\(",
    r"\bx(it|describe|test)\(",
    r"@Disabled",
    r"@Ignore",
    r"pytest\.mark\.(skip|xfail)",
    r"t\.Skip\(",
    r"#\[ignore",
)
# the sections that may say `default`
DEFAULTED = (
    "Limits",
    "Inline suppressions",
    "PII masking",
    "Security scans",
    "Security catalogue",
    "Signature",
)
# `default` in the list of patterns is the built-in set of `aw.secrets.mask_pii`
PII_PATTERNS: Tuple[str, ...] = (
    "địa chỉ email",
    "số điện thoại Việt Nam (`0` hoặc `+84` và 9 chữ số)",
    "số 12 chữ số (căn cước)",
    "số thẻ 13-19 chữ số qua kiểm Luhn",
)
SECURITY_CATALOGUE: Tuple[Tuple[str, str], ...] = (
    (
        "Input validation / injection",
        "dữ liệu ngoài vào SQL, shell, mẫu, truy vấn, regex có được tham số hoá, thoát, kiểm không",
    ),
    (
        "Authn / authz",
        "đường mới có kiểm đăng nhập và quyền theo yêu cầu; mã định danh lấy từ request có kiểm chủ sở hữu",
    ),
    (
        "Sensitive data in logs",
        "dữ liệu cá nhân, tài chính, mã truy cập bị log, trả thừa, ghi file tạm, gửi ra ngoài",
    ),
    ("Secrets / config", "secret ghi cứng; mặc định an toàn (tắt debug, CORS hẹp, TLS)"),
    ("Crypto", "thuật toán chuẩn, độ dài khoá, ngẫu nhiên; mã hoá tự chế, so mã truy cập không hằng thời gian"),
    (
        "SSRF / path traversal / deserialization",
        "URL, đường dẫn, dữ liệu giải tuần tự từ nguồn không tin cậy không giới hạn",
    ),
    ("New dependencies", "có cần, còn được duy trì, có trong kết quả quét, giấy phép hợp lệ"),
)
MASKING = "on"
DEPENDENCY_REPUTATION = "on"
SIGNATURE_REQUIRED = "no"

DEFAULTS: Dict[str, object] = {
    **LIMITS,
    "Inline suppressions": INLINE_SUPPRESSIONS,
    "PII masking": MASKING,
    "PII patterns": PII_PATTERNS,
    "Dependency reputation": DEPENDENCY_REPUTATION,
    "Security catalogue": SECURITY_CATALOGUE,
    "Signature required": SIGNATURE_REQUIRED,
}
