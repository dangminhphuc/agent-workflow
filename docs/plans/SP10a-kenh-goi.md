# SP10a — Lệnh của người trong phiên agent, gói một mã: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Trong một phiên Claude Code ở worktree của việc, người làm mọi việc của mình bằng `/aw`, `/aw-approve`, `/aw-reject`, không cần terminal; mỗi lần dừng là một gói với một mã.

**Architecture:** `aw.pending` gom thứ đang chờ thành `Package` và in ra. `aw.person` biến một lệnh người gõ thành lời gọi các hàm sẵn có ở `aw.commands`, qua một `Console` trả lời thay (`Reply`), nên không có đường ghi dấu thứ hai. `aw.adapters.claude` chỉ đổi JSON của hook. Agent in gói; engine đối chiếu nguyên văn lúc agent dừng.

**Tech Stack:** Python ≥ 3.9, chỉ thư viện chuẩn (`fcntl`/`msvcrt` cho khoá), pytest, mypy `--strict`.

**Spec:** `docs/specs/SP10-nguoi-quan-ly.md` (D-213, D-214). Kết quả thử hook: `docs/specs/SP10-poc.md`. Mã thử tham khảo: `~/github/aw_poc_sp10/hook.py`.

## Global Constraints

- Không dùng cú pháp mới hơn Python 3.9; `mypy --strict` phủ `src`, `tests`, `tools`; chạy được trên Windows.
- File mới đều là `*.py` dưới `src/aw`; không đổi `tools/build.py`; `.pyz` dựng lặp lại được.
- Tên riêng của Claude Code (`UserPromptExpansion`, `Stop`, `systemMessage`…) chỉ có trong `aw/adapters/claude.py`.
- Mọi dấu của người đi qua `approvals.confirm` hay `approvals.who`; không hàm nào ở `aw.person` tự dựng `Record`.
- Chữ người gõ qua `commands._typed` trước khi ghi hay in lại (`INV-015`).
- Mã gói: 4 ký tự đầu, viết hoa, của SHA-256. So mã không phân biệt hoa thường.
- `systemMessage` chỉ được **một dòng** (Claude Code chèn tiền tố vào từng dòng, `SP10-poc.md`). Chữ nhiều dòng chỉ đi bằng `reason`, hoặc do agent in.
- Các lệnh terminal cũ, `/aw-next`, `/aw-approvals`, `/aw-start` giữ nguyên hành vi.
- Test chạy song song (`-n auto`). Mỗi task xong: `pytest --ignore=tests/engine/test_e2e.py -q -n auto` và `mypy` sạch; commit riêng, kết bằng dòng `Co-Authored-By` của phiên đang chạy.

## Review Focus

1. Người gõ `/aw-approve` không mã ngay sau khi agent vừa lưu bản mới: không được duyệt bản họ chưa thấy. Test ở Task 4.
2. Gói nhiều mục mà mục giữa bị từ chối ghi: người phải biết mục nào đã ghi, mục nào chưa; gõ lại thì làm nốt phần còn lại. Test ở Task 2.
3. Agent dừng mà không chịu in gói, hoặc hook lỗi: phiên không được kẹt trong vòng lặp. Test ở Task 4 và 6.
4. Lời có dấu nháy, `|`, xuống dòng, dấu tiếng Việt dạng tổ hợp, hay chữ giống secret: giữ đúng lời hoặc từ chối rõ, không cắt lặng lẽ. Test ở Task 3.
5. Người gõ lệnh lúc `aw next` đang chạy vài phút: không được mất lời, không được hỏng `state.json`. Test ở Task 5.

## Chỗ plan tự đặt thêm (người xem khi duyệt plan)

1. **Mỗi lúc chỉ trình một gói**, theo thứ tự ở Task 1. Vì vậy “chỉ có một thứ đang chờ” luôn đúng trong một việc.
2. **Phát hiện mức nên sửa mà người chưa quyết thì gói ghi sẵn “bỏ qua”.** Duyệt gói là chấp nhận; đổi trước bằng `/aw FIND-1 sửa`. W-1 đã chạy như vậy. Tương tự: lời báo (`ALERT`) ghi sẵn “không yêu cầu nào làm theo”.
3. **Không phát hành** được ghi sẵn khi lời khai không có lệnh phát hành. Có lệnh thì người phải nói `/aw phát hành có`, hoặc `không: <lý do>`.
4. **Lời chấp nhận (UAT)** trong gói báo cáo lấy tên người duyệt và nguyên văn lệnh họ gõ. Người yêu cầu là người khác thì gõ `/aw chấp nhận <tên>: <lời>` trước.
5. **Trả lời một câu hỏi luôn được coi là khác giả định**, trừ khi lời trả lời là `giữ`, `đúng` hay `như giả định`. Coi là khác thì cùng lắm agent phải rà lại yêu cầu; coi là giống thì có thể sót.
6. `/aw <lời>` không có mã ở lát này chỉ chuyển cho agent như một câu chat, chưa ghi vào hồ sơ. Phần đó thuộc SP10b.
7. **Merge vẫn do người tự làm** ở lát này (SP10d mới đổi). Gói phát hành và đường lui ở `deploy` là gói luôn cần gõ mã.

