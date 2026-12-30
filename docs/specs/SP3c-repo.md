# SP3c — Repo đích: lời khai, cài đặt, tri thức bền vững

Trạng thái: **đã duyệt** (D-084), sửa theo D-086, D-088. Quyết định nền: D-036, D-040, D-072, D-083 (`docs/decisions.md`). Luật của quy trình:
`interface/`. Dữ liệu: `docs/specs/SP3a-data.md`. Vòng chạy: `docs/specs/SP3b-run.md`.

## 1. Mục tiêu và vì sao

3a và 3b lo phần của từng việc. Spec này lo phần sống lâu hơn một việc: repo khai gì với quy trình, mặc định là gì,
cài lần đầu ra sao, và tài liệu giải thích vì sao mã như vậy. Thiếu nó thì mọi luật dựa vào lời khai không có gì để
đọc, cài đặt thành rào cản (vấn đề 5), và tri thức bị đọc cho có (vấn đề 20).

## 2. Mục tiêu / không mục tiêu / phản mục tiêu

Mục tiêu:
- Repo mới cài được bằng một lần duyệt; chỉ phải khai thứ máy không đoán thay được.
- Mọi luật dựa vào lời khai đọc được nó bằng máy, và không luật nào tự nới được mà người không thấy.
- Agent chỉ nhận tri thức liên quan tới mã đang đụng.

Không mục tiêu: chọn công cụ quét, nguồn dữ liệu và ngưỡng danh tiếng gói, cách dò hệ sinh thái, wrapper tải engine
(SP4); gọi skill, subagent (SP5); nối hệ thống triển khai và giám sát (SP6); dựng tri thức cho repo có sẵn
(`/aw-bootstrap`, SP4/SP5).

Phản mục tiêu:
- Gõ sai một mục thì máy lặng lẽ dùng mặc định.
- Nâng engine đổi luật của việc đang làm mà không ai thấy.
- Tài liệu lệch mã nhưng vẫn được ghi là còn đúng theo thói quen.

## 3. Ràng buộc
- Như spec 3a §3. Không thư viện ngoài: không YAML; TOML cần Python 3.11.
- Phiên bản thay đổi bỏ qua `docs/aw/` (spec 3a §5.2). Vì vậy lời khai và tri thức nằm **ngoài** thư mục đó (sửa
  chúng phải làm lượt rà cũ đi), còn dấu duyệt cấp repo nằm **trong** (đóng dấu không được làm lượt rà cũ đi).
- `INV-014`: luật đọc lời khai ở điểm xuất phát, và bản được đọc luôn có dấu duyệt khớp.

## 4. Phương án

Tám lựa chọn C1–C8, người chốt theo đề xuất của agent (D-083).

| Mã | Chọn | Đã loại, và vì sao |
|---|---|---|
| C1 | một file Markdown khuôn cố định | JSON (khó viết quy ước, runbook); TOML (không có bộ đọc); nhiều file |
| C2 | bắt buộc ít, còn lại có mặc định | bắt khai hết (vấn đề 5); profile theo hệ sinh thái như v1 (thêm một lớp phải nuôi) |
| C3 | lệnh test khai kèm báo cáo JUnit XML | đọc chữ in ra (mỗi công cụ một kiểu); chỉ mã thoát (không đủ cho `CAP-implement-02`) |
| C4 | cài bằng một PR riêng, ngoài chuỗi stage | cài là một việc `chore` (nặng); gộp vào việc đầu tiên (PR lẫn hai thứ) |
| C5 | dấu duyệt cấp repo, theo từng phần | chỉ duyệt trong việc (sửa ngoài việc thì không đóng dấu được) |
| C6 | giữ tài liệu nạp theo stage; skill, subagent sang SP5 | giữ `uses` ở lõi (phụ thuộc từng harness) |
| C7 | tri thức mỗi tài liệu một file, phạm vi bằng mẫu đường dẫn | phạm vi từng mục trỏ dòng mã (người nuôi con trỏ); máy dựng ADR rồi so byte như v1 (chỗ đau nhất) |
| C8 | phán “còn đúng” phải trỏ cả tài liệu lẫn mã | chỉ trỏ tài liệu (v1 điểm yếu 21) |

