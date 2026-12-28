# Dùng với Claude Code

Bản này viết cho người dùng engine `aw` trong Claude Code. Adapter chỉ **chặn trước và chỉ đường**; kết quả vẫn do các
bước kiểm của engine quyết (engine vẫn chạy khi không có Claude Code).

## Vòng làm việc

1. Một lần cho mỗi repo: `aw init`, điền `aw/repo.md`, `aw approve declaration`, merge nhánh `aw/setup`. `aw init` ghi cả
   `.claude/commands/aw-start.md` (lệnh `/aw-start`) và `aw/aw.py` vào nhánh đó, để team review cùng lúc.
   - Đổi dòng `- Engine:` (ghim bản engine mới) thì phải `aw approve declaration` ở **nhánh đích** TRƯỚC khi
     `aw start` việc mới: cổng lời khai của việc đọc dấu ở điểm xuất phát của nó, dấu commit
     trên nhánh việc không đếm. Việc nào đã start trước khi duyệt mà **chưa merge** thì duyệt ở đích rồi `aw sync`
     (đổi điểm xuất phát của việc, việc chấm lại từ `plan`), hoặc xoá worktree + nhánh việc rồi `aw start` lại. Việc
     **đã merge** thì không cần: `deploy` và `operate` chạy tiếp dù engine đang chạy khác dòng `Engine` ở điểm xuất
     phát — xem `docs/guide/sau-khi-merge.md`.
   - Chi tiết cài đặt (lấy `aw.pyz` lần đầu, sha256) và bảng lỗi thường gặp: `docs/guide/cai-dat-va-loi.md`.
2. Ở checkout chính, mở Claude Code và gõ `/aw-start <YYYY-MM-DD-tên> --target <nhánh>`. Nó chạy `aw start` rồi dặn:
   “Mở phiên agent mới ở `<worktree>` rồi gõ `/aw-next`.” Hook chỉ nạp lúc một phiên bắt đầu, nên phải mở phiên mới.
3. Trong phiên ở worktree, gõ `/aw <việc bạn muốn>` (hay `/aw-next` nếu việc đã có nguồn). Agent lặp: `python3 aw/aw.py next` → làm → `python3 aw/aw.py save`. Tới bước
   chờ người, nó dừng và in **gói đang chờ bạn**. Lệnh engine trong lệnh của agent luôn là
   `python3 aw/aw.py <lệnh>`: `aw` trần ở `PATH` có thể là bản engine khác.
4. Bạn quyết ngay trong phiên bằng ba lệnh ở mục dưới. `/aw-approvals` liệt kê các việc đang chờ bạn. Các lệnh “chỉ người”
   ở terminal (`aw approve …`, `aw answer …`) vẫn dùng được; agent không gõ thay.
5. Sau khi báo cáo rà được duyệt: `deploy` (quyết phát hành, merge) rồi `operate` (theo dõi bản phát hành). Trình tự
   từng bước, thông báo của engine, và khi nào cần `aw sync`: `docs/guide/sau-khi-merge.md`.

## Ba lệnh của bạn trong phiên

| Gõ | Để |
|---|---|
| `/aw` | xem gói đang chờ bạn |
| `/aw <mã> <lời>` | quyết một mục: `/aw Q-1 30 phút`, `/aw FIND-1 sửa`, `/aw DEC-1 B vì …`, `/aw REQ-2 chỉ nhận chữ số` (đổi yêu cầu), `/aw rủi ro cao`, `/aw phát hành không: chưa cần`, `/aw tiếp` |
| `/aw <lời>` không mở đầu bằng mã | giao việc: trước khi bạn duyệt work item, lời thành nguồn của bạn; sau đó chỉ gửi cho agent |
| `/aw-approve [mã]` | duyệt cả gói đang chờ |
| `/aw-reject <lý do>` | trả gói lại; không có gói nào chờ thì rút lần duyệt gần nhất |

- **Giao việc.** Trước khi bạn duyệt work item, lời sau `/aw` không mở đầu bằng mã được ghi đúng từng chữ thành một nguồn
  của bạn, như `aw source add` ở terminal; nói thêm lần nữa là thêm một nguồn. Câu hỏi thì không ghi; lời dưới ba chữ không ghi
  trừ khi kết thúc bằng dấu chấm. Số di động, email… bị che theo `## PII masking` của lời khai, và bạn thấy đúng chữ đã lưu.
  Muốn nói chuyện với agent mà không ghi gì thì gõ thường, không qua `/aw`.
