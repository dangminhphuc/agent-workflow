<!-- Sinh tự động bởi aw_compiler — đừng sửa tay. Sửa file trong interface/ rồi chạy generate. -->

## Stage × artifact

Ô: `tạo` — stage tạo artifact; `đọc` — Input `Required: yes`; `đọc?` — Input `Required: no`. Artifact thêm của job type ghi kèm job type.

| Artifact | `plan` | `require` | `design` | `breakdown` | `implement` | `verify` | `deploy` | `operate` |
|---|---|---|---|---|---|---|---|---|
| `work-item` | tạo | đọc | đọc | đọc | đọc | đọc |  |  |
| `requirements` |  | tạo | đọc | đọc | đọc | đọc |  | đọc |
| `open-questions` |  | tạo | đọc |  |  | đọc |  |  |
| `design` |  |  | tạo | đọc | đọc | đọc |  |  |
| `task-plan` |  |  |  | tạo | đọc | đọc |  |  |
| `change` |  |  |  |  | tạo | đọc | đọc |  |
| `test-evidence` |  |  |  |  | tạo | đọc |  |  |
| `task-evidence` |  |  |  |  | tạo | đọc |  |  |
| `security-evidence` |  |  |  |  | tạo | đọc |  |  |
| `reproduction-evidence` (`bugfix`) |  |  |  |  | tạo | đọc? |  |  |
| `performance-evidence` (`perf`) |  |  |  |  | tạo | đọc? |  |  |
| `review-report` |  |  |  | đọc? |  | tạo | đọc |  |
| `delivery` |  |  |  |  |  |  | tạo | đọc |
| `operational-feedback` | đọc? |  |  |  |  |  |  | tạo |

## Job type × stage

Ô: `chạy`, `tuỳ chọn` (Optional), `bỏ` (Skipped).

| Job type | `plan` | `require` | `design` | `breakdown` | `implement` | `verify` | `deploy` | `operate` |
|---|---|---|---|---|---|---|---|---|
| `feature` | chạy | chạy | chạy | chạy | chạy | chạy | chạy | chạy |
| `bugfix` | chạy | chạy | tuỳ chọn | chạy | chạy | chạy | chạy | chạy |
| `refactor` | chạy | chạy | tuỳ chọn | chạy | chạy | chạy | chạy | chạy |
| `perf` | chạy | chạy | chạy | chạy | chạy | chạy | chạy | chạy |
| `chore` | chạy | chạy | bỏ | chạy | chạy | chạy | chạy | chạy |

## Khi nào mỗi stage xong

Ai phán từng capability; artifact cần người duyệt; invariant phải đúng khi kết thúc stage (chặn) và invariant được báo sớm (không chặn). Hậu tố sau mã invariant, như (`bugfix`): invariant chỉ áp cho job type đó (Only for).

| Stage | Máy | Agent | Người | Artifact cần duyệt | Invariant phải đúng | Invariant được báo sớm |
|---|---|---|---|---|---|---|
| `plan` | `CAP-plan-01`, `CAP-plan-04`, `CAP-plan-05`, `CAP-plan-06`, `CAP-plan-07`, `CAP-plan-08` | `CAP-plan-02`, `CAP-plan-09` | `CAP-plan-03` | `work-item` | `INV-001`, `INV-014`, `INV-015`, `INV-016`, `INV-017`, `INV-019` | — |
| `require` | `CAP-require-01`, `CAP-require-03`, `CAP-require-06`, `CAP-require-07`, `CAP-require-10`, `CAP-require-12` | `CAP-require-02`, `CAP-require-05`, `CAP-require-08`, `CAP-require-09` | `CAP-require-04`, `CAP-require-11` | `requirements` | `INV-001`, `INV-014`, `INV-015`, `INV-016`, `INV-017`, `INV-019` | `INV-009` (`refactor`, `perf`) |
| `design` | `CAP-design-01`, `CAP-design-08`, `CAP-design-09` | `CAP-design-02`, `CAP-design-03`, `CAP-design-05`, `CAP-design-10` | `CAP-design-04`, `CAP-design-06`, `CAP-design-07` | `design` | `INV-001`, `INV-014`, `INV-015`, `INV-016`, `INV-017`, `INV-019` | `INV-005`, `INV-009` (`refactor`, `perf`) |
| `breakdown` | `CAP-breakdown-01`, `CAP-breakdown-04`, `CAP-breakdown-06` | `CAP-breakdown-02`, `CAP-breakdown-03` | `CAP-breakdown-05` | — | `INV-001`, `INV-003`, `INV-004`, `INV-013`, `INV-014`, `INV-015`, `INV-016`, `INV-017`, `INV-019` | `INV-005`, `INV-009` (`refactor`, `perf`) |
| `implement` | `CAP-implement-01`, `CAP-implement-02`, `CAP-implement-03`, `CAP-implement-04`, `CAP-implement-05`, `CAP-implement-06`, `CAP-implement-07`, `CAP-implement-08`, `CAP-implement-09`, `CAP-implement-11`, `CAP-implement-12`, `CAP-implement-14` | — | `CAP-implement-10`, `CAP-implement-13` | — | `INV-001`, `INV-006`, `INV-008` (`bugfix`), `INV-009` (`refactor`, `perf`), `INV-010` (`refactor`, `perf`), `INV-011` (`perf`), `INV-012` (`chore`), `INV-014`, `INV-015`, `INV-016`, `INV-017`, `INV-019` | `INV-005`, `INV-018` |
| `verify` | `CAP-verify-02`, `CAP-verify-04`, `CAP-verify-05`, `CAP-verify-13`, `CAP-verify-14`, `CAP-verify-17`, `CAP-verify-18` | `CAP-verify-01`, `CAP-verify-03`, `CAP-verify-09`, `CAP-verify-10`, `CAP-verify-11`, `CAP-verify-12`, `CAP-verify-19`, `CAP-verify-20` | `CAP-verify-06`, `CAP-verify-07`, `CAP-verify-08`, `CAP-verify-15`, `CAP-verify-16` | `review-report` | `INV-001`, `INV-002`, `INV-005`, `INV-007`, `INV-014`, `INV-015`, `INV-016`, `INV-017`, `INV-018`, `INV-019` | — |
| `deploy` | `CAP-deploy-01`, `CAP-deploy-04` | — | `CAP-deploy-02`, `CAP-deploy-03` | — | `INV-001`, `INV-014`, `INV-015`, `INV-016`, `INV-017`, `INV-019` | — |
| `operate` | `CAP-operate-01` | `CAP-operate-02` | `CAP-operate-03` | — | `INV-001`, `INV-014`, `INV-015`, `INV-016`, `INV-017`, `INV-019` | — |

