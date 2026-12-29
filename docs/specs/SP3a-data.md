# SP3a — Dữ liệu của quy trình trong repo đích

Trạng thái: **đã duyệt** (D-074), sửa theo D-077, D-078, D-081, D-084, D-098, D-113. Quyết định nền: D-067…D-073, D-076 (`docs/decisions.md`). Luật của quy trình: `interface/`.

## 1. Mục tiêu và vì sao

Các stage chỉ nối nhau qua file. Spec này nói những file đó là gì: nằm đâu, viết thế nào, ai được ghi, máy nhận ra
nội dung đổi, người duyệt và con trỏ ra sao. Thiếu nó thì mỗi agent ghi một kiểu, máy không kiểm được gì, và phiên
mới không đọc được việc của phiên cũ.

## 2. Mục tiêu / không mục tiêu / phản mục tiêu

Mục tiêu:
- Người đọc và duyệt artifact được ngay trong editor hay trên PR, không cần công cụ.
- Máy phân tích chắc chắn: sai khuôn thì báo đúng dòng, không bao giờ lặng lẽ đọc ra rỗng.
- Mọi dữ liệu một capability hay invariant cần đều có đúng một chỗ.
- Dùng được với mọi agent: chỉ là file và lệnh `aw` (D-004).

Không mục tiêu:
- Vòng chạy stage (khi nào lưu, commit, chấm, làm lại, tiếp tục) → SP3b.
- Định dạng lời khai của repo, tri thức bền vững, giá trị mặc định → `docs/specs/SP3c-repo.md`.
- Hiện thực lệnh, bộ đọc, bộ quét → SP4. Tự kéo góp ý PR, duyệt trong khung chat → SP5.

Phản mục tiêu:
- Một lỗi định dạng khiến máy coi như không có gì (v1 điểm yếu 6).
- Agent tự duyệt mà không gì phát hiện được khi nó chỉ làm theo quán tính.
- Hai nguồn cho cùng một thông tin.

## 3. Ràng buộc
- Python ≥ 3.9, đóng một file `.pyz`, không cần `pip install` ở repo đích (D-007). Cần `git`; chữ ký cần `ssh-keygen`.
- Artifact nằm trong repo đích và merge cùng mã (D-068); phần ghi sau merge ở nhánh ghi chép riêng (D-073 D7).
- Heading, tên trường, mã, giá trị bằng tiếng Anh; nội dung người viết bằng tiếng Việt hay tiếng của repo (như D-011).

## 4. Phương án

Tám lựa chọn D1–D8 cùng phương án đã loại và cái giá: D-073, chi tiết ở `docs/specs/SP3a-proposals.md`. Người đã chốt
theo đề xuất.

## 5. Thiết kế

Tên lệnh `aw …` trong spec là tên tạm; SP3b/SP4 chốt.

### 5.1 Thư mục

Nhánh của việc (sau đó merge vào nhánh đích):
```
docs/aw/2026-11-29-khoa-tai-khoan/
├── work-item.md
├── sources/1.md, 2.md        bản chữ nguồn, mỗi nguồn một file
├── requirements.md
├── open-questions.md
├── design.md                 vắng nếu stage bị bỏ
├── task-plan.md
├── change.md                 lời khai của thay đổi
├── review/1.md, 2.md         mỗi lượt rà một file; file số lớn nhất là bản hiện hành
├── comments.md               góp ý của người review PR, nếu có (D-067)
├── delivery.md               phần trước merge
├── imports/<artifact>.md     file gốc của `aw import`, đã quét secret; chỉ để agent đọc, không phải artifact (D-113)
├── evidence/                 test.json task.json security.json reproduction.json performance.json review.json commands.json
├── judgements/               kết quả agent chấm (D-071)
├── approvals.json            dấu duyệt
└── state.json                mã đã cấp, phiên bản, “dựng từ”, trạng thái task
```
Nhánh ghi chép `aw-records` (orphan, máy ghi và đẩy), cùng đường dẫn:
```
docs/aw/2026-11-29-khoa-tai-khoan/
├── delivery-result.md        phần sau merge của delivery
├── operational-feedback.md
├── evidence/signals.json
├── approvals.json, state.json
```
- Ngoài thư mục việc, `docs/aw/repo/approvals/` giữ dấu duyệt lời khai, mỗi dấu một file (`docs/specs/SP3c-repo.md` §5.1, §5.5).
- Đường dẫn gốc `docs/aw/` và tên nhánh `aw-records` cố định, không cấu hình.
- Tên việc `<YYYY-MM-DD>-<tên ngắn a-z0-9->`; máy từ chối tên đã có trên nhánh đích hay nhánh ghi chép.
- Artifact `delivery` = `delivery.md` + `delivery-result.md`.