- Chữ bạn gõ được engine đọc ngay lúc bạn bấm Enter, trước khi agent được gọi. Ghi được thì agent làm tiếp luôn; không ghi
  được (mã sai, mã cũ, lời giống secret) thì lệnh bị chặn và bạn thấy lý do.
- **Mã** (`D25F`) là dấu vân của đúng nội dung trong gói. Nội dung đổi thì mã đổi, nên không duyệt nhầm bản cũ.
- `/aw-approve` không kèm mã chỉ có hiệu lực khi gói đó đã hiện trong chính phiên này và nội dung chưa đổi. Merge và đường lui
  luôn cần gõ mã.
- Khi có gói chờ, agent phải in nó nguyên văn ở cuối câu trả lời; engine đối chiếu từng chữ lúc agent dừng và bắt in lại một
  lần nếu thiếu. Vẫn thiếu thì bạn thấy một dòng bảo gõ `/aw`.
- Muốn gõ khi agent đang chạy một lệnh: nếu thấy “agent đang chạy một lệnh” thì bấm Esc rồi gõ lại.
- **Câu hỏi không bị ghi.** Sau một mã, lời kết thúc bằng `?`, bắt đầu bằng “tại sao”, “vì sao”, “sao”, “giải thích”, hay (từ hai
  chữ trở lên) kết thúc bằng “gì”, “vậy”, “nào”, “sao”, “không”, “chưa”, “đâu”, “đâu rồi” được coi là câu hỏi: agent trả lời, không
  ghi gì. Đúng là câu trả lời thì gõ lại, thêm dấu chấm ở cuối: `/aw Q-1 không cần gì.`
- “ok”, “duyệt”, “đúng rồi”, “giữ nguyên” sau mã một yêu cầu hay quyết định không đổi gì: duyệt thì gõ `/aw-approve`. Chọn phương
  án thì phải có `vì`: `/aw DEC-1 B vì <lý do>`.
- **Trả lại phải gõ hai lần.** Lời đổi một yêu cầu, quyết định hay task qua `/aw` chưa ghi ngay: engine nói sẽ trả lại gì, bạn gõ
  lại y hệt (ngay lệnh kế, cùng phiên) thì mới làm. Từ `implement` trở đi nó còn nói sẽ mất dấu duyệt nào.
- **Gõ không dấu cũng được** cho các từ lệnh: `/aw Q-1 giu`, `/aw FIND-1 sua`.
- **Lỡ từ chối:** khi agent chưa sửa file, gõ `/aw-approve` để xem mã, rồi `/aw-approve <mã>` để duyệt đúng bản đó.
- Việc đã merge thì không mở lại bằng `/aw` hay `/aw-reject`; muốn đổi thì mở việc mới.
- Lệnh ghi được một phần rồi mới lỗi thì bạn thấy `CHƯA ghi hết`, kèm mục đã ghi và mục chưa; gõ lại lệnh để ghi nốt.

### Một phiên mẫu

Các dòng `>` là bạn gõ; phần dưới là chữ engine trả, lấy từ kịch bản chạy tự động trên bản engine đóng gói (người được thay
bằng JSON của hook).