## 5. Thiết kế

Tên lệnh là tên tạm; SP4 chốt.

### 5.1 File trong repo đích

```
aw/repo.md                          lời khai
aw/knowledge/<YYYY-MM-DD>-<tên>.md  tri thức bền vững
docs/aw/repo/approvals/<hex>.json   dấu duyệt lời khai, mỗi dấu một file
```
- Ba đường dẫn cố định. `repo` không phải tên việc (tên việc luôn bắt đầu bằng ngày).
- Mỗi dấu một file, tên là phần hex của dấu vân tay bản ghi, để hai nhánh cùng đóng dấu không xung đột.
- File trong `aw/` không đi qua đường lưu của việc; chúng được quét secret trước khi `aw` commit hay đóng dấu, và trong
  một việc thì được quét như mọi file của thay đổi.

### 5.2 Khuôn `aw/repo.md`

Theo khuôn Markdown của spec 3a §5.3: heading, tên trường tiếng Anh; sai khuôn báo đúng dòng.

```
# Repository declaration
- Format: 1
- Engine: <phiên bản> sha256:<hex>
## Production code
…
```
- **Mọi mục dưới đây phải có mặt**, đúng thứ tự. Thiếu hay lạ là lỗi. Mục không dùng ghi `none`; mục dùng mặc định
  ghi `default`.
- Giá trị số hay tập mặc định viết `default (<giá trị>)`; máy báo lỗi nếu giá trị trong ngoặc khác mặc định của engine
  đó. Nâng engine mà mặc định đổi thì người thấy và duyệt lại mục.
- Phần có dùng `default`: `digest` tính trên chữ của phần cộng bản liệt kê cố định các giá trị mặc định đang áp, nên
  mặc định của engine đổi thì dấu cũ hết khớp (D-093).
- Giá trị máy đọc (mẫu đường dẫn, lệnh, biểu thức, trường, ô bảng máy đọc) chỉ gồm ASCII in được. Chỗ khác từ chối
  ký tự vô hình, khoảng trắng khác U+0020, U+2800 và chữ viết phải sang trái (D-093).
- Mỗi mục `##` (và phần đầu file) là một **phần** duyệt riêng.
- Mẫu đường dẫn như spec 3a: `*` trong một thư mục, `**` qua thư mục.