## File Structure

| File | Việc |
|---|---|
| `src/aw/pending.py` (mới) | `Item`, `Package`, `current`, `render`, `code_of` |
| `src/aw/person.py` (mới) | `Reply`, `Answer`, `approve`, `reject`, `decide`, `command`, `stop` |
| `src/aw/approvals.py` | `who(console, git)`; `confirm` dùng nó |
| `src/aw/commands.py` | `approve_touched` dùng `approvals.who` ở lượt rà |
| `src/aw/work.py` | `exclusive(work, wait)` |
| `src/aw/guard.py` | từ chối `aw person` |
| `src/aw/adapters/claude.py` | `person(stdin_text) -> str`; ba file lệnh mới; hai hook mới |
| `src/aw/cli.py` | lệnh `person --format claude`; khoá quanh các lệnh ghi |
| `tests/engine/test_pending.py`, `test_person.py`, `test_exclusive.py` (mới); `test_guard_shell.py`, `test_adapter_claude.py`, `test_adapter_install.py`, `test_e2e.py` (sửa) | kiểm chứng |

---

### Task 1: Gói đang chờ và màn hình của nó

**Files:** Create `src/aw/pending.py`, `tests/engine/test_pending.py`.

**Interfaces — Produces:**

```python
@dataclass(frozen=True)
class Item:
    id: str                   # xem bảng dưới
    label: str                # cột trái
    lines: Tuple[str, ...]    # cột phải, ít nhất một dòng
    digest: str
    default: str = ""         # giá trị ghi khi duyệt mà người chưa quyết

@dataclass(frozen=True)
class Package:
    work: str
    stage: str
    items: Tuple[Item, ...]   # đúng thứ tự sẽ ghi
    asks: Tuple[Item, ...]    # cần lời của người; còn mục nào ở đây thì items == () và code == ""
    files: Tuple[str, ...]    # đường dẫn từ gốc repo
    check: Tuple[str, ...]    # cách tự kiểm
    change: str               # dòng mẫu đổi một mục có thật, như "/aw REQ-1 <điều muốn đổi>"; "" khi không có
    code: str
    first: bool               # việc chưa có dấu nào của người
    needs_code: bool
    note: str                 # lời của bước, khi không có items lẫn asks

def code_of(items: Sequence[Item]) -> str
def current(ctx: Context, step: loop.Step) -> Optional[Package]   # None khi step.kind không phải "human" hay "stuck"
def render(package: Package) -> str
```

Gói theo stage. Nhiều dòng cùng stage thì trình gói đầu tiên còn việc:

| Stage | Gói (theo thứ tự) | `id` của từng mục | `digest` |
|---|---|---|---|
| `plan` | phạm vi | `work-item` | phiên bản artifact |
| `require` | câu hỏi (`asks`) | `Q-n` mức `blocking` | phần của mục |
| | yêu cầu | `ALERT-n` chưa xử lý (`default="not-followed"`), rồi `requirements` | phần của mục; phiên bản |
| `design`, `normal` | thiết kế | `design`; mỗi `DEC-n` là một dòng của nó | phiên bản |
| `design`, `high` | chọn (`asks`) → giữ → thiết kế | `DEC-n` → `DEC-n` → `design` | `decisions.kept_digest` |
| `breakdown` | task quá rộng | `TSK-n` | `breakdown.reason_digest` |
| `implement` | kiểm tay (`asks`) → ngoại lệ → phụ thuộc mới | `TSK-n` → `EXC-n` → `dep:<tên>` | `exceptions.sign`; tên, phiên bản, lý do |
| `verify` | câu hỏi (`asks`) → ngoại lệ → phần bị đụng → mã nhạy cảm → báo cáo | `Q-n` → `EXC-n` → `touched` → `read-sensitive` → (`FIND-n` với `default="skip"`…, `accept`, `review-report`) | theo `review.*_digest`; phiên bản |
| `deploy` | góp ý PR (`asks`) → phát hành và đường lui, `needs_code=True` | `CMT-n` → `release`, `rollback` | `deploy.rollback_digest` |
| `operate` | theo `operate.holds` (`asks`) | `Window`, `OPS-n` | phần của mục |

Bước `human` hay `stuck` không khớp dòng nào thì gói chỉ có `note = step.text`.