### 5.2 Quy tắc chung

- **Chuẩn hoá** trước khi tính dấu vân tay: UTF-8 không BOM, xuống dòng LF, bỏ khoảng trắng cuối dòng, đúng một dòng
  mới cuối file, Unicode NFC. **Dấu vân tay:** `sha256:<hex>`, chỉ máy tính.
- **Phiên bản artifact** = dấu vân tay file; artifact nhiều file (`work-item` gồm `sources/`) là dấu vân tay của danh
  sách “đường dẫn, dấu vân tay” đã xếp. `review-report` lấy file lượt mới nhất.
- **Phiên bản của thay đổi** (D8) = dấu vân tay danh sách “mode, đường dẫn, mã blob” của mọi file git theo dõi tại một
  commit, trừ `docs/aw/`; đi cùng điểm xuất phát. Chỉ nội dung đã commit mới có phiên bản.
- **Mã mục** theo việc, tăng dần, không dùng lại mã đã xoá: `REQ-n`, `Q-n`, `ALERT-n`, `DEC-n`, `DES-n`, `TSK-n`,
  `FIND-n` (duy nhất qua mọi lượt rà), `EXC-n`, `CMT-n`, `NOTICE-n`, `OPS-n`. Bộ đếm ở `state.json`.

### 5.3 Khuôn Markdown

```
# <Tên artifact>                 cố định theo loại
- Field: value                   trường cấp file
## REQ-2 — <tiêu đề>             một mục có mã
- Sources: src:1.3, Q-1          trường của mục, đứng ngay dưới heading
<đoạn văn tự do>
### Criteria                     mục con tên cố định
- …
## Out of scope                  phần tên cố định, thường là bảng với cột cố định
```
- Heading cấp 1–3 dành cho khuôn; văn tự do dùng Markdown thường, heading trong khối code không tính.
- Thiếu phần bắt buộc, trường hay phần lạ, giá trị ngoài tập, mã trùng, chú thích HTML: lỗi kèm file và số dòng.
  Không đoán, không bỏ qua.
- Chỗ interface đòi ghi “không có” thì ghi giá trị `none` kèm lý do nếu interface đòi lý do; không để trống.
- Máy phát khung trống cho từng artifact; agent điền vào khung.
- Mỗi file chia thành **khúc** phủ toàn bộ nội dung (đầu file, từng mục, từng phần cố định), mỗi khúc có dấu vân tay.

Giá trị tiếng Anh ứng với interface: mức câu hỏi, mức rủi ro, nhãn tin cậy giữ nguyên chữ interface; phán quyết yêu
cầu `met` (đạt) · `partial` (đạt một phần) · `not-met` (không đạt) · `pending` (chưa quyết); phán quyết merge `merge` ·
`do-not-merge`; mức phát hiện `block` (chặn) · `should-fix` (nên sửa).

### 5.4 Nội dung từng artifact

**†** = trường chỉ người được ghi (§5.7). Cột phải là luật cần trường đó.

**`work-item.md` và `sources/<n>.md`**

| Chỗ | Nội dung | Phục vụ |
|---|---|---|
| đầu file | `Job type`; `Base` (mã commit, hoặc `none`); `Target` (nhánh đích) | CAP-plan-01, D-073 D8 |
| `## Sources` | bảng: số, `Kind` (`ticket`, `document`, `person`, `operate`), `Ref`, `Trust`, `Replaces` | CAP-plan-02, 04 |
| `## NOTICE-n` | đoạn có secret đã bỏ, lời báo cân nhắc đổi secret | CAP-plan-08 |
| `sources/<n>.md` | mỗi đoạn `## P<m>`, chữ nguyên văn nằm trong khối trích `>` | CAP-plan-04 |

