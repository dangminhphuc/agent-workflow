# Tiến độ engine v2

Điểm vào duy nhất khi tiếp tục. Mở phiên mới (người hay agent bất kỳ): đọc file này, làm **Bước tiếp theo**.

## Bước tiếp theo

Trạng thái 2026-12-08: mọi lát SP4b1→SP4d1 đã code xong và rà; chưa lát nào có kết quả thử repo thật của người (mục "Kết quả thử repo thật" ở từng plan còn trống). Việc agent tự làm tiếp: không còn; hướng kế tiếp là SP4d2 (brainstorm) sau khi người thử xong 4d1. Checklist gộp để người thử: `docs/trial/CHECKLIST-repo-that.md` (chạy theo phần 0→5, ghi kết quả vào plan của từng lát, rồi phần 6).

**Lần thử repo thật đang làm (từ 2026-12-09)**, theo `docs/trial/CHECKLIST-repo-that.md` trong clone `/home/dangminhphuc/github/aw-trial`: lời khai đã duyệt lại (commit `fc7e540` trên `aw/setup` ở clone). `declaration check --run` chưa đạt hết: năm dòng `test` của `implement` đạt (2434 test, 0 hỏng, mỗi dòng dưới 600 giây, dòng sát nhất 556 giây); dòng `e2e` ở `verify` chạy quá 600 giây (`declaration.TIMEOUT`, mỗi lệnh; đo riêng 2150 giây, 62 test đạt), nên đã chia thành 5 dòng `e2e` bằng `-k` (người duyệt; `docs/trial/SP4b1-repo.md`, đã chép vào `aw/repo.md` của clone, đúng khuôn, chưa duyệt). Tiếp theo: người `approve declaration` lại, rồi `declaration check --run` (10 lệnh, khoảng 72 phút, chạy trong `tmux`), rồi merge `aw/setup` vào `v2` và push (người xác nhận), rồi `aw start` và checklist phần 1. Phát hiện cần ghi vào kết quả thử: suite unit 2144 giây vượt cả `runner.RUN_TIMEOUT = 1800` (một lệnh test không đủ ở `implement`); checklist thiếu `pip install -e .` (đã sửa).

SP5 đang brainstorm song song (chưa code, chưa spec): việc ánh xạ quyền đã chốt (D-122 mức C cho `Bash`, D-123 các điểm còn lại), dấu duyệt và `/aw-approvals` đã chốt (D-124, có POC `! aw approve`); lệnh của agent và nơi đặt file sinh ra đã chốt (D-125: `/aw-start`, `/aw-next`, `.claude/` sinh trong worktree; `/aw-bootstrap` trả về SP4 vì chưa có logic); subagent cho bước `session` đã chốt, skill theo stage để sau (D-126); tiếp theo là xếp việc 6 (kéo góp ý PR, ticket) và cắt lát SP5.

SP4d đã cắt bốn lát (D-116); spec 4d1 (`docs/specs/SP4d1-scan.md`, D-117) đã duyệt (D-118); plan `docs/plans/SP4d1-scan.md` (D-119) đã duyệt (D-120); code xong 6 task, đã rà cả nhánh và sửa một lượt (D-121; suite 2502 đạt). Còn: **người** thử repo thật với công cụ thật (mục cuối plan). Xong thì SP4d2 (brainstorm). SP4c2 vẫn còn lần thử repo thật của người (Task 1, CI Windows, tạm hoãn).

SP4c2: code xong Task 2–11 (D-115: đã rà cả nhánh bằng reviewer mới, sửa một lượt). Còn: **người** thử repo thật có `origin` (`sync`, `comment`, một lần merge thật; ghi vào mục cuối `docs/plans/SP4c2-deploy-sync-comment-import.md`). Task 1 (CI Windows xanh) tạm hoãn theo người (2026-12-08): không chạy CI Windows lúc này; Ubuntu 3.9 và 3.x xanh ở run `47894370343`. Chỉ còn M5 là lỗi nhỏ chưa sửa (D-115). Xong thì SP4d (`operate`).

SP4c1: code xong 11 task, đã rà cả nhánh bằng reviewer mới và sửa một lượt (D-111; suite 2202 đạt, 2 bỏ qua). Còn: **người** thử repo thật (mục cuối `docs/plans/SP4c1-verify.md`, sau lần thử SP4b1, SP4b2). CI Windows đỏ từ SP4b2 (test khai lệnh với đường dẫn Windows không đặt trong nháy), chưa sửa. Tiếp theo: SP4c2 (brainstorm).

SP4b2: code xong 11 task (Task 11 chạy kịch bản đầu cuối trên `.pyz`; build hai lần cho cùng sha256). Đã rà cả nhánh bằng reviewer mới và sửa một lượt (D-106; suite 1978 đạt, e2e 33 đạt). Còn: **người** thử repo thật theo mục "Kết quả thử repo thật" cuối `docs/plans/SP4b2-implement.md` (Step 6, cùng lần thử SP4b1: D-103.1). Xong thì SP4c1.

SP4b1: code xong, đã rà cả nhánh và sửa cả lỗi nhỏ. Còn: **người** thử repo thật (gộp với lần thử SP4b2).

SP4a: xong (Task 1–11; commit Task 11 `ea003e0`). Thử tay trên Windows bị bỏ qua theo quyết định của người; CI Windows không chờ để đóng lát, nên chưa xác minh xanh trên Windows (run `46489723713`).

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
| SP4 | Runtime engine                   | đang làm (4a xong; 4b1–4d1 code xong, chờ người thử repo thật) | —    | —    |
| SP4a | ↳ Nền, `plan`, `require`        | xong         | `docs/specs/SP4a-core.md` | `docs/plans/SP4a-core.md` |
| SP4b1 | ↳ `design`, `breakdown`        | code xong, đã rà, chờ thử repo thật (gộp với SP4b2) | `docs/specs/SP4b1-design-breakdown.md` | `docs/plans/SP4b1-design-breakdown.md` |
| SP4b2 | ↳ `implement`                  | code xong, đã rà, chờ thử repo thật | `docs/specs/SP4b2-implement.md` | `docs/plans/SP4b2-implement.md` |
| SP4c1 | ↳ `verify`, đo hiệu năng | code xong, đã rà, chờ thử repo thật | `docs/specs/SP4c1-verify.md` | `docs/plans/SP4c1-verify.md` |
| SP4c2 | ↳ `deploy`, `sync`, `comment`, `import` | code xong, đã rà; chờ CI Windows và thử repo thật | `docs/specs/SP4c2-deploy-sync-comment-import.md` | `docs/plans/SP4c2-deploy-sync-comment-import.md` |
| SP4d | ↳ Bảo mật, `operate`, phát hành (cắt 4d1 quét, 4d2 chữ ký, 4d3 `operate`, 4d4 phát hành: D-116) | 4d1 code xong, chờ người thử repo thật (D-121) | `docs/specs/SP4d1-scan.md` | `docs/plans/SP4d1-scan.md` |
| SP5 | Adapter                          | brainstorm (D-122…D-126) | —    | —    |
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