| Mục | Nội dung | Khi `default` / `none` | Luật dùng |
|---|---|---|---|
| `Production code` | mẫu đường dẫn | **bắt buộc**; repo không có thì `none` | INV-012 |
| `Sensitive code` | mẫu | `none` | CAP-require-08, CAP-verify-06 |
| `Fence files` | mẫu | `none` (nháp của `aw init` điền sẵn) | INV-014, 018 |
| `Commands` | bảng §5.3 | **bắt buộc** | INV-017 |
| `Worktree setup` | mỗi dòng `- `lệnh``: cài thứ dự án cần ở một cây chỉ có file git giữ (`npm ci`). Không bắt buộc: thiếu mục thì coi như `none` | `none`: không chạy gì | D-225 |
| `Agent commands` | `Judge`, `Judge isolated` (lệnh chấm không có công cụ, cho `CAP-require-09`), `Review`: lệnh | `none`: người mở phiên mới (spec 3b §5.6) | D-071 |
| `Pull request` | `- Open: `lệnh``: lệnh mở PR theo khuôn `aw-pr/1`, engine gọi sau khi người duyệt gói `deploy`. `- Merge: `, không bắt buộc: `git`, hay `` `lệnh` `` theo khuôn `aw-merge/1`, engine gọi ngay trong lệnh duyệt gói merge của người. Không bắt buộc: thiếu mục thì coi như `none` | `none`: engine không đẩy nhánh, không mở PR, không merge | spec SP25 §4, spec SP10 §5.6 |
| `Agent tools` | bảng: stage (hay `all`), tên tool của agent (được `*` ở cuối). Không bắt buộc: thiếu mục thì coi như `none` | `none`: tool `search` và `other` bị chặn | spec SP5a §5.4, D-123 |
| `Limits` | bảng §5.4 | từng dòng `default` | CAP-breakdown-04, CAP-implement-05, CAP-verify-13 |
| `Inline suppressions` | mỗi dòng một biểu thức chính quy; dòng `default` gồm cả bộ mặc định | bộ mặc định | CAP-implement-07 |
| `PII masking` | `Masking` (`on`, `off` kèm lý do); mẫu, dòng `default` như trên | bật, mẫu mặc định | CAP-plan-07 |
| `Security scans` | nhóm tắt (kèm lý do); `Group commands` (nhóm, lệnh, báo cáo SARIF cho `sast`, `sca`, `iac`, `container`); nhóm khai thêm (tên, lệnh, báo cáo SARIF); `Dependency reputation` (`on`, `off` kèm lý do); `Dependency commands` (`list`, `check`: lệnh, báo cáo JSON) — hợp đồng ở spec SP4d1 §5.4–5.5 (D-118) | không tắt, không thêm, không lệnh (nhóm bật mà thiếu lệnh thì chặn), kiểm danh tiếng bật | CAP-implement-05, 08 |
| `Security catalogue` | bảng: hạng mục, câu hỏi | bảy hạng mục §5.4 | CAP-verify-12 |
| `Repository rules` | bảng: tên, điều phải đúng, lệnh | `none` | CAP-implement-06 |
| `Conventions` | văn tự do, mục con `###` | `none` | CAP-verify-09 |
| `Stage documents` | bảng: stage, đường dẫn | `none` | §5.6 |
| `Knowledge documents` | mẫu đường dẫn của tài liệu có sẵn | `none` | §5.7 |
| `Extra sources` | bảng: nơi, dùng để làm gì | `none` | bảng quyền theo stage |
| `Runbook` | bảng: hành động, khi nào, lệnh, nơi cần tới | `none` | bảng quyền theo stage, CAP-operate-03 |
| `Signature` | `Required` (`yes`, `no`); bảng: tên, email, khoá công khai | `no` | spec 3a §5.7 |

### 5.3 Lệnh và báo cáo

Bảng `Commands`: `Stage` (`implement`, `verify`, `deploy`), `Kind`, `Command`, `Report`.

| `Kind` | Stage | Máy đọc kết quả | Bắt buộc |
|---|---|---|---|
| `test` | `implement` | JUnit XML ở `Report` (mẫu đường dẫn) | ít nhất một |
| `e2e` | `verify` | mã thoát; JUnit XML nếu khai | ít nhất một |
| `performance` | `implement`, `verify` | JSON: danh sách `{"metric", "value", "unit"}` | khi việc cần đo |
| `mutation` | `implement` | JSON `mutation-testing-elements` (SP15) | không bao giờ |
| `dast` | `verify` | SARIF | khi việc `high` |
| `release` | `deploy` | kết quả do hệ thống triển khai báo (SP6) | khi phát hành |
| `other` | bất kỳ | mã thoát | — |

- `e2e` bắt buộc ngay từ khi cài vì `CAP-verify-04` không cho “nên merge” khi thiếu. “Hệ thống đã ghép” là gì do lệnh
  của repo quyết (thư viện có thể là test trên gói đã đóng).
- Lệnh chạy ở gốc của cây đang xét (thay đổi hay điểm xuất phát), **không qua shell**. Máy xoá file `Report` cũ trước
  khi chạy; lệnh chạy xong mà không có báo cáo là hỏng. Tên một test là `<classname>::<name>` của JUnit.
- Khớp quyền (`aw run`, `Proof` của task): lệnh phải trùng một dòng của stage; dòng kết thúc bằng ` *` cho thêm tham
  số tuỳ ý. Giới hạn: dòng rộng (như `make *`) mở quyền rộng, người duyệt chịu khi duyệt.
- `Repository rules`: lệnh in mỗi vi phạm một dòng `<file>:<dòng>: <thông điệp>`; mã thoát 0 hoặc 1 là chạy được, khác
  là hỏng. So mới/có sẵn như phát hiện quét.
- `Judge`, `Judge isolated`, `Review`, lệnh của luật repo và nhóm quét khai thêm là lệnh của công cụ; agent không chạy được qua `aw run`
  trừ khi cũng có trong `Commands`.