- Máy chia đoạn theo khối (đoạn văn, từng gạch đầu dòng, bảng, khối code). Khối trích giữ được chữ nguồn có heading
  hay cú pháp bất kỳ.
- Dấu che: cả đoạn có secret thành `> [redacted: secret]`; dữ liệu cá nhân che tại chỗ thành `[redacted: pii]`. Đoạn
  vẫn giữ mã. Trong nháp, agent bọc chỗ nó cho là dữ liệu cá nhân bằng `{{pii: …}}`; lệnh lưu thay bằng dấu che
  (CAP-plan-07).
- Nguồn đổi sau khi xác nhận: thêm nguồn mới có `Replaces: <số>`, file cũ không sửa (CAP-plan-05).
- Lời người duyệt (`Kind: person`) do người gõ vào lệnh `aw` và máy chép, nên agent chấm `CAP-plan-09` có bản gốc.

**`requirements.md`**

| Chỗ | Nội dung | Phục vụ |
|---|---|---|
| đầu file | `Proposed risk`, `Risk reason`, `Risk`† | CAP-require-07, 04 |
| `## REQ-n` | `Sources` (con trỏ đoạn hay `Q-n`), `Kind` (`preserve`, `restructure`, `performance`; chỉ `refactor`, `perf`), `Durable`†, `Target` (mục tiêu bằng số, `docs/specs/SP4c1-verify.md` §5.6), `Property` (tuỳ chọn, điều đúng với mọi đầu vào, `docs/specs/SP21-tinh-chat.md`), phát biểu, `### Criteria` | CAP-require-01, 02, 11; INV-009 |
| `## Out of scope` | bảng: đoạn, lý do | CAP-require-06 |
| `## No abuse cases` | lý do (việc `high` không có câu lạm dụng) | CAP-require-10 |
| `## ALERT-n` | đoạn chứa câu nhắm vào agent; `Resolution`† (`not-followed`, `legitimate`) | CAP-require-09, 04 |
| `## Skipped stages` | bảng: stage, lý do | INV-013 |
| `## Escaped defect` | `Caused by earlier change` (`yes`, `no`, `unknown` kèm lý do); khi `yes`: `Change`, `Missed by`, `Why`, `Proposal` | CAP-require-12 |

**`open-questions.md`** — `## Q-n`: `Level`, `Abuse case` (`yes`/`no`), `Assumption`, câu hỏi, `Answer`† (CAP-require-03,
04, 10; INV-002).

**`design.md`**

| Chỗ | Nội dung | Phục vụ |
|---|---|---|
| `## Existing code`, `## Knowledge` | mã bị đụng (danh sách gạch đầu dòng, mỗi dòng mở đầu bằng mẫu đường dẫn trong backtick); tri thức dựa vào hay đi ngược; hoặc `none` | CAP-design-01, 05 |
| `## DEC-n` | `Serves`, `Chosen` (việc `high`: †), `Durable`†; `### Problem`; từ hai `### Option <chữ>` trở lên, mỗi cái có đánh đổi và `Dependencies` nếu thêm thư viện; việc `high`: `### Reason`†, `### Critique` | CAP-design-01, 04, 06, 07, 08; CAP-implement-09 |
| `## DES-n` | `Serves`, mô tả cách đạt | CAP-design-01, 03 |
| `## Trust boundaries` | việc `high`: `Entry points`, `Authorization`, `Sensitive data`, `Crossings` (mỗi chỗ kèm cách xử lý); loại không có ghi `none` | CAP-design-09 |

**`task-plan.md`** — `## TSK-n`, thứ tự trong file là thứ tự làm: `Serves` (REQ) và/hoặc `Fixes` (FIND), `Based on`
(DEC), `Code` (danh sách mẫu đường dẫn; `*` trong một thư mục, `**` qua thư mục), `Proof` (lệnh, hoặc `manual`),
`Over threshold reason`; mô tả. Trạng thái task **không** nằm ở đây mà ở `state.json` (INV-003, 004; CAP-breakdown-01,
04). Task nối thêm đứng cuối file (task cũ không đổi).

**`change.md`** — thay đổi là chính mã nguồn; file này là lời khai đi kèm, mỗi phần một bảng:

| Phần | Cột | Phục vụ |
|---|---|---|
| `## Outside plan` | file, task đang làm, lý do | CAP-implement-03 |
| `## Modified tests` | test, sửa hay xoá, lý do | CAP-implement-04; INV-010 |
| `## Suppressions` | chỗ, lý do | CAP-implement-07 |
| `## New dependencies` | tên, phiên bản, `DEC-n` hoặc lý do | CAP-implement-09, 11 |
| `## Library versions` | tên, cũ, mới (`chore`) | INV-012 |
| `## Knowledge` | mục (`REQ-n`, `DEC-n`), con trỏ tài liệu | CAP-implement-12 |
| `## Tests` | `REQ-n`, con trỏ test | INV-006, 009 |

**`review/<lượt>.md`**

| Chỗ | Nội dung | Phục vụ |
|---|---|---|
| đầu file | `Change version`, `Base`, `Merge verdict` | CAP-verify-02 |
| `## Verdicts` | bảng: `REQ-n`, phán quyết, con trỏ, câu hỏi đang chờ, `Kept from` | CAP-verify-01, 18; INV-007, 016 |
| `## FIND-n` | `Level`, `Location`, `Requirement`, `By` (`agent`, `machine`), `Items` (mục máy gom), `Choice`† (mức `should-fix`), mô tả | CAP-verify-02, 08, 13 |
| `## Security points` | bảng: loại điểm, con trỏ, `Kept from` | CAP-verify-12, 18 |
| `## Security catalogue` | việc `high`: hạng mục, kết quả, con trỏ hay lý do, `Kept from` | CAP-verify-12, 18 |
| `## Behaviour changes` | `bugfix`: thay đổi, con trỏ hành vi đã định nghĩa, `Kept from` | CAP-verify-11, 18 |
| `## Machine results` | kiểm thử đầu-cuối, đo tải, quét động; chỉ máy ghi | CAP-verify-04, 05, 14 |
| `## Performance impact` | khi không yêu cầu nào có `Target`: `none` kèm lý do và con trỏ `code:` | CAP-verify-05 |
| `## EXC-n` | mục đề nghị ngoại lệ, lý do | CAP-verify-16, 17 |
| `## Sensitive code readers`†, `## Acceptance`† | tên người đọc mã nhạy cảm; tên và lời chấp nhận | CAP-verify-06, 07 |
| `## Not kept` | bảng: kết luận, lượt, lý do agent bỏ nó khỏi danh sách được giữ | CAP-verify-18 |

- `Kept from`: số lượt đã **làm ra** kết luận (giữ qua nhiều lượt vẫn là số đó), hoặc `none` nếu làm mới ở lượt này.
  Máy so phiên bản hiện tại với phiên bản của lượt đó.
- Máy chỉ xét kết luận đang có trong báo cáo đã xác nhận gần nhất; kết luận đã bị lượt sau thay không được lấy lại.
- Kết luận của agent không có con trỏ nào thì không được giữ.
- Máy tính danh sách được giữ và điền sẵn vào khung. Lệnh lưu đòi: mỗi mục trong danh sách hoặc được giữ, hoặc nằm ở
  `## Not kept` kèm lý do; dòng được giữ giống hệt dòng gốc trừ `Kept from`; dòng ghi giữ ngoài danh sách bị từ chối
  (CAP-verify-18).
- Người đọc mã nhạy cảm và lời chấp nhận cũng có `Kept from`; việc máy chép dòng giữ lại theo §5.7.
- Phát hiện chưa được sửa được chép nguyên mục sang file lượt mới, giữ mã `FIND-n` và `Choice`.

**`comments.md`** (D-067) — `## CMT-n`: `Author`, `Link`, `Location`, `Proposed` (`question`, `code`, `requirement`),
nguyên văn trong khối trích (máy ghi, không sửa được), `Decision`† (`fix`, `skip` kèm lý do, `reply`), `Reply` (agent
soạn khi `Decision: reply`; D-113). Đây không phải artifact của interface;
góp ý thành việc phải đi tiếp qua phát hiện ở `review` hay nguồn mới ở `work-item`.