`check`: ở `plan`, `require`, `design`, `breakdown` là `! git show <commit cuối đụng file của gói>`. Ở `verify` là lệnh test đầu tiên của lời khai (bỏ ` *` ở cuối) có `! ` đứng trước, rồi mỗi gạch đầu dòng của `### Criteria` là một dòng `REQ-n: …`, tối đa 12 dòng, phần dư ghi `… và <n> dòng nữa trong requirements.md`. Ở `deploy` là phiên bản đã rà và số commit nhánh đích có thêm.

- [x] **Step 1: Viết test hỏng**

```python
REQ = Item("requirements", "yêu cầu", ("REQ-1 Nhập số, bấm nút", "REQ-2 Chỉ nhận chữ số"), "a" * 64)
def package(**more: Any) -> Package:
    base: Dict[str, Any] = dict(work="2026-12-24-kiem-tra-sdt", stage="require", items=(REQ,), asks=(),
        files=("docs/aw/2026-12-24-kiem-tra-sdt/requirements.md",), check=("! git show 0bd6780",),
        change="/aw REQ-1 <điều muốn đổi>", code=code_of((REQ,)), first=True, needs_code=False, note="")
    return Package(**{**base, **more})

def test_the_screen_is_exactly_this() -> None:
    code = code_of((REQ,))
    assert render(package()) == (
        "aw · 2026-12-24-kiem-tra-sdt   stage: require (2/8)\n\n"
        "CHỜ BẠN DUYỆT · một mã duyệt cả gói\n"
        "  yêu cầu       REQ-1 Nhập số, bấm nút\n"
        "                REQ-2 Chỉ nhận chữ số\n\n"
        "ĐỌC Ở ĐÂU\n  docs/aw/2026-12-24-kiem-tra-sdt/requirements.md\n\n"
        "TỰ KIỂM\n  ! git show 0bd6780\n\n"
        "GÕ TIẾP\n"
        "  /aw-approve                   duyệt cả gói này\n"
        "  /aw REQ-1 <điều muốn đổi>     đổi một mục\n"
        "  /aw-reject <lý do>            chưa đúng, làm lại\n\n"
        "Mã " + code + " là dấu vân của đúng nội dung trên. Nội dung đổi thì mã đổi,\n"
        "nên bạn không thể duyệt nhầm bản cũ."
    )

def test_only_the_first_package_explains_the_code() -> None:
    assert render(package(first=False)).endswith("\n\nMã " + code_of((REQ,)))

def test_a_package_that_needs_its_code_prints_it_in_the_command() -> None:
    p = package(needs_code=True)
    assert "  /aw-approve %s              duyệt cả gói này\n" % p.code in render(p)

def test_asks_cannot_be_approved() -> None:
    ask = Item("Q-1", "Q-1", ("Khoá trong bao lâu? Tạm giả định: 15 phút",), "b" * 64)
    text = render(package(items=(), asks=(ask,), code="", change="/aw Q-1 <trả lời>"))
    assert "CẦN LỜI CỦA BẠN" in text and "/aw-approve" not in text and "Mã " not in text

def test_code_follows_content_and_default() -> None:
    assert re.fullmatch(r"[0-9A-F]{4}", code_of((REQ,)))
    assert code_of((REQ,)) != code_of((replace(REQ, digest="c" * 64),))
    assert code_of((replace(REQ, default="skip"),)) != code_of((replace(REQ, default="fix"),))
```

Thêm một test cho mỗi dòng của bảng gói, dựng bằng fixture sẵn có của stage đó (`at_verify`, `at_deploy`…): so `[i.id for i in found.items]`, `[i.id for i in found.asks]`, `found.needs_code`. Với `verify`: `["FIND-1", "accept", "review-report"]`, `FIND-1` có `default == "skip"`; thêm `touched` chưa có dấu thì gói là `["touched"]`.

- [x] **Step 2:** Run `pytest tests/engine/test_pending.py -q -n auto`. Expected: FAIL, `No module named 'aw.pending'`.
- [x] **Step 3:** Viết `pending.py`. `code_of` băm `json.dumps([[i.id, i.digest, i.default] for i in items])`. Mọi chữ lấy từ file của agent đi qua `packages.shown_text`.
- [x] **Step 4:** Chạy lại: PASS. Chạy cả suite và `mypy`.
- [x] **Step 5:** Commit `SP10a: gói đang chờ và màn hình của nó`.
- [x] **Step 6 (người, D-212):** Dựng màn hình từ **dữ liệu thật** của việc `2026-12-23-inv-008-so-commit-diem-xuat-phat-tai-hien` ở `plan`, `require`, `design`, `verify`, `deploy`, cộng một gói `asks`. Đưa người xem như chạy thật; ghi vào `docs/trial/demo/<ngày>-SP10a-man-hinh.md`. **Dừng chờ người** trước Task 2: đổi màn hình lúc này rẻ nhất.

### Task 2: Duyệt cả gói bằng một mã

