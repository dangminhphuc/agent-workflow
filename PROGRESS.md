# Tiến độ engine v2

Điểm vào duy nhất khi tiếp tục. Mở phiên mới (người hay agent bất kỳ): đọc file này, làm **Bước tiếp theo**.

## Bước tiếp theo

**Đang làm: SP5a** (adapter Claude Code). Spec `docs/specs/SP5a-adapter.md` (D-155), plan `docs/plans/SP5a-adapter.md` (D-156). **Task 2–8 xong** (mã, test, tài liệu `docs/guide/claude-code.md`; chỗ làm khác plan ghi ở cuối plan, mục “Ghi chú thực hiện”). Còn một việc cần người:

1. **Task 1 xong** (agent chạy `claude -p`, D-157): hook gãy thì Claude Code chặn tool, đã bỏ ghim trình thông dịch. Chưa thử phiên tương tác; để ý ở Task 9.
2. **Task 9 (repo thật thứ hai):** gắn thẻ engine mới, `aw init`, người gõ `/aw-start` rồi `/aw-next` ở phiên mới; người gõ mọi lệnh “chỉ người”. Đo lại thời gian `aw guard` (ở repo e2e: lệnh `aw …` 0,58 s, `write`/`git` ~1,3 s). Xong SP5a khi việc đi tới `done`; ghi `D-NNN` đóng.

Test e2e `test_e2e_verify_5_scan_that_does_not_run` đã sửa theo đúng nghĩa D-154 (commit `dd4223c`) — nó chặn Release vì `release.yml` cần CI xanh; xung đột nghĩa còn lại (đường EXC cho `dast:not-run` không còn tới được sau D-154) ghi thành phát hiện của Task 9.

Đã rà bằng reviewer mới (D-158): sửa C1, C2, I1, I3. Người đã quyết I2 và I4, sửa xong (D-159) trước Task 9.

Riêng ngày 2026-12-14: giảm thời gian CI (D-160) — fixture flow dựng template một lần (`flow_template`, `verify_template`, rồi `deploy_template` cho cả `at_operate`), e2e chạy `-n auto`; run CI `393b879` trên runner: tổng 22:29 (unit 12:29, e2e 9:29) so với ~50–55 phút trước đó; `ci.yml` lọc `push` theo nhánh để tag push không chạy suite 2 lần. Ba việc còn thấy đã xử lý: bỏ nhân đôi spawn git (D-162, cache listing hook), `Deploy.__init__` theo template, tag push chạy 2 lần. Còn lại (nếu người muốn): `Operate` chưa có template riêng (bộ test operate vẫn tự đi lại cổng deploy mỗi test).

Backlog nhỏ: phát hiện 2–9 của D-151 (làm rải theo SP5/SP6 hay thành việc riêng khi người muốn).

Lịch sử đã chuyển khỏi mục này (2026-12-14): chi tiết SP4 nằm ở `docs/decisions.md` (D-086…D-152) và mục “Kết quả thử repo thật” của từng plan SP4; chi tiết SP5 đến nay ở D-153…D-156 và `docs/specs/SP5a-poc.md`.

## Dự án con

| SP  | Tên                              | Trạng thái   | Spec | Plan |
|-----|----------------------------------|--------------|------|------|
| SP1 | Định nghĩa interface SDLC        | xong         | `docs/specs/SP1-interface.md` | `docs/plans/SP1-interface.md` |
| SP7 | Chọn lại tính năng của v1        | xong | `docs/specs/SP7-v1-features.md` | `docs/plans/SP7-v1-features.md` |
| SP2 | Trình biên dịch interface        | xong | `docs/specs/SP2-compiler.md` | `docs/plans/SP2-compiler.md` |
| SP3 | Mô hình làm việc của agent       | xong         | —    | —    |
| SP3a | ↳ Dữ liệu                       | xong         | `docs/specs/SP3a-data.md` | không cần (D-075) |
| SP3b | ↳ Vòng chạy                     | xong         | `docs/specs/SP3b-run.md` | không cần (D-082) |
| SP3c | ↳ Repo đích                     | xong         | `docs/specs/SP3c-repo.md` | không cần (D-085) |
| SP4 | Runtime engine                   | xong (2026-12-13, D-151: lần thử repo 1 `aw-trail` trọn vòng + 9 phát hiện ghi D-151; thẻ `v2.0.0.dev0` đã gắn; 4b1–4d4 có mục "Kết quả thử repo thật") | —    | —    |
| SP4a | ↳ Nền, `plan`, `require`        | xong         | `docs/specs/SP4a-core.md` | `docs/plans/SP4a-core.md` |
| SP4b1 | ↳ `design`, `breakdown`        | xong (D-151) | `docs/specs/SP4b1-design-breakdown.md` | `docs/plans/SP4b1-design-breakdown.md` |
| SP4b2 | ↳ `implement`                  | xong (D-151) | `docs/specs/SP4b2-implement.md` | `docs/plans/SP4b2-implement.md` |
| SP4c1 | ↳ `verify`, đo hiệu năng | xong (D-151) | `docs/specs/SP4c1-verify.md` | `docs/plans/SP4c1-verify.md` |
| SP4c2 | ↳ `deploy`, `sync`, `comment`, `import` | xong (D-151; bài tập `sync`/`comment`/`import` trên repo thật để lần sau, D-148) | `docs/specs/SP4c2-deploy-sync-comment-import.md` | `docs/plans/SP4c2-deploy-sync-comment-import.md` |
| SP4d | ↳ Bảo mật, `operate`, phát hành (cắt 4d1 quét, 4d2 giữ dấu, 4d3 `operate`, 4d4 phát hành: D-116) | xong (D-151; 4d1–4d4, thẻ `v2.0.0.dev0`) | `docs/specs/SP4d1-scan.md` | `docs/plans/SP4d1-scan.md` |
| SP5 | Adapter                          | brainstorm xong (D-122…D-127, D-153); venv/`PATH` đã sửa (D-154); 4 POC xong; spec SP5a đã duyệt (D-155); plan đã duyệt (D-156); Task 2–8 xong, còn Task 1 và 9 (cần người) | `docs/specs/SP5a-adapter.md` | `docs/plans/SP5a-adapter.md` |
| SP6 | Điểm nối deploy/operate          | chưa bắt đầu | —    | —    |
| SP8 | Chuyển đổi từ v1                 | chưa cần     | —    | —    |
| SP9 | Tài liệu người dùng              | rải theo SP  | —    | —    |