```text
(agent dừng và in gói ở cuối câu trả lời; engine đối chiếu từng chữ)

> /aw-approve
aw · đã duyệt gói AFB7

> /aw
aw · 2026-11-30-khoa-tai-khoan   stage: require (2/8)

CHỜ BẠN DUYỆT · một mã duyệt cả gói
  yêu cầu       REQ-1 Khoá sau 5 lần sai
                ngoài phạm vi: 1 đoạn của nguồn, lý do ở requirements.md
                rủi ro: thường (chỉ đổi luồng đăng nhập)
                Q-1 Khoá bao lâu?
                  tạm giả định: khoá 15 phút

ĐỌC Ở ĐÂU
  docs/aw/2026-11-30-khoa-tai-khoan/requirements.md
  docs/aw/2026-11-30-khoa-tai-khoan/open-questions.md

TỰ KIỂM
  ! git show c248232

GÕ TIẾP
  /aw-approve                   duyệt cả gói này
  /aw REQ-1 <điều muốn đổi>     đổi một mục
  /aw-reject <lý do>            chưa đúng, làm lại

Mã 8B8F

> /aw REQ-1 khoá sau 3 lần sai, không phải 5
aw · chưa ghi gì. Lời này sẽ TRẢ LẠI requirements: “REQ-1: khoá sau 3 lần sai, không phải 5”. Đúng ý thì gõ lại y hệt; muốn duyệt thì gõ /aw-approve.

> /aw REQ-1 khoá sau 3 lần sai, không phải 5
aw · đã từ chối `requirements`; agent gọi `aw next` để sửa theo lý do

> /aw-approve 8B8F
aw · CHƯA duyệt: mã 8B8F không phải của gói đang chờ

…engine in lại gói mới, với yêu cầu đã đổi (“REQ-1 Khoá sau 3 lần sai”) và mã A152…

> /aw-approve A152
aw · đã duyệt gói A152

…thiết kế: `/aw` rồi `/aw-approve`, cùng cách…

> /aw
aw · 2026-11-30-khoa-tai-khoan   stage: verify (6/8)

CHỜ BẠN DUYỆT · một mã duyệt cả gói
  báo cáo rà    phán quyết: merge được
                đạt: REQ-1
                máy chạy đạt: e2e (1 lượt)
  FIND-1        TSK-1 khai phần mã rộng: khớp 1 file, đổi 0 (`src/app/**`)
                duyệt gói là bỏ qua 1 mục nên sửa này; muốn sửa thì gõ: /aw FIND-1 sửa
  chấp nhận     duyệt gói này là chấp nhận kết quả. Người yêu cầu là người khác thì gõ:
                /aw chấp nhận <tên>: <lời>

ĐỌC Ở ĐÂU
  docs/aw/2026-11-30-khoa-tai-khoan/review/1.md

TỰ KIỂM
  ! python3 tests/run.py .aw/junit.xml
  REQ-1: lần sai thứ 3 thì khoá

GÕ TIẾP
  /aw-approve                   duyệt cả gói này
  /aw FIND-1 sửa                đổi một mục
  /aw-reject <lý do>            chưa đúng, làm lại

Mã CCA3

…duyệt báo cáo, rồi quyết phát hành: `/aw phát hành không: chưa cần`…

> /aw-approve
aw · CHƯA duyệt: gói này luôn cần gõ mã
(engine in lại gói ngay dưới, có mã 8BB7)

> /aw-approve 8BB7
aw · đã duyệt gói 8BB7
```

### Khi hook hỏng thì gõ ở terminal

Lệnh trong phiên bị chặn với câu “engine lỗi”, hay không có chữ nào hiện ra, thì làm ở terminal của bạn, trong worktree của
việc:

| Trong phiên | Ở terminal |
|---|---|
| `/aw` | `python3 aw/aw.py show` (hay `show --package`) |
| `/aw <việc bạn muốn>` | `python3 aw/aw.py source add <tên việc>` |
| `/aw-approve` | `python3 aw/aw.py approve <artifact>`, `confirm <mục>`, `accept`, `read-sensitive`, `set <id> <trường> <giá trị>` |
| `/aw-reject <lý do>` | `python3 aw/aw.py reject <artifact> <lý do>` |
| `/aw Q-1 …` | `python3 aw/aw.py answer Q-1` |

`show` in đúng tên lệnh và các dòng sẽ được hỏi. File hook bị mất hay sửa thì `python3 aw/aw.py adapter claude` ghi lại, rồi
mở phiên mới.

### Giới hạn chống giả

Trong worktree của việc, agent không ghi được dấu của bạn: tool `Skill` với lệnh của người, `claude -p`, `aw person` và sửa file dấu đều bị chặn.
Ngoài worktree, hay từ mã test mà agent viết, một agent cố tình vẫn giả được; mức này ngang với giả terminal, không kém hơn,
cũng không hơn. Chỉ chữ ký mới chặn được.

Ba lệnh này đã chạy bằng JSON của hook; việc người gõ tay ở một phiên tương tác thật còn đang được thử.

## Chấm và rà bằng Claude Code, không mở phiên

Mặc định mỗi lượt chấm và mỗi lượt rà chờ bạn mở một phiên agent mới. Khai ba lệnh trong `## Agent commands` của
`aw/repo.md` thì `aw next` tự chạy chúng bằng Claude Code:

```
## Agent commands
- Judge: `python3 tools/agent/claude.py judge`
- Judge isolated: `python3 tools/agent/claude.py judge-isolated`
- Review: `python3 tools/agent/claude.py review`
```

- Chép `tools/agent/claude.py` của repo engine vào repo của bạn (file chỉ cần thư viện chuẩn). Đổi lời khai thì người
  duyệt lại ở nhánh đích, như mọi phần khác.
- Cần `claude` trong `PATH` và đã đăng nhập. Đăng nhập nhập tay có thể hết hạn giữa chừng: Claude Code cảnh báo và bảo
  chạy `claude setup-token` cho việc chạy không cần người. Hết hạn thì lệnh gãy và `aw next` quay lại bảo mở phiên.
- Agent chấm và agent rà chỉ đọc được: công cụ đọc file và các lệnh shell chỉ đọc; lệnh ghi hay commit nào cũng
  không chạy được; lượt chấm cô lập không có công cụ gì. Mô hình là bản bạn đặt trong Claude Code. Trong repo có hook
  (mục "Hook chặn gì"), hook vẫn chạy cho các lượt này.
- Lệnh hỏng (sập, quá giờ, kết quả sai khuôn hai lần) thì `aw next` dừng ở bước `session` như khi chưa khai lệnh: bạn
  vẫn mở phiên tay được. Một lượt đã có kết quả bằng lệnh thì không nhận kết quả mở tay nữa.
  Từ bản engine `v2.0.0.dev11`, `aw next` chờ phiên đó và không tự chạy lại lệnh; nếu lệnh chỉ hỏng nhất thời (hết
  hạn đăng nhập, quá giờ) thì sửa xong bạn chạy `aw continue` để lệnh được chạy lại.

## Những chỗ dễ dính lần đầu

- **`implement` chạy từng task theo trình tự:** `aw task start TSK-n` → sửa mã → khai file ngoài phần `Code` của
  task ở `## Outside plan` của `change.md` → `aw task done` (engine tự commit mã của task rồi chạy cách chứng minh).
  Bỏ `task start` thì `CAP-implement-03` chặn và trừ bộ đếm lỗi.
- **Khuôn máy đọc:** ở `design.md`, gạch đầu dòng của `## Existing code` mở bằng đường dẫn trong backtick; ở
  `task-plan.md`, `Based on` chỉ nhận `DEC-n`; `Risk` và `Release` là trường chỉ người ghi, để `none` trong nháp;
  `## Performance impact` của báo cáo rà phải mở bằng `none`, kèm lý do và một con trỏ, khi không yêu cầu nào có
  `Target`. Mỗi lỗi engine đều nói rõ, sửa một lượt là xong.
- **Một phiên agent cho một checkout:** hai phiên cùng ghi một repo (một ở worktree có hook, một ở checkout chính
  không hook) ghi đè nhau; quy trình chỉ bảo vệ phạm vi của việc, không bảo vệ nhánh đích. Mở Claude Code ở checkout
  chính chỉ để `/aw-start`; mọi việc làm trong phiên ở worktree.

`aw start` ghi vào worktree `.claude/settings.local.json`, `.claude/commands/aw-next.md`, `.claude/commands/aw-approvals.md`,
`aw.md`, `aw-approve.md`, `aw-reject.md` (đã thêm vào exclude của git, nên không bị commit) và dấu vân của chúng ở `.aw/adapter/<tên>.json`.
Việc bắt đầu bằng bản engine cũ thì chạy `python3 aw/aw.py adapter claude` để có các lệnh mới. Nhánh đích chưa có
`aw/aw.py` thì không sinh `.claude/`; có rồi thì chạy `aw adapter claude`. File bị xoá hay sửa thì `aw next` cảnh báo
(không chặn); `aw adapter claude` ghi lại.

## Phát hành (`Release: yes`)

`aw` không phát hành và không hoàn tác; nó chỉ hỏi kết quả. Trước khi bắt đầu việc, `aw/repo.md` (đã duyệt, trên
nhánh đích) phải khai hai lệnh trong `## Commands`; thiếu một lệnh thì cổng trước merge không mở:

| Stage | Kind | Lệnh làm gì | `Report` |
|---|---|---|---|
| deploy | release | nhận thêm một đối số cuối là sha của commit merge, ghi `aw-release/1` | đuôi `.json`, tối đa một dòng |
| operate | signals | ghi `aw-signals/1` | đuôi `.json` |

```json
{"format": "aw-release/1", "status": "pending", "commit": "<sha đầy đủ>", "version": "v1.2.0",
 "at": "2026-12-16T08:00:00Z", "note": "..."}
```

- `status`: `pending`, `success`, `failed`, `rolled-back`. `pending` không cần trường nào khác; `success`, `failed`
  cần `commit`, `version`, `at`; `rolled-back` cần `at`, `note`.
- Bản được phát hành phải chứa commit đã merge (được thêm commit nâng phiên bản, hay gộp nhiều thay đổi).
- Lệnh không biết kết quả (mất mạng, chưa đăng nhập) thì thoát khác 0, đừng ghi `pending` hay `failed`.
- Trong vòng: ghi `Environment` và `## Rollback` → người `aw set head Release yes`, `aw confirm rollback`, merge →
  phát hành ở ngoài → `aw next` hỏi kết quả → `operate`. Người quyết hoàn tác (`aw set OPS-n Rollback yes`) thì
  việc chỉ xong khi lệnh `release` báo `rolled-back`. Trình tự từng bước và thông báo của engine:
  `docs/guide/sau-khi-merge.md`.

## Hook chặn gì

`aw guard` chạy trước mọi lệnh gọi tool trong worktree của một việc. Hai hook nữa (`UserPromptExpansion`, `Stop`) chỉ phục vụ
ba lệnh của bạn; agent không gọi được `aw person`.

| Tool | Luật |
|---|---|
| Đọc file, tìm file, tool không đụng gì | cho |
| Ghi file | `plan`…`breakdown`, `deploy`, `operate`: chỉ `.aw/draft/<tên>/`. `verify`: chỉ `review/<n>.md` trong đó. `implement`: nháp và mã. Phiên chấm, phiên rà: thêm file kết quả `.aw/judge/<tên>/<lượt>.result.json` mà gói bảo ghi. Không bao giờ: `.claude/`, `aw/`, `docs/aw/`, `.git/`, `.aw/` |
| Bash | một lệnh đơn (không `;` `&` `|` `>` `<` `$` backtick, ngoặc, xuống dòng ngoài nháy): `aw …`, `python3 aw/aw.py …`, hoặc `git status`/`diff`/`log`/`show`. Lệnh dự án đi qua `aw run -- <lệnh>` |
| WebFetch | chỉ URL nằm dưới `Ref` của một nguồn trong `## Sources`, hay `Where` của `## Extra sources` |
| WebSearch, MCP, tool mới | chặn, trừ khi `## Agent tools` mở |
| Skill | chỉ `aw-next`, `aw-approvals`; skill khác như tool mới |
| Subagent | cho; tool của subagent chịu cùng luật |

Khi máy đang chờ người, chỉ còn đọc và lệnh `aw`. Lời từ chối luôn là một câu chỉ cách làm đúng; agent làm theo.
`aw guard` gãy thì từ chối và nói rõ (không bao giờ cho qua).

## Mở thêm tool: `## Agent tools`

Mục không bắt buộc của `aw/repo.md`; đổi nó thì người duyệt lại như mọi phần khác. Engine đọc lời khai ở **điểm xuất phát của
việc**, nên sửa `aw/repo.md` trong worktree của việc không có tác dụng. Với việc đang chạy: sửa trên nhánh đích, `aw approve declaration`,
đẩy lên `origin`, rồi `aw sync` ở việc đó (việc quay về `plan`).

```
## Agent tools

| Stage | Tool |
|---|---|
| design | WebSearch |
| all | mcp__context7__* |
```

`Stage` là một stage hay `all`; `Tool` là tên tool, được `*` ở cuối. Mục này chỉ mở `WebSearch` và các tool MCP/plugin;
không mở được ghi file, `shell` hay `fetch`.

## Giới hạn

- Hook chỉ nạp lúc phiên bắt đầu; dấu vân chỉ cho biết file còn nguyên, không chứng minh phiên đã nạp.
- Nếu lệnh hook không khởi động được (không có `python3`, thiếu `aw/aw.py`), Claude Code **chặn tool** (POC 5), nên không có chuyện tool chạy không có hook. `aw start` vẫn không sinh `.claude/` khi thiếu `aw/aw.py`, để người biết lý do ngay từ đầu.

## Ví dụ trọn luồng

Ví dụ đi từ một repo vừa cài `aw` đến lúc một việc đã bắt đầu. Các lệnh và kết quả ở đây đã chạy thật trên `aw.pyz` của `v2.0.0.dev8` trong một repo thử. Phần sau khi người duyệt lời khai (`/aw-next` đến khi việc `done`) mô tả theo vòng làm việc ở trên; chưa chạy lại từ đầu đến cuối trong tài liệu này.

**1. Cài (một lần cho repo).** Theo mục [Cài đặt](cai-dat-va-loi.md#cài-đặt). Với repo thử, `python3 aw.pyz init` in ra:

```text
- đã tạo aw/repo.md (nhánh `aw/setup`)
- đã commit aw/aw.py (nhánh `aw/setup`)
- đã commit .claude/commands/aw-start.md (nhánh `aw/setup`): `/aw-start` cho Claude Code
- chạy engine ở repo này bằng `python3 aw/aw.py <lệnh>` (lấy đúng bản đã ghim ở `Engine`)
```

Lệnh tự điền dòng `- Engine:`; các chỗ `TODO` trong `aw/repo.md` thì người điền.

**2. Đưa nhánh cài vào nhánh đích.** Sau khi duyệt và merge `aw/setup` (xem bước 5 của mục Cài đặt), chuyển sang nhánh đích và merge:

```bash
git checkout main
git merge aw/setup
```

**3. Bắt đầu một việc.** Ở nhánh đích, `python3 aw/aw.py start 2026-12-20-demo --target main` in ra:

```text
đã tạo việc 2026-12-20-demo, nhánh `aw/2026-12-20-demo`
worktree: <repo>.aw/2026-12-20-demo
điểm xuất phát đề xuất: b1118897e19e534191ef9a1015d802dd9e1beb3c (nhánh đích `main`)
mở phiên agent mới ở <worktree> rồi gõ `/aw-next` (hook chỉ nạp lúc phiên bắt đầu)
làm tiếp trong worktree đó: `aw next`
```

Mã băm điểm xuất phát thay đổi theo repo. `<repo>.aw/` nằm cạnh repo, không nằm trong repo.

**4. Xem bước kế tiếp.** Trong worktree, `python3 aw/aw.py next` dừng ở giai đoạn `plan` và báo người phải làm gì:

```text
step: human
work: 2026-12-20-demo
stage: plan

không có lời khai ở điểm xuất phát và không có bản nào đã duyệt trong lịch sử; cài bằng `aw init`, rồi người chạy `aw approve declaration` và merge. Người duyệt chạy `aw approve declaration` (trên nhánh đích) rồi merge

- declaration
```

Đây là lúc người phải làm: lời khai chưa được duyệt ở nhánh đích thì agent không đi tiếp. Lệnh `aw next` vẫn thoát mã 0; nó chỉ dừng và chỉ đường.

**5. Người duyệt lời khai.** Ở nhánh đích, người chạy `python3 aw/aw.py approve declaration` trong terminal của mình, rồi chạy lại `python3 aw/aw.py next` trong worktree.

**6. Phần còn lại.** Từ đây, mở phiên agent mới ở worktree, gõ `/aw-next`. Agent chạy lặp `next` → làm → `save` như mục 3 ở trên, và dừng ở mỗi bước cần người. Khi người cần gõ lệnh, `/aw-approvals` liệt kê các lệnh và các dòng sẽ được hỏi, theo thứ tự. Việc đến `done` khi mọi giai đoạn đạt. Nếu `Release: yes`, việc còn đi qua `deploy` và `operate` (xem mục Phát hành ở trên).