**Files:** Create `src/aw/person.py`, `tests/engine/test_person.py`. Modify `src/aw/approvals.py` (`confirm`), `src/aw/commands.py` (`approve_touched`).

**Interfaces — Consumes:** `Package`, `Item` (Task 1). **Produces:**

```python
class Reply:  # một Console; interactive() là True
    said: List[str]
    mark: Dict[str, str]
    def __init__(self, answers: Sequence[Tuple[str, str]] = (), mark: Optional[Mapping[str, str]] = None) -> None
    # ask(): PROMPT → "yes"; còn lại lấy cặp kế (phần đầu lời hỏi, câu trả lời); lời hỏi không khớp → Refused

def approve(work: WorkDir, package: Package, typed: str) -> str      # typed: nguyên văn lệnh người gõ
# approvals.py
def who(console: Console, git: Git) -> Dict[str, str]                # identity(git) cộng console.mark nếu có
```

`mark` là `{"via": "claude", "code": <mã>, "words": <typed>}`, nằm trong `by` của bản ghi. Mỗi `Item.id` gọi đúng một hàm sẵn có:

| `id` | Gọi |
|---|---|
| `work-item`, `requirements`, `design`, `review-report`, `touched` | `commands.approve` |
| `DEC-n`, `TSK-n`, `EXC-n`, `dep:…`, `rollback` | `commands.confirm` |
| `ALERT-n`, `FIND-n`, `release` | `commands.set_field` với `Resolution`, `Choice`, `Release` và `default` |
| `accept`, `read-sensitive` | `commands.accept`, `commands.read_sensitive`; tên là tên git, lời là `typed` |

- [x] **Step 1: Viết test hỏng**

```python
def test_one_code_approves_the_report_and_its_findings(at_verify: Work, monkeypatch: pytest.MonkeyPatch) -> None:
    # gói: FIND-1 (skip), accept, review-report
    said = person.approve(at_verify.work, package_of(at_verify), "/aw-approve 7C91")
    kinds = [(r.kind, r.target) for r in at_verify.ctx().records][-3:]
    assert kinds == [("set", "review-report:FIND-1"), ("set", "acceptance:1"), ("approve", "review-report")]
    assert all(r.by["via"] == "claude" and r.by["words"] == "/aw-approve 7C91" for r in at_verify.ctx().records[-3:])
    assert said.startswith("đã duyệt gói ")

def test_a_refusal_in_the_middle_names_what_was_written(...) -> None:
    # accept bị làm hỏng bằng monkeypatch → Refused
    with pytest.raises(Refused, match=r"đã ghi: `FIND-1`; chưa ghi: `accept`, `review-report`"): ...
    # chạy lại không monkeypatch: làm nốt, không ghi FIND-1 lần hai
    assert [r.target for r in ctx.records].count("review-report:FIND-1") == 1

def test_reply_refuses_a_question_it_was_not_given() -> None:
    with pytest.raises(Refused, match="lời hỏi ngoài dự kiến"):
        Reply([("Tên người", "A")]).ask("Khác giả định? (yes/no): ")

def test_records_from_the_terminal_are_as_before(...) -> None:   # FakeConsole không có `mark`
    assert set(record.by) == {"name", "email"}
```

Thêm: thiết kế `normal` hai quyết định → một mã, ba dấu (`DEC-1`, `DEC-2`, `design`); gói `touched` ghi mỗi phần một dấu, `by` có `via`.

- [x] **Step 2:** Run `pytest tests/engine/test_person.py -q -n auto`. Expected: FAIL.
- [x] **Step 3:** Viết `Reply`, `approve`, `approvals.who`; `confirm` trả `who(console, git)`; `approve_touched` thay `approvals.identity` bằng `approvals.who` ở nhánh lượt rà.
- [x] **Step 4:** PASS; cả suite; `mypy`. `test_approvals.py`, `test_people.py` không phải sửa.
- [x] **Step 5:** Commit `SP10a: một mã duyệt cả gói`.

### Task 3: Từ chối, và quyết một mục bằng `/aw <mã> <lời>`

**Files:** Modify `src/aw/person.py`, `tests/engine/test_person.py`.

**Interfaces — Produces:**

```python
def reject(work: WorkDir, package: Optional[Package], reason: str, typed: str) -> str
def decide(work: WorkDir, words: str, typed: str) -> Optional[str]   # None: không mở đầu bằng mã hay từ khoá nào
```

`reject`: gói có mục nào thì từ chối đích chính của nó (`work-item`, `requirements`, `design`, `task-plan`, `review-report`, `EXC-n`, `dep:…`; `touched` trả lời `no` kèm lý do). Không có gói (`None`) thì `commands.reject` artifact có dấu `approve` mới nhất còn hiệu lực. `asks`, `release` và `rollback` không từ chối được: lời đáp chỉ cách gõ `/aw …`.