### 5.4 Giá trị mặc định (đóng trong engine)

| Giới hạn | Mặc định |
|---|---|
| `Max files per task` — vượt thì ghi lý do | 30 |
| `Over-declare ratio` — số file khớp chia số file đổi, vượt thì ghi phát hiện | 10 |
| `Blocking severity` — phát hiện quét mới từ mức này trở lên thì chặn | `high` |
| `Minimum package age` (số ngày) — gói mới hơn số ngày này thì chặn (`CAP-implement-08`) | 14 |
| `Minimum version age` — bản vừa phát hành trong số ngày này thì chặn | 7 |
| `Failure limit` — số lần không đạt liên tiếp trước khi dừng | 3 |

**Tắt tại chỗ** (một bộ chung mọi hệ sinh thái): `nosec`, `# noqa`, `type: ignore`, `eslint-disable`, `@ts-ignore`,
`@ts-expect-error`, `@ts-nocheck`, `NOSONAR`, `nosemgrep`, `//nolint`, `#\[allow\(`, `@SuppressWarnings`,
`gitleaks:allow`, `trivy:ignore`, `checkov:skip`, `hadolint ignore`, `\.only\(`, `\.skip\(`, `\bf(it|describe)\(`,
`\bx(it|describe|test)\(`, `@Disabled`, `@Ignore`, `pytest\.mark\.(skip|xfail)`, `t\.Skip\(`, `#\[ignore`.

**Che dữ liệu cá nhân:** địa chỉ email; số điện thoại Việt Nam (`0` hoặc `+84` và 9 chữ số; che cả khi đứng sau dấu phẩy
sau một số, D-090); số 12 chữ số (căn cước);
số thẻ 13–19 chữ số qua kiểm Luhn. Che thừa thì người sửa mẫu trong lời khai; agent vẫn tự đánh dấu chỗ khác.

**Danh mục bảo mật** (từ v1):

| Hạng mục | Câu hỏi |
|---|---|
| `Input validation / injection` | dữ liệu ngoài vào SQL, shell, mẫu, truy vấn, regex có được tham số hoá, thoát, kiểm không |
| `Authn / authz` | đường mới có kiểm đăng nhập và quyền theo yêu cầu; mã định danh lấy từ request có kiểm chủ sở hữu |
| `Sensitive data in logs` | dữ liệu cá nhân, tài chính, mã truy cập bị log, trả thừa, ghi file tạm, gửi ra ngoài |
| `Secrets / config` | secret ghi cứng; mặc định an toàn (tắt debug, CORS hẹp, TLS) |
| `Crypto` | thuật toán chuẩn, độ dài khoá, ngẫu nhiên; mã hoá tự chế, so mã truy cập không hằng thời gian |
| `SSRF / path traversal / deserialization` | URL, đường dẫn, dữ liệu giải tuần tự từ nguồn không tin cậy không giới hạn |
| `New dependencies` | có cần, còn được duy trì, có trong kết quả quét, giấy phép hợp lệ |

### 5.5 Duyệt lời khai

- `aw approve declaration` (người, terminal tương tác) hiện các phần chưa có dấu khớp — lần đầu là tất cả — cùng giá trị
  đang áp, ghi dấu cho từng phần, rồi commit `aw/repo.md` cùng các dấu.
- Dấu: bản ghi như spec 3a §5.7 với `target: "declaration:<phần>"`, `digest` của phần; chữ ký khi `Signature` bật.
- Phần lời khai được duyệt riêng ở `verify` (`CAP-verify-15`) cũng ghi vào cùng thư mục này. Dấu của file hàng rào vẫn ở
  `approvals.json` của việc.
- **Một bản lời khai là đã duyệt** khi mọi phần của nó có dấu khớp. Dấu gắn với nội dung nên lấy ở nhánh việc, điểm xuất
  phát hay đầu nhánh đích đều được. Hai nhánh sửa hai phần khác nhau thì bản gộp vẫn đã duyệt.
- Chỉ dấu **đã commit** được tính; dấu nằm ở cây làm việc mà chưa commit thì bỏ qua. Với mỗi đích, trong cây của commit
  đang xét chỉ dấu mới nhất (theo `at`) còn hiệu lực; dấu từ nhánh khác chỉ dùng cho đích mà cây đó chưa có dấu nào.
  Quay về nội dung cũ đã duyệt phải đóng dấu lại (D-093).