Thứ tự: SP1 → SP7 → SP2 ∥ SP3 → SP4 → SP5 → SP6 (`docs/decisions.md` D-008); trong SP3: 3a → 3b → 3c (D-072). Trong SP4: 4a → 4b1 → 4b2 → 4c1 → 4c2 → 4d (D-086, D-097, D-107).

Trạng thái: `chưa bắt đầu` → `brainstorm` → `spec chờ duyệt` → `plan chờ duyệt` → `đang làm` → `xong`.

### Phạm vi từng dự án con

- **SP1 — Định nghĩa interface SDLC.** Danh sách stage; mỗi stage: định nghĩa, mục đích, input,
  output, ai cho kết thúc, capability, ví dụ vào/ra; invariant xuyên stage; job type; khuôn viết trang.
  Xong khi người duyệt từng trang. Chưa có code.
- **SP7 — Chọn lại tính năng của v1.** Mỗi tính năng v1 (ADR, luật nghiệp vụ `BR-`, `conventions.md`,
  bootstrap, trạng thái task, ship, cross-check stale…): đưa vào interface, bỏ (có lý do), hay để sau.
- **SP2 — Trình biên dịch interface.** File người → hợp đồng máy; báo lỗi theo dòng; kiểm bản đã commit
  khớp; kiểm tham chiếu. Unit test cho từng loại lỗi.
- **SP3 — Mô hình làm việc của agent.** Agent chạy một stage thế nào: đọc gì, ghi gì, dừng chờ người ở
  đâu, checker nào chạy; cấu trúc artifact ở repo đích; vào giữa chừng; mở lại quyết định. Hợp đồng
  agent-agnostic.
  - 3a — dữ liệu: artifact, định dạng, mã và con trỏ, dấu duyệt, chỗ nháp.
  - 3b — vòng chạy: đọc gì, dừng, chấm, làm lại, tiếp tục, vào giữa chừng, quyền, bằng chứng.
  - 3c — repo đích: lời khai, mặc định, cài lần đầu, tri thức bền vững.
- **SP4 — Runtime engine.** CLI `aw`, checker máy từng stage, đóng gói `.pyz`, wrapper tải theo phiên bản
  kiểm sha256, CI Linux/macOS/Windows.
- **SP5 — Adapter.** Sinh lệnh/skill/hook cho từng agent; Claude Code trước; tăng tốc không đổi kết quả.
- **SP6 — Điểm nối deploy/operate.** Hợp đồng input/output với CI/CD và observability; sự cố thành việc mới.
- **SP8 — Chuyển đổi từ v1.** Chưa cần.
- **SP9 — Tài liệu người dùng.** Cài đặt, ví dụ trọn luồng, xử lý lỗi; viết dần theo từng SP.

## Cách dừng và tiếp tục

1. Chỉ dừng ở ranh giới: sau khi một quyết định đã ghi vào `docs/decisions.md`, hoặc sau khi một task đã
   commit. Không dừng giữa một thay đổi chưa ghi.
2. Trước khi dừng: sửa **Bước tiếp theo** — một câu đủ để người hay agent biết làm gì kế tiếp.
3. Commit sau mỗi quyết định hoặc mỗi lần duyệt, rồi push nhánh `v2`.
4. Tiếp tục: phiên mới, "đọc `PROGRESS.md` và làm bước tiếp theo". Không cần nhớ gì từ phiên trước.

## Tài liệu

- `docs/decisions.md` — quyết định đã chốt và câu hỏi đang mở.
- `docs/specs/SPn-<tên>.md` — spec từng dự án con.
- `docs/plans/SPn-<tên>.md` — plan từng dự án con.
- `docs/specs/SP3-problems.md` — danh mục vấn đề của SP3, cái nào ưu tiên (tham chiếu).
- `docs/specs/SP3a-proposals.md` — phương án D1–D8 của 3a (đã chốt, D-073; giữ để tra).
- `interface/` — interface SDLC (SP1 xong, D-029).
- v1 (tham chiếu): nhánh `main`, `/home/dangminhphuc/github/agent-workflow`.