`decide` đọc chữ đầu, không phân biệt hoa thường, sau khi chuẩn hoá NFC:

| Người gõ | Gọi |
|---|---|
| `Q-1 30 phút` | `answer`, khác giả định; `giữ`, `đúng`, `như giả định` → lời của `Assumption`, không khác |
| `DEC-1 C vì …` (việc `high`) | `choose` với chữ `C`, phần còn lại là lý do |
| `FIND-1 sửa` / `bỏ qua` | `Choice` `fix` / `skip` |
| `ALERT-1 chính đáng` / `không theo` | `Resolution` `legitimate` / `not-followed` |
| `CMT-1 sửa` / `trả lời` / `bỏ qua: <lý do>` | `Decision` `fix` / `reply` / `skip: …` |
| `OPS-1 việc mới` / `bỏ: <lý do>` / `hoàn tác` / `không hoàn tác` | `Decision` `new-work` / `dismiss: …`; `Rollback` `yes` / `no` |
| `TSK-1 <đã kiểm gì> \| <thấy gì> \| <vì sao không viết test>` | `taskcmd.record`; thiếu phần nào thì `Refused` nêu khuôn |
| `REQ-1 lưu bền` / `không lưu bền`, `DEC-1 …` cũng vậy | `Durable` `yes` / `no` |
| `rủi ro cao` / `thường` | `set head Risk high` / `normal` |
| `phát hành có` / `không: <lý do>` | `set head Release yes` / `no: …` |
| `theo dõi 7d` | `set head Window 7d` |
| `chấp nhận <tên>: <lời>` | `accept` với tên và lời đó |
| `tiếp` | `commands.continue_`; không có gì để tiếp thì trả lời đúng câu của nó |
| `REQ-1 <lời khác>`, `DEC-1 <lời khác>` (việc `normal`), `TSK-1 <lời khác>` ở `breakdown` | `reject` artifact chứa mục, lý do `REQ-1: <lời>` |

- [x] **Step 1: Viết test hỏng.** Một test tham số cho mỗi dòng của bảng, so `(kind, target, values)` của bản ghi mới nhất hay trường trong file. Và:

```python
@pytest.mark.parametrize("words", ['Q-1 khoá 3 lần, "không phải 5"', "Q-1 " + unicodedata.normalize("NFD", "khoá ba lần")])
def test_words_are_kept_as_typed(words: str) -> None:
    ...; assert item.fields["Answer"] == unicodedata.normalize("NFC", words[4:])

def test_a_secret_is_refused_and_not_repeated(...) -> None:
    with pytest.raises(Refused) as e: person.decide(work, "Q-1 " + AWS_KEY, "")
    assert AWS_KEY not in str(e.value)

def test_changing_an_approved_requirement_goes_back_to_require(...) -> None:
    # yêu cầu đã duyệt, đang ở design
    person.decide(work, "REQ-2 chỉ nhận chữ số", "/aw REQ-2 chỉ nhận chữ số")
    assert loop.current_stage(commands.factory(work)) == "require"
    assert "REQ-2: chỉ nhận chữ số" in packages.work(ctx, step)      # agent đọc được lời đó

def test_no_code_is_not_a_decision(...) -> None:
    assert person.decide(work, "khoá sau 3 lần thôi", "") is None

def test_reject_without_a_package_withdraws_the_newest_approval(...) -> None: ...
```

- [x] **Step 2:** FAIL. **Step 3:** Viết `reject`, `decide`; mục không có trong file → `Refused` “không có `REQ-9`; đang có REQ-1 … REQ-7”. **Step 4:** PASS; suite; `mypy`.
- [x] **Step 5:** Thêm test canh: mỗi khoá của `prompts.PROMPTS` có đường qua `person` (bảng `ROUTES: Dict[str, str]` trong `person.py`); trừ `import`, `comment`, `source add`, `declaration approve`, `reopen`, thuộc lát sau, liệt kê rõ trong test. Commit `SP10a: từ chối và quyết từng mục`.

### Task 4: Trả lời một lệnh, và kiểm gói lúc agent dừng

**Files:** Modify `src/aw/person.py`, `tests/engine/test_person.py`.

**Interfaces — Produces:**

```python
@dataclass(frozen=True)
class Answer:
    go_on: bool   # True: agent được gọi tiếp; False: lệnh bị chặn, `text` là lý do
    text: str     # go_on thì tối đa một dòng

def command(work: WorkDir, name: str, words: str, typed: str, session: str) -> Answer   # name: "aw" | "aw-approve" | "aw-reject"
def stop(work: WorkDir, last: str, again: bool, session: str) -> Optional[Answer]       # None: để agent dừng
```

Gói đã hiện được nhớ ở `.aw/person/<việc>.json`: `{"format": 1, "session": …, "code": …}`.

