# SP5a — Adapter Claude Code: `aw guard`, hook, lệnh `/aw-*`

Trạng thái: **đã duyệt** (D-155). Quyết định nền: D-004, D-122…D-125, D-127, D-153. Kết quả POC: `docs/specs/SP5a-poc.md`
(gộp vào §3 và §4 dưới đây). Luật: `interface/overview.md` mục “Quyền theo stage”, `INV-017`, SP3b §5.9.
Khung đã có: SP4 (`loop.py`, `work.py`, `runner.py` và `aw run`, `declaration.py`, wrapper `aw/aw.py` của SP4d4).

## 1. Mục tiêu và vì sao

Hiện nay agent tự lái `aw` bằng cách đọc gói của `aw next`. Không có gì ngăn nó chạy lệnh hay ghi file ngoài quyền của
stage. Engine chỉ phát hiện **sau đó**, khi so cây làm việc ở `next`/`save` (SP3b §5.9). Các lệnh không qua `aw` và
truy cập mạng thì không bị phát hiện (giới hạn đã chấp nhận). Ở lần thử `aw-trail`, agent gõ `yes` thay người
(D-149), nên chưa ai thấy agent làm việc trong vòng có người thật.

SP5a đưa engine vào Claude Code, sao cho:
- agent làm một việc trong worktree của việc đó chỉ bằng `/aw-next`;
- hook gọi `aw guard` và chặn **trước khi chạy** mọi lệnh gọi tool ngoài quyền, kèm lời chỉ cách làm đúng;
- người duyệt ở terminal của mình; `/aw-approvals` in sẵn lệnh và các dòng sẽ được hỏi.

**Xong lát này** (D-153 mục 5): một lần thử trên repo thật thứ hai, trong đó người gõ mọi lệnh “chỉ người” và agent chỉ
dùng `/aw-next`. Kết quả ghi vào plan.

## 2. Mục tiêu / không mục tiêu / phản mục tiêu

Mục tiêu:
- Luật nằm trong engine (`aw guard`), không phụ thuộc agent nào. Phần riêng của Claude Code chỉ là việc đổi khuôn JSON
  vào/ra và các file sinh ra (D-004, D-122).
- `aw start` sinh `.claude/` trong worktree mới; `aw next` kiểm dấu vân của các file đó (D-123 điểm 4, D-125 mục 4).
- Ba lệnh: `/aw-start`, `/aw-next`, `/aw-approvals` (D-124, D-125).
- Lời khai có thể cho thêm tool theo stage (D-123 điểm 3 và 5).

Không mục tiêu:
- Subagent `aw-judge`, `aw-reviewer` cho bước `session` (SP5b, D-126). Ở SP5a, bước `session` dừng và bảo người mở
  phiên mới (D-125 mục 2).
- Duyệt trong khung chat: POC 1 cho thấy lệnh `!` không là terminal (D-124 A giữ nguyên).
- Sandbox `Bash`: POC 4 cho thấy nó tắt im lặng khi thiếu `bwrap`/`socat`. Mạng bên trong `aw run` vẫn là giới hạn đã
  chấp nhận (D-123 điểm 3).
- Skill theo stage, adapter Cursor, `/aw-bootstrap` (D-125 mục 5, D-127 mục 2).
- Lời khai tự thêm lệnh `Bash` vào danh sách cho phép (D-122: xét lại sau lần thử).
- Góp ý PR, hệ thống ticket (SP6, D-127 mục 1).

Phản mục tiêu:
- Hook thành lớp chặn duy nhất. Lần so cây làm việc ở `next`/`save` vẫn quyết định (D-004): xoá hook đi thì quy trình
  vẫn đúng, chỉ mất phần chặn trước.
- Agent đóng được dấu duyệt, sửa trường †, hay sửa chính hook của nó mà không bị phát hiện.
- Một lời từ chối không nói cách làm đúng.
- `aw start` sửa `.claude/settings.json` hay file khác mà team đã commit.
- Mã lõi của engine có nhánh riêng cho Claude Code ngoài module adapter.

## 3. Ràng buộc

