# Tiến độ engine v2

Điểm vào duy nhất khi tiếp tục. Mở phiên mới (người hay agent bất kỳ): đọc file này, làm **Bước tiếp theo**.

## Bước tiếp theo

**Đang làm: SP5a** (adapter Claude Code). Spec `docs/specs/SP5a-adapter.md` đã duyệt (D-155); plan `docs/plans/SP5a-adapter.md` đã duyệt (D-156), chưa bắt đầu task nào.

1. Người chọn cách làm plan: subagent-driven hay native (agent đề xuất native).
2. Task 1 của plan: thử tay — hook không khởi động được thì Claude Code có chạy tool không. Người mở phiên Claude Code ở `/home/dangminhphuc/github/aw-poc-sp5a`; kết quả ghi vào `docs/specs/SP5a-poc.md` (mục POC 5).
3. Rồi Task 2→9 theo plan. Xong SP5a khi lần thử repo thật thứ hai đạt: người gõ mọi lệnh “chỉ người”, agent chỉ dùng `/aw-next` (D-153 mục 5).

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
| SP4b1 | ↳ `design`, `breakdown`        | code xong, đã rà, chờ thử repo thật (gộp với SP4b2) | `docs/specs/SP4b1-design-breakdown.md` | `docs/plans/SP4b1-design-breakdown.md` |
| SP4b2 | ↳ `implement`                  | code xong, đã rà, chờ thử repo thật | `docs/specs/SP4b2-implement.md` | `docs/plans/SP4b2-implement.md` |
| SP4c1 | ↳ `verify`, đo hiệu năng | code xong, đã rà, chờ thử repo thật | `docs/specs/SP4c1-verify.md` | `docs/plans/SP4c1-verify.md` |
| SP4c2 | ↳ `deploy`, `sync`, `comment`, `import` | code xong, đã rà; chờ người thử repo thật (CI Windows bỏ qua: D-139) | `docs/specs/SP4c2-deploy-sync-comment-import.md` | `docs/plans/SP4c2-deploy-sync-comment-import.md` |
| SP4d | ↳ Bảo mật, `operate`, phát hành (cắt 4d1 quét, 4d2 giữ dấu, 4d3 `operate`, 4d4 phát hành: D-116) | 4d1, 4d2, 4d3 code xong, chờ người thử repo thật (D-121, D-134, D-138); 4d4 code xong (spec D-141, duyệt D-142; rà và sửa D-143: thẻ chờ CI, `aw init` commit `aw/aw.py`), CI trên `v2` xanh với 3.x (run `49064780854`); nhánh `release-dry-run` đã xoá (`dc32e36`); thẻ `v2.0.0.dev0` đã gắn 2026-12-13 (Release `49067534851`); còn người thử repo thật | `docs/specs/SP4d1-scan.md` | `docs/plans/SP4d1-scan.md` |
| SP5 | Adapter                          | brainstorm xong (D-122…D-127, D-153); venv/`PATH` đã sửa (D-154); 4 POC xong; spec SP5a đã duyệt (D-155); plan đã duyệt (D-156), chưa làm | `docs/specs/SP5a-adapter.md` | `docs/plans/SP5a-adapter.md` |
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