| Tình huống | Trả |
|---|---|
| `/aw`, có gói chờ | `go_on=False`, text là `render(gói)`; ghi nhớ đã hiện |
| `/aw`, tới lượt agent; `/aw <lời>` không có mã | `go_on=True`, `""` |
| `/aw <mã> …` ghi được | `go_on=True`, một dòng kết quả |
| `/aw-approve <mã>` đúng | `go_on=True`, `aw · đã duyệt gói <mã>` |
| `/aw-approve <mã>` sai hay cũ | `go_on=False`, `aw · CHƯA duyệt: mã <mã> không phải của gói đang chờ` rồi gói; ghi nhớ đã hiện |
| `/aw-approve` không mã, đã hiện trong phiên này, cùng mã, không `needs_code` | như duyệt đúng mã |
| `/aw-approve` không mã, thiếu một điều kiện | `go_on=False`, `aw · CHƯA duyệt: ` + lý do (`gói này chưa hiện trong phiên này` / `nội dung đã đổi từ lúc bạn xem` / `gói này luôn cần gõ mã`) rồi gói; ghi nhớ đã hiện |
| `/aw-approve`, không có gì chờ | `go_on=False`, `aw · không có gì chờ bạn duyệt` |
| `Refused` ở bất cứ đâu | `go_on=False`, `aw · CHƯA ghi: <lý do>` |
| Dừng, không chờ người | `None` |
| Dừng, `last` chứa nguyên văn gói (bỏ qua khoảng trắng cuối dòng) | `None`; ghi nhớ đã hiện |
| Dừng, thiếu gói, `again=False` | `go_on=False`, `In nguyên văn khối dưới đây trong một khối ```text, đặt ở cuối câu trả lời:` rồi gói |
| Dừng, thiếu gói, `again=True` | `go_on=True`, `aw · gói <mã> đang chờ bạn; gõ /aw để xem` |

- [x] **Step 1: Viết test hỏng.** Mỗi dòng của bảng một test. Ba test quan trọng nhất:

```python
def test_a_version_the_person_did_not_see_is_not_approved(...) -> None:
    assert person.stop(work, "xong\n" + render(first), False, "s1") is None     # đã hiện
    save_new_requirements(work)                                                 # agent lưu bản mới
    found = person.command(work, "aw-approve", "", "/aw-approve", "s1")
    assert not found.go_on and "nội dung đã đổi từ lúc bạn xem" in found.text
    assert not newest_is_approval(work)
    assert person.command(work, "aw-approve", "", "/aw-approve", "s1").go_on    # lần này đã hiện bản mới

def test_a_package_shown_in_another_session_does_not_count(...) -> None: ...
def test_the_rollback_package_always_needs_its_code(at_deploy: Any) -> None: ...
def test_a_retold_package_is_not_the_package(...) -> None:
    assert person.stop(work, render(p).replace("REQ-2", "REQ-3"), False, "s1").go_on is False
```

- [x] **Step 2:** FAIL. **Step 3:** Viết. `stop` hỏi `guard._cached_step` trước, chỉ dựng `Context` khi đang chờ người. **Step 4:** PASS; suite; `mypy`. **Step 5:** Commit `SP10a: trả lời lệnh và kiểm gói lúc dừng`.

### Task 5: Hai bên không ghi đè nhau

**Files:** Modify `src/aw/work.py`, `src/aw/cli.py`. Create `tests/engine/test_exclusive.py`.

**Interfaces — Produces:** `exclusive(work: WorkDir, wait: float) -> ContextManager[None]`; hết giờ thì `Busy(Refused)`.

Khoá của hệ điều hành trên `.aw/lock` (`fcntl.flock`, `msvcrt.locking`), nên tiến trình chết thì khoá tự nhả. Lấy khoá: `next`, `save`, `task start|done|record`, `sync`, `redo`, `reopen`, `repro`, `exception`, các lệnh của người, `person`. Không lấy: `status`, `show`, `guard`, `knowledge`, `run`. Các lệnh chờ 30 giây; `person` chờ 5 giây.

- [x] **Step 1: Viết test hỏng**

```python
def test_the_second_waits_then_gives_up(tmp_work: WorkDir) -> None:          # giữ khoá ở một tiến trình con
    with held_by_a_child(tmp_work), pytest.raises(Busy): 
        with exclusive(tmp_work, 0.2): pass

def test_a_killed_holder_leaves_no_lock(tmp_work: WorkDir) -> None: ...       # kill tiến trình con rồi lấy được ngay

def test_a_person_typing_while_the_agent_works_is_told_so(...) -> None:
    found = person.command(work, "aw", "Q-1 30 phút", "/aw Q-1 30 phút", "s1")   # khoá đang bị giữ
    assert not found.go_on
    assert found.text == "aw · CHƯA ghi: agent đang chạy một lệnh. Bấm Esc rồi gõ lại: /aw Q-1 30 phút"