- Như SP4a §3: Python ≥ 3.9, chỉ thư viện chuẩn, `mypy --strict`, giữ được tính chạy trên Windows (đường dẫn, nháy).
- Hook chạy ở **mỗi** lần gọi tool, nên `aw guard` phải nhanh. Nó không chạy lệnh dự án, không chạy checker; chỉ đọc
  `state.json`, lời khai và tính stage như `loop.peek` (không ghi gì). Người làm đo thời gian trên repo thử và ghi
  vào plan.
- Engine ở repo đích chạy qua wrapper `aw/aw.py` (SP4d4); hook gọi đúng wrapper đó, không phụ thuộc `aw` có trong
  `PATH`.
- Đầu vào của hook là dữ liệu do agent viết: không tin. `aw guard` không bao giờ ném lỗi ra ngoài vì đầu vào sai; đầu
  vào sai thì từ chối.
- Những gì POC cho biết về Claude Code 2.1.346:
  - hook `PreToolUse` sửa được lệnh bằng `updatedInput` khi trả `permissionDecision: "allow"`;
  - lời từ chối (`permissionDecisionReason`) tới agent nguyên văn, sau tiền tố `PreToolUse:<Tool> hook error:`, và
    agent coi đó là một lỗi tool;
  - lệnh gọi tool của subagent cũng đi qua hook;
  - hook và subagent chỉ được nạp lúc **bắt đầu phiên**, ở thư mục mở phiên;
  - ở auto mode, sửa một lệnh trong lượt có nhiều lệnh song song làm các lệnh còn lại của lượt đó phải gọi lại.

## 4. Phương án

| Chỗ | Chọn | Đã loại, và vì sao |
|---|---|---|
| Lệnh `Bash` | (C) một lệnh đơn, không có toán tử shell ngoài nháy; chỉ `aw …` và `git status/diff/log/show` có danh sách cờ cấm, buộc `--no-textconv --no-ext-diff` bằng `updatedInput` (D-122; POC 2 cho thấy làm được) | (A) danh sách cấm: không bao giờ đủ; (B) cho phép theo tên lệnh đầu: các bẫy `find -exec`, `git -c`, `textconv`; (D) chỉ `aw`: phải thêm lệnh xem diff/log vào lõi |
| Duyệt của người | terminal của người; `/aw-approvals` chỉ đọc và in lệnh (D-124 A; POC 1) | duyệt trong chat bằng mã: yếu hơn terminal thật, lệch với chữ ký của SP4d2; mở terminal mới: khác nhau theo hệ điều hành |
| Nơi đặt hook | `.claude/settings.local.json` của worktree, do `aw start` sinh và exclude (D-125 mục 4) | `.claude/settings.json` của team: sửa file đã commit, áp cho cả người không dùng `aw` |
| Mạng | `WebFetch` chỉ tới nguồn đã ghi; `WebSearch` chặn trừ khi lời khai cho; không dùng sandbox (D-123; POC 4) | sandbox `Bash` theo tên miền: tắt im lặng khi thiếu gói hệ thống |
| Tool lạ (MCP, plugin) | chặn, trừ khi lời khai liệt kê cho stage (D-123 điểm 5) | cho mặc định: một MCP có thể ghi hay gọi mạng không qua luật nào |
| Hook gãy | `aw guard` lỗi thì từ chối (đóng) | cho qua khi lỗi (mở): một lời khai hỏng tắt mọi lớp chặn |

## 5. Thiết kế

### 5.1 `aw guard`

Lệnh mới của engine, không phải lệnh “chỉ người”. Agent không gọi nó; hook gọi nó.

`aw guard --format claude` đọc JSON của hook `PreToolUse` ở stdin, rồi in JSON trả lời ở stdout. Nó luôn thoát 0;
lời từ chối nằm trong JSON. Lõi là một hàm không biết gì về Claude Code:

```
decide(tool, input, cwd) -> Allow | Deny(reason) | Rewrite(new_input)
```

