# Tiến độ engine v2

Điểm vào duy nhất khi tiếp tục. Mở phiên mới (người hay agent bất kỳ): đọc file này, làm **Bước tiếp theo**.

## Bước tiếp theo

**Đang làm: SP5a** (adapter Claude Code) — **Task 9 đã chạy xong (D-163), SP5a chưa đóng.** Việc `2026-12-15-giu-nhap-ra-2` ở repo `aw-trail2` đi tới `done` (merge ff lên `trial-target`, đẩy origin) nhưng qua ủy quyền trọn vòng D-161 — tiêu chí “người gõ mọi lệnh ‘chỉ người’” (D-153 mục 5) chưa đạt. Kết quả, số đo `aw guard` (đường nhanh 0,76 s; **đường chậm 13,5 s** ở repo thật) và năm phát hiện: mục “Kết quả thử repo thật” của plan + D-163; log ở `/home/dangminhphuc/github/aw-trail2-logs/`. Việc 2–4 dưới đây đã xong hết; **engine `v2.0.0.dev4` đã phát hành (D-169)** — lần thử người-gõ-thật dùng bản này.

**Việc kế của SP5a, theo thứ tự đề nghị:**
1. **Lần thử người-gõ-thật** (điều kiện đóng SP5a, D-153 mục 5) — **lần thử 3 đã tới `done` qua ủy quyền (D-172), SP5a vẫn mở**. Đã sửa nhóm phát hiện 1–4 của D-172 (D-173, `v2.0.0.dev5`): lệnh `aw source add <tên-việc>` in đủ, `approve declaration` nói rõ cổng base, guide có thứ tự duyệt-trước-start, trình tự nhập của `source add`/`task record`/`comment` đúng thật. Còn phát hiện 5–7 (marker paste, khuôn máy trong gói, trình tự task trong gói) — để sau. **Việc kế: chuẩn bị lần thử người-gõ-thật mới ở `aw-trail2` ghim `dev5` — người gõ từ đầu tới cuối.**
2. **Sửa `/aw-approvals` in đủ trình tự nhập thật — đã làm (D-168, commit `03ade03` của phiên trước, ghi quyết định bây giờ)**: `aw accept` in lời tựa thật (dòng trống kết thúc); `aw approve design` in một lời hỏi cho từng DEC-… chưa giữ rồi một lời cho thiết kế.
3. **Cache bước `aw guard` — đã làm (D-164, commit `5886fe7`)**: cache `.aw/guard-step.json` khoá bằng digest mọi file của thư mục việc + `aw/repo.md`; đo lại repo thật **13,33 s → 0,24 s**. Repo thật hưởng từ **`v2.0.0.dev4`** (D-169). Điểm chết INV-005 sau sync đã sửa (D-165); INV-017 đã nhận lệnh khớp lời khai ở base hay head và `aw repro` nói rõ bẫy (D-166); còn mở cho người quyết: đổi semantic đọc lời khai cho lượt tái hiện (chi tiết `aw-trail2-logs/trial2-old-work-2026-12-15.md`).
4. **Port mã sửa D-151 #4 — đã làm (D-167, commit `947d589`)**: hoàn tất guard `if not draft_there:` của `open_round` (bản port đầu `7e4d301` thiếu guard và test quá yếu); thêm file test tái hiện `tests/engine/test_review_draft.py`; phần `invariants.py` của D-166 bị sót ở `50d15dd` đã commit riêng (`ef35b82`). Đã gắn thẻ **`v2.0.0.dev4`** (D-169, tại `5fc9cf5`) sau khi e2e 67 đạt trên `.pyz` — lưu ý `dev2`/`dev3` ghi "open_round giu nhap" nhưng thiếu guard, repo ghim hai thẻ đó cần đổi lên `dev4`.

Test e2e `test_e2e_verify_5_scan_that_does_not_run` đã sửa theo đúng nghĩa D-154 (commit `dd4223c`); xung đột nghĩa còn lại (đường EXC cho `dast:not-run` không còn tới được sau D-154) là một phần phát hiện 3 của D-163.

Đã rà bằng reviewer mới (D-158): sửa C1, C2, I1, I3. Người đã quyết I2 và I4, sửa xong (D-159). Ba việc CI đã xử lý ngày 2026-12-14 (D-160, D-162); còn lại nếu người muốn: `Operate` chưa có template riêng.

Backlog nhỏ: phát hiện 2–9 của D-151 (làm rải theo SP5/SP6 hay thành việc riêng khi người muốn). Phát hiện 4 của D-163 (hai phiên agent cùng ghi một repo) nhớ thêm vào tài liệu dùng với Claude Code khi viết SP9.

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
| SP5 | Adapter                          | brainstorm xong (D-122…D-127, D-153); 4 POC + Task 1 (D-157) + Task 2–8 xong; Task 9 chạy xong **qua ủy quyền D-161** — việc tới `done`, 5 phát hiện (D-163); **chờ lần thử người-gõ-thật để đóng** | `docs/specs/SP5a-adapter.md` | `docs/plans/SP5a-adapter.md` |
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