def test_reading_does_not_wait(...) -> None: ...                                # `aw show` chạy được khi khoá bị giữ
```

- [x] **Step 2–4:** FAIL → viết → PASS; suite; `mypy`. Kiểm thêm: không lệnh nào lấy khoá hai lần trong một tiến trình (chạy cả suite với `wait=0`).
- [x] **Step 5:** Commit `SP10a: khoá khi ghi`.

### Task 6: Nối vào Claude Code

**Files:** Modify `src/aw/adapters/claude.py`, `src/aw/cli.py`, `src/aw/guard.py`, `tests/engine/test_adapter_claude.py`, `test_adapter_install.py`, `test_guard_shell.py`.

**Interfaces — Consumes:** `person.command`, `person.stop`, `Answer`. **Produces:** `claude.person(stdin_text: str) -> str`; `PERSON_COMMANDS: Dict[str, str]` (đường dẫn → nội dung) cho `aw.md`, `aw-approve.md`, `aw-reject.md`.

| Sự kiện | `Answer` | JSON |
|---|---|---|
| `UserPromptExpansion` | `go_on=True`, có chữ | `{"systemMessage": text}` |
| | `go_on=True`, `""` | `{}` |
| | `go_on=False` | `{"decision": "block", "reason": text}` |
| `Stop` | `None` | `{}` |
| | `go_on=False` | `{"decision": "block", "reason": text}` |
| | `go_on=True` | `{"systemMessage": text}` |
| lỗi bất kỳ, `UserPromptExpansion` | | chặn: `aw · CHƯA ghi gì: engine lỗi (…). Xem \`aw show\` ở terminal.` |
| lỗi bất kỳ, `Stop` | | `{}`: không bao giờ giữ agent lại vì engine lỗi |

Việc được tìm theo `CLAUDE_PROJECT_DIR`, như `aw guard`. Ngoài worktree của một việc: lệnh của người bị chặn với câu `aw · mở phiên ở worktree của việc rồi gõ lại`, còn `Stop` trả `{}`. Lệnh khác ba tên trên (kể cả `/aw-next`) → `{}`. Hook `UserPromptExpansion` kết bằng `|| exit 2` như hook cũ; hook `Stop` thì không. Cả hai có `"timeout": 600`.

Ba file lệnh có `disable-model-invocation: true`. Thân của `aw.md` là vòng lặp của `/aw-next`, mở đầu bằng `Lời của người: "$ARGUMENTS"`; bước `human` đổi thành: “dừng; in nguyên văn, trong một khối ```text ở cuối câu trả lời, những gì `python3 aw/aw.py show --package` in ra”. `aw-approve.md` và `aw-reject.md` trỏ tới cùng vòng lặp đó. `show --package` in `pending.render`.

- [x] **Step 1: Viết test hỏng.** Mỗi dòng của bảng JSON một test; `systemMessage` không bao giờ có `\n` (thử với mọi câu trả lời ở Task 4). Thêm:

```python
@pytest.mark.parametrize("command", ["aw person --format claude", "python3 aw/aw.py person --format claude", "python aw/aw.py  person"])
def test_the_agent_cannot_speak_for_the_person(command: str) -> None:
    found = shell_rule(command)
    assert isinstance(found, Deny) and "chỉ hook gọi" in found.reason

@pytest.mark.parametrize("tool, tool_input", [("Skill", {"skill": "aw-approve", "args": "D25F"}),
    ("Bash", {"command": "claude -p '/aw-approve D25F'"}), ("Write", {"file_path": ".aw/person/x.json", "content": "{}"}),
    ("Write", {"file_path": "docs/aw/x/approvals.json", "content": "[]"})])
def test_every_known_way_to_forge_a_mark_is_denied(...) -> None: ...

def test_a_broken_engine_never_holds_the_agent(monkeypatch: ...) -> None:       # person.stop ném lỗi
    assert json.loads(claude.person(stop_event())) == {}