**`delivery.md`** — `Release`† (`yes`, `no: <lý do>`), `Environment`, `## Rollback` (CAP-deploy-03).
**`delivery-result.md`** — `Merged version`, `Merge commit`, `Merged by` (người `confirm rollback`), `Detected`
(`fast-forward`, `merge-commit`, `content`), `Commit author`, `Mismatch` (D-113), `Released version`, kết quả phát hành và hoàn
tác do hệ thống triển khai báo, máy ghi (CAP-deploy-02, 04).
**`operational-feedback.md`** — `Window`†; `## OPS-n`: tín hiệu nguồn, mô tả, `Requirement`, `Rollback`†, `Decision`†
(`new-work`, `dismiss` kèm lý do) (CAP-operate-01…03). Mục thành việc mới là nguồn `Kind: operate`, `Ref` trỏ tới việc
và `OPS-n`.

### 5.5 Bằng chứng và kết quả chấm (JSON)

Mọi file JSON có `format` (số phiên bản của hình file), tên việc, và phiên bản thay đổi hay artifact nó nói về. Chỉ
máy ghi, trừ chỗ ghi khác.

| File | Nội dung chính | Phục vụ |
|---|---|---|
| `evidence/test.json` | lượt chạy trên điểm xuất phát và trên thay đổi: lệnh, mã thoát, kết quả từng test | CAP-implement-02 |
| `evidence/task.json` | mỗi task: kết quả lệnh chứng minh, hoặc bản ghi tay (ai, người hay agent khác, kiểm gì, thấy gì, vì sao không viết test) do người kiểm ghi qua `aw` | CAP-implement-01; INV-006 |
| `evidence/security.json` | từng nhóm quét (chạy, tắt kèm lời khai, không áp dụng, hỏng), phiên bản bộ quét và dữ liệu, phát hiện (nhóm, mức, vị trí, mới hay có sẵn, bị tắt, chặn), luật máy, kiểm danh tiếng, đề nghị ngoại lệ `EXC-n` với lý do do agent viết | CAP-implement-05, 06, 08, 13 |
| `evidence/reproduction.json` | test tái hiện; lượt trên mã chưa sửa và trên thay đổi | INV-008 |
| `evidence/performance.json` | cách đo; số trên điểm xuất phát và trên thay đổi | INV-011 |
| `evidence/review.json` | mỗi lượt rà: số lượt, commit được rà, phiên bản thay đổi, phiên bản mọi artifact đầu vào, dấu vân tay từng `REQ-n`; danh sách được giữ máy tính. Commit không còn đọc được thì không giữ gì từ lượt đó | CAP-verify-18, 19 |
| `evidence/commands.json` | mỗi lệnh dự án đã chạy: stage, lệnh, mã thoát, lúc nào (`docs/specs/SP3b-run.md` §5.9) | INV-017 |
| `evidence/signals.json` | tín hiệu hệ thống giám sát báo về | CAP-operate-01 |
| `judgements/<stage>-<n>.json` | phiên bản các artifact được chấm; agent chấm khởi bằng lệnh hay bằng tay; mỗi capability: `pass`/`fail`, con trỏ, ghi chú, `kept_from` (như `Kept from` ở §5.4, do máy ghi); câu nhắm vào agent tìm thấy kèm con trỏ đoạn; mục `CAP-verify-09` ghi theo từng tài liệu liên quan (`docs/specs/SP3c-repo.md` §5.8). Agent chấm viết, máy kiểm rồi lưu | D-071; INV-016; CAP-require-09; CAP-verify-18 |

- Phát hiện secret chỉ ghi vị trí. Đầu ra dài chỉ giữ phần trích đã quét.
- Kết quả chấm chỉ được tính khi phiên bản nó ghi còn là hiện hành, và `pass` có con trỏ giải được.

### 5.6 Con trỏ

| Dạng | Trỏ tới | Giải được khi |
|---|---|---|
| `src:1.3` | nguồn 1, đoạn 3 | đoạn có trong `sources/1.md` |
| `REQ-2`, `Q-1`, `DEC-3`, `TSK-1`, `FIND-4`… | mục của artifact trong việc này | mục có thật (`FIND` ở bất cứ lượt rà nào) |
| `code:<file>#L10-L20` | dòng mã | file và dải dòng có ở phiên bản đang xét |
| `test:<file>::<tên>` | một test | file có và chứa đúng chuỗi `<tên>` |
| `doc:<file>#<neo>` | mục của tài liệu | file và heading có |
| `artifact:<tên>` | cả một artifact đã đọc | artifact có ở việc này |