- Đổi `Signature` được kiểm bằng khoá của bản lời khai đã duyệt trước đó.
- Máy đọc lời khai ở điểm xuất phát. Bản đó có phần chưa duyệt thì `aw next` trả `human`: duyệt, rồi mới chạy tiếp.
- Ngoại lệ sau merge (D-185): khi cổng chỉ đóng vì `Engine` ở điểm xuất phát khai phiên bản hay sha256 khác
  bản engine đang chạy, mọi phần của bản đó đã duyệt, thay đổi của lượt rà đã duyệt đã nằm trên nhánh đích và
  nhánh việc còn giữ đúng phiên bản đã rà, thì `aw next` không dừng ở cổng: máy chỉ chạy `deploy` và `operate`
  bằng lời khai đã duyệt ở điểm xuất phát, không chạy lại stage nào trước đó, và báo rõ lý do trong bước trả ra.
- Điểm xuất phát không có lời khai: đọc bản đã duyệt mới nhất trong lịch sử của nhánh việc hay nhánh đích; toàn bộ lời
  khai tính là phần bị đụng (`INV-014`). Không có bản nào thì không chạy stage nào.
- Sửa trong một việc: task có phần mã gồm `aw/repo.md`; duyệt riêng ở `verify`; luật của việc đó vẫn đọc bản cũ.
- Sửa ngoài việc: sửa, `aw approve declaration`, PR thường.

### 5.6 Cài lần đầu, nâng engine, tài liệu theo stage

1. `aw init`: tạo nhánh `aw/setup`, sinh `aw/repo.md` từ khung — điền sẵn thứ dò được (hệ sinh thái, lệnh test, file
   hàng rào), chỗ chưa biết để `TODO` (còn `TODO` thì không duyệt được) — và wrapper chạy engine (SP4).
2. Agent hay người điền nốt; `aw declaration check` báo lỗi theo dòng, và chạy thử lệnh `test`, `e2e` khi người yêu cầu.
3. Người `aw approve declaration`, đẩy nhánh, mở PR, merge. Việc đầu tiên khi đó đã thấy lời khai ở điểm xuất phát.

- Repo chưa có commit nào: commit cài đặt là commit đầu.
- Cài đặt không phải việc: không stage, không artifact; quyền theo stage không áp. PR được người review như mọi PR.
- **Engine:** `Engine` ghi phiên bản và mã băm của file `.pyz`, đọc ở điểm xuất phát; wrapper chỉ chạy file khớp mã băm.
  Nâng là sửa mục đầu file qua PR; việc đang làm giữ engine cũ tới khi
  `aw sync` đưa điểm xuất phát mới vào, lúc đó người thấy trong gói xác nhận `plan` — trừ việc đã merge: việc đó đi
  tiếp bằng engine mới ở `deploy` và `operate` (ngoại lệ ở §5.5). Engine mới phải đọc được dữ liệu việc do engine cũ
  ghi (SP4).
- **`Stage documents`:** gói của stage (spec 3b §5.4) nêu đường dẫn các tài liệu đó, đọc ở điểm xuất phát. Chúng là
  hướng dẫn, không phải luật máy kiểm. Gói `implement` và gói rà có thêm mục `Conventions`.

### 5.7 Tri thức bền vững

Tài liệu của quy trình, `aw/knowledge/<ngày>-<tên a-z0-9->.md`:
```
# <Tiêu đề>
- Kind: decision | business-rule | module
- Covers: src/auth/**, src/session/*.py
- From: 2026-11-29-khoa-tai-khoan/DEC-2
## <mục tự đặt tên>
…
```
- Chỉ phần đầu theo khuôn; thân là văn tự do, heading `##` là neo cho con trỏ `doc:`. `From` là danh sách việc và mã đã
  sinh hay sửa nó, hoặc `none`.