```

- [x] **Step 2–4:** FAIL → viết → PASS; suite; `mypy`. `test_settings_is_one_hook_on_every_tool` sửa thành ba hook.
- [x] **Step 5:** Commit `SP10a: nối vào Claude Code`.

### Task 7: Đi trọn một việc trên `.pyz`, đo thời gian, tài liệu

**Files:** Modify `tests/engine/test_e2e.py`, `docs/guide/claude-code.md`, `docs/specs/SP5a-adapter.md` (§5.3, §5.5), `PROGRESS.md`, `docs/decisions.md`.

- [x] **Step 1:** Kịch bản e2e `test_e2e_person_only_by_hooks`: một việc từ `plan` tới gói đường lui ở `deploy`; mọi lời của người là JSON `UserPromptExpansion` đưa vào `aw person`, không dùng `e2e_driver.py`. Có một lần đổi yêu cầu, một mã cũ bị từ chối, một lần duyệt không mã. Khẳng định: mọi dấu có `by.via == "claude"`.
- [x] **Step 2:** Đo trên `.pyz`, mỗi thứ 10 lần, lấy trung vị: `Stop` khi không chờ người (đích ≤ 1 giây), `/aw` (≤ 5 giây), duyệt gói báo cáo (≤ 15 giây). Không đạt thì ghi số đo vào plan và báo người, không tự nới đích.
- [x] **Step 3:** `docs/guide/claude-code.md`: ba lệnh, một phiên mẫu dán từ e2e, mục “khi hook hỏng thì gõ ở terminal thế nào”, và giới hạn chống giả của spec §5.2.
- [x] **Step 4:** `python tools/build.py --out dist/aw.pyz`, rồi e2e với `-n auto`: PASS; hai lần dựng cùng sha256. Commit.

**Số đo (2026-12-25, `.pyz`, WSL2, 6 nhân, máy rảnh, trung vị 10 lần):**

| Đo | Trung vị | Đích |
|---|---|---|
| `Stop`, không chờ người, ngay sau lệnh `aw` (chưa có cache) | 1,73 s | ≤ 1 s — **không đạt** |
| `Stop`, không chờ người, bước đã được `aw guard` cache | 0,59 s | ≤ 1 s |
| `Stop`, có gói chờ và agent in đúng | 3,95 s | không đặt |
| `/aw`, có gói chờ | 3,96 s | ≤ 5 s |
| `/aw-approve <mã>` gói báo cáo | 5,21 s | ≤ 15 s |

Đích thứ nhất chưa đạt và không được nới: chờ người quyết. Phần vượt là lúc engine phải dựng lại bước vì các lệnh `aw` không ghi cache bước của `aw guard`.

**Đo lại (2026-12-28, D-224; chỉ dòng `Stop`, không chờ người, chưa có cache, trạng thái `implement` đang chờ agent làm; `.pyz` dựng từ HEAD trước và sau sửa; 12 lần xen kẽ):** trước sửa trung vị **1,75 s** (lớn nhất 1,91 s), sau sửa **0,94 s** (lớn nhất 1,02 s). Đích ≤ 1 giây đạt theo trung vị, biên hẹp. Hai dòng `Stop` có gói chờ, `/aw` và `/aw-approve` chưa đo lại, nên số cũ vẫn là số cũ.


### Task 8: Phiên thật, người gõ

Đây là lần đầu ba lệnh chạy ở phiên tương tác, vì người đã bỏ qua phần thử tay trước plan (D-214). **SP10a chưa đóng khi chưa xong task này.**

**Xong 2026-12-29 (D-242):** người tự gõ bằng `v2.0.0.dev13`, bản ghi `docs/trial/demo/2026-12-29-SP10a-nguoi-go-that.md`. Bản ghi thiếu số lượt hỏi, xem và đối chiếu bốn vướng W-1; D-242 nêu rõ các phần chưa chứng minh.

- [x] **Step 1:** Người chọn một việc nhỏ có thật, `aw start` trên bản dựng mới, mở phiên ở worktree. Làm theo `docs/trial/QUY-TRINH-demo-phong-van.md`, lần này engine là thật.
- [x] **Step 2:** Ghi P1–P4 vào `docs/specs/SP10-poc.md`. P3 chỉ để biết cho SP10d.
- [x] **Step 3** (P1 đạt nên không phải dừng)**:** P1 không đạt thì dừng: người dùng tiếp lệnh terminal (không mất gì, vì các lệnh cũ còn nguyên), và xem lại D-211.
- [x] **Step 4:** Bản ghi ở `docs/trial/demo/`: số lượt quyết, hỏi, xem; bốn vướng 1–4 của W-1 có xuất hiện lại không. Ghi `D-NNN` đóng SP10a hoặc việc còn lại; sửa `PROGRESS.md`.

## Self-review

- **Phủ spec:** §5.1 (Task 3, 6), §5.2 (Task 2, 4, 6), §5.3 (Task 1, 2, 4), §5.4 phần mở đầu bằng mã (Task 3), §5.6 phần gói cần mã (Task 1, 4), §5.8 phần của lát này (Task 2–7), §9 (Task 8). §5.4 phần còn lại là SP10b, §5.5 và §5.7 là SP10c, merge bằng mã là SP10d.
- **Tên dùng chung:** `Item`, `Package`, `code_of`, `current`, `render`, `Reply`, `Answer`, `approve`, `reject`, `decide`, `command`, `stop`, `who`, `exclusive`, `Busy`, `claude.person`.
- **Review Focus:** 1 → Task 4; 2 → Task 2; 3 → Task 4, 6; 4 → Task 3; 5 → Task 5.