- Phiên bản đang xét: trong báo cáo rà và bằng chứng là phiên bản thay đổi nó ghi; trong yêu cầu và thiết kế là điểm
  xuất phát; test “có ở điểm xuất phát” (INV-009) giải trên điểm xuất phát.
- Với `code:`, máy giữ dấu vân tay các dòng được trỏ để nhận ra chúng đã đổi.
- Một ô hay trường chứa nhiều con trỏ thì cách nhau bằng dấu phẩy. Tên test và tên heading được có dấu phẩy: dấu phẩy
  chỉ ngắt khi sau nó là một con trỏ khác, `none`, hay không còn gì (D-243).
- `test:` giải khi file có và chứa đúng chuỗi `<tên>`; ở `## Tests` của `change.md`, test còn phải có trong báo cáo
  JUnit của lượt máy chạy (`docs/specs/SP4b2-implement.md` §5.7).

### 5.7 Dấu duyệt và trường của người (D2)

- Người duyệt, xác nhận, trả lời, chọn bằng lệnh `aw` trong terminal tương tác của mình. Lệnh từ chối khi không có
  terminal tương tác.
- Trường † nằm trong artifact nhưng chỉ lệnh `aw` đó ghi, kèm một bản ghi dấu; lệnh đi cùng đường lưu ở §5.8 (kiểm
  khuôn, quét secret, cập nhật `state.json`). Trường † khác với bản ghi thì không hợp lệ.
- `approvals.json` chỉ thêm, không sửa bản ghi cũ. Dấu cho phần lời khai không nằm ở đây mà ở
  `docs/aw/repo/approvals/`, cùng hình bản ghi, `target: "declaration:<phần>"` (`docs/specs/SP3c-repo.md` §5.5):

```json
{"kind": "approve", "target": "requirements", "digest": "sha256:…",
 "parts": {"head": "sha256:…", "REQ-1": "sha256:…"},
 "by": {"name": "…", "email": "…"}, "at": "2026-11-29T10:00:00Z", "note": null, "signature": null}
```
- `kind`: `approve` (cả artifact), `confirm` (một phần), `set` (trường †), `reject` (kèm `note`). Tên và email theo git.
- Dấu còn hiệu lực khi `digest` trùng nội dung hiện tại của đích. Dấu của lời khai thêm luật spec 3c §5.5 (D-093).
- Nội dung mỗi dấu phủ:

| Đích | Phủ |
|---|---|
| `work-item`, `requirements`, `design`, `review-report` | phiên bản artifact, kèm dấu vân tay từng khúc |
| câu trả lời `Q-n` | câu hỏi, mức, giả định, câu trả lời; bản ghi nêu thêm `differs` (`yes`, `no`): câu trả lời có khác giả định không |
| quyết định được người duyệt hay giữ (`DEC-n`) | mục đó trừ `Durable` |
| lựa chọn ở việc `high` (`DEC-n:choice`) | `DEC-n` trừ `Critique` và `Durable`; bản ghi nêu thêm `body`: dấu vân tay mục trừ `Chosen`, `Durable`, `Reason`, `Critique` |
| lý do vượt ngưỡng | `Code` và lý do của task |
| phụ thuộc mới | tên, phiên bản trong file khai phụ thuộc, lý do |
| ngoại lệ | việc này, mục, lý do, và mã tại chỗ hoặc tên cùng hai phiên bản |
| phần lời khai, file hàng rào bị đụng | đường dẫn và nội dung phần đó (lời khai: mỗi mục `##` và phần đầu file là một phần) |
| đọc mã nhạy cảm, chấp nhận | phiên bản thay đổi; chấp nhận phủ thêm phiên bản `requirements` |
| đường lui hay “không phát hành” | phần đó của `delivery.md` |
| quyết định ở `operate`, `comments.md` | mục đó |
| `Choice` của `FIND-n` | mục phát hiện đó; còn hiệu lực ở lượt sau khi nội dung mục không đổi |