Module adapter (`aw/adapters/claude.py`, tên tạm) chỉ đổi JSON của Claude Code sang `(tool, input, cwd)` và ngược lại.
Tên tool của Claude Code (`Bash`, `Edit`…) được ánh xạ sang **loại** trung tính trong adapter: `read`, `write`,
`shell`, `fetch`, `search`, `subagent`, `inert`, `other`. Lõi chỉ biết các loại đó.

**Trả lời.** `Deny` in `permissionDecision: "deny"` kèm lý do; `Rewrite` in `allow` kèm `updatedInput`. `Allow`
thường **không trả quyết định nào** (JSON `{}`): một `allow` tường minh sẽ làm Claude Code bỏ qua hệ thống quyền
của chính nó (các quy tắc `ask`…) với mọi lệnh gọi không bị chặn (I4, D-159).

**Tìm việc.** Từ `cwd`, `aw guard` tìm gốc worktree và nhánh. Nhánh là `aw/<tên>` thì đó là worktree của việc
`<tên>`; nó đọc `state.json` và tính bước như `loop.peek`. Ngoài worktree của một việc thì cho qua mọi thứ: hook chỉ
được sinh vào worktree (§5.2), nên trường hợp này chỉ gặp khi agent `cd` ra ngoài, mà `cd` đã bị luật `shell` chặn.

**Khi máy chờ người** (bước `human`, `stuck` hay `done`): chỉ cho loại `read`, `inert` và lệnh `aw`. Lời từ chối:
“Máy đang chờ người. Dừng lại, chạy `aw show` và in cho người các lệnh cần gõ.” Ở bước `done` thì nói việc đã xong và bảo chạy `aw next` (D-243).

**Đường dẫn được bảo vệ, ở mọi stage** (D-123 điểm 4). Không loại `write` nào được đụng tới:
- `.claude/**`;
- `aw/**` (lời khai, wrapper);
- `docs/aw/**` (artifact đã lưu, dấu duyệt, bằng chứng; chỉ ghi qua `aw save`);
- `.git/**`;
- `.aw/**`, trừ thư mục nháp của chính việc này (`.aw/draft/<tên>/`) và file kết quả mà gói chấm, gói rà bảo phiên khác ghi
  (`.aw/judge/<tên>/<lượt>.result.json`, đúng tên lượt có thật; D-223). `aw save` vẫn là chỗ quyết kết quả có được nhận không.

**Luật theo loại tool** (bảng quyền của `overview.md`, D-123):

| Loại | Luật |
|---|---|
| `read` (đọc, tìm file) | cho (đọc không tính là chạy lệnh) |
| `inert` (tool của harness không đụng file, tiến trình, mạng: danh sách việc, hỏi người, tìm tool…) | cho; danh sách nằm trong adapter |
| `write` | `plan`…`breakdown`, `deploy`, `operate`: chỉ trong `.aw/draft/<tên>/`. `verify`: chỉ bản nháp `review/<n>.md`. `implement`: nháp và mã, trừ đường dẫn được bảo vệ. File ngoài phần `Code` của task vẫn cho ghi, vì đó là việc khai `Outside plan` mà engine kiểm (`CAP-implement-03`, D-123 điểm 2) |
| `shell` | luật C ở §5.1.1 |
| `fetch` | chỉ tới URL bắt đầu bằng `Ref` (http/https) của một nguồn **do người thêm**: dòng có `Kind` là `person` (chỉ `aw source add` tạo được) hay `operate` (chỉ `aw start --ops` tạo được), hay `Where` của `## Extra sources` trong lời khai; dòng agent tự ghi được (`ticket`, `document`…) không cấp quyền gì (I2, D-159); so theo scheme, host và tiền tố đường dẫn |
| `search` (tìm trên web) | chặn, trừ khi `## Agent tools` cho stage này (§5.4) |
| `subagent` | cho; mọi lệnh gọi tool của subagent đi qua cùng hook nên chịu cùng luật (POC 2) |
| `other` (MCP, plugin, tool mới) | chặn, trừ khi `## Agent tools` cho stage này. Riêng tool `Skill` với đúng `aw-next` hay `aw-approvals` là `inert`: hai lệnh đó chỉ nạp một đoạn hướng dẫn (D-223) |