- Tài liệu sai thì sửa hay xoá trong thay đổi; lịch sử ở git. Không đánh số chung, không chỉ mục sinh ra.
- Tài liệu có sẵn khớp `Knowledge documents` không cần khuôn; phạm vi của nó là thư mục chứa nó (file ở gốc phủ cả repo).
- **Liên quan** = phạm vi khớp ít nhất một file đang xét. `aw knowledge <đường dẫn…>` liệt kê. Gói đưa:

| Lúc | File đang xét |
|---|---|
| `design` | agent hỏi bằng lệnh; gói chấm gồm tài liệu khớp mã ở `## Existing code` |
| `implement`, mỗi task | phần mã của task |
| `verify` | file thay đổi đã đổi, cộng tài liệu thay đổi thêm hay sửa |

- `CAP-implement-12`, máy kiểm: mỗi mục `Durable` có dòng ở `## Knowledge` của `change.md` trỏ tới tài liệu mà thay đổi
  thêm hay sửa; tài liệu trong `aw/knowledge/` phải đúng khuôn, `Covers` khớp ít nhất một file và `From` nêu mục đó.

### 5.8 Chống “đọc cho có” (vấn đề 20)

- Phán “đạt” của `CAP-verify-09` ghi **từng tài liệu liên quan**: ít nhất một con trỏ `doc:` vào tài liệu đó và một con
  trỏ `code:` vào file thay đổi đã đổi trong phạm vi của nó. Thiếu một tài liệu hay một loại con trỏ thì chưa phán.
- Tài liệu do chính thay đổi sửa mà phạm vi không có file mã đổi: chỉ cần con trỏ `doc:` và một `code:` bất kỳ trong
  phạm vi.
- Tài liệu không liên quan thì không đòi đọc.
- Con trỏ `code:` đổi thì kết luận không được giữ sang lượt sau (spec 3a §5.4).
- **Giới hạn:** máy chỉ kiểm con trỏ có thật, không chứng minh agent đã hiểu. Phạm vi rộng vẫn đòi đọc thừa; người sửa
  `Covers`.

### 5.9 Chỗ spec 3a, 3b sửa theo spec này
- 3a §5.1: thêm `docs/aw/repo/approvals/`; §5.5: mục `CAP-verify-09` ở `judgements/` ghi theo từng tài liệu; §5.7:
  dấu phần lời khai ở thư mục cấp repo.
- 3b §5.1: thêm `aw init`, `aw declaration check`, `aw approve declaration`, `aw knowledge`; §5.4: gói thêm tài liệu
  theo stage, quy ước, tri thức liên quan.

## 6. Để người làm (SP4) quyết
Công cụ quét từng nhóm và bộ quét secret; dữ liệu và ngưỡng danh tiếng gói; cách dò hệ sinh thái cho `aw init`; cách
tách tham số của lệnh trên các hệ điều hành; giới hạn thời gian lệnh; wrapper và kiểm sha256 của engine; tương thích
dữ liệu giữa các phiên bản.

## 7. Quyết định của agent (người đọc lại khi duyệt)
1. Dấu duyệt lời khai ở `docs/aw/repo/approvals/`, không cạnh file như đề xuất C5: đặt trong `aw/` thì mỗi lần đóng dấu
   làm đổi phiên bản thay đổi (§3).
2. Mọi mục phải có mặt; mặc định viết `default (<giá trị>)` và máy kiểm khớp engine (§5.2).
3. “Đã duyệt” tính theo từng phần, không đòi một dấu cho cả file (§5.5).
4. Bắt buộc cả lệnh `e2e` khi cài (§5.3).
5. Lệnh không qua shell; ` *` cho thêm tham số; luật máy của repo in `file:dòng` (§5.3).
6. Ngưỡng 30 / 10 / `high` / 3; bộ mẫu tắt tại chỗ và che dữ liệu (§5.4).
7. Tri thức không có trường thay thế hay trạng thái; sai thì sửa hay xoá (§5.7).
8. Bỏ `high_risk_keywords` và profile của v1.

Các mục ở §5.9 đã đưa vào spec 3a, 3b (D-084).

## 8. Xong SP3c khi
- Người duyệt spec này.
- Mọi mục trong định nghĩa “Lời khai của repo” của `interface/overview.md` có chỗ ở §5.2.
- Spec 3a, 3b được sửa theo §5.9.