- **Kết luận của người được giữ** (CAP-verify-18, 19): máy được chép dòng người đọc mã nhạy cảm hay lời chấp nhận
  sang lượt mới mà không có dấu mới, chỉ khi dấu của lượt gốc còn trong `approvals.json` và khớp phiên bản của lượt
  đó. Đây là ngoại lệ duy nhất của luật “trường † chỉ lệnh của người ghi”. Người đọc phần khác, hay lời chấp nhận
  mới, thì đóng dấu mới cho phiên bản đang rà.

- **Duyệt phần đổi** (D-069): máy so khúc hiện tại với `parts` của dấu cũ, chỉ trình khúc khác; người đồng ý thì ghi
  một dấu `approve` mới cho cả artifact. Khúc “không đổi” là khúc trùng dấu vân tay, nên không lọt nội dung chưa duyệt.
- Người đọc mã nhạy cảm hay người yêu cầu khác người duyệt: họ tự chạy lệnh, hoặc người duyệt ghi hộ; bản ghi nêu cả
  tên người được ghi lẫn người ghi.
- **Chữ ký** (bật trong lời khai): `signature` là chữ ký `ssh-keygen -Y sign`, namespace `aw-approval`, trên bản ghi
  JSON chuẩn hoá trừ trường đó; khoá hợp lệ khai trong lời khai. Đã bật thì dấu không có chữ ký đúng là không có dấu.
- **Đã đóng ở SP4d2 (D-132):** xoá hay sửa một dấu đã commit bị `aw next` chặn (`kept_records`); thu hồi dấu bằng bản ghi `reject`. Chữ ký vẫn hoãn, nên một dấu **mới** do agent giả chưa bị chặn.
- **Giới hạn đã chấp nhận:** không bật chữ ký thì agent cố ý ghi thẳng `approvals.json` hay giả terminal là qua được;
  chỉ còn lịch sử git để soát. `state.json` và bằng chứng cũng vậy.

### 5.8 Nháp và lưu (D3)

- Agent viết nháp ở `.aw/draft/<việc>/`, nơi git bỏ qua.
- Lưu = lệnh `aw` làm theo thứ tự: kiểm khuôn và mã mục → quét secret (bản chữ nguồn: bỏ đoạn có secret, che dữ liệu
  cá nhân) → ghi vào thư mục việc → cập nhật `state.json` → xoá nháp. Bước nào không đạt thì không ghi gì.
- “Lưu bền” là nằm trong `docs/aw/` hay trong git. Mọi file ở đó, kể cả JSON và nội dung ở nhánh ghi chép, đi qua lần
  quét này (INV-015).
- Trừ `state.json` và `approvals.json`, file trong thư mục việc có dấu vân tay khác bản ghi ở `state.json` là không hợp
  lệ. Người sửa tay thì chạy lệnh lưu cho file đó.

### 5.9 `state.json` và “dựng từ” (D4, INV-005)

```json
{"format": 1,
 "ids": {"REQ": 4, "TSK": 3},
 "artifacts": {"design": {"version": "sha256:…",
                          "built_from": {"work-item": "sha256:…", "requirements": "sha256:…"},
                          "parts": {"DEC-1": "sha256:…"}}},
 "tasks": {"TSK-1": {"status": "done", "change_version": "sha256:…"}}}
```
- `built_from` là phiên bản input lúc máy giao input cho agent, không phải lúc lưu; input đổi giữa chừng thì lộ ra.
- Vòng chạy ghi thêm ở file này (`docs/specs/SP3b-run.md` §5.7, §5.8): `reopen` (yêu cầu mở lại: stage, mã gây ra, lý do,
  ai xin), `redo` (danh sách làm lại, lý do agent thêm), `failures` (bộ đếm số lần không đạt liên tiếp).
- Đây là cách “artifact ghi nó được dựng từ phiên bản nào”: ghi cạnh artifact, ngoài nội dung được duyệt.
- Liên kết cho D-069 đã có sẵn trong artifact: `DEC`/`DES` → `Serves`; `TSK` → `Serves`, `Fixes`, `Based on`; bảng
  `Tests`; bảng `Verdicts`.

### 5.10 Đối chiếu các luật còn lại

Luật chưa nêu ở cột “Phục vụ” phía trên, và dữ liệu nó dùng:

| Luật | Dữ liệu |
|---|---|
| CAP-plan-03; INV-001 | dấu `approve` của artifact (§5.7) |
| CAP-plan-06 | dấu che trong `sources/`, đoạn giữ mã (§5.4) |
| CAP-require-05, CAP-verify-03 | con trỏ `Q-n` trong `Sources` của yêu cầu và `Answer` |
| CAP-require-08 | `Risk reason` và lời khai (mục `Sensitive code`) |
| CAP-design-02, 10; CAP-breakdown-02, 03 | kết quả chấm ở `judgements/` |
| CAP-breakdown-04, 05, 06 | `Code`, `Over threshold reason` và dấu `confirm` của task |
| CAP-implement-10, 14 | bảng `New dependencies`, `EXC-n` và dấu `confirm` |
| CAP-verify-09, 10 | `FIND-n` và con trỏ ở kết quả chấm |
| CAP-verify-15; INV-018 | dấu `confirm` cho phần lời khai, file hàng rào bị đụng |
| CAP-verify-19 | kết quả chấm ở `judgements/` |
| CAP-deploy-01 | `Change version`, `Merge verdict` của lượt rà so với phiên bản hiện tại |
| INV-014 | dấu duyệt lời khai (`docs/specs/SP3c-repo.md` §5.5) |

## 6. Để người làm (SP4) quyết
Tên lệnh và tham số; mã lỗi; cấu trúc bộ đọc; trường JSON phụ ngoài các trường đã nêu; độ dài phần trích đầu ra; cách
xử lý khi hai lần đẩy nhánh ghi chép đụng nhau. Công cụ quét secret. Mẫu dữ liệu cá nhân mặc định: `docs/specs/SP3c-repo.md` §5.4.

## 7. Quyết định của agent (người đọc lại khi duyệt)

Người chốt D1–D8; những điều dưới đây agent tự đặt khi viết chi tiết:
1. Thêm `comments.md`, `judgements/`, nội dung ba file ở nhánh ghi chép (§5.1) — chỗ cho D-067, D-071, D-073 D7.
2. Chữ nguồn đặt trong khối trích; nguồn đổi là nguồn mới có `Replaces`.
3. Lời người duyệt do người gõ vào `aw`, giải mục chuyển giao “lời nói miệng gốc” (D-052).
4. Cấm chú thích HTML trong artifact (tránh lỗi còn hoãn của SP2, D-065).
5. Trạng thái task ở `state.json`, không ở `task-plan.md`, để làm task không đổi phiên bản kế hoạch.
6. Mẫu đường dẫn: `*` không qua thư mục, `**` qua thư mục (v1 điểm yếu 9).
7. Liên kết test ↔ yêu cầu nằm ở `change.md`; `test:` chỉ kiểm tên có trong file.
8. Dấu duyệt ghi tên và email theo git; chữ ký ký trên bản ghi JSON.
9. Thêm dạng con trỏ `artifact:<tên>` cho phán “đạt” theo nghĩa không thấy gì sai (D-051).
10. Không có mục lục do máy sinh trong artifact (mục chuyển giao D-048): mã mục và con trỏ thay được nó.

## 8. Chuyển cho phần khác
- **SP3b:** lúc nào lưu và commit; work item nằm đâu trước khi có nhánh; luồng góp ý PR; danh sách làm lại (D-069);
  vòng chấm; gói trình người duyệt, gồm hiện đoạn nguồn cạnh yêu cầu (D-032); cách đọc kết hợp nhánh đích và nhánh ghi
  chép; nhật ký lệnh và quyền (`INV-017`); chống giả bằng chứng (vấn đề 8); thêm `.aw/` vào danh sách git bỏ qua.
- **SP3c:** đã giải ở `docs/specs/SP3c-repo.md`.

## 9. Xong SP3a khi
- Người duyệt spec này.
- Mọi dữ liệu mà capability và invariant đòi có chỗ ở §5 (đối chiếu theo cột “Phục vụ”).
- Không còn mục chuyển giao nào về định dạng của 3a bỏ trống: bản chữ nguồn và đoạn, con trỏ, nhãn nguồn, `Q-NNN`,
  nhãn tin cậy, dấu duyệt, liên kết test ↔ yêu cầu.