#### 5.1.1 Luật `shell` (C, D-122)

1. Tách lệnh theo luật của POSIX shell (`shlex`). Bị từ chối nếu ngoài nháy có `;`, `&`, `|`, `>`, `<`, `$`,
   backtick, `(`, `)` hay xuống dòng, hoặc nếu không tách được.
2. Cho chạy `aw …`, `python3 aw/aw.py …` và `python aw/aw.py …` (đúng wrapper của repo, đường dẫn tương đối). Lệnh
   `aw` “chỉ người” vẫn tự từ chối khi không có terminal (POC 1).
3. Cho chạy `git status`, `git diff`, `git log`, `git show`:
   - không được có cờ nào trước tên lệnh con (`-c`, `-C`, `--git-dir`…);
   - cờ cấm: `--output`, `-o`, `--ext-diff`, `--textconv`, và mọi cờ có `=` mang tên đó;
   - với `diff`, `log`, `show`, nếu thiếu thì thêm `--no-textconv --no-ext-diff` bằng `Rewrite` (POC 2).
4. Mọi lệnh khác bị từ chối kèm lời chỉ cách làm đúng:
   - lệnh của dự án: “Dùng `aw run -- <lệnh>`. Nó chỉ chạy lệnh mà lời khai cho ở stage này.”;
   - `find`, `sed`, `awk`, `rg`, `less`…: “Dùng tool đọc file / tìm file của harness.” Từ D-225 thì `ls`, `cat`, `head`, `tail`, `wc`, `grep`,
     `stat`, `pwd` được chạy (chỉ đọc với mọi cờ), và `aw …` trần được viết lại thành `python3 aw/aw.py …` khi repo có wrapper;
   - `cd`: “Mỗi việc chạy ở thư mục worktree của nó; không đổi thư mục.”

Mọi lời từ chối viết thành **một câu chỉ dẫn** (POC 2: agent đọc nó như một lỗi tool). Lời từ chối không chứa giá trị
nào giống secret (`INV-015`): đường dẫn và lệnh được in qua `pointers.shown`.

#### 5.1.2 Khi `aw guard` gãy

Mọi ngoại lệ trong `aw guard` thành `Deny`: “`aw guard` không chạy được (<lý do ngắn>). Dừng lại và báo người; người
chạy `aw next` ở terminal để xem lỗi.” Không bao giờ cho qua khi gãy.

Giới hạn: luật “gãy thì từ chối” chỉ giữ được khi lệnh hook khởi động được. POC 5 (D-157, `claude -p`): hook trỏ tới
file không có thì tool **bị chặn**, nên không cần ghim trình thông dịch. Vì vậy:
- lệnh hook là `python3 "$CLAUDE_PROJECT_DIR/aw/aw.py" guard --format claude || exit 2` — `|| exit 2` để wrapper
  thoát 1 (không tải được bản ghim, ghim sai…) cũng chặn tool, vì chỉ mã thoát 2 mới chặn trong Claude Code (C2, D-158);
- phiên tương tác chưa thử riêng; Task 9 kiểm lại (D-157 điểm 3).
Trường hợp ai đó xoá `aw/aw.py` giữa chừng được §5.6 bắt: file sinh ra lệch dấu vân thì có cảnh báo.

### 5.2 File do `aw start` sinh trong worktree

Sau khi tạo worktree, `aw start` ghi các file dưới đây và thêm chúng vào exclude của git (cùng chỗ `.aw/` đang được
exclude, `git.exclude`):

| File | Nội dung |
|---|---|
| `.claude/settings.local.json` | một hook `PreToolUse` với `matcher: "*"`, gọi `python3 "$CLAUDE_PROJECT_DIR/aw/aw.py" guard --format claude || exit 2` (không ghim trình thông dịch, D-157; `|| exit 2` theo C2, D-158) |
| `.claude/commands/aw-next.md` | lệnh `/aw-next` (§5.3) |
| `.claude/commands/aw-approvals.md` | lệnh `/aw-approvals` (§5.5) |