## Invariant × stage

Ô: `chặn` — phải đúng khi kết thúc stage (Checked at); `báo` — vi phạm được báo, không chặn (Warned from). Only for `—`: áp cho mọi job type.

| Invariant | `plan` | `require` | `design` | `breakdown` | `implement` | `verify` | `deploy` | `operate` | Only for |
|---|---|---|---|---|---|---|---|---|---|
| `INV-001` — Chỉ dùng artifact đã duyệt và chưa bị sửa sau khi duyệt | chặn | chặn | chặn | chặn | chặn | chặn | chặn | chặn | — |
| `INV-002` — Câu hỏi chặn review đã được trả lời trước khi merge |  |  |  |  |  | chặn |  |  | — |
| `INV-003` — Mọi task truy về yêu cầu hoặc phát hiện, mọi yêu cầu và phát hiện cần sửa có task |  |  |  | chặn |  |  |  |  | — |
| `INV-004` — Task chỉ dựa trên quyết định có trong thiết kế |  |  |  | chặn |  |  |  |  | — |
| `INV-005` — Artifact được dựng từ bản hiện hành của input |  |  | báo | báo | báo | chặn |  |  | — |
| `INV-006` — Mọi yêu cầu có test, hoặc được kiểm tay có lý do |  |  |  |  | chặn |  |  |  | — |
| `INV-007` — Mọi yêu cầu có phán quyết trong báo cáo rà |  |  |  |  |  | chặn |  |  | — |
| `INV-008` — Test tái hiện lỗi đỏ trên mã chưa sửa, xanh sau khi sửa |  |  |  |  | chặn |  |  |  | `bugfix` |
| `INV-009` — Yêu cầu không thêm hành vi |  | báo | báo | báo | chặn |  |  |  | `refactor`, `perf` |
| `INV-010` — Không xoá test có sẵn |  |  |  |  | chặn |  |  |  | `refactor`, `perf` |
| `INV-011` — Số đo trước và sau do máy ghi |  |  |  |  | chặn |  |  |  | `perf` |
| `INV-012` — Không đụng mã production, thư viện đổi được khai |  |  |  |  | chặn |  |  |  | `chore` |
| `INV-013` — Stage tuỳ chọn bị bỏ có người duyệt việc bỏ |  |  |  | chặn |  |  |  |  | — |
| `INV-014` — Lời khai và file hàng rào được đọc ở điểm xuất phát, lời khai được đọc đã được duyệt | chặn | chặn | chặn | chặn | chặn | chặn | chặn | chặn | — |
| `INV-015` — Thứ quy trình lưu bền được quét secret trước khi lưu | chặn | chặn | chặn | chặn | chặn | chặn | chặn | chặn | — |
| `INV-016` — Mọi phán đạt của agent có con trỏ giải được | chặn | chặn | chặn | chặn | chặn | chặn | chặn | chặn | — |
| `INV-017` — Lệnh agent chạy nằm trong quyền của stage | chặn | chặn | chặn | chặn | chặn | chặn | chặn | chặn | — |
| `INV-018` — Phần lời khai và file hàng rào bị đụng được duyệt riêng trước khi merge |  |  |  |  | báo | chặn |  |  | — |
| `INV-019` — Quyết định theo luật nằm trong danh sách đóng và trỏ tới một luật có dấu của người duyệt | chặn | chặn | chặn | chặn | chặn | chặn | chặn | chặn | — |