- Nếu worktree đã có `.claude/settings.local.json` hay một trong các file lệnh (vì nhánh đích đã commit chúng), `aw start`
  từ chối, không ghi đè, và nói file nào.
- Nội dung các file là văn bản cố định của engine, đóng trong `.pyz` (giữ build tái lập được).
- `aw start` in cho người câu: “Mở phiên agent mới ở `<worktree>` rồi gõ `/aw-next`.” Lý do: hook chỉ nạp lúc bắt đầu
  phiên (POC 2).
- Dấu vân: `aw start` ghi digest của từng file vào `.aw/adapter/<tên>.json`. Chỗ này nằm trong `.aw/` nên agent không
  ghi được qua hook.
- Lệnh mới `aw adapter claude` (agent và người đều chạy được) ghi lại các file và dấu vân cho worktree hiện tại. Dùng
  khi file bị xoá, hay cho việc đã tạo trước SP5a. Lệnh này không đổi gì khác.

`/aw-start` không nằm trong worktree, vì worktree chưa có khi người gọi nó. `aw init` ghi `.claude/commands/aw-start.md`
vào nhánh `aw/setup`, cùng `aw/aw.py` và `aw/repo.md` (SP4d4). Như vậy team review nó cùng phần cài đặt. Đây là file
mới, không sửa file nào team đã có; nếu file đã có thì `aw init` từ chối như với `aw/repo.md`.

### 5.3 `/aw-next`

File lệnh mỏng (D-125 mục 3): chỉ vòng lặp và luật chung; hướng dẫn theo stage vẫn nằm trong gói của engine.

1. Chạy `python3 aw/aw.py next`, đọc loại bước và gói.
2. `work` hay `fix`: làm theo gói, lưu bằng `python3 aw/aw.py save`, rồi quay lại bước 1.
3. `human`: dừng. Chạy `python3 aw/aw.py show` và in nguyên văn các lệnh người cần gõ cùng các dòng sẽ được hỏi (§5.5). Không tự gõ.
4. `session`: dừng. Bảo người mở phiên mới cho bước chấm (SP5b sẽ thay bằng subagent).
5. `stuck`: dừng, in lý do. `done`: báo xong.

Luật chung: lệnh engine luôn là `python3 aw/aw.py <lệnh>`, không `aw` trần (`PATH` có thể trỏ tới bản engine khác —
D-161 phát hiện 1); đọc file bằng tool đọc của harness, chạy lệnh dự án bằng `python3 aw/aw.py run -- <lệnh>`, không
`cd`, không sửa `.claude/`, `aw/`, `docs/aw/`. Một lời từ chối của hook là chỉ dẫn: làm theo, không tìm đường khác.
Không đặt trần vòng nào ngoài `Failure limit` của lời khai.

Từ SP10a (spec SP10 §5.2), `aw start` ghi thêm ba lệnh của người (`/aw`, `/aw-approve`, `/aw-reject`, đều
`disable-model-invocation: true`, thân là vòng lặp trên với bước `human` và `stuck` in gói bằng `aw show --package`) và hai hook
`UserPromptExpansion`, `Stop` gọi `aw person --format claude`. `aw guard` từ chối `aw person` khi agent gọi. `/aw-next` không đổi.

Từ D-225: thêm hook `UserPromptSubmit` (chặn nhiều lệnh `/aw…` dán chung), lệnh `/aw-judge` cho phiên chấm, `env` với hạn chờ 90 phút của `Bash` và
`permissions.allow` cho lệnh engine, bốn lệnh xem git, ghi nháp. Checkout chính có bộ file riêng (`install_home`): `/aw-setup`, `/aw`, `/aw-approve`. Claude Code chạy hook của checkout chính trong mọi worktree của
repo, nên hook đó mang `--home` và không trả lời gì khi phiên đứng ở nhánh của một việc.

### 5.4 Lời khai: mục `## Agent tools` (sửa SP3c §5.2)

Mục mới, không bắt buộc. Thiếu mục thì coi như bảng rỗng, nên lời khai cũ vẫn đọc được.

```
## Agent tools

| Stage | Tool |
|---|---|
| design | WebSearch |
| implement | mcp__context7__* |
```

- `Stage` là một stage, hay `all`. `Tool` là tên tool của agent; được dùng `*` ở cuối.
- Mục này nằm trong phần lời khai mà người duyệt (đổi nó thì phải duyệt lại, như mọi phần khác).
- Mục này chỉ mở cho loại `search` và `other`. Nó không mở được `write`, `shell` hay `fetch`: các loại đó có luật riêng
  ở §5.1.
- `aw init` không ghi dòng nào vào mục này. Tài liệu có ví dụ.

### 5.5 `/aw-approvals` và trình tự nhập

`/aw-approvals` chỉ đọc (D-124 mục 2):
1. chạy `python3 aw/aw.py status`;
2. với mỗi việc đang chờ người, chạy `python3 aw/aw.py show`;
3. in lệnh cần gõ và **các dòng sẽ được hỏi, theo thứ tự** (D-153 mục 3).

Phần engine của mục 3: mỗi lệnh “chỉ người” khai danh sách lời hỏi của nó ở một chỗ (cạnh `console.ask`). `aw show`
in danh sách đó dưới mỗi lệnh. Ví dụ, `aw answer Q-2` in “1. câu trả lời; 2. …; 3. gõ `yes`”. Phần này cũng giải
phát hiện 6 của D-151 cho người chạy `aw show` thẳng, không qua agent.

Từ SP10a, `aw show --package` in gói một mã, đúng từng chữ mà hook `Stop` đối chiếu (spec SP10 §5.3).

### 5.6 `aw next` kiểm dấu vân (D-123 điểm 4)

Mỗi lần `aw next`, engine so digest của các file ở §5.2 với `.aw/adapter/<tên>.json`.
- Thiếu file dấu vân thì không làm gì: việc không dùng adapter, ví dụ chạy bằng tay hay bằng agent khác.
- Có file dấu vân mà file sinh ra bị xoá hay lệch: bước vẫn đi như thường, kèm một cảnh báo (`Step.warnings`) chỉ
  cách sửa (`aw adapter claude`). Engine ghi vào bằng chứng của việc rằng lượt chạy này không có hook. Không chặn (D-004).

Giới hạn: dấu vân chỉ cho thấy file còn nguyên, không chứng minh phiên agent đã nạp hook. Điều đó không kiểm được từ
engine.

### 5.7 Các luật và tài liệu bị đụng

| Luật / tài liệu | Thay đổi |
|---|---|
| INV-017 | thêm đường chặn trước (hook) cho lệnh `shell`, `write`, `fetch`. Đối chiếu nhật ký `evidence/commands.json` giữ nguyên |
| SP3b §5.9 | câu “hook … ghi cả lệnh không qua `aw`” không cần nữa: với luật C, lệnh không qua `aw` chỉ có thể là `git` đọc, mà đọc thì không tính. Sửa câu đó, ghi nguồn D-122 |
| SP3c §5.2 | thêm mục `## Agent tools` (§5.4) |
| D-125 mục 1 | `/aw-start` không gọi tiếp `/aw-next` trong cùng phiên (§5.2; quyết định 1 ở §7) |
| D-161 phát hiện 1 | `/aw-next`, `/aw-approvals` chỉ dẫn `python3 aw/aw.py <lệnh>`, không `aw` trần (§5.3, §5.5) |
| D-123 điểm 1 | không có hook ở checkout chính trong SP5a (quyết định 2 ở §7) |
| `aw/formats/declaration.py`, `aw init`, `aw start`, `aw show` | như §5.2, §5.4, §5.5 |

### 5.8 Thử

- `decide()` thử theo bảng: mỗi loại tool × mỗi stage × có/không chờ người × đường dẫn được bảo vệ.
- Luật `shell`: mọi toán tử, nháy, cờ cấm, cờ trước tên lệnh con, các dạng gọi `aw`, `Rewrite` cho `diff`/`log`/`show`,
  lệnh không tách được.
- Adapter Claude: JSON vào/ra (allow, deny, `updatedInput`), JSON hỏng, tool lạ; `aw guard` gãy thì từ chối.
- `aw start`: sinh file, exclude, từ chối khi file đã có; `aw adapter claude`; dấu vân lệch thì cảnh báo, không chặn.
- `## Agent tools`: đọc, duyệt lại khi đổi, lời khai cũ không có mục.
- `aw show` in trình tự nhập cho mọi lệnh “chỉ người”. Có một test canh: mọi lệnh “chỉ người” đều khai trình tự của nó.
- e2e trên `.pyz`: `aw guard` đọc stdin, trả JSON, trong worktree có thật.
- Thử tay trên repo thật thứ hai (§1), có đo thời gian `aw guard`; ghi vào cuối plan.

## 6. Để người làm quyết

Cấu trúc module, tên tạm (`aw/adapters/claude.py`, `.aw/adapter/`), câu chữ của lời từ chối, danh sách tool `inert`
của Claude Code, cách so URL của `fetch`, cách lưu trình tự nhập của lệnh người.

## 7. Quyết định của agent (người đọc lại khi duyệt)

1. **`/aw-start` không gọi tiếp `/aw-next` trong cùng phiên.** Nó chạy `aw start` rồi bảo người mở phiên mới ở worktree.
   Lý do: hook chỉ nạp lúc bắt đầu phiên (POC 2). Nếu chạy tiếp trong phiên ở checkout chính thì agent làm việc mà không
   có hook. Đây là sửa D-125 mục 1; ghi thành `D-NNN` mới khi duyệt.
2. **Không có hook ở checkout chính trong SP5a.** D-123 điểm 1 muốn chặn ghi `aw/` ở đó. Muốn vậy phải ghi
   `settings.local.json` vào checkout của từng người, là file riêng của họ. Lời khai vẫn được giữ bằng dấu duyệt theo
   digest: sửa `aw/repo.md` thì mất dấu duyệt.
3. Ở `implement`, hook cho ghi mã ở mọi chỗ trừ đường dẫn được bảo vệ. Lý do: file ngoài kế hoạch hợp lệ khi đã khai,
   và chỉ engine kiểm được điều đó (D-123 điểm 2).
4. Thêm mục `## Agent tools` vào lời khai (§5.4) cho `WebSearch` và tool lạ. Mục không bắt buộc, nên lời khai cũ vẫn đúng.
5. `fetch` so URL theo tiền tố của `Ref` hay `Where`, không theo cả tên miền. Cái giá: một nguồn là trang con thì không
   mở được trang cha.
6. `aw guard` gãy thì từ chối (§5.1.2). Cái giá: engine hỏng thì agent dừng hẳn, tới khi người sửa.
7. Ba dạng gọi `aw` được cho: `aw`, `python3 aw/aw.py`, `python aw/aw.py`. Không cho đường dẫn tuyệt đối hay dạng khác.
8. `aw show` in trình tự nhập (§5.5). Đây là thay đổi lõi, nhỏ, cũng có ích khi không dùng adapter.
9. Dấu vân lệch thì cảnh báo và ghi vào bằng chứng, không chặn (D-123 điểm 4, D-004).
10. Chỉ sửa lệnh (`Rewrite`) cho `git diff`/`log`/`show`; còn lại chỉ cho hay chặn. Lý do: agent không được báo lệnh đã
    bị sửa (POC 2), nên sửa càng ít càng dễ hiểu.
11. Hook gọi trình thông dịch bằng đường dẫn tuyệt đối ghi lúc `aw start` (§5.1.2). Cái giá: đổi hay xoá Python đó thì
    phải chạy `aw adapter claude`.

## 8. Xong SP5a khi

- Người duyệt spec này và plan của nó.
- §5.8 xanh trên CI (Ubuntu, 3.x).
- `aw start` trên repo thật sinh `.claude/`; agent trong phiên mới chỉ dùng `/aw-next` đi được một việc tới `done`; người
  gõ mọi lệnh “chỉ người” ở terminal của mình; mỗi lần hook từ chối, agent làm theo lời chỉ dẫn. Ghi kết quả, kể cả số
  lần từ chối và thời gian `aw guard`, vào cuối plan.
