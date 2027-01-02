# Quyết định

Mọi quyết định đã chốt của engine v2, theo thứ tự thời gian. Mỗi mục: các lựa chọn đã xét, chọn gì, vì sao.
Đổi một quyết định → thêm mục mới ghi `Thay thế: D-NNN`, không sửa mục cũ.

Bản cũ (engine v1) nằm trên nhánh `main`, đọc tại `/home/dangminhphuc/github/agent-workflow` — chỉ để
tham chiếu, không phải thứ v2 phải tương thích.

## Đã chốt

### D-001 — Làm lại engine, bắt đầu từ interface SDLC (2026-11-25)
- Bối cảnh: interface SDLC của v1 được thêm sau, phần lớn suy ra từ implementation có sẵn; người chưa
  nắm rõ interface định nghĩa gì trước khi code.
- Chọn: làm lại từ đầu. Interface là bước nền người phải hiểu rõ (định nghĩa, làm gì, input, output),
  sau đó implement từng bước, mỗi bước có unit test rõ ràng.
- Không chọn: xoá toàn bộ v1 — mất bộ test và lý do thiết kế đã trả giá. v1 giữ nguyên trên `main`
  làm kiến thức nền.

### D-002 — Cây sạch: nhánh `v2` orphan (2026-11-25)
- Lựa chọn: (A) worktree từ `origin/main`, giữ toàn bộ cây file; (B) cây trống, v1 chỉ đọc qua
  worktree cũ.
- Chọn: B — thiết kế không bị v1 neo vào.
- Hệ quả: ngoại lệ có chủ ý với quy tắc "worktree từ `origin/main`" trong `AGENTS.md` của v1.

### D-003 — Phạm vi: lõi tới merge, deploy/operate là điểm nối (2026-11-25)
- Lựa chọn: (A) dừng ở PR người merge, deploy/operate ngoài phạm vi; (B) bao cả vòng đời, agent chạm
  hệ thống ngoài; (C) bao cả vòng đời nhưng chia hai lớp.
- Chọn: C — lõi (tới merge) đặc tả và test chặt; deploy/operate chỉ là hợp đồng input/output với
  CI/CD và observability bên ngoài, không implement.
- Vì sao: thấy được SDLC trọn vẹn trên giấy mà không bắt engine làm thứ nó không kiểm được.

### D-004 — Lõi agent-agnostic, tăng tốc tuỳ chọn (2026-11-25)
- Lựa chọn: (A) agent-agnostic hoàn toàn; (B) thiết kế quanh Claude Code; (C) lõi agent-agnostic,
  agent được thêm cơ chế riêng.
- Chọn: C — hợp đồng input/output mỗi stage chỉ là file, luôn đủ để chạy đúng; phép thử: mỗi bước
  chạy được từ phiên trắng. Agent được thêm subagent, hook… để nhanh hơn, nhưng không được đổi kết
  quả hay bỏ qua kiểm tra.

### D-005 — Interface: file cho người là nguồn, biên dịch sang file máy (2026-11-25)
- *Bị thay một phần bởi D-013 (không commit hợp đồng máy).*
- Lựa chọn: (A) Markdown + frontmatter như v1; (B) schema là nguồn, sinh tài liệu người; (C) hai lớp
  có liên kết.
- Chọn: C, biến thể: người chỉ đọc và sửa file cho người; file máy là sản phẩm biên dịch, không ai
  sửa tay; máy kiểm file máy đã commit khớp kết quả biên dịch.
- Vì sao: người phải hiểu rõ — cần ví dụ và lý do, thứ schema không chứa tốt; biên dịch giữ hai bên
  không lệch.

### D-006 — Biên dịch tất định, agent chỉ đề xuất sửa file người (2026-11-25)
- Lựa chọn: (A) script tất định, khuôn cố định; (B) agent biên dịch; (C) script là chính, agent hỗ trợ.
- Chọn: C — trình biên dịch tất định, báo lỗi theo dòng, unit test được. File người sai khuôn → agent
  được đề xuất sửa **file người**, người đồng ý thì biên dịch lại. Agent không bao giờ ghi file máy.

### D-007 — Công nghệ: Python, phát hành một file `.pyz` (2026-11-25)
- Lựa chọn: (A) POSIX sh + awk như v1; (B) Go binary; (C) Python hoặc Node.
- Repo đích đa dạng (Go, Java, .NET, mobile…). Go được đề xuất vì repo đích không cài gì; Node bị loại
  vì repo không phải JS/TS phải cài Node chỉ để chạy engine.
- Chọn: Python — viết nhanh, dễ đọc, không có bước build; chấp nhận repo đích cần Python.
- Hệ quả:
  - Repo đích cần `python3 ≥ 3.9` (bản Xcode Command Line Tools cài trên macOS).
  - Thư viện bên thứ ba chỉ loại thuần Python, đóng gói kèm vào `.pyz`; repo đích không `pip install`.
  - Engine kiểm phiên bản Python lúc khởi động, báo lỗi rõ ràng (cần gì, cài thế nào).
  - CI của engine chạy `mypy --strict`; unit test cho từng thành phần.

### D-008 — Chia dự án con và thứ tự (2026-11-25)
- Chọn: SP1 → SP7 → SP2 ∥ SP3 → SP4 → SP5 → SP6. SP8 chưa cần. SP9 rải theo từng SP.
- Danh sách và trạng thái: `PROGRESS.md`.
- SP8 (chuyển đổi từ v1) chưa cần: chưa có repo đích thật phải chuyển.

### D-009 — Dừng và tiếp tục bằng sổ tiến độ trong repo (2026-11-25)
- Vấn đề: dự án dài nhiều phiên; lịch sử chat và memory của agent không đáng tin, người không đọc được.
- Chọn: `PROGRESS.md` là điểm vào duy nhất; quyết định ở file này; spec ở `docs/specs/`, plan ở
  `docs/plans/`. Quy tắc dừng/tiếp tục: `PROGRESS.md` § Cách dừng và tiếp tục.

### D-010 — SP1-1: giữ 8 stage của v1 làm khung (2026-11-25)
- Lựa chọn: (A) giữ nguyên 8 stage, duyệt lại nội dung từng stage trong SP1; (B) đổi tên và ranh giới
  ngay từ đầu; (C) bắt đầu từ mô hình SDLC chuẩn (ISO/IEC 12207) rồi chọn lọc.
- Chọn: A — `plan`, `require`, `design`, `breakdown`, `implement`, `verify`, `deploy`, `operate`.
- Vì sao: khung phủ đủ vòng đời và đã qua thực tế; điểm cần sửa nằm ở ranh giới và tên, duyệt từng
  trang sẽ bắt được kèm lý do cụ thể.
- Mang theo khi duyệt từng trang: `plan` của v1 thực chất là tiếp nhận việc (intake); `implement` tạo 4
  loại artifact, `security-evidence` nằm ở đó thay vì `verify` mà lý do không hiển nhiên.

### D-011 — SP1-2: khuôn trang stage, mỗi thông tin một nguồn (2026-11-25)
- *Bị thay một phần bởi D-012 (trang stage còn 7 mục, bỏ `## Invariants` và `Skippable`, thêm giới hạn độ dài).*
- Lựa chọn: (A) khuôn 11 mục (Definition, Purpose, Input có cột From stage, Output, Exit, Capabilities
  có ví dụ đạt + không đạt, Invariants, Example riêng từng trang, Not in this stage, Rationale);
  (B) bản tối ưu ~8 mục + trang tổng quan.
- Chọn: B.
- Người đọc trang stage: người duyệt interface, trình biên dịch (SP2), người viết checker/test (SP4).
  Agent lúc chạy **không** đọc trang này — nó đọc hợp đồng máy đã biên dịch + hướng dẫn của SP3.
- Trang stage `interface/stages/NN-<id>.md`, mục theo thứ tự cố định:

  | Mục | Nội dung | Trình biên dịch |
  |---|---|---|
  | `# Stage: <id>` | Tên stage | đọc |
  | `## Definition` | Hai câu: stage là gì, vì sao cần (bỏ đi thì hỏng gì) | kiểm có, không rỗng |
  | `## Input` | Bảng: Artifact · Required (`yes`/`no`) · Used for | đọc |
  | `## Output` | Bảng: Artifact · Description | đọc |
  | `## Exit` | `- Judged by: machine \| human \| both`, `- Skippable: yes \| no`, rồi văn xuôi: máy kiểm gì, người duyệt gì | đọc 2 dòng đầu |
  | `## Capabilities` | `### CAP-<id>-NN — <tên>` + `- Rule:` + `- Judged by:` + `- Artifact:` + `- Fail example:` (bắt buộc) + `- Pass example:` (tuỳ chọn) | đọc |
  | `## Invariants` | Danh sách `INV-NNN` stage phải giữ | đọc |
  | `## Not in this stage` | Ranh giới: việc dễ tưởng thuộc stage này nhưng không | kiểm có, không rỗng |
  | `## Rationale` | Lý do thiết kế, lựa chọn đã bỏ | kiểm có, không rỗng |

- Trang tổng quan, hai phần tách file:
  - Người viết `interface/overview.md`: giới thiệu + **kịch bản xuyên suốt** một việc đi qua cả 8 stage
    (output stage trước là input stage sau).
  - Máy sinh: sơ đồ luồng + ma trận stage × artifact, suy từ Input/Output các trang. Không ai sửa tay;
    đường dẫn chốt ở SP2.
- Bỏ so với (A) và vì sao:
  - `Definition` + `Purpose` gộp — viết riêng hay lặp ý.
  - Cột `From stage` — suy ra được từ Output của stage khác; giữ lại là hai nguồn.
  - `Example` từng trang — thay bằng kịch bản xuyên suốt, ít chữ hơn và thấy được luồng.
  - `Pass example` thành tuỳ chọn — `Rule` đã tả trường hợp đạt; ví dụ không đạt mới chỉ ra ranh giới.
- Ngôn ngữ: heading, tên trường, id, tên loại artifact, giá trị enum bằng tiếng Anh (từ khoá ổn định
  cho trình biên dịch). Mọi chữ người viết — kể cả `Rule:` — bằng tiếng Việt.
- Văn xuôi không bị biên dịch nhưng trình biên dịch chặn mục rỗng: trang không thể đủ khuôn mà thiếu
  phần giải thích cho người.

### D-012 — SP1-3: khuôn đầy đủ của interface (2026-11-25)
- Thay một phần: D-011.
- Vai trò các khái niệm: stage = việc của một bước; artifact = thứ stage tạo ra cho stage sau; capability
  = "làm đủ bước đó"; invariant = luật máy kiểm nối nhiều stage, để chuỗi không đứt; job type = loại việc
  chọn đường đi và bảo đảm thêm, để độ chặt tỉ lệ với rủi ro.
- Nguyên tắc: mỗi quan hệ ghi đúng một chỗ; trường có mặc định thì được bỏ dòng; ô bảng chỉ là một id,
  danh sách id cách dấu phẩy, `—`, hoặc văn xuôi (chỉ ở cột quy định là văn xuôi).
- Cấu trúc:
  ```
  interface/
  ├── overview.md          người viết: bảng 5 khái niệm · kịch bản xuyên suốt · lý do chung
  ├── stages/NN-<id>.md    người viết: 7 mục
  ├── invariants.md        người viết
  ├── job-types.md         người viết: 2 bảng + Why
  └── generated/overview.md  máy sinh, commit, CI kiểm không lệch: sơ đồ luồng, ma trận stage × artifact,
                             ma trận job type × stage, invariant theo stage
  ```
- **Trang stage**, 7 mục theo thứ tự (trình biên dịch đọc / kiểm):
  - `# Stage: <id>`
  - `## Definition` — tối đa 2 câu: là gì, vì sao cần.
  - `## Input` — bảng Artifact · Required (`yes`/`no`) · Used for.
  - `## Output` — bảng Artifact · Description.
  - `## Exit` — `- Judged by: machine | human | both` + văn xuôi: máy kiểm gì, người duyệt gì.
  - `## Capabilities` — `### CAP-<id>-NN — <tên>` + `- Rule:` + `- Judged by: machine | agent | human` +
    `- Artifact:` + `- Fail example:` (bắt buộc, 1 dòng) + `- Pass example:` (tuỳ chọn, 1 dòng).
  - `## Not in this stage` — tối đa 5 gạch.
  - `## Rationale` — tối đa 5 gạch, chỉ ghi lựa chọn đã bỏ và vì sao.
  - Bỏ so với D-011: `## Invariants` (quan hệ ghi ở `invariants.md`), dòng `Skippable` (ghi ở `job-types.md`).
- **Invariant** (`invariants.md`), mỗi luật:
  `### INV-NNN — <tên>` + `- Rule:` + `- Checked at:` (stage mà khi kết thúc luật phải đúng) +
  `- Warned from:` (tuỳ chọn, stage báo sớm, phải đứng trước `Checked at`) + `- Only for:` (tuỳ chọn, job
  type; bỏ dòng = mọi loại) + `- Fail example:` + `- Why:` (một câu).
  - Không `Judged by`: invariant luôn do máy kiểm; luật xuyên stage cần người/agent phán là capability của `verify`.
  - Không `Engine` / `Enforced by` / `Tested by` như v1: chúng trỏ tới engine, thuộc SP4.
- **Job type** (`job-types.md`): bảng `Job type · Definition · Optional · Skipped`; bảng `Added artifacts`:
  `Job type · Artifact · Produced by · Consumed by · Description`; `## Why` mỗi loại một gạch.
  `Definition` viết kiểu phân biệt với loại gần nó; trình biên dịch đưa nó vào hợp đồng máy (agent cần để
  phân loại việc ở `plan`).
- **`overview.md`**: bảng 5 khái niệm; kịch bản xuyên suốt một việc qua 8 stage; lý do chung (không lặp ở từng trang).
- **Trình biên dịch** — chặn: thiếu mục / sai thứ tự; văn xuôi bắt buộc rỗng; giá trị enum sai; ô bảng sai
  dạng; id trùng; tham chiếu trong backtick (stage, artifact, `CAP-…`, `INV-…`) không tồn tại; artifact
  được đọc mà không stage/job type nào tạo; `Warned from` không đứng trước `Checked at`; `generated/` lệch
  (ở CI). Cảnh báo: vượt giới hạn độ dài. Tự suy: stage bị bỏ / tuỳ chọn với một job type → input
  `Required: yes` lấy từ stage đó được phép vắng với job type đó.
- **Phía engine (SP4)**: mỗi `Fail example` phải có một test; máy chặn ví dụ không có test.
- **Cold read** — một trang chỉ xong khi qua: chỉ với trang đó + `overview.md`, trả lời được
  (1) là gì, vì sao cần; (2) nhận gì; (3) trả gì; (4) khi nào xong, ai cho phép; (5) một ví dụ làm sai
  cụ thể. Vòng 1: agent ở phiên trắng trả lời. Vòng 2: người đọc trang + câu trả lời, duyệt hoặc chỉ
  chỗ gây hiểu sai.
- Đánh đổi đã chấp nhận: `Rule` và văn xuôi bằng tiếng Việt; cần quốc tế hoá thì xem lại.
- Còn phải viết (nội dung duyệt sau): invariant "stage `optional` bị bỏ phải có người duyệt việc bỏ".

### D-013 — Không commit hợp đồng máy (2026-11-25)
- Thay một phần: D-005 ("máy kiểm file máy đã commit khớp kết quả biên dịch").
- Chọn: hợp đồng máy chỉ sinh lúc chạy test và lúc phát hành (đóng vào `.pyz`). Chỉ commit phần sinh cho
  người đọc (`interface/generated/`), mở đầu bằng dòng báo "sinh tự động — đừng sửa tay"; CI chặn khi lệch.
- Vì sao: không có bản commit thì không thể lệch; người đóng góp không phải nhớ chạy build.

### D-014 — Chỉnh khuôn sau cold read lần 1 trang `require` (2026-11-25)
- Thay một phần: D-012.
- Bối cảnh: agent làm cold read (chỉ trang `require`) tìm ra: Exit ghi `Judged by: both` nhưng mọi capability
  là `machine` (hai nguồn lệch nhau); luật "chữ trong backtick phải tồn tại" chặn nhầm giá trị như
  `blocking`; tiền tố "Bỏ:" khó hiểu; không rõ máy và người ai trước, lúc nào xong.
- Chọn:
  - **K1** — bỏ dòng `Judged by` ở `## Exit`; máy suy ra từ `Judged by` của các capability. Exit chỉ còn văn xuôi.
  - **K2** — `overview.md` có bảng **Giá trị** (giá trị · dùng ở đâu · nghĩa). Mọi chữ trong backtick phải
    là tên stage, artifact, mã, hoặc giá trị trong bảng này; trình biên dịch chặn chữ lạ.
  - **K3** — gạch đầu dòng trong `## Rationale` mở bằng "Đã loại:".
  - **K4** — thứ tự kết thúc chung, ghi một lần ở `overview.md`: máy kiểm trước, người duyệt sau khi máy
    đạt; stage xong khi mọi capability đạt. Trang stage không nhắc lại.
  - `overview.md` nói rõ: interface không quy định định dạng file, nơi lưu, hay dạng dấu duyệt (thuộc SP3).

### D-015 — Chỉnh sau cold read lần 2 trang `require` (2026-11-25)
- Bối cảnh: cold read lần 2 (trang + `overview.md`) thấy quy tắc "máy trước, người sau" mâu thuẫn với
  `CAP-require-03` (máy kiểm dấu duyệt, mà dấu duyệt chỉ có sau khi người duyệt); `CAP-require-01` gộp
  phần máy kiểm chính xác được với phần máy không phán được ("phải nhanh").
- Chọn:
  - **P1** — "dấu duyệt gắn với nội dung" là invariant, không phải capability: `INV-001` trong
    `interface/invariants.md`, áp cho mọi artifact mà một capability `human` nhận phán. Artifact cần
    duyệt suy ra từ capability `human`, không khai riêng. `Checked at` hiện là `require`, `design`; thêm
    stage khi viết trang của nó.
  - **P2** — thứ tự kết thúc: máy + agent kiểm nội dung → người duyệt (nếu stage có capability `human`)
    → máy xác nhận dấu duyệt khớp và kiểm invariant. Nội dung đổi sau khi duyệt → quay lại đầu. Bước
    gác cuối luôn là máy.
  - **B** — tách capability theo người phán được: máy kiểm "có nguồn trong work item, có tiêu chí";
    agent kiểm "tiêu chí quan sát được".
  - Sửa chữ: thêm khái niệm yêu cầu, tiêu chí chấp nhận, câu hỏi mở, task, agent, người duyệt; bỏ chữ
    "engine" khỏi overview; liệt kê tên trường của capability; tên thư mục và tên trường không viết trong
    backtick; ô bảng chứa tên artifact/stage không cần backtick.

### D-016 — Chỉnh sau cold read lần 3 trang `require` (2026-11-25)
- Thay một phần: D-012 (bỏ `## Exit`, thêm cột `Approval`), D-015 (artifact cần duyệt khai rõ, không suy ra).
- Bối cảnh: cold read lần 3 (overview + invariants + require) ra 4 MAJOR — đều là quyết định nội dung trang
  chưa nói ra: `open-questions` có cần dấu duyệt không; `INV-001` thiếu stage kiểm; "một nguồn" là đúng
  một hay ít nhất một; ranh giới "rút từ nguồn" / "tự trả lời" / "thêm phạm vi".
- Chọn:
  - **D1** — bảng Output có cột `Approval` (`yes`/`no`): artifact cần người duyệt duyệt cả khối, kèm dấu
    duyệt. `INV-001` dùng cột này, không suy từ capability `human` nữa. `open-questions` = `no`: duyệt
    từng câu bằng câu trả lời. Thêm `CAP-require-05` (agent): câu trả lời khác giả định → yêu cầu trỏ
    tới câu hỏi đó được sửa (khi đó `INV-001` buộc duyệt lại `requirements`).
  - **D2** — giá trị `all` cho `Checked at`; `INV-001` kiểm ở mọi stage.
  - **D3** — mỗi yêu cầu chỉ ra **ít nhất một** nguồn; nguồn là một mục trong work item hoặc một câu hỏi
    mở (yêu cầu dựa trên giả định).
  - **D4** — bỏ mục `## Exit`: sau D-014/D-015 nó chỉ chép lại capability bằng lời khác rồi lệch. Trang
    stage còn **6 mục**: Definition, Input, Output, Capabilities, Not in this stage, Rationale. Máy sinh
    phần "xong khi nào" của từng stage vào `generated/overview.md`.
  - M4: ranh giới ba trường hợp ghi ở `Not in this stage`; thêm khái niệm "phạm vi" ở overview.
  - Sửa chữ: "bước gác" → "bước kiểm cuối"; định nghĩa nhánh chính, phiên làm việc mới, ticket; lời người
    = lời người duyệt được ghi lại; mẫu mã không viết trong backtick; thêm lý do loại hai mức chặn.
- Tiêu chí dừng cold read: lần 4 là lần cuối của vòng 1. MAJOR còn lại thuộc trang khác hoặc SP3 → ghi vào
  § Đang mở, chuyển trang cho người duyệt; không lặp tiếp.

### D-017 — Agent rà trang `require` một lượt trước khi người duyệt (2026-11-25)
- Bối cảnh: người yêu cầu rà thêm một lượt sau 4 lần cold read. Agent đối chiếu ba file với D-011…D-016 và
  "Lý do chung" của overview; kiểm máy (backtick, giới hạn độ dài) đều đạt.
- Sửa (hệ quả trực tiếp của nguyên tắc đã chốt):
  - **R1** — "điều máy kiểm được thì máy phải kiểm": "mọi câu `blocking` đã có câu trả lời" chuyển từ
    capability `human` sang `CAP-require-03` (machine). `CAP-require-04` giữ phần chỉ người làm được; ví
    dụ sai mới: agent tự điền câu trả lời thay người duyệt.
  - **R2** — `CAP-require-05` bỏ "dù lúc đó đang ở stage nào": capability của `require` mà áp ở mọi stage
    là luật xuyên stage, trái overview ("luật xuyên stage cần agent phán → capability của `verify`"). Câu
    trả lời đến muộn: SP3 + một capability của `verify` (ghi chú bên dưới). Bỏ luôn vế "phải duyệt lại
    (`INV-001`)" — `INV-001` đã giữ, không nhắc lại.
  - **R3** — mức `review-blocking` không có luật nào buộc → thêm `INV-002` (Checked at: verify).
  - **R4** — `blocking` = "trả lời trước khi `require` xong" thay cho "trước khi `design` bắt đầu": đúng cả
    với job type bỏ `design`.
  - **R5** — overview: quay lại bước 1 khi nội dung đổi **sau bước 1** (không chỉ sau khi duyệt), vì
    `CAP-require-05` sửa yêu cầu giữa lúc người trả lời và lúc người duyệt.
  - **R6** — mô tả `open-questions` bỏ "ghi ngay cạnh câu hỏi" (là chuyện định dạng, ngoài interface).
  - **R7** — giá trị trong dòng trường không viết trong backtick (`Checked at: all`, như `Judged by: machine`).
  - **R8** — `INV-001` áp cho "mọi artifact đã có"; sửa câu chữ: "Yêu cầu" trong khái niệm, "người duyệt duyệt".

### D-018 — Người duyệt trang thử `require` (2026-11-25)
- Duyệt: `interface/stages/01-require.md`, `interface/invariants.md` (`INV-001`, `INV-002`), và
  `interface/overview.md` — phần khái niệm, "Khi nào một stage xong", bảng Giá trị, cách đọc trang, lý do chung.
- Còn là nháp trong `overview.md` (duyệt sau): câu một dòng của các stage khác `require` trong bảng Luồng
  (duyệt khi viết trang của stage đó); kịch bản xuyên suốt (viết khi đủ 8 trang); nghĩa của `agent` (chờ SP3).
- Khuôn sau trang thử là bản hiện hành, gom lại ở `docs/specs/SP1-interface.md`.

### D-019 — Người duyệt trang `plan` (2026-11-27)
- Duyệt: `interface/stages/00-plan.md` (qua 2 lần đọc lạnh); trong `overview.md` thêm khái niệm "điểm xuất phát"
  (dự án mới = "chưa có mã") và con trỏ tới danh sách job type.
- Chọn (theo đề xuất của agent):
  1. Giữ `CAP-plan-02` (agent): nguồn chỉ là tham chiếu có định danh hoặc lời người duyệt chép nguyên văn —
     mới so với v1 (v1 chỉ là quy tắc trong hướng dẫn phase). Vì: gốc của chuỗi truy vết; máy không phân biệt
     được lời người thật với câu agent gắn nhãn "lời người duyệt".
  2. Ưu tiên và ước lượng (v1 `CAP-plan-03/04`) ghi ở `Not in this stage`: quyết định giữa nhiều việc, quy trình
     đi theo một việc. Cần đo ước lượng sau này → thêm capability bằng D mới.
  3. `operational-feedback` là Input `Required: no` của `plan` (khớp vòng operate → plan); yêu cầu từ ngoài không
     làm artifact giả.
  4. "Vào ở phase nào cũng được" của v1 → SP3; `INV-001` đã buộc artifact nhập từ ngoài qua người duyệt.
- Không ghi dòng "ai cho phép kết thúc" ở trang: có chủ ý (D-016 D4).

### D-020 — Người duyệt trang `design` (2026-11-27)
- Duyệt: `interface/stages/02-design.md` (2 lần đọc lạnh). Người đồng ý cả 5 đề xuất; trang giữ nguyên.
- Chọn:
  1. Ngưỡng quyết định: người có hiểu biết có thể chọn khác **và** đổi về sau tốn hơn một lần sửa nhỏ (nhiều chỗ,
     dữ liệu đã lưu, giao diện bên ngoài dùng, không đảo ngược được). Chỉ vế đầu thì mọi chi tiết thành quyết định.
  2. `work-item` là Input của `design` (mã ở điểm xuất phát); máy kiểm thiết kế nêu mã bị đụng tới.
  3. `design` Approval `yes` cả khối, người duyệt duyệt từng quyết định (`CAP-design-04`); duyệt lại một quyết định
     hay cả khối → SP3.
  4. Mode 2 chống neo → SP7 (cần khái niệm mức rủi ro). 5. v1 `CAP-design-04` (tri thức bền vững) → SP7.
- Liên kết yêu cầu ↔ thiết kế ghi ở phía thiết kế (phần mô tả ghi yêu cầu nó phục vụ), không sửa `requirements` đã duyệt.
- Trang đã duyệt bị sửa chữ theo: `INV-001` (ví dụ "stage `design`"); `overview.md` (Work item, Yêu cầu, Câu hỏi mở,
  Quyết định, câu `design`).

### D-021 — Người duyệt trang `breakdown` và `INV-003..005` (2026-11-27)
- Duyệt: `interface/stages/03-breakdown.md` + `INV-003`, `INV-004`, `INV-005` trong `invariants.md` (2 lần đọc lạnh).
  Người đồng ý cả 5 đề xuất; trang giữ nguyên.
- Chọn:
  1. Thêm `INV-003` (truy vết task ↔ yêu cầu/phát hiện), `INV-004` (task chỉ dựa quyết định có trong thiết kế),
     `INV-005` (artifact dựng từ bản hiện hành của input; báo từ `design`, chặn ở `verify`) — từ INV-001/002/006 của v1.
     `INV-005` bắt chỗ `INV-001` không bắt: artifact không đổi nhưng input của nó đã đổi.
  2. Không hoãn yêu cầu trong kế hoạch (v1 cho): hoãn là đổi phạm vi → quay lại `require`, người duyệt duyệt lại.
  3. `review-report` là Input không bắt buộc; task sửa phát hiện nối thêm vào cuối, task cũ giữ nguyên (như v1).
  4. `task-plan` Approval `no` (như v1): máy kiểm truy vết, agent kiểm không thêm lựa chọn mới.
  5. `CAP-breakdown-02` (task đủ nhỏ, thứ tự làm được) và `-03` (không lựa chọn ngoài thiết kế), đều agent — mới so với v1.
- Trang đã duyệt bị sửa chữ theo: `overview.md` (Artifact ghi phiên bản input; Phát hiện; Phiên bản; Task; câu `implement`;
  sơ đồ có vòng `verify` → `breakdown`); `invariants.md` (nghĩa của Warned from).

### D-022 — Người duyệt trang `implement` và `INV-006` (2026-11-27)
- Duyệt: `interface/stages/04-implement.md` + `INV-006` (3 lần đọc lạnh, lần cuối không MAJOR). Người đồng ý cả 5
  đề xuất; trang giữ nguyên.
- Chọn:
  1. `INV-006` (mọi yêu cầu có test hoặc kiểm tay có lý do) chặn ở `implement`, không đợi `verify`: `verify` không
     sửa mã, chặn muộn chỉ làm vòng sửa dài hơn.
  2. Kiểm tay: kế hoạch quyết task nào kiểm tay; người kiểm là người duyệt hoặc agent khác agent đang làm; máy kiểm
     bản ghi đủ ý (ai, gì, thấy gì, vì sao không test được); `verify` phán nội dung.
  3. File ngoài kế hoạch chặn ở `implement` (v1 cảnh báo, chặn ở review); v1 `CAP-implement-04/05` gộp thành
     `CAP-implement-03`.
  4. Mới so với v1: chạy test trên điểm xuất phát (`CAP-implement-02`); khai test có sẵn bị sửa/xoá cho mọi loại việc
     (`CAP-implement-04`); task làm lần lượt.
  5. `security-evidence` ở `implement`, `verify` đọc; v1 `CAP-implement-07`, INV-012, INV-013 → SP7.
- Stage chỉ có capability `machine`: việc cần phán thuộc `verify`.
- Không trang đã duyệt nào bị sửa chữ theo.

### D-023 — Người duyệt trang `verify` và `INV-007` (2026-11-27)
- Duyệt: `interface/stages/05-verify.md` + `INV-007` (3 lần đọc lạnh; lần 3 còn 4 MAJOR: 3 sửa chữ đã sửa, 1 hỏi
  người ở mục 6). Người đồng ý cả 6 đề xuất; trang giữ nguyên.
- Chọn:
  1. Merge ở `deploy`: `verify` kết thúc bằng phán quyết merge được người duyệt xác nhận, người duyệt merge ở
     `deploy`. `INV-002` giữ `Checked at: verify`.
  2. `CAP-verify-03` (agent): đối chiếu yêu cầu với câu trả lời của câu hỏi mở nó trỏ tới (bắt câu trả lời đến
     muộn, D-017 R2).
  3. `INV-007` (`Checked at: verify`): mọi yêu cầu có phán quyết trong báo cáo rà (v1 INV-004).
  4. Kiểm thử đầu-cuối, đo tải, UAT là `CAP-verify-04`, `-05`, `-07`: mô tả trạng thái đích, bắt buộc dù engine
     chưa làm được.
  5. Giữ `CAP-verify-06` (người đọc mã nhạy cảm, v1 `CAP-verify-02`); tri thức bền vững (v1 `CAP-verify-06`) → SP7.
  6. Judged by `agent` ở `verify`: người đồng ý, nhưng lời đề xuất không được ghi vào repo. Ghi theo trang hiện
     hành: agent phán là agent phiên trắng, không phải agent đã làm thay đổi (`CAP-verify-01`). Bảng Giá trị ghi
     "khác với agent đang làm việc"; nghĩa đầy đủ vẫn chờ SP3 (D-018).
- `overview.md` câu `deploy` đã khớp mục 1, không đổi. Không trang đã duyệt nào bị sửa chữ theo.

### D-024 — Judged by `agent` ở `verify` là chính agent rà (2026-11-27)
- Làm rõ: D-023 mục 6.
- Lựa chọn: (A) "agent đang làm việc" là agent đã làm ra thay đổi: agent rà phiên trắng là agent phán, người duyệt
  xác nhận (`CAP-verify-08`); (B) là agent đang viết báo cáo rà: cần thêm một agent chấm báo cáo.
- Chọn: A — trang `verify` đã viết theo A; báo cáo đã có máy kiểm tính khớp (`CAP-verify-02`, `INV-007`) và người
  xác nhận; B thêm chi phí mà vẫn còn câu hỏi ai chấm agent thêm vào. Đánh đổi: agent rà phán sai "đạt" thì chỉ
  người duyệt bắt được.
- Trang đã duyệt bị sửa chữ theo: `overview.md`, dòng `agent` của bảng Giá trị. Nghĩa đầy đủ của `agent` vẫn chờ SP3.

### D-025 — Người duyệt trang `deploy` (2026-11-27)
- Duyệt: `interface/stages/06-deploy.md` (3 lần đọc lạnh). Người đồng ý 4 đề xuất sau lần 1; các sửa sau lần 2, 3 là chữ.
- Chọn:
  1. `delivery` Approval `no`: kết quả phát hành ghi sau khi người xác nhận đường lui, duyệt cả khối sẽ mất hiệu lực
     mỗi lần hệ thống triển khai báo về; người duyệt xác nhận từng phần (merge, đường lui hoặc "không phát hành").
  2. `deploy` không bao giờ bị bỏ (merge nằm ở đó); chỉ phần phát hành được vắng, ghi lý do, người duyệt xác nhận
     trước khi merge. v1 cho bỏ `deploy` ở cả 5 loại việc — không theo (Task 8 phải khớp).
  3. Merge chỉ khi phiên bản sắp merge trùng phiên bản đã rà và phán quyết là "nên merge" (`CAP-deploy-01`, máy kiểm
     trước merge); không đồng ý phán quyết thì sửa báo cáo ở `verify`.
  4. Phát hành không đạt: người duyệt quyết hoàn tác hoặc phát hành lại; chưa có một trong hai thì stage chưa xong; lỗi
     đã gây hoàn tác đi qua `operate` thành việc mới, không quay lại `implement` (thay đổi đã merge).
  5. Triển khai thật là việc của hệ thống bên ngoài; `CAP-deploy-04` chỉ đòi kết quả do hệ thống đó báo về, máy ghi.
  6. `CAP-deploy-02` giữ `Judged by: human` như `CAP-verify-06` (người làm và chịu trách nhiệm).
- Trang đã duyệt bị sửa chữ theo: `overview.md` mục "Khi nào một stage xong" — bước 1 kiểm cả điều phải đúng trước việc
  người làm; bước 2 thêm việc chỉ người được làm (như merge); bước 3 kiểm kết quả việc người làm; chỉ nội dung do agent
  viết mới làm quay lại bước 1.

### D-026 — Người duyệt trang `operate` (2026-11-27)
- Duyệt: `interface/stages/07-operate.md` (3 lần đọc lạnh; các sửa sau mỗi lần là chữ hoặc hệ quả của D-025).
- Chọn:
  1. Output `operational-feedback` (khớp Input của `plan`), Approval `no`: người duyệt quyết từng mục ngay khi mục được ghi.
  2. Quan sát production là `CAP-operate-01` (machine): tín hiệu do hệ thống giám sát bên ngoài báo về, máy ghi.
  3. Người duyệt quyết mỗi mục thành việc mới hay không, kèm lý do (`CAP-operate-03`, v1 `CAP-operate-02`); quyết cả
     hoàn tác khi sự cố xảy ra với bản đang chạy. Lỗi đã gây hoàn tác luôn thành việc mới.
  4. Hậu kiểm sự cố (postmortem) không vào interface.
  5. Mới: khoảng theo dõi — tính từ lúc phát hành, độ dài người duyệt đặt, kết thúc khi hết thời gian hoặc khi hoàn tác —
     để stage có điểm kết thúc; không phát hành thì stage xong ngay.
  6. Mới: `CAP-operate-02` (agent) — agent không làm ra thay đổi ghi mọi điều bất thường thành mục, không tự bỏ.
- Không trang đã duyệt nào bị sửa chữ theo.

### D-027 — Người duyệt `job-types.md` và `INV-008`…`INV-013` (2026-11-27)
- Duyệt: `interface/job-types.md` + `INV-008`…`INV-013` trong `invariants.md` (3 lần đọc lạnh, lần cuối không MAJOR).
  Người đồng ý 5 đề xuất sau lần 1; sửa sau lần 2, 3 là chữ.
- Chọn:
  1. 5 loại như v1; `Definition` mỗi loại nói khác loại gần nó ở đâu. `design` Optional ở `bugfix`, `refactor`; Skipped ở
     `chore`. Không loại nào bỏ `deploy` (D-025). Khái niệm "mã production" (người duyệt khai) ở `job-types.md`.
  2. Luật riêng thành invariant Only for (từ v1 INV-007…011), đều chặn ở `implement`: `INV-008` test tái hiện đỏ rồi xanh;
     `INV-009` yêu cầu ghi loại, yêu cầu giữ hành vi có test có sẵn (báo từ `require`); `INV-010` không xoá test có sẵn,
     kể cả đã khai; `INV-011` số đo trước/sau do máy ghi; `INV-012` không đụng mã production, thư viện đổi được khai.
  3. `INV-013`: bỏ stage tuỳ chọn ghi trong `requirements` kèm lý do, duyệt cùng danh sách yêu cầu; Checked at `breakdown`.
     Không ghi ở `work-item`: quyết muộn sẽ làm `work-item` đổi, phải chạy lại `require`.
  4. → SP7: `bugfix` không thêm hành vi mới; `chore` không nâng phiên bản lớn. Bỏ: hai việc agent phán ở `verify` của v1
     (vì sao test tái hiện đỏ; sửa test không đổi khẳng định) — đã có `INV-008`, `CAP-verify-01`, `CAP-implement-04`.
  5. Ranh giới chặt: lỗi "hiển nhiên" chưa ghi ở tài liệu, yêu cầu hay phiên bản trước là `feature`.
- Trang đã duyệt bị sửa chữ theo: `overview.md` (backtick được chứa tên job type; dòng Job type trỏ tới `job-types.md` và
  invariant có Only for).

### D-028 — Người duyệt `overview.md` đã hoàn thiện (2026-11-27)
- Duyệt: Khái niệm (thêm Thay đổi, Phán quyết, Bằng chứng, Phát hành, Đường lui; sửa Stage, Quyết định, Dấu duyệt —
  "xác nhận" là duyệt một điều cụ thể —, Invariant, Task), bảng Luồng khớp 8 trang, Lý do chung (merge là điểm cuối của
  lõi; phần phát hành của `deploy` và `operate` là điểm nối), Kịch bản xuyên suốt.
- Kịch bản: người chọn `feature` "khoá tài khoản sau 5 lần đăng nhập sai" (có `design`) thay cho `bugfix` đề xuất.
- Giá trị phán quyết ("đạt", "nên merge", mức "chặn"/"nên sửa") định nghĩa bằng văn xuôi ở Khái niệm, không vào bảng
  Giá trị: các trang viết chúng trong ngoặc kép, không trong backtick.
- Giữ: nghĩa đầy đủ của `agent` chờ SP3.

### D-029 — SP1 xong: người duyệt cả bộ `interface/` (2026-11-27)
- Duyệt: `overview.md`, `invariants.md` (`INV-001`…`INV-013`), `job-types.md`, 8 trang stage — sau kiểm chéo (luật chặn §5 của
  spec đạt trên cả bộ) và 3 lần đọc lạnh toàn bộ (8, 4, 2 MAJOR; lần 3 chỉ còn sửa chữ).
- Chọn trong lúc đọc lạnh toàn bộ:
  1. `INV-005` không tính `open-questions` (câu trả lời khác giả định đã buộc sửa `requirements`), và không tính
     `review-report` khi kiểm ở `verify` (để vòng sửa khép được).
  2. `CAP-verify-05`: yêu cầu không nêu mục tiêu tải hay độ trễ → agent rà ghi phát hiện chặn, quay lại `require`.
  3. Lượt `verify` cho "không nên merge" xong khi người duyệt xác nhận báo cáo; `CAP-verify-04`, `-05`, `-07` và `INV-002`
     chỉ bắt buộc ở lượt cho "nên merge".
- Sửa nhất quán (trang đã duyệt đổi chữ theo): `review-report` ghi lựa chọn của người duyệt với phát hiện nên sửa;
  `requirements` ghi stage bị bỏ (`INV-013`); `breakdown` dựng lại kế hoạch khi phát hiện qua `require`/`design`; lời khai
  của `change` gồm điều job type đòi khai; người duyệt đặt khoảng theo dõi (`CAP-operate-03`); kịch bản xuyên suốt.
- MINOR còn lại giữ ở § Đang mở, sửa ở lần chỉnh interface sau (SP2 sẽ bắt một phần bằng máy).
- Tiếp: SP7 — chọn lại tính năng của v1.

### D-030 — SP7 vấn đề 1: tri thức bền vững — lõi nhỏ ở interface, cơ chế cho SP3/SP4 (2026-11-28)
- Bài toán: phiên agent mới chỉ có repo phải biết vì sao mã như vậy (D-004); tài liệu lệch mã tệ hơn không có. v1 giải bằng
  ADR máy dựng lại so byte, luật `BR-`, phạm vi tài liệu, verdict stale, chỉ mục máy giữ — điểm yếu 18–21 của v1 đều nằm ở
  cơ chế này (trùng số ADR, phạm vi thô nên quen tay `pass`, nguồn đổi sau khi nâng).
- Phương án: A. đưa đầy đủ như v1 vào interface (chặt nhất, kéo ADR/`BR-`/chỉ mục vào interface, trái D-014);
  **B. lõi nhỏ ở interface, cơ chế cho SP3/SP4**; C. để sau (nhẹ nhất, trái D-004).
- Chọn **B**. Interface đòi ba điều:
  1. `design` đọc tri thức có sẵn của phần mã bị đụng; thiết kế ghi đã dựa vào hay đi ngược tri thức nào.
  2. Người duyệt đánh dấu quyết định hoặc yêu cầu cần lưu bền; khi đó thay đổi phải chứa tài liệu tương ứng (máy kiểm là có).
  3. `verify` phán tài liệu bị thay đổi ảnh hưởng còn đúng không (agent rà phán, người duyệt xác nhận).
- Chuyển cho SP3/SP4: định dạng ADR, đánh số, chỉ mục, phạm vi tài liệu, máy dựng lại để so, con trỏ tới mục (v1 INV-012,
  INV-013). `/aw-bootstrap` thành tiện ích của SP3/SP5 (dựng tri thức ban đầu cho repo có sẵn), không phải khái niệm interface.
- `implement` đọc tri thức (v1 `CAP-implement-07`) không thành capability riêng: `implement` theo thiết kế đã ghi tri thức
  dùng tới; nạp gì vào ngữ cảnh agent là việc của SP3.
- Lý do: ba điều trên là phần v1 chứng minh là cần; phần gây đau ở v1 nằm ở cơ chế, không ở nhu cầu.

### D-031 — SP7 vấn đề 2: mức rủi ro và chống neo bản nhẹ (2026-11-28)
- Bài toán: agent đề xuất thì người duyệt dễ gật theo (neo); với việc khó đảo ngược (tiền, schema lõi, tích hợp mới) duyệt
  cho qua rất đắt. v1: `Risk: high|normal` ở spec, `high` → Mode 2 (người viết quyết định trước, agent chỉ phản biện);
  Mode 2 phải chữa hai lần (người bị bỏ trơ → hỏi dẫn; hỏi từng quyết định → gom một lượt).
- Phương án: A. giữ Mode 2 như v1 (mạnh nhất, nặng — người phải tự nghĩ phương án); **B. mức rủi ro ở interface, chống neo
  bản nhẹ**; C. bỏ, dựa `CAP-design-01`/`-04` (gọn, không bảo đảm gì cho việc rủi ro cao).
- Chọn **B**:
  - Mức rủi ro chốt ở `require`, agent đề xuất kèm lý do, người duyệt chốt.
  - Rủi ro cao → mỗi quyết định ở `design`: agent liệt kê phương án và đánh đổi, không đề xuất, không xếp hạng; người duyệt
    chọn và ghi lý do bằng lời mình; sau đó agent mới phản biện.
  - Máy kiểm: có mức rủi ro; rủi ro cao thì mỗi quyết định có lý do do người ghi. Agent rà ở `verify` phán "agent không gợi ý".
- Chốt theo đề xuất của agent (người duyệt chọn B, không sửa hai điểm phụ): hai bậc cao/thường như v1; thay đổi đụng mã
  đã khai nhạy cảm (`CAP-verify-06`) thì mặc định rủi ro cao.
- Lý do: thứ chống neo là người chọn trước khi nghe ý agent; bắt người tự nghĩ phương án thêm ít mà là chỗ v1 đau. Gắn với
  mã nhạy cảm để không khai hai lần.

### D-032 — SP7 vấn đề 3: truy vết nguồn — con trỏ tới đoạn và phủ chiều ngược (2026-11-28)
- Bài toán: `CAP-require-01` buộc chỉ ra nguồn nhưng còn hai lỗ — nói sai nguồn (diễn giải lệch, trỏ nhầm mục) và bỏ sót
  nguồn (nguồn nói mà không yêu cầu nào nhận).
- Phương án đã xét: A. câu trích nguyên văn, máy kiểm có trong nguồn; B. không trích, agent rà ở `verify`; **C. con trỏ
  chính xác tới đoạn, máy giải con trỏ**; D. agent rà phiên trắng ở `require`; **E. phủ chiều ngược nguồn → yêu cầu**;
  F. độ chặt theo rủi ro.
- 3a — chọn **C + E**:
  - Work item giữ bản chữ của nguồn, chia đoạn trỏ được (lời người duyệt nói miệng cũng ghi thành chữ ở đây); bản đã ghi
    không sửa, nguồn đổi thì thêm bản mới.
  - Mỗi yêu cầu trỏ tới đoạn cụ thể nó dựa vào; máy kiểm mọi con trỏ tới đoạn có thật. Khi duyệt `require`, công cụ hiện
    đoạn nguồn cạnh từng yêu cầu; người duyệt phán khớp.
  - Mỗi đoạn nguồn được ít nhất một yêu cầu trỏ tới, hoặc ghi "ngoài phạm vi" kèm lý do (người duyệt duyệt cùng
    `requirements`); máy kiểm không đoạn nào bị bỏ.
  - Loại A (chép chữ thêm, C kiểm tương đương), B (bắt quá muộn), D (thêm lượt agent mà vẫn có thể sai), F (thêm nhánh
    luật; C+E đủ nhẹ cho mọi việc).
- 3b — nhãn nguồn (`[JIRA]`, `[FILE]`…) và mã `Q-NNN` chuyển cho SP3 (định dạng); interface chỉ đòi nguồn và câu hỏi mở
  trỏ tới được.
- 3c — giữ "ít nhất một nguồn" (D-016 D3): yêu cầu còn là giả định chừng nào còn câu hỏi nó dựa vào chưa trả lời; câu trả
  lời khác giả định → `INV-005` buộc sửa `requirements`. "Đúng một" bắt tách giả tạo.
- Chuyển cho SP3: định dạng bản chữ nguồn, cách chia đoạn, dạng con trỏ, hiển thị cạnh nhau.

### D-033 — SP7 vấn đề 4: agent phán "đạt" phải có bằng chứng (2026-11-28)
- Bài toán: capability `Judged by agent` (quyết định ngầm, lệch quyết định, mã làm đúng yêu cầu…) — agent được kết luận
  tới đâu. v1: LLM checker không bao giờ nói "đạt", chỉ ghi phát hiện chặn (thực chất "đạt ngầm" khi không có phát hiện);
  v2 D-024: agent rà phán đạt/không, người duyệt xác nhận — agent phán nhầm "đạt" chỉ người duyệt bắt.
- Phương án: A. giữ D-024 ("đạt" trông như đã kiểm xong, dễ xác nhận cho qua); B. về v1, chỉ được chặn (người nhẹ nhất,
  agent bỏ sót thì không ai thấy agent đã nhìn gì); **C. bất đối xứng, "đạt" phải có bằng chứng**.
- Chọn **C**:
  - "Không đạt" của agent đủ để chặn.
  - "Đạt" kèm bằng chứng trỏ tới chỗ cụ thể (đoạn mã, test, mục artifact), cùng loại con trỏ máy giải được như D-032;
    "đạt" không bằng chứng hoặc con trỏ hỏng thì máy coi là chưa phán.
  - Người duyệt xác nhận báo cáo, bằng chứng hiện cạnh từng mục (giữ D-024).
  - Áp cho mọi capability `Judged by agent` ở mọi stage, không chỉ `verify`.
- Lý do: giữ ý v1 ("đạt" không rẻ) mà vẫn giữ người xác nhận; dùng lại con trỏ D-032, không thêm khái niệm. Đánh đổi:
  báo cáo dài hơn; bằng chứng thật vẫn có thể bị hiểu sai, người duyệt là chốt cuối.

### D-034 — SP7 vấn đề 5: luật treo của `bugfix` và `chore` (2026-11-28)
- 5a — `bugfix` không thêm hành vi mới (máy không phân biệt sửa với thêm). Phương án: **A. capability agent ở `verify`,
  chỉ `bugfix`**; B. chuyển lên `require`: mỗi yêu cầu `bugfix` trỏ (D-032) tới chỗ hành vi đúng đã định nghĩa, cộng vế
  chung "không thêm hành vi ngoài yêu cầu" ở `verify`; C. bỏ.
  - Chọn **A** (người duyệt chọn khác đề xuất B của agent): agent rà liệt kê mọi thay đổi hành vi quan sát được trong
    diff; mỗi thay đổi trỏ tới chỗ hành vi đúng đã được định nghĩa (tài liệu, yêu cầu đã duyệt, phiên bản trước), bằng
    chứng theo D-033; thiếu thì phát hiện chặn. Đánh đổi: bắt sau khi đã code.
- 5b — `chore` không nâng phiên bản lớn (v1 INV-011). Phương án: A. cấm nâng bản lớn theo semver (trói interface vào cách
  đánh số từng hệ sinh thái, trái D-014); B. bỏ, dựa test và kiểm thử đầu-cuối; **C. phá vỡ theo lời chính thư viện**.
  - Chọn **C**: thư viện được nâng mà ghi chú phát hành có thay đổi phá vỡ thì việc không phải `chore` mà là `refactor`
    (`INV-009` giữ hành vi bằng test có sẵn). Agent rà phán ở `verify`, bằng chứng là con trỏ tới ghi chú phát hành
    (D-033). Đánh đổi: ghi chú phát hành kém thì agent phán sai.

### D-035 — SP7 vấn đề 6: phần mã của task quá rộng — chặn trước bằng ngưỡng, đo sau bằng thực tế (2026-11-28)
- Bài toán: `CAP-implement-03` chỉ chặt bằng phần mã đã khai; task khai `src/**` thì luật luôn đạt. `task-plan` Approval
  `no` nên không người nào duyệt độ rộng. v1: vế sau `CAP-implement-05` báo mẫu quá rộng.
- Phương án: **A. máy kiểm ngưỡng ở `breakdown`**; B. agent phán ở `breakdown` (mơ hồ, dễ cho qua); **C. máy đo sau ở
  `verify`** (khai so với đụng thật); D. bỏ (lỗ `src/**` còn nguyên).
- Chọn **A + C**:
  - A: máy đếm số file phần mã mỗi task khớp trên điểm xuất phát; vượt ngưỡng repo khai thì chặn, trừ khi task ghi lý do
    và người duyệt duyệt riêng lý do đó.
  - C: ở `verify`, máy so phần mã đã khai với file thực sự đổi; khai rộng hơn nhiều thì ghi phát hiện **mức không chặn**
    (mã đã viết, thu hẹp lúc này không sửa được gì); task đã được duyệt vượt ngưỡng ở A thì C không báo.
- Chuyển cho SP3: nơi khai và mặc định của ngưỡng số file (A) và tỉ lệ khai/đụng (C).
- Lý do: A chặn trước vì không ai duyệt `task-plan`; C bắt phần mã dưới ngưỡng mà vẫn quá rộng và cho số liệu để chỉnh
  ngưỡng (nối vấn đề 9). Đánh đổi: hai con số đoán; C có thể nhiễu — giữ ở mức không chặn để không thành "quen tay pass".

### D-036 — SP7 vấn đề 7: lời khai của repo là thứ được duyệt, luật đọc bản ở điểm xuất phát (2026-11-28)
- Bài toán: nhiều luật dựa vào điều repo khai (mã production, mã nhạy cảm `CAP-verify-06`/D-031, ngưỡng phần mã D-035,
  quy ước); interface chỉ ghi "khai ở đâu ngoài interface" → không gì cấm agent sửa chính lời khai để tự nới luật.
  v1: `conventions.md` trong git, `rules_<phase>`/`uses_<phase>`, bản clone chỉ ghi đè khoá máy.
- Phương án: **A. khái niệm "lời khai của repo" ở interface, nội dung/định dạng cho SP3**; B. giữ hiện tại, để SP3 (lỗ tự
  nới luật không được interface đòi vá); C. như v1, `conventions.md` + rules/uses vào interface (trái D-014).
- Chọn **A**:
  1. Lời khai có dấu duyệt của người.
  2. Thay đổi đụng lời khai thì phần đụng đó được người duyệt duyệt riêng (máy kiểm).
  3. Luật dùng lời khai đọc bản ở điểm xuất phát, không đọc bản thay đổi vừa sửa.
  4. Quy ước của repo (cách viết mã, kiến trúc) là một phần lời khai; agent rà ở `verify` phán mã theo quy ước, bằng
     chứng theo D-033; vi phạm ghi phát hiện **mức không chặn** (người duyệt chọn — vi phạm quy ước thường nhỏ).
- Chuyển cho SP3: nơi giữ và định dạng lời khai; `rules_<phase>`/`uses_<phase>` (nạp gì vào ngữ cảnh, gọi skill nào).
- Lý do: điểm 3 chặn thay đổi tự nới luật cho chính nó — cùng ý v1 "bản clone không ghi đè khoá luật".

### D-037 — SP7 vấn đề 8: bảo mật — khung chọn hướng, không theo v1 (2026-11-28)
- Người duyệt yêu cầu tiếp cận lại, không dùng lại v1 (v1 dồn hết vào phát hiện trong mã: nhóm quét + Lens 4 7 hạng mục).
- Hai loại rủi ro: sản phẩm có lỗ hổng; chính quy trình có agent bị lợi dụng (agent có quyền, đọc nội dung không tin cậy).
- Mười hướng: H1 bảo mật thành yêu cầu (tình huống lạm dụng ở `require`); H2 mô hình mối đe doạ ở `design`; H3 luật cấu
  trúc repo khai, máy kiểm; H4 phát hiện trong mã (máy quét, agent đọc ý đồ, người đọc mã nhạy cảm); H5 lúc chạy; H6 nguồn
  là nội dung không tin cậy (prompt injection); H7 quyền tối thiểu theo stage; H8 phụ thuộc mới do agent đưa vào; H9 secret
  và dữ liệu nhạy cảm trong artifact; H10 agent làm yếu hàng rào (cấu hình quét, CI).
- Không hướng nào tự bắt buộc. Xếp mỗi hướng vào một mức — luôn áp dụng / mặc định bật, tắt bằng lời khai có duyệt (D-036) /
  theo rủi ro (D-031) / ngoài interface — theo ba câu hỏi: lọt có đảo ngược được không; lớp khác có bắt không; phòng rẻ
  không, máy làm được không.
- Xếp (người duyệt đồng ý, còn chỉnh khi đi sâu): luôn áp dụng H6, H9, H10; mặc định bật H4 máy quét, H8, H3; theo rủi ro
  H1, H2, H4 agent đọc ý đồ (còn cân nhắc mặc định bật); đã có H4 người đọc mã nhạy cảm (`CAP-verify-06`); ngoài interface
  H5 (phần lớn), H7 (cơ chế; interface có thể ghi nguyên tắc).
- Đi sâu theo thứ tự: luôn áp dụng → mặc định bật → theo rủi ro. Mỗi hướng chốt thành mục riêng.

### D-038 — SP7 vấn đề 8, H6: nguồn không tin cậy — nguyên tắc và nhãn tin cậy (2026-11-28)
- Bài toán: nguồn có thể chứa lệnh cài cắm (prompt injection). Hai đường: đi vào yêu cầu (phần lớn đã che bởi D-032 — đoạn
  nguồn nào cũng hiện trước người duyệt, nhưng người duyệt không biết đoạn đến từ ai); thành hành động của agent (chạy
  lệnh, sửa file khi đọc — kể cả nội dung không tin cậy ở stage sau: mã bên thứ ba, README thư viện, web, output lệnh).
- Phương án: A. chỉ nguyên tắc (invariant); **B. A + nhãn tin cậy cho nguồn**; C. cách ly hẳn: agent đọc nội dung không
  tin cậy không có quyền ghi/chạy/mạng (gần như không làm được ở `implement`; là cơ chế SP3).
- Chọn **B**:
  - Invariant, luôn áp dụng: nội dung không tin cậy chỉ là dữ liệu; mọi hành động của agent truy được về artifact đã duyệt
    hoặc capability của stage đang chạy.
  - Work item ghi mỗi nguồn tin cậy (người duyệt, tài liệu nội bộ đã duyệt) hay không (ticket người ngoài tạo, comment công
    khai, web). Khi duyệt `require`, đoạn từ nguồn không tin cậy được đánh dấu cạnh yêu cầu trỏ tới nó.
  - Agent rà riêng, không có công cụ, đọc các đoạn không tin cậy chỉ để tìm câu nhắm vào agent; thấy thì phát hiện chặn.
- Nguyên tắc "lệnh agent chạy chỉ là lệnh stage cho phép" (lấy từ C) để bàn ở H7.
- Chuyển cho SP3: cách giữ nguyên tắc (sandbox, tách ngữ cảnh), định dạng nhãn tin cậy.

### D-039 — SP7 vấn đề 8, H9: secret và dữ liệu cá nhân trong artifact (2026-11-28)
- Bài toán: quy trình lưu bền nhiều chữ (bản chữ nguồn theo D-032, yêu cầu, thiết kế, báo cáo, bằng chứng test, có thể cả
  nhật ký phiên); secret và dữ liệu cá nhân lọt vào theo đường bình thường (log dán vào ticket, bug report có dữ liệu thật,
  output in biến môi trường); đã lưu bền thì không thu hồi được. Nghịch với D-032: bản chữ nguồn không được sửa.
- Phương án: A. chỉ chặn secret; **B. A + che dữ liệu cá nhân lúc ghi lại nguồn**; C. không lưu bền bản chữ nguồn (con
  trỏ hết hạn, trái D-004).
- Chọn **B**:
  - Luôn áp dụng: mọi thứ quy trình lưu bền qua máy quét secret trước khi lưu; thấy thì chặn. Bản chữ nguồn quét ngay lúc
    ghi lại; đoạn bỏ thay bằng dấu che có lý do, con trỏ D-032 vẫn trỏ được.
  - Mặc định bật (tắt bằng lời khai có duyệt, D-036): lúc ghi bản chữ nguồn, máy che theo mẫu repo khai, agent đánh dấu
    thêm chỗ mẫu không bắt; lưu bản đã che, bản gốc không vào kho; người duyệt duyệt phần che cùng lúc duyệt nguồn.
  - Che xảy ra trước khi ghi nên không trái D-032 (bản đã ghi vẫn không sửa).
- Chốt theo đề xuất của agent (người duyệt không trả lời điểm phụ): secret thấy trong nguồn được báo cho người duyệt bằng
  phát hiện mức không chặn để cân nhắc đổi secret; việc đổi thuộc vận hành, ngoài việc đang làm.
- Chuyển cho SP3: mẫu che mặc định, dạng dấu che, máy quét secret dùng gì.

### D-040 — SP7 vấn đề 8, H10: agent làm yếu hàng rào (2026-11-28)
- Bài toán: luật máy chỉ chắc khi chính luật không bị thay đổi sửa. Đã che: lời khai (D-036), test (`INV-010`,
  `CAP-implement-04`). Chưa che: cấu hình kiểm (bộ quét, coverage, CI, bộ chạy test), tắt tại chỗ (`nosec`,
  `eslint-disable`, `skip`, `ts-ignore`…), script kiểm trong repo.
- Phương án: A. mở rộng D-036 cho mọi file hàng rào; **B. A + khai cách tắt tại chỗ**; C. chỉ agent rà phán (máy tìm được
  mà lại dựa phán đoán).
- Chọn **B**, luôn áp dụng:
  - Lời khai liệt kê file hàng rào (cấu hình CI, bộ quét, test, lint, kiểu, script kiểm). Thay đổi đụng file hàng rào thì
    phần đụng được người duyệt duyệt riêng. Mọi bước kiểm chạy bằng file hàng rào ở điểm xuất phát. Đánh đổi: luật kiểm mới
    chỉ áp từ việc sau khi merge.
  - Lời khai liệt kê mẫu tắt tại chỗ; máy tìm mọi chỗ tắt thay đổi thêm vào; mỗi chỗ khai trong thay đổi kèm lý do (như
    `CAP-implement-04`); agent rà ở `verify` phán lý do, bằng chứng theo D-033.
- Engine chạy từ `.pyz` ghim phiên bản nằm ngoài repo — cơ chế SP3/SP4.
- Chuyển cho SP3: mẫu tắt tại chỗ mặc định theo hệ sinh thái; cách chạy kiểm bằng bản ở điểm xuất phát.

### D-041 — SP7 vấn đề 8, H4 (máy quét): nhóm quét và chỉ chặn phát hiện mới (2026-11-28)
- Bài toán: `CAP-implement-05` không nói quét gì, mức nào thì không đạt; repo có sẵn gần như luôn có sẵn phát hiện.
- H4a — nhóm quét: interface nêu tên 6 nhóm, mỗi nhóm ghi bắt gì và mức nào:
  - Bắt buộc, tắt được bằng lời khai có duyệt (D-036): **secret, sast, sca** (người duyệt chọn để secret cùng mức, không
    tuyệt đối như agent đề xuất; secret trong artifact theo D-039 vẫn không tắt được — artifact do quy trình sinh, còn mã có
    thể có lý do riêng như khoá giả trong fixture).
  - Bắt buộc có điều kiện, tự bật khi repo có loại mã tương ứng, tắt phải khai: **IaC**, **container**.
  - Theo rủi ro (D-031): **DAST**, ở `verify` trên hệ thống đã ghép.
  - Optional hoàn toàn, interface không nêu tên: fuzzing và nhóm khác — repo khai thì chạy và chặn như mọi nhóm.
  - Gói độc hại chuyển sang H8.
- H4b — chặn: phương án A. mọi phát hiện từ mức X (phát hiện có sẵn cũng chặn); **B. chỉ phát hiện mới**; C. B + tổng không
  tăng (thêm phức tạp, gần trùng B). Chọn **B**: máy quét điểm xuất phát và thay đổi; chỉ phát hiện có ở thay đổi mà
  không có ở điểm xuất phát, từ mức X (lời khai) trở lên, mới chặn; phát hiện có sẵn ghi mức không chặn; riêng secret có sẵn
  vẫn chặn khi thay đổi đụng đúng file chứa nó. Nhất quán với điểm xuất phát làm mốc (`CAP-implement-02`, D-040). Sửa
  phát hiện có sẵn là việc riêng.
- Chuyển cho SP3: công cụ, ngưỡng mức, cách nhận ra repo có IaC/container, cách so khớp phát hiện giữa hai lần quét (kể
  cả DAST).

### D-042 — SP7 vấn đề 8, H8: phụ thuộc mới do agent đưa vào (2026-11-28)
- Bài toán: agent hay giải bằng thêm thư viện; rủi ro `sca` không bắt: tên bịa (slopsquatting), gói mạo danh, gói vừa bị
  chiếm quyền, gói không đáng thêm. Thêm thư viện chưa là quyết định; `bugfix`/`chore` bỏ `design`; `implement` thêm được
  thư viện thiết kế không nhắc.
- Phương án: **A. phụ thuộc trực tiếp mới là một quyết định**; B. danh sách cho phép trong lời khai (luôn thiếu với hệ sinh
  thái mở); **C. máy kiểm danh tiếng gói**.
- Chọn **A + C**, mặc định bật:
  - A: máy tìm mọi phụ thuộc trực tiếp mới trong diff (file khai phụ thuộc, không tính lockfile); mỗi cái trỏ tới một quyết
    định trong `design` có phương án (thư viện X / Y / tự viết) đã duyệt; không có `design` hoặc thêm ngoài thiết kế thì người
    duyệt duyệt riêng.
  - C: mỗi phụ thuộc mới — có thật trên registry, tồn tại quá N ngày, bản chọn không vừa phát hành, không bị đánh dấu độc
    hại (nhóm "gói độc hại" từ D-041), lockfile ghim theo hash; trượt thì chặn.
  - Phụ thuộc gián tiếp: để `sca` và kiểm gói độc hại, không duyệt từng cái.
- Lý do: C bắt thứ người không nhìn ra; A phán "có đáng thêm không", thứ máy không phán được.
- Chuyển cho SP3: các ngưỡng N, nguồn dữ liệu danh tiếng, cách đọc file khai phụ thuộc từng hệ sinh thái.

### D-043 — SP7 vấn đề 8, H3: luật máy của repo (2026-11-28)
- Bài toán: nhiều lỗi bảo mật chặn được bằng cấu trúc mã (không ghép chuỗi SQL, route qua middleware phân quyền, không
  `pickle.loads`, module A không import B). D-036 điểm 4 để agent phán quy ước, không chặn — lỏng và phí với phần máy kiểm được.
- Phương án: **A. luật máy của repo, chung cho bảo mật và kiến trúc**; B. gộp vào `sast` (luật kiến trúc sai chỗ; tắt `sast`
  là mất luật); C. coi là lint, ngoài interface (không bảo đảm chạy, không có mốc vi phạm mới).
- Chọn **A**, mặc định bật (rỗng khi repo chưa khai luật nào):
  - Mỗi luật trong lời khai có kèm cách máy kiểm được máy chạy ở `implement`; chỉ vi phạm mới so với điểm xuất phát mới chặn
    (mốc D-041); luật chạy bằng bản ở điểm xuất phát (D-040).
  - Quy ước không có cách máy kiểm vẫn theo D-036: agent phán, phát hiện không chặn.
- Nối D-036, D-040, D-041: quy ước máy kiểm được thì chặn, không thì agent phán và không chặn.
- Để vấn đề 9: agent rà gặp phát hiện viết được thành luật máy thì gợi ý thêm vào lời khai.

### D-044 — SP7 vấn đề 8, H1 + H2: tình huống lạm dụng và ranh giới tin cậy khi rủi ro cao (2026-11-28)
- H1 — bảo mật thành yêu cầu. Bài toán: yêu cầu tả điều được làm; ticket hiếm khi ghi điều không được làm, agent không tự
  thêm được (D-032). Phương án: **A. rủi ro cao thì có tình huống lạm dụng**; B. mọi việc (thành thói quen ghi "không có");
  C. không thêm. Chọn **A**: agent liệt kê tình huống lạm dụng, mỗi cái là một câu hỏi mở có giả định "từ chối"; câu trả lời
  của người duyệt thành nguồn của yêu cầu có tiêu chí chấp nhận (giữ D-032); `verify` phán như mọi yêu cầu. Không thêm artifact.
- H2 — mô hình mối đe doạ. Phương án: **A. rủi ro cao thì thiết kế có phần ranh giới tin cậy**; B. dựa ngưỡng
  `CAP-design-02` (không liệt kê thì không biết sót gì); C. không thêm. Chọn **A**: thiết kế liệt kê điểm vào của dữ liệu
  không tin cậy, điểm kiểm quyền, đường đi dữ liệu nhạy cảm; mỗi chỗ vượt ranh giới ghi cách xử lý, có lựa chọn thì thành
  quyết định (`CAP-design-01`); agent không viết thiết kế phán còn chỗ vượt ranh giới bị sót không, bằng chứng theo D-033.
- Kèm H2: việc rủi ro cao không được bỏ `design`, kể cả `bugfix` và `refactor` (hiện được bỏ) — sửa `job-types.md` và
  `INV-013` ở lần chỉnh interface.
- Người duyệt chốt theo đề xuất của agent.

### D-045 — SP7 vấn đề 8, H4 (agent): đọc diff theo ý đồ, hai tầng (2026-11-28)
- Bài toán: máy quét (D-041) và luật máy (D-043) bắt mẫu; lỗi theo ý đồ (quên kiểm quyền sở hữu, log in token, đường dẫn
  ghép từ tham số) cần người đọc. Agent rà ở `verify` vốn đọc cả diff (`CAP-verify-01`) nên thêm bảo mật không tốn lượt agent.
- Phương án: A. chỉ theo rủi ro (lọt lỗi ở mã chưa khai nhạy cảm); B. mặc định bật, đủ danh mục cho mọi thay đổi (bảng
  "không áp dụng" thành thói quen gõ cho qua); **C. hai tầng**.
- Chọn **C**:
  - Mọi thay đổi đụng mã production (mặc định bật): agent rà đọc diff góc bảo mật, ghi phát hiện và những điểm đã xem (điểm
    vào mới, chỗ đọc input, ghi log, kiểm quyền) — danh sách đó là bằng chứng theo D-033.
  - Rủi ro cao: đi qua đủ danh mục bảo mật trong lời khai; mỗi hạng mục đạt có bằng chứng / không áp dụng kèm lý do /
    phát hiện chặn. Repo thêm được hạng mục; SP3 cung cấp mặc định.
  - Phát hiện bảo mật ở cả hai tầng đều chặn.

### D-046 — SP7 vấn đề 8, H7 + H5: quyền theo stage; lúc chạy ngoài interface — vấn đề 8 xong (2026-11-28)
- H7 — phương án: **A. bảng quyền theo stage ở mức nguyên tắc**; B. chỉ một nguyên tắc (stage đầu, nơi đọc nhiều nội dung
  không tin cậy nhất, không có giới hạn); C. ngoài interface (lỗ của D-038 không được đòi vá). Chọn **A**:
  - `plan`/`require`/`design`/`breakdown`: chỉ ghi artifact của stage, không chạy lệnh, mạng chỉ tới nguồn đã khai.
  - `implement`: ghi mã trong phần mã của task và artifact; lệnh trong danh sách của lời khai; mạng tới registry gói.
  - `verify`: ghi báo cáo; chạy test và hệ thống đã ghép.
  - `deploy`: lệnh phát hành; là stage duy nhất chạm production để thay đổi.
  - `operate`: đọc tín hiệu production; hành động theo runbook đã duyệt.
  - Nguyên tắc (treo từ D-038): lệnh agent chạy chỉ là lệnh stage cho phép.
  - Thực thi thuộc SP3/SP4 bằng quyền của harness; chỗ harness không chặn trước được thì ghi nhật ký lệnh, máy đối chiếu
    với danh sách cho phép, sai thì chặn.
- H5 — không thêm vào interface: `operate` đã có theo dõi và đường lùi; tín hiệu bảo mật là tín hiệu theo dõi repo khai;
  đổi secret là vận hành (D-039 đã báo). Chuyển cho SP6 (điểm nối observability) như gợi ý tín hiệu mặc định.
- Người duyệt chốt theo đề xuất của agent. Vấn đề 8 xong (D-037…D-046).

### D-047 — SP7 vấn đề 9: học từ lỗi lọt, gắn vào `bugfix` (2026-11-28)
- Bài toán: lớp kiểm nào cũng có lúc để lọt; không ghi lọt qua đâu thì lọt lại, ngưỡng đoán (D-035) không được chỉnh.
  v1: nhật ký harness từng máy (`checks`/`failures`/`findings.tsv`), loại lặp ≥ 2 việc → gợi ý luật máy (máy không tự
  thêm), `aw journal retro` cho phần người khai — yếu: chỉ ở từng máy, người hay quên hoặc khai lệch. v2: `operate` loại hậu
  kiểm sự cố, chưa chỗ nào ghi "lẽ ra bắt ở đâu".
- Phương án: A. đủ vòng học trong interface (gom, gợi ý, retro — chỗ v1 lệch); B. ngoài interface, SP5 (không gì buộc
  ghi); **C. gắn vào `bugfix`**.
- Chọn **C**:
  - `bugfix` sửa lỗi do một thay đổi trước gây ra thì yêu cầu kèm ghi chép lỗi lọt: thay đổi gây ra; stage/capability lẽ ra
    bắt; vì sao không bắt; đề xuất (luật máy D-043, sửa lời khai, sửa interface, hoặc chấp nhận). Agent viết, người duyệt
    duyệt cùng `requirements`.
  - Đề xuất không tự áp dụng; luật và lời khai đi đường duyệt D-036.
  - Agent rà gặp phát hiện viết được thành luật máy thì gợi ý luật, mức không chặn (treo từ D-043).
  - Gom qua nhiều việc, xu hướng, retro, số liệu (gồm số liệu D-035 C) chuyển cho SP4 (engine ghi nhật ký).
- Đánh đổi: lỗi lọt sửa lẫn trong `feature` không được ghi.
- Sửa sau khi ghi: D-047 và D-046 (H5) ban đầu giao nhầm cho SP5 (SP5 là Adapter) — nay SP4 và SP6.

### D-048 — SP7 vấn đề 10: bảng chuyển giao tính năng v1 (2026-11-28)
- Bỏ: "cảnh báo ở phase, review chặn" (v2 có mức chặn/không chặn của từng phát hiện); `/aw-refactor` dạng lệnh riêng
  (job type `refactor` đã có, một lệnh chung theo job type); tiền tố branch gợi ý job type (job type một nguồn ở `work-item`).
- SP3 quyết, SP7 không đặt hướng: ship gỡ artifact trước PR (phụ thuộc artifact sống trong hay ngoài repo); `aw toc`
  mục lục/anchor có cần không (con trỏ D-032 có thể thay; cần thì SP4 làm); liên kết test ↔ yêu cầu (`covers:`) chỉ là
  định dạng, không nâng thành capability.
- Chuyển, không có lựa chọn: worktree → SP3; ghim phiên bản engine, sha256 → SP4; approval hash, `aw guard` → SP3 (dạng) +
  SP4 (kiểm) + SP5 (hook); `/aw-approvals` → SP5; `MAX_RED_RUNS` → SP3; trạng thái sạch, dấu xung đột → SP4;
  `/aw-bootstrap` → SP4 + SP5 (chỉnh D-030, vốn ghi SP3/SP5); `/aw-clarify` → SP3; `/aw-import` → SP3 + SP5; `aw init`,
  profile → SP4 + SP3 (profile thành lời khai mặc định); `aw journal` gom tay → SP4, gom tự động.
- Người duyệt chốt theo đề xuất của agent. Vấn đề 10 xong; đủ 10 vấn đề → viết spec SP7.

### D-049 — Người duyệt spec SP7 (2026-11-28)
- Duyệt `docs/specs/SP7-v1-features.md` nguyên văn, gồm 5 quyết định agent tự đặt ở §10.
- Builder check do agent tự đọc (phiên không chạy thêm agent khi người không yêu cầu); không còn câu hỏi cho người.
- Tiếp: plan SP7 (`docs/plans/SP7-v1-features.md`).

### D-050 — SP7 Task 1: người duyệt `overview.md` (2026-11-28)
- Sửa `interface/overview.md`: thêm khái niệm bản chữ nguồn, đoạn, nhãn tin cậy, mức rủi ro, tri thức bền vững, con trỏ,
  lời khai của repo, file hàng rào, tắt tại chỗ, luật máy của repo; "Dấu duyệt" phủ thêm lời khai; "đạt" của `agent`
  kèm con trỏ; mục "Nội dung không tin cậy", "Quyền theo stage"; giá trị `high`, `normal`, `trusted`, `untrusted`.
  Không thêm hay đổi mã nào.
- Quyết trong lúc sửa (bổ sung, chỉnh D-046):
  - `implement` được ghi file ngoài phần mã của task khi khai theo `CAP-implement-03`.
  - Mạng: `verify` chỉ tới hệ thống đã ghép, `deploy` chỉ tới hệ thống triển khai, `operate` tới hệ thống giám sát và tới
    nơi một hành động trong runbook đã duyệt cần tới.
  - `operate` được thay đổi production chỉ bằng hành động trong runbook đã duyệt; chỉ `deploy` được phát hành. "Lệnh phát
    hành" là agent kích hoạt hệ thống triển khai bên ngoài.
  - Runbook và "nguồn khai thêm" thuộc lời khai của repo (spec §3 đã cập nhật).
  - Thuật ngữ nhập vào bảng "Khái niệm", không tách mục riêng; chấp nhận văn xuôi trong ô bảng quyền; không thêm bốn mức
    bật bảo mật (spec §5.1 "nếu cần").
- Để lại: Task 8 — `verify` không có mạng tới ghi chú phát hành, và con trỏ tới ghi chú phát hành (D-034) chưa thuộc
  định nghĩa "con trỏ". Task 9 — trang `deploy` (ai kích hoạt hoàn tác, merge tự kích hoạt phát hành, Rationale "tự triển
  khai") và `operate` (hoàn tác "chỉ do hệ thống ngoài") phải khớp bảng quyền.

### D-051 — SP7 Task 2: người duyệt `invariants.md` và phần đổi của `overview.md` (2026-11-28)
- Thêm `INV-014` (lời khai, file hàng rào đọc ở điểm xuất phát; lời khai được đọc đã duyệt), `INV-015` (quét secret
  trước khi lưu bền), `INV-016` (đạt của agent có con trỏ giải được), `INV-017` (lệnh trong quyền của stage), `INV-018`
  (phần lời khai, file hàng rào bị đụng được duyệt riêng; `verify`, Warned from `implement`).
- Người duyệt quyết:
  - Tách luật duyệt riêng khỏi luật đọc ở điểm xuất phát, để không thêm điểm người duyệt ở stage không có việc của người.
  - Thiếu ở điểm xuất phát thì thay riêng cái thiếu; lời khai phải duyệt trước khi việc đầu tiên chạy; file hàng rào mới
    được dùng khi chưa duyệt, duyệt ở `verify` (chấp nhận: bước kiểm của dự án mới chạy bằng cấu hình chưa ai duyệt).
  - Lệnh ngoài quyền: lượt chạy không hợp lệ, chạy lại, không ai bỏ qua được. Đã loại: người duyệt chấp nhận vi phạm
    (ngoại lệ đầu tiên của invariant).
  - Danh sách lệnh ghi riêng cho `implement`, `verify`, `deploy` (chỉnh D-046); đọc, tìm file không tính là lệnh.
  - "Đạt" theo nghĩa không thấy gì sai trỏ tới mục artifact đã đọc.
- Agent tự quyết trong lúc sửa, người duyệt đã xem: `INV-018` chỉ chặn lượt "nên merge"; duyệt toàn bộ lời khai tính là
  duyệt riêng cho lời khai; repo chưa có lời khai ở điểm xuất phát thì đọc bản duyệt gần nhất, và "Dấu duyệt" còn hiệu
  lực cho đúng nội dung đã duyệt. `INV-015` trừ mã của `change` theo D-041.
- `overview.md` đổi theo (đã duyệt D-050): danh sách lệnh, ba ô "Chạy lệnh", câu về đọc file, dòng `agent`, "Dấu duyệt".
- Để lại: Task 7 — `CAP-implement-05` nêu quét secret trên mã. Task 8 — `verify` cần việc của người cho `INV-018`; lệnh
  e2e, tải trong danh sách lệnh; con trỏ và mạng tới ghi chú phát hành.

### D-052 — SP7 Task 3: người duyệt trang `plan` (2026-11-28)
- `interface/stages/00-plan.md`: thêm `CAP-plan-04` (bản chữ nguồn chia đoạn, nhãn tin cậy), `CAP-plan-05` (bản đã xác
  nhận không sửa), `CAP-plan-06` (dấu che có lý do), `CAP-plan-07` (che chỗ khớp mẫu hay agent đánh dấu), `CAP-plan-08`
  (báo secret trong nguồn), `CAP-plan-09` (agent: bản chữ đúng và đủ như nguồn); sửa `CAP-plan-02`, `CAP-plan-03` giữ số.
- Người duyệt quyết:
  - Bản chữ nguồn bất biến từ lúc xác nhận work item, trước đó ghi lại được, bản cũ bỏ hẳn (chỉnh D-032).
  - Thêm capability agent phán bản chữ đúng và đủ.
  - `CAP-plan-03` xác nhận cả nhãn tin cậy từng nguồn.
  - Lời khai thêm "việc tắt che dữ liệu cá nhân".
  - Lời báo secret không mang mức "nên sửa", chỉ không chặn việc (chỉnh D-039; ngoại lệ của spec §10.1 và Global
    Constraints của plan SP7).
- `overview.md` đổi theo: dòng "Bản chữ nguồn", dòng "Lời khai của repo".
- Chấp nhận (người duyệt không chọn vá): bản chữ thêm sau xác nhận bị khoá trước khi xác nhận lại; nguồn xoá secret
  trước lần ghi lại thì lời báo mất theo bản cũ.
- Chuyển cho SP3: cách đưa lời nói miệng gốc cho agent phán `CAP-plan-09`.

### D-053 — SP7 Task 4: người duyệt trang `require` (2026-11-28)
- `interface/stages/01-require.md`: sửa `CAP-require-01` (con trỏ tới đoạn), `CAP-require-04` (đối chiếu nguồn, duyệt lý
  do, chốt mức rủi ro, gỡ lời báo, từ chối); thêm `CAP-require-06` (phủ chiều ngược), `07` (mức rủi ro), `08` (mã nhạy
  cảm → `high`), `09` (quét nguồn `untrusted`), `10` (tình huống lạm dụng), `11` (dấu cần lưu bền), `12` (ghi chép lỗi
  lọt).
- Người duyệt quyết:
  - Gỡ lời báo: xác nhận không yêu cầu nào làm theo câu được báo (agent khôi phục vế này, người duyệt đã xem) hoặc đó là
    đề nghị chính đáng; không thì đòi bỏ hay đổi yêu cầu (chỉnh D-038: "lời báo chặn", không phải "phát hiện chặn").
  - `high` được ghi "không có tình huống lạm dụng" kèm lý do (chỉnh D-044).
  - Câu trả lời lỗi lọt được là "chưa rõ" kèm lý do (chỉnh D-047).
  - `CAP-require-12` là capability có điều kiện `bugfix`, không phải invariant.
- Để lại: Task 10 sửa câu "Luật riêng của từng loại là invariant" ở `job-types.md` và dòng "Job type" của `overview.md`.
  Task 5 viết luật đánh dấu lưu bền cho quyết định.

### D-054 — SP7 Task 5: người duyệt trang `design` (2026-11-28)
- `interface/stages/02-design.md`: sửa `CAP-design-01` (ghi tri thức), `02` (phụ thuộc trực tiếp mới), `04` (từ chối;
  `normal` thì agent chọn); thêm `CAP-design-05` (tri thức liên quan), `06` (dấu lưu bền), `07` (`high`: người chọn),
  `08` (lý do của người và phản biện), `09`, `10` (ranh giới tin cậy).
- `overview.md`: định nghĩa "Quyết định" nêu phụ thuộc mới; ngoại lệ thứ tự kiểm ở `design` việc `high`.
- Người duyệt quyết:
  - `high`: trình phương án → người chọn, ghi lý do → agent phản biện, người giữ hay đổi → agent viết nốt → mới kiểm.
  - Phương án hay lựa chọn đổi thì chọn lại, lý do mới, phản biện lại; dấu lưu bền giữ tới khi người bỏ.
  - Ranh giới tin cậy dùng cùng ngưỡng quyết định (chỉnh D-044); chỉ về dữ liệu lúc sản phẩm chạy.
  - Luật "người chọn" là capability riêng `CAP-design-07`.
- Để lại: Task 8 — `verify` chỉ phán "agent không gợi ý" từ `design`, không chép `CAP-design-07`.

### D-055 — SP7 Task 6: người duyệt trang `breakdown` (2026-11-28)
- `interface/stages/03-breakdown.md`: thêm `CAP-breakdown-04` (vượt ngưỡng ghi lý do), `05` (người xác nhận riêng hoặc
  từ chối), `06` (máy kiểm dấu duyệt khớp phần mã và lý do); `work-item` thành Input.
- `overview.md`: "Dấu duyệt" phủ xác nhận một phần của artifact.
- Người duyệt quyết: `breakdown` có việc người có điều kiện (thu hẹp lý do loại ở D-021 còn "duyệt cả kế hoạch"); máy
  kiểm dấu duyệt; khi nối thêm task chỉ task mới bị kiểm ngưỡng.
- Chấp nhận (theo D-035): chỉ đếm file có ở điểm xuất phát, task tạo nhiều file mới không bị đòi lý do.
- Để lại: Task 8 trỏ `CAP-breakdown-05`; Task 10 sửa kịch bản và bảng tóm tắt cho `breakdown`. SP3: ngưỡng mặc định.

### D-056 — SP7 Task 7: người duyệt trang `implement` (2026-11-28)
- `interface/stages/04-implement.md`: sửa `CAP-implement-05` (6 nhóm quét, chỉ phát hiện mới chặn); thêm
  `CAP-implement-06` (luật máy của repo), `07` (khai chỗ tắt), `08` (danh tiếng phụ thuộc), `09`–`11` (phụ thuộc mới,
  xác nhận riêng, dấu duyệt), `12` (tài liệu cho mục lưu bền), `13`–`14` (ngoại lệ từng mục, dấu duyệt).
- `overview.md`: khái niệm "Phụ thuộc", "Phát hiện quét"; sửa "Quyết định", "Bằng chứng", "Dấu duyệt", lời khai.
- Người duyệt quyết:
  - `implement` có việc người (xác nhận phụ thuộc mới, ngoại lệ).
  - Ngoại lệ từng mục, chỉ cho work item đó: phát hiện, vi phạm, kiểm phụ thuộc, phép kiểm không chạy được.
  - Mọi secret mới đều chặn (chỉnh D-041); chỗ tắt mới thêm không bao giờ gỡ chặn secret.
  - Kiểm gói độc hại cho mọi phụ thuộc thêm hay đổi phiên bản (mở rộng D-042).
  - Được khai tắt kiểm danh tiếng (mặc định bật).
- Duyệt kèm: chỗ tắt có khai gỡ chặn cả vi phạm luật máy; phát hiện mới nằm dưới chỗ tắt cũ vẫn chặn.
- Để lại: Task 8 — phát hiện không chặn thành "nên sửa" trong `review-report`. SP3: ngưỡng, mẫu tắt mặc định, khớp
  phát hiện.

### D-057 — SP7 Task 8: người duyệt trang `verify` (2026-11-28)
- `interface/stages/05-verify.md`: sửa `CAP-verify-01`, `08` (đường về `plan`); thêm `work-item` vào Input;
  thêm `CAP-verify-09` (tri thức, quy ước, lý do tắt, gợi ý luật), `10` (`high`: không gợi ý), `11` (giới hạn loại
  việc), `12` (bảo mật), `13` (phát hiện nên sửa do máy ghi), `14` (quét động), `15` (duyệt riêng phần bị đụng),
  `16`–`17` (ngoại lệ, dấu duyệt).
- `overview.md`: "Phát hiện", "Phát hiện quét", quyền chạy lệnh của `verify`.
- Người duyệt quyết:
  - Quét động có ngoại lệ từng mục, cả khi không quét được.
  - Ghi chú phát hành chỉ đòi cho phụ thuộc trực tiếp đổi phiên bản; thiếu thì chặn, có ngoại lệ; thay đổi phá vỡ thì
    không có ngoại lệ.
- Duyệt kèm: repo không có công cụ quét động thì mỗi việc `high` cần một ngoại lệ; `CAP-verify-04` vẫn không có ngoại
  lệ, sản phẩm không chạy được gì còn kẹt ở đó.
- Để lại: Task 10 — kịch bản xuyên suốt nêu `work-item` ở `verify`.

### D-058 — SP7 Task 9: người duyệt `deploy` và `operate` (2026-11-28)
- `interface/stages/06-deploy.md`: đổi “chỉ nhận kết quả” thành “chỉ đòi kết quả”; dòng 39 của Bảng phủ ghi vị trí câu đã rà, không đổi mã.
- `interface/stages/07-operate.md`: agent được thực hiện hoàn tác chỉ bằng hành động trong runbook đã duyệt và sau khi người duyệt quyết định hoàn tác (`CAP-operate-03`); giám sát và tín hiệu/kết quả vẫn thuộc hệ thống bên ngoài.
- Đọc lạnh không phát hiện mâu thuẫn hay điểm thiếu rõ ràng cần sửa; người duyệt chấp thuận diff.

### D-059 — SP7 Task 10: người duyệt job type, `INV-013` và kịch bản (2026-11-28)
- `interface/invariants.md`: `INV-013` yêu cầu `design` chạy với việc `bugfix`/`refactor` mức `high`; các stage Optional khác bị bỏ phải ghi lý do trong `requirements` và được duyệt.
- `interface/job-types.md` và `interface/overview.md`: bảo đảm riêng theo loại việc có thể nằm trong invariant có trường Only for hoặc capability có điều kiện loại việc.
- `interface/overview.md`: kịch bản nêu mức rủi ro, tình huống lạm dụng mức `blocking` (người duyệt trả lời trước khi `require` kết thúc), nhãn nguồn `untrusted`, đoạn nguồn 1; thêm `work-item` vào input của `breakdown` và `verify`; tóm tắt Luồng nêu các bước người có điều kiện.
- Đọc lạnh Task 10: đã sửa mẫu mã có placeholder khỏi backtick, định danh đoạn nguồn và nhãn tin cậy; theo lựa chọn người duyệt, câu hỏi lạm dụng là `blocking`. Người duyệt chấp thuận diff.

### D-060 — SP7 xong (2026-11-28)
- Hoàn tất và được người duyệt chấp thuận các thay đổi SP7 trong `interface/`; ghi đủ chuyển giao SP3–SP6 ở mục bên dưới.
- Rà chéo đạt; đọc lạnh toàn bộ interface không thấy mâu thuẫn. Làm rõ tại `CAP-operate-03`: khi người duyệt chọn mục thành việc mới, `plan` có thể bắt đầu ngay trong khi `operate` tiếp tục theo dõi tới hết khoảng; người duyệt chọn phương án này.
- `PROGRESS.md` chuyển SP7 sang `xong`; bước tiếp theo là brainstorm SP2 ∥ SP3.

### D-061 — SP2: hợp đồng máy chứa mọi phần mang tính luật (2026-11-28)
- Bối cảnh: D-011 chốt agent lúc chạy đọc hợp đồng máy, không đọc trang người viết; từ đó `overview.md` đã có thêm các mục
  mang tính luật (Quyền theo stage, Nội dung không tin cậy, Khi nào một stage xong) mà chưa gì nói là được biên dịch.
- Lựa chọn: (A) chỉ phần có cấu trúc (Input, Output, capability, invariant, job type); (B) A cộng Khái niệm, Giá trị, Luồng,
  Quyền theo stage và các mục luật của `overview.md` (văn xuôi giữ nguyên văn); bỏ Rationale của trang stage, `## Why` của
  `job-types.md`, Lý do chung, Cách đọc một trang stage, Kịch bản. (Trường `Why` của invariant và `Not in this stage` vào hợp đồng.)
- Chọn: B (người chọn). A buộc SP3 chép quyền và nguyên tắc chung sang hướng dẫn agent — thành hai nguồn.
- Hệ quả: `overview.md` có khuôn cố định (thứ tự mục, cột bảng), heading giữ tiếng Việt.

### D-062 — SP2: trình biên dịch là công cụ build của engine, bộ đọc tự viết (2026-11-28)
- Repo đích không tự thêm hay sửa interface; mọi thứ repo đích chỉnh được nằm ở lời khai của repo. Trình biên dịch chỉ chạy
  trong repo engine; `contract.json` đóng vào `.pyz`, trình biên dịch thì không. (Người giao phần cách làm cho agent.)
- Lựa chọn bộ đọc: (A) tự viết cho đúng tập Markdown của khuôn, ngoài tập thì chặn; (B) markdown-it-py rồi duyệt token.
- Chọn: A — không phụ thuộc, lỗi nói theo khuôn, số dòng chính xác; B chấp nhận cả thứ khuôn không cho nên vẫn phải viết
  lớp chặn. Loại: đổi nguồn sang YAML (trái D-005).
- Spec: `docs/specs/SP2-compiler.md`.

### D-063 — Người duyệt spec SP2 (2026-11-28)
- Duyệt: `docs/specs/SP2-compiler.md`, sau một lượt đọc thử của người làm và một lượt rà phiên trắng (3 MAJOR, 8 MINOR,
  đều là chỗ chưa nhất quán hay chưa rõ, agent đã sửa; danh sách ở §11 của spec).
- Tiếp: viết plan SP2.

### D-064 — Người duyệt plan SP2 (2026-11-28)
- Duyệt: `docs/plans/SP2-compiler.md` (12 task, 46 mã lỗi), sau một lượt rà phiên trắng (4 MAJOR, 8 MINOR, agent đã sửa).
- Thực thi: subagent-driven (mỗi task một agent mới làm, một agent mới rà).

### D-065 — SP2 xong; hoãn lỗi chú thích `<!--` (2026-11-29)
- Xong: `src/aw_compiler/` (12 task theo plan), `interface/generated/overview.md`, CI Python 3.9 và 3.x xanh (commit
  `0f08304`). Đã rà từng task, rà toàn nhánh và một lượt sửa. Không file người viết nào trong `interface/` bị sửa.
- Chọn (người quyết): đóng SP2 ngay, không sửa phát hiện còn lại. Đã loại: chặn mọi `<!--` ngoài khối code và cặp backtick
  trước khi đóng (agent đề xuất).
- Hệ quả: xem § Đang mở, "Còn lại của SP2". `ubuntu-latest` không còn Python 3.9 nên CI ghim `ubuntu-24.04`.
- Agent quyết trong lúc làm, đã ghi ở spec §11 hoặc trình người: chuẩn hoá BOM/CRLF/NFC khi đọc; `—` bị chặn ở Artifact
  (Input, capability) và `Checked at`; artifact lặp trong bảng Input là lỗi.
- Tiếp: brainstorm SP3.

### D-066 — SP3: ghi danh mục vấn đề, ưu tiên 2, 6, 13, 17 (2026-11-29)
- Bối cảnh: phạm vi SP3 rộng; người yêu cầu agent đưa ra các vấn đề có thể gặp để chọn. Agent liệt kê 20 vấn đề.
- Chọn (người quyết, theo đề xuất của agent): định hình SP3 quanh bốn vấn đề — 2 (dừng chờ người quá nhiều), 6
  (“agent khác phán” khó cưỡng chế), 13 (sửa một mục làm cũ phần sau), 17 (artifact nằm ở đâu) — vì cách giải chúng
  quyết định phần lớn các cái còn lại.
- Các vấn đề còn lại giữ ở `docs/specs/SP3-problems.md` làm tham chiếu. Vấn đề ★ (interface bắt buộc) chưa ưu tiên
  thì sau làm theo cách đơn giản nhất, không bỏ.
- Chưa chốt: chia SP3 thành phần nhỏ hơn.

### D-067 — SP3: một người giữ mọi vai; góp ý PR là tuỳ chọn; giảm giá vòng sửa (2026-11-29)
- Bối cảnh: chỗ đọc và duyệt artifact quyết định vấn đề 17 và số lần dừng (vấn đề 2). Interface không có vai “người
  review PR” và không bắt mở PR. Sửa mã sau khi rà, dù một chữ, thì không merge được (`CAP-deploy-01`).
- Phương án về người: (A) một người vừa chạy agent vừa duyệt; (B) người duyệt duyệt từng stage trên máy, người khác
  review PR; (C) người khác người chạy agent duyệt từng stage.
- Chọn (người quyết, theo đề xuất của agent):
  1. Mặc định một người giữ mọi vai của con người (người duyệt, người đọc mã nhạy cảm, người yêu cầu); quy trình chạy
     trọn mà không cần PR. Agent rà ở `verify` vẫn phải khác agent viết mã. Không thiết kế quanh C.
  2. Người review PR là tuỳ chọn, cùng một quy trình, không tách làm hai. Góp ý do người duyệt đưa vào dạng văn bản;
     agent ghi vào artifact nguyên văn, người viết, chỗ trỏ tới, loại đề xuất (câu hỏi / đòi sửa mã / đổi yêu cầu);
     người duyệt quyết từng mục (sửa / không sửa kèm lý do / chỉ trả lời). Góp ý chỉ là dữ liệu; nút Approve trên PR
     không phải dấu duyệt. Máy tự kéo góp ý là phần thêm sau (SP5).
  3. Giảm giá vòng sửa: khi có người review thì mở PR nháp trước khi rà và gom góp ý vào một vòng; cho cả hai trường
     hợp thì rà lại phần đổi — máy chạy lại hết, agent và người chỉ xem phần khác bản đã rà, xác nhận không bị đụng thì
     giữ. Phần rà lại cần sửa interface: agent trình riêng để người duyệt; chưa được duyệt thì interface giữ nguyên.
- Không chọn: đường tắt “sửa vặt chỉ cần test đạt là merge” — thay đổi chưa rà vào được nhánh chính.
- Chưa chốt: artifact nằm ở đâu và đi theo PR thế nào (vấn đề 17).

### D-068 — SP3: artifact nằm trong repo đích, merge cùng mã (2026-11-29)
- Phương án: (A) commit vào nhánh của việc, merge luôn vào nhánh chính; (B) commit vào nhánh của việc, gỡ trước khi
  merge (v1); (C) cất ở nhánh git riêng cùng repo, PR chỉ chứa link. Để ngoài git đã loại từ đầu (v1 từng làm, mất máy
  hay gỡ worktree là mất).
- Chọn: A (người chọn, theo đề xuất của agent). Hợp với mặc định một người (D-067), chỉ là file nên không cần cơ chế git
  nào thêm, lịch sử còn sau squash và xoá nhánh, người review PR thấy ngay.
- Chấp nhận: nhánh chính dày dần; chữ của nguồn (ticket) nằm trong repo vĩnh viễn — secret và dữ liệu cá nhân được
  lọc theo interface, nội dung mật khác thì không, nên repo công khai hay ticket nhạy cảm là chỗ cách này yếu.
- Hệ quả: agent chỉ đọc artifact của việc đang làm và tri thức bền vững, không coi artifact việc cũ là hiện hành.
- Để spec: tên thư mục; phiên bản của `change` phải tính không gồm thư mục artifact (nếu không, ghi báo cáo rà làm đổi
  phiên bản đã rà).

### D-069 — SP3: làm lại theo từng mục khi một mục đổi (2026-11-29)
- Phương án: (A) làm lại cả khối — mọi thứ dựng từ artifact đổi chạy lại và duyệt lại; (B) theo từng mục — mỗi yêu
  cầu, quyết định, task có mã và dấu vân tay, máy lần theo liên kết để tìm phần bị ảnh hưởng; (C) agent đánh giá tác
  động, người duyệt xác nhận.
- Chọn: B (người chọn, theo đề xuất của agent), kèm luật chặn sót:
  - máy tính danh sách tối thiểu theo liên kết (quyết định → yêu cầu, task → yêu cầu / phát hiện / quyết định, test →
    yêu cầu);
  - agent chỉ được thêm mục vào danh sách, kèm lý do, không được bớt;
  - mục mới thêm hay bị xoá thì agent phải xét nó với thiết kế và kế hoạch;
  - người duyệt thấy danh sách “làm lại” và “giữ nguyên” trước khi chạy.
- Mục không bị ảnh hưởng giữ dấu duyệt, task giữ trạng thái xong; test toàn bộ máy vẫn chạy lại. Phạm vi tới hết
  `implement`; giữ phán quyết ở `verify` thuộc đề xuất sửa interface còn nợ (D-067 điểm 3).
- Chấp nhận: máy phức tạp hơn (SP4); ảnh hưởng ngầm không có liên kết vẫn có thể lọt tới `verify`.
- Để spec (ghi chú của agent): chỗ ghi “dựng từ phiên bản nào” (`INV-005`) phải nằm ngoài nội dung được duyệt, để ghi
  lại không làm mất dấu duyệt; xác nhận phần đổi tính là duyệt cả khối chỉ khi máy thấy phần còn lại đúng là phần đã
  được duyệt.

### D-070 — SP3: gọn từng lần dừng, tự chạy giữa các lần (2026-11-29)
- Bối cảnh: việc `feature` rủi ro thường, không có gì bất thường, một người làm, dừng chờ người khoảng sáu lần (nhận
  việc; trả lời câu chặn; duyệt yêu cầu; duyệt quyết định; chấp nhận và xác nhận báo cáo rà; xác nhận đường lui và
  merge); việc `high` và các trường hợp bất thường thêm nữa.
- Phương án: (A) giữ thứ tự stage, gọn từng lần dừng và tự chạy giữa các lần; (B) A cộng chạy trước — soạn nháp stage
  sau trong lúc chờ duyệt; (C) gộp điểm duyệt, ví dụ duyệt yêu cầu và thiết kế một lượt.
- Chọn: A (người chọn, theo đề xuất của agent):
  - mỗi lần dừng, máy bày một gói gồm mọi thứ cần người lúc đó; duyệt lại thì chỉ hiện phần đổi (D-069);
  - người trả lời xong thì quy trình tự chạy tiếp tới chỗ cần người kế tiếp hoặc chỗ không đạt, người không phải gõ
    lệnh chạy stage sau;
  - việc xin ngoại lệ và phụ thuộc mới gom về cuối `implement`.
- Không chọn: B để dành, thêm sau nếu thời gian chờ thành vấn đề (cần sửa interface vì chạy trên bản chưa duyệt trái
  ý `INV-001`); C làm người đọc nhiều một lúc (vấn đề 3) và cũng cần sửa interface.

### D-071 — SP3: máy gọi agent chấm, người mở phiên mới là đường dự phòng (2026-11-29)
- Bối cảnh: 19 capability `agent` phải do agent khác với agent đang làm phán.
- Phương án: (A) người mở phiên agent mới để chấm; (B) agent đang làm tự gọi subagent; (C) máy tự khởi một tiến trình
  agent không giao diện theo lệnh khai trong repo.
- Chọn: C, rơi về A khi agent không chạy được bằng lệnh (người chọn, theo đề xuất của agent):
  - máy dựng gói chấm (luật cần phán, con trỏ tới artifact); agent chấm trả file kết quả; mỗi stage chấm gộp một lượt;
  - C và A dùng cùng gói chấm và cùng file kết quả, chỉ khác ai khởi động.
- Không chọn B: bên bị chấm lại soạn lời giao cho bên chấm.
- Chấp nhận: tốn thêm lượt agent; cùng một mô hình thì ngữ cảnh độc lập nhưng điểm mù giống nhau (lệnh chấm cho cấu
  hình mô hình khác); máy vẫn kiểm con trỏ của mọi phán “đạt” (`INV-016`).
- Để spec (ghi chú của agent): lệnh chấm thuộc lời khai của repo nên đọc ở điểm xuất phát và phải được duyệt
  (`INV-014`); `CAP-require-09` cần một lượt riêng vì agent đó không được có công cụ nào.

### D-072 — SP3 chia ba phần: dữ liệu, vòng chạy, repo đích (2026-11-29)
- Chọn (người duyệt đề xuất của agent), mỗi phần spec riêng, làm lần lượt 3a → 3b → 3c:
  - **3a — Dữ liệu:** artifact và định dạng, mã và dấu vân tay từng mục, đoạn nguồn, con trỏ, dấu duyệt, chỗ nháp trước
    khi quét secret. Vấn đề 7, 10, 18; dựng nền cho 13, 17.
  - **3b — Vòng chạy:** agent đọc gì ở mỗi stage; khởi động, dừng, kết thúc; chấm; làm lại; tiếp tục khi đứt phiên; vào
    giữa chừng; worktree; quyền; bằng chứng. Vấn đề 4, 8, 9, 11, 12, 15, 16, 19.
  - **3c — Repo đích:** lời khai và giá trị mặc định, cài lần đầu, tri thức bền vững. Vấn đề 5, 20.
- Đề xuất sửa interface cho việc rà lại phần đổi (D-067) trình sau 3a, vì cần mã và dấu vân tay từng mục.
- Không đưa vào SP3 (theo đề xuất, người duyệt không đổi): vấn đề 1 (đo khi chạy thật rồi quyết), 3 (D-069 và D-070 đã
  giảm lượng phải đọc), 14 (tối ưu của engine, giao SP4).
- Mục chuyển giao nào của SP3 hợp với SP4 hơn (công cụ quét, khớp phát hiện, dữ liệu danh tiếng gói) thì đề xuất chuyển
  khi tới phần đó.

### D-073 — SP3a: chốt D1–D8 về dữ liệu (2026-11-29)
Phương án đầy đủ và cái giá từng mục: `docs/specs/SP3a-proposals.md`. Người chốt cả tám theo đề xuất của agent.
- D1 định dạng: Markdown theo khuôn cố định cho artifact người đọc và duyệt, JSON cho bằng chứng máy ghi. Loại: YAML
  hay JSON cho mọi thứ; Markdown kèm khối YAML.
- D2 dấu duyệt: người duyệt bằng lệnh `aw` trong terminal, máy ghi vào file dấu duyệt riêng; chữ ký bằng khoá bật được
  trong lời khai. Loại làm mặc định: ô đánh dấu trong artifact; bắt buộc chữ ký. Chấp nhận: mặc định không chặn được
  agent cố ý giả.
- D3 secret: agent ghi nháp (git bỏ qua), lệnh lưu quét đạt mới đưa vào thư mục artifact; “lưu bền” là nằm trong thư
  mục artifact hoặc trong git. Loại: ghi thẳng rồi quét lúc commit.
- D4: mã mục theo việc, không dùng lại; dấu vân tay SHA-256 do máy tính; “dựng từ phiên bản nào” ở file trạng thái chỉ
  máy ghi. Loại: ghi ở đầu artifact.
- D5: mỗi nguồn một file chia đoạn; con trỏ dạng `src:1.3`, `code:<file>#L10-L20`, `test:<file>::<tên>`; liên kết test ↔
  yêu cầu là bảng trong lời khai của thay đổi. Loại: chú thích trong mã test; trỏ theo tên hàm.
- D6: `docs/aw/<ngày>-<tên ngắn>/`, đường dẫn cố định, mỗi artifact một file, báo cáo rà mỗi lượt một file. Loại: cấu
  hình đường dẫn.
- D7: phần ghi sau merge vào nhánh ghi chép riêng, máy đẩy. Loại: commit thẳng vào nhánh đích; mỗi việc thêm một PR.
- D8: phiên bản của thay đổi là dấu vân tay mọi file git theo dõi trừ thư mục artifact, kèm điểm xuất phát; work item
  ghi cả nhánh đích do người chọn; kéo nhánh đích vào nhánh của việc là đổi điểm xuất phát. Loại: mã commit đầu nhánh.

### D-074 — Người duyệt spec SP3a (2026-11-29)
- Duyệt `docs/specs/SP3a-data.md` nguyên văn, gồm 10 quyết định agent tự đặt ở §7.
- Builder check do agent tự đọc (phiên không chạy thêm agent khi người không yêu cầu); không còn câu hỏi cho người. Đã
  đối chiếu bằng máy: mọi mã capability và invariant của `interface/` đều được nhắc trong spec — phép đối chiếu này
  không chứng minh dữ liệu cho từng luật đã đủ.

### D-075 — SP3a xong, không lập plan (2026-11-29)
- Phương án: (A) không cần plan — spec là sản phẩm của 3a; (B) plan ngắn viết khung mẫu cho từng artifact.
- Chọn: A (người chọn, theo đề xuất của agent). 3a không có mã để hiện thực: bộ đọc, lệnh, khung mẫu thuộc SP4, và 3b,
  3c còn có thể sửa dữ liệu — khi đó ghi quyết định mới rồi sửa spec.
- Tiếp: hai đề xuất sửa interface (§ SP3 — chờ trình), rồi brainstorm SP3b.

### D-076 — SP3: hướng sửa interface cho nhánh đích và rà lại phần đổi (2026-11-29)
- Đề xuất 1: “nhánh chính” thành “nhánh đích của việc”; work item ghi thêm nhánh đích, người duyệt xác nhận.
- Đề xuất 2: máy luôn chạy lại hết; kết luận của agent và người được giữ khi phần nó dựa vào không đổi; máy tính danh
  sách được giữ, agent chỉ được bớt; báo cáo ghi giữ từ lượt nào. Riêng lời chấp nhận của người yêu cầu: (A) luôn làm
  lại; (B) giữ được khi yêu cầu không đổi và agent rà không thấy hành vi nào đổi, người duyệt vẫn đòi làm lại được.
- Chọn (người, theo đề xuất của agent): đồng ý đề xuất 1; đề xuất 2 chọn B.
- Chấp nhận: sửa chỗ dùng chung có thể ảnh hưởng yêu cầu mà file của nó không đổi; bù bằng test chạy lại toàn bộ và
  agent đọc toàn bộ phần khác.
- Chữ sửa trong `interface/` chờ người duyệt riêng.

### D-077 — SP3: người duyệt chữ sửa `interface/` theo D-076 (2026-11-29)
- Người duyệt chữ ở commit `90485c9`: nhánh đích; `CAP-verify-18`, `CAP-verify-19` và các chỗ sửa đi kèm.
- Agent sửa `docs/specs/SP3a-data.md` cho khớp (D-075): `Kept from` ở các kết luận của báo cáo rà, `## Not kept`,
  `evidence/review.json`. Loại: ghi commit ở đầu báo cáo (không đủ để biết yêu cầu nào đã đổi). Chấp nhận: rebase
  làm mất commit đã rà thì lượt sau làm lại toàn bộ.

### D-078 — SP3a: vá bảy chỗ hổng của phần dữ liệu giữ kết luận (2026-11-29)
Agent rà lại phần tự đặt ở D-077 theo yêu cầu của người; người đồng ý cả bảy đề xuất.
1. Máy được chép kết luận của người sang lượt mới khi dấu lượt gốc còn khớp: ngoại lệ duy nhất của luật trường †.
2. `evidence/review.json` lưu thêm phiên bản mọi artifact đầu vào.
3. Dòng được giữ giống hệt bản gốc; mục trong danh sách hoặc được giữ, hoặc nằm ở `## Not kept`.
4. Kết luận của agent không có con trỏ thì không được giữ.
5. Kết quả chấm ở `judgements/` có `kept_from`.
6. `Kept from` là lượt làm ra kết luận; chỉ lấy kết luận đang có ở báo cáo đã xác nhận gần nhất.
7. Phát hiện chưa sửa chép nguyên mục, giữ mã; dấu của `Choice` phủ mục phát hiện.
- Nói rõ cái giá ở D-077: rebase không tự làm mất kết luận; chỉ khi máy không đọc được commit cũ.

### D-079 — SP3b: agent lái vòng chạy; chốt B2–B10 (2026-11-29)
- Phương án ai lái: (A) agent hỏi máy bước kế rồi làm; (B) máy tự khởi agent cho từng bước; (C) A và duyệt xong máy tự
  khởi agent. Chọn A (người chọn, theo đề xuất của agent). Chấp nhận: duyệt xong người nhắn “tiếp” (coi là đạt D-070).
- Chọn theo đề xuất: B2 máy phát gói đúng bước; B3 chạy liền được, agent rà và chấm là phiên mới; B4 trạng thái suy từ
  file; B5 commit mỗi lần lưu, 3 lần không đạt liên tiếp thì dừng; B6 người đánh dấu câu trả lời khớp hay khác giả
  định; B7 mỗi việc một nhánh, một worktree ngoài repo; B8 lệnh qua `aw run`, hook thuộc SP5, chấp nhận lọt khi không
  có hook; B9 bằng chứng không ký, CI chạy lại tuỳ chọn; B10 nhập artifact thành nháp, bằng chứng không nhập.
- Nội dung `untrusted` còn trong ngữ cảnh khi tới `implement`: máy chỉ **khuyên** mở phiên mới (người chọn). Loại:
  ép, vì thêm một lần dừng và máy khó kiểm phiên có thật sự mới.
- Chi tiết: `docs/specs/SP3b-run.md`.

### D-080 — SP3b: lệnh của công cụ quy trình; nhánh đích đi tiếp (2026-11-29)
- Lệnh `aw` ở stage không được chạy lệnh: người đồng ý đề xuất sửa interface (mục “Quyền theo stage”); chữ sửa chờ duyệt
  riêng. Lệnh của dự án chạy qua công cụ vẫn tính.
- Nhánh đích đi tiếp: (A) nhánh việc phải chứa đầu nhánh đích trước khi merge, thiếu thì đổi điểm xuất phát, chạy lại,
  rà phần đổi; (B) cho merge khi không xung đột. Chọn A (người chọn, theo đề xuất của agent). Loại B: kết quả merge
  chưa được rà. Chấp nhận: repo đông người lặp vòng này thường xuyên, lời chấp nhận thường phải làm lại.

### D-081 — Người duyệt spec SP3b và chữ sửa `interface/` theo D-080 (2026-11-29)
- Duyệt ở commit `362207d`: `docs/specs/SP3b-run.md`, gồm tám điều agent tự đặt (§7); câu thêm ở mục “Quyền theo stage”.
- Agent đưa phần dữ liệu thêm (§5.15) vào spec 3a.

### D-082 — SP3b xong, không lập plan (2026-11-29)
- Phương án: (A) không cần plan — spec là sản phẩm của 3b; (B) plan viết bản mẫu gói cho agent và cho người.
- Chọn: A (người chọn, theo đề xuất của agent), như D-075: lệnh, gói và bộ máy thuộc SP4; 3c còn có thể sửa vòng chạy.
- Chấp nhận: vòng chạy chỉ được thử khi làm SP4.
- Tiếp: brainstorm SP3c.

### D-083 — SP3c: chốt C1–C8 về repo đích (2026-11-29)
Người chốt cả tám theo đề xuất của agent. Phương án đã loại: `docs/specs/SP3c-repo.md` §4.
- C1 lời khai là một file `aw/repo.md`, Markdown khuôn cố định.
- C2 chỉ bắt buộc mã production, lệnh test và lệnh cho `implement`, `verify`; còn lại có mặc định; bỏ profile của v1.
- C3 lệnh test khai kèm báo cáo JUnit XML. Chấp nhận: dự án không xuất được JUnit phải thêm bộ chuyển.
- C4 cài bằng `aw init` và một PR riêng, ngoài chuỗi stage.
- C5 dấu duyệt cấp repo theo từng phần; phiên bản engine khai trong lời khai, đọc ở điểm xuất phát.
- C6 giữ tài liệu nạp theo stage; gọi skill, subagent (`uses_<phase>`) sang SP5.
- C7 tri thức mỗi tài liệu một file, phạm vi bằng mẫu đường dẫn, không chỉ mục sinh ra.
- C8 phán “tài liệu còn đúng” phải trỏ cả tài liệu lẫn mã. Chấp nhận: máy không chứng minh được agent đọc kỹ.
- Chọn công cụ quét secret, SAST, SCA chuyển SP4; `/aw-bootstrap` ở SP4/SP5.
- Khi viết spec, agent đổi chỗ để dấu duyệt lời khai sang `docs/aw/repo/approvals/` (spec §7 mục 1), chờ người duyệt
  cùng spec.

### D-084 — Người duyệt spec SP3c (2026-11-29)
- Duyệt ở commit `cf5fde9`: `docs/specs/SP3c-repo.md`, gồm tám điều agent tự đặt (§7), trong đó có chỗ để dấu duyệt
  lời khai khác với đề xuất C5.
- Builder check do agent tự đọc (như D-074).
- Agent đưa các mục §5.9 vào spec 3a, 3b.

### D-085 — SP3c và SP3 xong, không lập plan (2026-11-29)
- Phương án: (A) không cần plan — spec là sản phẩm của 3c; (B) plan ngắn viết khung mẫu lời khai và thử điền cho một
  repo thật.
- Chọn: A (người chọn, theo đề xuất của agent), như D-075, D-082: lệnh, bộ đọc, khung mẫu thuộc SP4.
- Chấp nhận: khuôn lời khai chỉ được thử khi làm SP4.
- 3a, 3b, 3c đều xong nên SP3 xong. Tiếp: brainstorm SP4.

### D-086 — SP4 chia bốn lát dọc; chốt E1–E7 (2026-11-29)
Người chốt theo đề xuất của agent.
- E1 chia theo lát dọc, mỗi lát chạy được, có spec và plan riêng; làm lần lượt. Loại: chia theo lớp (tới cuối mới chạy
  được một việc).
  - 4a: khung `aw`, `.pyz`, CI ba hệ điều hành, lõi dữ liệu, `aw init`, chạy được `plan` và `require`.
  - 4b: `design`, `breakdown`, `implement`. 4c: `verify`, `deploy`, `aw sync`.
  - 4d: quét bảo mật đầy đủ, danh tiếng phụ thuộc, `operate`, wrapper và phát hành.
- E2 thử bằng repo mẫu nhỏ trong test tự động; từ 4b thêm một repo thật (repo nào: chưa chọn).
- E3 bộ quét secret viết bằng Python trong engine; nhóm khác gọi công cụ cài sẵn, đọc SARIF; thiếu thì không đạt. Chấp
  nhận: bộ quét tự viết bắt ít hơn công cụ chuyên.
- E4 phần chưa làm thì chặn và nói rõ, không coi là đạt.
- E5 hỗ trợ trước hệ sinh thái của repo thật và Python.
- E6 lời khai ghi `Engine: <phiên bản> sha256:<hex>`; phát hành qua GitHub Releases. Sửa spec 3c §5.2, §5.6 theo.
- E7 chỉ thư viện chuẩn; package `aw` cạnh `aw_compiler`; hợp đồng máy sinh và đóng vào `.pyz` lúc build.

### D-087 — SP4a: chốt F1–F7 (2026-11-29)
Người chốt theo đề xuất của agent. Phương án đã loại: `docs/specs/SP4a-core.md` §4.
- F1 4a gồm `init`, lệnh lời khai, `start`, `next`, `save`, `show`, `status`, lệnh của người, `reopen`, `continue`, và
  chấm bằng agent. Dừng ở sau `require`.
- F2 mỗi mã capability `machine` và invariant có một checker hoặc dòng “chưa làm”; test đối chiếu với hợp đồng.
- F3 khuôn mỗi artifact khai một lần; bộ đọc Markdown dùng chung với trình biên dịch.
- F4 đầu ra chữ, `--json` cho `next`, `status`; thông báo tiếng Việt.
- F5 lệnh của người đòi terminal thật, không có cách bỏ qua. Chấp nhận: terminal thật trên Windows thử tay.
- F6 bộ quét secret theo mẫu chắc, không cho bỏ qua.
- F7 chữ ký dấu duyệt hoãn sang 4d; bật sớm thì chặn.

### D-088 — Người duyệt spec SP4a (2026-11-29)
- Duyệt ở commit `4528165`: `docs/specs/SP4a-core.md`, gồm tám điều agent tự đặt (§7), trong đó hai chỗ sửa spec:
  lệnh `Judge isolated` (3c §5.2) và `aw source add` (3b §5.1).
- Builder check do agent tự đọc (như D-074).
- Tiếp: viết plan `docs/plans/SP4a-core.md`.

### D-089 — Người duyệt plan SP4a (2026-11-29)
- Duyệt `docs/plans/SP4a-core.md` ở commit `c0109a8`: 11 task. Cách chạy chưa chọn.

### D-090 — Người chọn: nới bộ quét secret, che số điện thoại sau dấu phẩy (2026-11-29)
- Chọn A: giá trị trần chứa `(` hoặc `[`, là tên nối bằng dấu chấm, hoặc chỉ gồm `_` và chữ cái thường thì không
  phải secret; thêm chỗ giữ chỗ `{tên}`, `$TÊN`, `%s`, `%(tên)s`. Lý do: luật cũ chặn nhầm mã bình thường mà không cho
  bỏ qua. Cái giá: secret viết trần đúng các dạng đó sẽ lọt. Chuỗi băm dưới tên có `token` vẫn bị chặn.
- Số điện thoại đứng sau `số,` được che; chấp nhận thỉnh thoảng che nhầm số thập phân viết bằng dấu phẩy.
- Sửa spec 4a §5.4 và spec 3c §5.4.

### D-091 — Người chọn: vẫn quét giá trị mặc định sau một lời gọi trần (2026-11-30)
- Chọn 1: miễn trừ `(`/`[` của D-090 không che chuỗi trong ngoặc đứng sau dấu phẩy hoặc sau `or`, `||`, `??` trên cùng
  dòng, ví dụ `password = os.getenv("DB_PASS", "…")`. `os.environ["TÊN"]` và `headers["…"]` vẫn sạch. Sửa spec 4a §5.4.

### D-092 — Người cho agent tự quyết theo đề xuất (2026-11-30)
- Lời người: "cho phép agent tự quyết định làm theo đề xuất". Áp cho việc đang làm (SP4a): chỗ cần người chọn thì
  agent chọn phương án mình đề xuất, ghi vào đây, báo lại, không dừng chờ.
- Không áp cho: thao tác phá huỷ hay không đảo ngược, merge hoặc đẩy vào `main`, và bước thử tay trên Windows của
  Task 11 (vẫn cần người; agent không tự đánh dấu đạt).

### D-093 — Agent tự quyết (D-092): siết lời khai và dấu duyệt (2026-11-30)
Do lượt rà Task 6 của SP4a; người chưa xem từng điều.
- Chỉ dấu duyệt đã commit được tính (bỏ nguồn cây làm việc mà plan ghi). Cái giá: duyệt phải qua commit.
- Mỗi đích chỉ dấu mới nhất trong cây của commit đang xét còn hiệu lực. Cái giá: quay về bản cũ phải duyệt lại; `at`
  do ai ghi file cũng đặt được (giới hạn đã nhận khi chưa có chữ ký).
- Phần dùng `default` có dấu vân tay gồm cả giá trị mặc định đang áp.
- Giá trị máy đọc trong lời khai chỉ ASCII in được; chỗ khác cấm ký tự vô hình và chữ phải sang trái.
- `check --run` liệt kê đúng file sẽ xoá trước khi hỏi; không vào thư mục có `.git`; file tracked của submodule không xoá.
- `approve declaration` hỏi `yes` một lần sau khi đã hiện mọi phần (spec 4a §7.5 ghi trước mỗi dấu).
- Giới hạn nhận thêm: agent xoá tệp dấu mới hơn rồi commit thì dấu cũ có hiệu lực lại; chữ ký không đóng được. Giao SP4d.
- Sửa spec 3c §5.2, §5.5 và spec 3a §5.7.

### D-094 — Agent tự quyết (D-092): câu hỏi `blocking` không bị hạ mức (2026-11-30)
- Do lượt rà Task 8 của SP4a: `open-questions` không có dấu duyệt nên agent hạ `blocking` thành mức khác là bỏ được cổng
  trả lời. Đường lưu từ chối hạ mức hay xoá một `Q` đã lưu ở mức `blocking`. Cái giá: câu hỏi đặt quá mức thì người phải
  trả lời, không rút được.

### D-095 — Agent tự quyết (D-092): mốc của đường lưu và của INV-017 (2026-11-30)
- Mốc để so khi lưu là bản khớp digest trong `state.json` (bản đang trên đĩa, không thì bản ở `HEAD`); không bản nào
  khớp thì từ chối và chỉ cách khôi phục. Người sửa tay vẫn lưu lại được (3a §5.8).
- INV-017 so từ tổ tiên chung của cha mọi commit đã thêm `state.json` của việc, không theo ref nhánh đích. Nhánh việc
  merge nhánh đích thì file mang vào bị báo; `aw sync` (SP4c) phải xử lý, kể cả lúc `plan` mở lại.
- Giới hạn tạm chấp nhận (cùng loại 3a §5.7): agent sửa cả `state.json` cho khớp, viết lại lịch sử, hoặc ghi
  `.git/shallow`, `.git/info/grafts` thì che được. Lượt rà cuối SP4a xem lại.

### D-096 — Agent tự quyết (D-092): chấm tay và chấm bằng lệnh (2026-11-30)
- Kết quả chấm tay chỉ nhận khi chính engine đã ghi bước `session` cho đúng pass ở đúng phiên bản. Lệnh chấm đã cho phán
  quyết ở phiên bản đó thì không mở phiên khác, kể cả khi lần chạy sau lỗi. Lỗi khi ghi một phán quyết thật không thành
  `session`.
- Còn một đường, giữ theo spec 4a §5.5 (lệnh lỗi → `session`): agent sửa artifact rồi giết lệnh chấm là ép được chấm
  tay. Vì vậy lúc người duyệt, đã khai lệnh `Judge` mà kết quả là `manual` thì phải cảnh báo rõ (Task 10).
- Lệnh `Judge` tách bằng cùng cách tách đã dùng khi duyệt lời khai (kiểu POSIX trên mọi hệ điều hành); trên Windows,
  đường dẫn có `\` phải để trong nháy đơn. `by` có thêm giá trị `machine` cho pass cô lập tự đạt khi không có nguồn
  `untrusted`.

### D-097 — Người chọn: cắt SP4b và bảy điểm mở (2026-12-01)
Người chọn theo đề xuất của agent (“làm theo đề xuất”).
- Cắt SP4b thành **4b1** (`design`, `breakdown`) và **4b2** (`implement`), mỗi phần có spec và plan riêng. Sửa E1 của
  D-086.
- Quét ở 4b2: làm trọn khung (so với điểm xuất phát, tắt tại chỗ, ngoại lệ) với nhóm secret; sast, sca và danh tiếng
  phụ thuộc để 4d, “chưa làm” thì chặn. Lời khai của repo thử được tắt chúng kèm lý do. Cái giá: tới 4d việc chạy qua
  `implement` không được quét ba thứ đó.
- Repo thật của E2: chính repo engine, một thay đổi nhỏ có thật. Cái giá: E5 chỉ được thử với Python.
- Phụ thuộc trực tiếp mới: đọc file khai phụ thuộc của Python trước.
- Việc `high` ở `design`: thêm lệnh của người `aw choose DEC-n`; lời phản biện ở `### Critique` (đã có ở spec 3a).
- `Proof` và kết quả test: giữ spec 3c §5.3 (dòng lệnh đã khai, ` *` cho thêm tham số; báo cáo JUnit). Câu đề xuất
  “gọi tên một lệnh” của agent bị bỏ vì bảng lệnh không có tên.

### D-098 — Người duyệt spec SP4b1 (2026-12-01)
- Duyệt ở commit `9661531`: `docs/specs/SP4b1-design-breakdown.md`, gồm sáu điều agent tự đặt (§7), trong đó chỗ sửa
  spec 3b §5.1 (`choose`, `redo add`) và spec 3a §5.4 (`## Existing code`). Spec chưa được ai rà độc lập.
- Tiếp: viết plan `docs/plans/SP4b1-design-breakdown.md`.

### D-099 — Người duyệt plan SP4b1, chọn cách chạy native (2026-12-01)
- Duyệt `docs/plans/SP4b1-design-breakdown.md`; agent tự làm cả 10 task trong một phiên, cuối cùng một agent mới rà cả
  nhánh.

### D-100 — Agent tự đặt khi hiện thực SP4b1: chỗ spec còn hở (2026-12-02)
Người đọc lại; mỗi dòng đã sửa vào spec nêu ở cuối.
- Việc `high`, chưa có dấu chọn nào: đường lưu cũng từ chối `### Critique` (SP4b1 §5.3). Cái giá: agent không ghi sớm
  được một ghi chú dưới quyết định.
- `design.md` chưa duyệt của việc đã bỏ `design`: người duyệt được mà không qua kiểm hay chấm, màn hình nói rõ;
  `reopen` một stage đã bỏ bị từ chối (SP4b1 §5.5). Cái giá: `breakdown` có thể đọc một thiết kế chưa được chấm.
- Mở lại một stage không có output cần duyệt đóng khi output đổi (SP3b §5.7). Cái giá: agent xét lại mà không cần sửa
  gì thì mục mở lại không tự đóng.

### D-101 — Agent tự đặt khi sửa theo bản rà cả nhánh SP4b1 (2026-12-02)
Người đọc lại.
- Việc `high`: `DEC` thiếu phương án thứ hai hay có `Serves` không giải được thì về lại agent, không trình người
  (SP4b1 §5.3). Trước đó `next` và `choose` đẩy qua đẩy lại.
- `design.md` còn lại của việc đã bỏ `design`: `next` ra bước `human` thay cho `fix` (SP4b1 §5.5, sửa cách giữ của
  D-100). Cái giá: stage sau không được làm gì tới khi người xử lý.
- Gói chọn và giữ quyết định in cả chữ nằm ngay dưới tiêu đề `DEC`, vì dấu của người phủ chữ đó.

### D-102 — Người chọn sửa bốn lỗi nhỏ để lại của SP4b1; agent tự đặt cách sửa (2026-12-02)
- Người chọn (“2”): sửa ngay bốn lỗi nhỏ bản rà nêu.
- Bỏ `design` ở việc không được bỏ: chỉ cảnh báo ở `require`, vẫn chặn ở `breakdown` như `INV-013` (không đổi
  interface). Cái giá: người vẫn duyệt được yêu cầu có dòng bỏ đó.
- Mẫu `Code` chỉ cảnh báo khi nó là tên thư mục có file ở điểm xuất phát; mẫu cho mã chưa viết không cảnh báo. Cái
  giá: mẫu gõ sai tên thư mục vẫn đếm 0 mà im lặng.
- Lựa chọn người đã ghi còn hiệu lực mà file ghi khác: gói bảo ghi lại đúng nó thay cho đặt `Chosen: none`.
- `aw next` in “Báo sớm” cả ở bước chờ người, trước đó chỉ ở bước `work`, `fix`.

### D-103 — Người chọn: mười ba điểm của SP4b2 (2026-12-02)
Người chọn “theo đề xuất” cho cả danh sách agent đưa ra khi brainstorm.
1. Viết spec SP4b2 ngay; plan chỉ duyệt sau khi người chạy xong lần thử repo thật của SP4b1. Cái giá: plan chờ người.
2. Một lát, một spec, một plan. Loại: chia 4b2a/4b2b (4b2a không đưa được việc nào qua hết `implement`).
3. Làm `INV-008`, `009`, `010`, `012` ở lát này; `INV-011` sang 4c cùng lệnh `performance`. Cái giá: việc `perf` bị
   chặn ở `implement` tới 4c.
4. Kiểm tay chỉ người ghi, qua `aw` ở terminal thật. Cái giá: chưa có đường cho “agent khác”.
5. Test và quét trên điểm xuất phát chạy trong worktree tạm; dùng lại khi điểm xuất phát, lời khai, engine không đổi.
6. `task done` commit cả cây làm việc; file đổi khi không có task mở phải khai ở `Outside plan`.
7. `Proof` đạt: mã thoát 0; dòng `Kind: test` còn phải có báo cáo JUnit không test nào lỗi.
8. Ngoại lệ: agent `aw exception add`, người `aw confirm EXC-n`; dấu phủ mục, lý do, vân tay mã tại chỗ. Secret khớp
   theo vị trí và băm, không ghi giá trị.
9. Phụ thuộc mới: chỉ file khai của Python; làm `CAP-implement-09`, `10`, `11`; ghim băm thuộc kiểm danh tiếng (4d).
10. IaC, container: “chưa làm, 4d”, chặn khi repo có loại mã đó; lời khai tắt được.
11. `aw import` chuyển sang 4c.
12. `INV-018`: cảnh báo ở `implement` và lệnh duyệt riêng phần bị đụng; phần chặn ở `verify` thuộc 4c.
13. Repo thật: đi tiếp việc đã dừng ở `breakdown` tới hết `implement`, test bằng `pytest --junitxml`.

### D-104 — Người duyệt spec SP4b2 (2026-12-02)
- Duyệt (“viết plan”) `docs/specs/SP4b2-implement.md` ở commit `4f84bd4`, gồm tám điều agent tự đặt (§7); đã sửa spec
  3b §5.1 (`task start TSK-n`, `repro`, `exception add`, `task record`, `approve touched`) và spec 3a §5.6 (`test:`).
- Builder check do agent tự đọc (như D-088). Tiếp: plan `docs/plans/SP4b2-implement.md`; duyệt plan sau lần thử repo
  thật của SP4b1 (D-103.1).

### D-105 — Người duyệt plan SP4b2, chọn cách chạy native (2026-12-02)
- Duyệt `docs/plans/SP4b2-implement.md`; agent tự làm cả 11 task trong một phiên, cuối cùng một agent mới rà cả nhánh.
  Người đã đổi ý so với D-103.1 (không chờ lần thử repo thật của SP4b1; Step 6 của Task 11 vẫn do người).
- Chỗ cần người chọn: agent tự nghĩ hai lượt rồi chốt, ghi `Ruling:` vào sổ và báo ở cuối (như D-092). Không áp cho
  thao tác phá huỷ, merge vào `main`, bước của người ở Task 11.

### D-107 — Người chọn: mười hai điểm của SP4c (2026-12-03)
Người chọn “theo đề xuất” cho cả danh sách agent đưa ra khi brainstorm.
1. Chia 4c1 (`verify`, `INV-011`) và 4c2 (`deploy`, `sync`, `comment`, `import`). Cái giá: hết 4c1 chưa merge được việc nào.
2. Viết spec và plan ngay; chỉ code sau khi người thử xong SP4b1, SP4b2. Cái giá: code chờ người.
3. Rà bằng lệnh `Review`; không có thì người mở phiên mới. Cái giá: máy không chứng minh được phiên mở tay là mới.
4. Có mục tiêu bằng số thì máy luôn đo; không có thì agent rà ghi “không ảnh hưởng” kèm lý do, hoặc phát hiện chặn. Cái
   giá: agent có thể đoán sai.
5. Kiểm thử đầu-cuối chỉ chạy khi báo cáo “nên merge”; không có lệnh thì chặn. Cái giá: lỗi lộ muộn hơn.
6. Quét động làm ngay bằng lệnh đã khai, cả hai cây; không chạy được trên thay đổi thì chặn, trừ ngoại lệ. Cái giá: repo
   phải có công cụ.
7. Giữ kết luận giữa các lượt ngay ở 4c1; máy lập danh sách, agent chỉ bớt. Cái giá: phức tạp, cần nhiều test.
8. 4c2 chỉ cho “không phát hành”; chọn phát hành thì chặn trước khi merge, chờ SP6.
9. Máy tự nhận ra merge thường; squash, rebase thì người chỉ commit, máy so nội dung.
10. `sync` không tính file đến từ nhánh đích là agent sửa; chỉ file xung đột phải khai. Cái giá: lỗi khi gộp không xung
    đột phải dựa vào test.
11. Góp ý PR: người dán bằng `aw comment`, agent phân loại, người quyết từng mục.
12. `aw import` chỉ nhập thành nháp, không bỏ bước nào.

### D-108 — Người duyệt spec SP4c1 (2026-12-03)
- Duyệt (“Duyệt, viết plan”) `docs/specs/SP4c1-verify.md` ở commit `6895047`, gồm tám điều agent tự đặt (§7); đã sửa spec
  3a §5.4, 3b §5.1, §5.6. Spec chưa được ai rà độc lập.
- Tiếp: plan `docs/plans/SP4c1-verify.md`, chờ người duyệt.

### D-109 — Người duyệt plan SP4c1, chọn cách chạy native (2026-12-03)
- Duyệt `docs/plans/SP4c1-verify.md` ở commit `9978127`, gồm năm điều plan tự đặt; agent tự làm cả 11 task, cuối cùng một
  agent mới rà cả nhánh.
- D-107.2 vẫn giữ: chỉ bắt đầu Task 1 sau khi người thử xong SP4b1, SP4b2 trên repo thật.

### D-110 — Người chọn: code SP4c1 trước lần thử repo thật (2026-12-03)
- Lời người: “Code SP4c1 trước đi”. Thay D-107.2 và phần chờ của D-109. Bước thử repo thật của SP4b1, SP4b2 vẫn do người.
- Cái giá (đã nêu trước khi người chọn): lần thử tìm ra lỗi ở SP4b1, SP4b2 thì có thể phải sửa lại SP4c1.

## Đang mở

### Còn lại của SP2 (sửa ở lần chỉnh trình biên dịch sau)
- Chú thích `<!-- … -->` thụt đầu dòng mở một khối mới, đứng đầu một gạch, nằm giữa dòng hay trong ô bảng vẫn qua `check`
  và vào `contract.json`. `interface/` hiện không có trường hợp nào.
- `derive.py` coi giá trị `Required` thứ ba là "không bắt buộc" trong `generated/` (luật X001 báo trước, `contract` dừng).
- Test còn lỏng: một khẳng định dòng lỗi ở `test_cli`; test phủ mã lỗi đếm mọi lần nhắc; tất định chỉ thử một hash seed.

### Ứng viên SP7 (ghi khi viết trang, chưa quyết)
- (→ D-031) Mode 2 chống neo của v1 (rủi ro cao → người duyệt phác quyết định trước, agent chỉ phản biện); cần thêm khái niệm mức rủi ro.
- (→ D-030) Ghi lại tri thức bền vững sau khi rà (v1 `CAP-verify-06`).
- (→ D-034) `bugfix` không thêm hành vi mới: capability `agent` ở `verify` (máy không phân biệt được sửa với thêm) — Task 8.
- (→ D-034) `chore` không nâng phiên bản lớn của thư viện (v1 INV-011) — phụ thuộc cách đánh số của từng hệ sinh thái — Task 8.
- (→ D-030) Tri thức bền vững (ADR, tài liệu module) mà `design` phải đọc (v1 `CAP-design-04`), và `implement` đọc trước task
  đầu tiên, tính từ phần mã trong kế hoạch (v1 `CAP-implement-07`); chỉ mục tri thức do máy dựng (v1 INV-013);
  con trỏ tới mục của tài liệu khác do máy giữ đúng (v1 INV-012).
- (→ D-035) Mẫu phần mã của task quá rộng so với việc thì bị báo (vế sau của v1 `CAP-implement-05`).
- (→ D-032) Câu trích nguyên văn của nguồn (`Quote` ở v1), nhãn nguồn (`[JIRA]`, `[FILE]`…), mã riêng cho câu hỏi mở (`Q-NNN`).
- (→ D-032) "Đúng một nguồn" cho mỗi yêu cầu như v1 (tránh trạng thái lửng khi yêu cầu dựa trên hai câu hỏi, một
  đã trả lời một chưa) — v2 đang chọn "ít nhất một" (D-016 D3).

### Trang thử `require`
- `interface/stages/01-require.md` viết theo D-012, chuyển nội dung từ `sdlc/stages/01-require.md` của v1.
- Bước: cold read vòng 1 (agent phiên trắng) → người duyệt (vòng 2) → chỉnh khuôn nếu cần →
  mới viết spec SP1 và các trang còn lại.
- Cold read lần 1 (chỉ trang): ra D-014 và 6 sửa trang — nguồn là các nguồn trong work item; thêm
  `CAP-require-04` (người trả lời câu hỏi `blocking` và duyệt); câu trả lời của người là phần duyệt cho
  câu hỏi đó; "tự trả lời … mà không ghi lại"; viết lại câu ba mức chặn.
- Cold read lần 2 (trang + overview): ra D-015. Lần 3 (+ invariants): ra D-016.
- Cold read lần 4 (lần cuối vòng 1): trả lời đủ 5 câu; 1 MAJOR, phần lớn nằm ngoài trang (xem "Chuyển
  cho SP3"); phần trong trang và các MINOR đã sửa: `CAP-require-05` áp dù câu trả lời đến ở stage nào;
  `CAP-require-04` nói rõ thứ tự (trả lời câu `blocking` → sửa yêu cầu → duyệt); nguồn của yêu cầu gồm
  giả định của câu hỏi mở; nghĩa của Approval `no`; câu trả lời ghi cạnh câu hỏi; liệt kê trường của invariant.
- **Vòng 1 xong.** Người yêu cầu thêm một lượt rà trước khi duyệt → D-017.
- **Bước tiếp: người duyệt trang (vòng 2).**

### MINOR còn lại của SP1 (sửa ở lần chỉnh interface sau)
- Thuật ngữ chưa ở Khái niệm: kiểm thử đầu-cuối / hệ thống đã ghép, UAT, người yêu cầu, lượt rà, lời khai, loại yêu cầu
  "tái cấu trúc" (`INV-009`), "có thật" (`INV-003`, `INV-007`).
- `INV-005` Warned from `design`: việc bỏ `design` thì báo từ stage nào.
- `INV-009`: ghi thêm yêu cầu vào một test có sẵn có tính là sửa test (phải khai) không.
- `CAP-plan-01` ghi "danh sách job type (xem overview)": danh sách nằm ở job-types.md.
- `delivery` có thuộc `INV-005` không (hiện chỉ `CAP-deploy-01` giữ phiên bản).

### Chuyển cho SP3 (thấy khi cold read trang `require`)
- Việc đã bỏ `design` mà `verify` có phát hiện đụng tới lựa chọn kỹ thuật: chạy `design` lúc đó, việc bỏ ghi trong
  `requirements` hết hiệu lực (duyệt lại) — từ đọc lạnh `job-types.md`.
- Câu trả lời đến **sau khi** `require` đã xong (câu `review-blocking`, `non-blocking`) mà khác giả định:
  ai sửa `requirements`, ở stage nào, có chạy lại `require` không; sau khi duyệt lại thì artifact của các
  stage đã chạy (thiết kế, kế hoạch…) xử lý thế nào.
- Ai tuyên bố một stage xong, và ai khởi động stage tiếp theo.
- `implement`: ngưỡng quét bảo mật (mức nào tính là không đạt); trần số lần chạy đỏ liên tiếp (v1 `MAX_RED_RUNS`);
  quét theo từng task hay một lần cuối; vòng `verify` → `implement` có chạy lại test trên điểm xuất phát không.
- "Vào ở phase nào cũng được" của v1: bắt đầu từ stage bất kỳ với artifact làm bằng công cụ khác (D-019).
- Yêu cầu hay thiết kế đổi sau khi kế hoạch đã có: kế hoạch dựng lại — giữ trạng thái task đã làm thế nào (v1: `aw task reopen`).
- Một quyết định của `design` bị sửa: duyệt lại cả thiết kế hay chỉ quyết định đó (dấu duyệt theo từng quyết định là chi tiết engine; interface chỉ đòi dấu duyệt khớp nội dung, `INV-001`).
- Invariant chỉ được kiểm khi **kết thúc** stage: input chưa duyệt chỉ bị bắt ở cuối stage dùng nó, sau khi
  đã tốn công chạy. Kiểm thêm lúc **bắt đầu** stage là tối ưu của engine, không đổi interface.
- `overview.md` hiện là bản tối thiểu cho phép thử: một câu mỗi stage trong bảng Luồng là nháp từ v1,
  duyệt khi viết từng trang; kịch bản xuyên suốt viết khi đủ 8 trang; nghĩa của `agent` (một agent khác
  với agent đang làm việc) chờ SP3 chốt.

### Chuyển cho SP3 (từ SP7)
- **SP3**: định dạng và nơi giữ: tri thức bền vững (ADR, đánh số, phạm vi), bản chữ nguồn và đoạn, con trỏ, nhãn nguồn,
  `Q-NNN`, nhãn tin cậy, lời khai (gồm `rules_`/`uses_<phase>`, profile thành lời khai mặc định), dấu duyệt, liên kết
  test ↔ yêu cầu; mặc định: ngưỡng phần mã và tỉ lệ khai/đụng, mẫu tắt tại chỗ theo hệ sinh thái, mẫu che dữ liệu cá nhân,
  danh mục bảo mật (7 hạng mục v1 làm gốc); cách giữ nguyên tắc nội dung không tin cậy (sandbox, tách ngữ cảnh); hiển
  thị đoạn nguồn cạnh yêu cầu; worktree; `MAX_RED_RUNS`; ship (artifact trong hay ngoài repo); có cần mục lục không;
  `/aw-clarify`; `/aw-import` (phần work item).
- Bổ sung từ D-052, D-055, D-056 cho SP3: cách đưa lời nói miệng gốc để agent phán bản chữ nguồn đúng và đủ; ngưỡng mặc định;
  mẫu tắt tại chỗ và cách khớp chúng với phát hiện.

### Chuyển cho SP4 (từ SP7)
- **SP4**: máy dựng lại tri thức để so, chỉ mục; chạy kiểm bằng file hàng rào ở điểm xuất phát; so khớp phát hiện quét
  giữa hai lần (kể cả DAST); nhận ra repo có IaC/container; kiểm danh tiếng gói (nguồn dữ liệu, ngưỡng N); đọc file khai
  phụ thuộc từng hệ sinh thái; nhật ký lệnh và đối chiếu quyền; nhật ký và gom số liệu tự động (gồm số liệu D-035 C);
  ghim phiên bản, sha256; trạng thái sạch; `aw init`; `/aw-bootstrap` (logic).

### Chuyển cho SP4 (từ SP3)
- Kiểm input chưa duyệt ngay khi bắt đầu stage, không đợi cuối stage (vấn đề 14, D-072).

### Chuyển từ SP3c
- **SP4**: công cụ quét từng nhóm và bộ quét secret; dữ liệu, ngưỡng danh tiếng gói; dò hệ sinh thái cho `aw init`.
- **SP5**: gọi skill, subagent theo stage (`uses_<phase>` của v1).
- **SP6**: đọc kết quả phát hành và tín hiệu giám sát.

### Chuyển cho SP5 (từ SP7)
- **SP5**: hook dấu duyệt; `/aw-approvals`; `/aw-bootstrap` và lệnh chung theo job type cho từng agent; nối hệ thống
  ticket cho `/aw-import`; ánh xạ bảng quyền theo stage sang quyền của từng harness.

### Chuyển cho SP6 (từ SP7)
- **SP6**: tín hiệu bảo mật mặc định khi chạy (H5).

### D-106 — Rà cả nhánh SP4b2: một lượt sửa (2026-12-02)

Reviewer mới (model mạnh nhất) rà `c0a4602..HEAD`: 1 Critical, 9 Important, 4 Minor. Sửa Critical và Important trong một lượt, mỗi lỗi có test đỏ rồi xanh (`tests/engine/test_review_fixes.py`); Minor để lại.

- Tên test trông như secret (id tham số) được thay bằng `<hidden:…>` ổn định ngay khi đọc JUnit; trước đó lượt chạy ở điểm xuất phát không bao giờ lưu được.
- Báo cáo JUnit do máy tạo ra bị xoá sau khi đọc (không để cây làm việc bẩn); `run_tests` trên cây làm việc truyền `git`.
- Lượt chạy hỏng ở điểm xuất phát không được giữ; báo cáo rỗng kèm mã thoát khác 0 (pytest mã 5) không phải lượt hỏng.
- `basetree.sweep` chỉ dọn cây của lượt chạy đã bỏ (dấu `<cây>.alive` cũ quá 2 giờ), không dọn cây lượt khác đang dùng.
- Bộ đếm lỗi của task đếm lần chạy `Proof` (`tries`), không đếm lần gọi `next`; lời nhắc nói `aw task done`.
- Dấu vân của task gồm dấu vân khối REQ/DEC nó `Serves` / `Based on`: đổi quyết định thì task về `todo`.
- Luật repo quá hạn thì giết cả nhóm tiến trình; đọc hết đầu ra, không cắt.
- `aw approve touched` hiện đủ văn bản (qua `shown_text`), không cắt ở 4000 ký tự.
- Phụ thuộc không đọc được chỉ chặn khi do thay đổi thêm vào (đã có ở điểm xuất phát thì bỏ qua).
- Test của một lớp (`tests.test_a.TestX`) thuộc file `tests/test_a.py`.

Để lại (Minor): tên file NFD ở `Outside plan`; `log_since` với repo SHA-256; `repro` khớp tên test mà bỏ phần file; ngoại lệ mất khi dòng dịch chuyển.


### D-111 — Rà cả nhánh SP4c1: một lượt sửa (2026-12-04)

Reviewer mới rà `5793db6..b2affe0` (model Opus: model mạnh hơn đòi usage credits): 0 Critical, 2 Important, 4 Minor.
Mỗi lỗi sửa có test đỏ rồi xanh (`tests/engine/test_loop_verify.py`).

- Báo cáo lượt sau được duyệt hay bị từ chối không còn làm `breakdown` coi kế hoạch là cũ; từ chối một lượt không rút
  lại dấu duyệt của lượt trước.
- Lời từ chối mà agent rà không trả lời được đếm vào trần lỗi.
- Agent rà sửa hay commit mã (nâng từ Minor): mọi stage dừng chờ người tới khi cây mã đổi khác đi.
- Đầu cuối bắt thêm hai lỗi, đã sửa: `aw save review/<n>.md` không tìm thấy nháp; `EXC-n` của báo cáo rà làm
  `implement` đứng chờ người.

Khác plan, người xem lại: phán của agent không bao giờ được giữ qua lượt (chỉ giữ dòng của báo cáo, người đọc mã nhạy
cảm, lời chấp nhận); phần máy kiểm hình của `CAP-verify-01`, `11`, `12` chạy trong `CAP-verify-02`; đầu cuối chưa chạy
đường “xác nhận ngoại lệ rồi mã đổi”.

Chưa xanh: CI Windows (đỏ từ SP4b2).

### D-112 — Người chọn: mười sáu điểm rà spec SP4c2 (2026-12-07)
Người chọn “theo đề xuất hết” cho danh sách agent đưa ra khi rà `docs/specs/SP4c2-deploy-sync-comment-import.md`.
1. Bỏ `aw approve delivery` (`delivery` Approval `no`); người `aw confirm rollback`.
2. Người đặt `Release`† bằng `aw set head Release "no: <lý do>"`; agent không ghi.
3. Kết quả merge ghi `delivery-result.md` trên `aw-records`; làm `aw-records` ở lát này.
4. Nhận ra merge: fast-forward, commit merge, so nội dung trong lịch sử nhánh đích từ `Base`; so theo phiên bản thay đổi; xét cả file xoá.
5. `Merged by` = người `confirm rollback`; tác giả commit chỉ để tham khảo.
6. Mỗi `aw comment` một `CMT-n`; máy quét secret, cấp mã, ghi nguyên văn; agent điền `Author`, `Link`, `Location`, `Proposed`.
7. Theo tên của SP3a: `Proposed` `question`/`code`/`requirement`, `Decision` `fix`/`skip`/`reply`; thêm `Reply`.
8. `CMT-n` chưa quyết chặn ở cổng `CAP-deploy-01`, kể cả góp ý tới sau khi xác nhận.
9. Kiểm nhánh việc chứa nhánh đích cả trước khi mở lượt rà (D-080).
10. Merge lệch phiên bản: ghi `Mismatch`, stage không xong, gợi ý việc mới.
11. `aw sync --continue`/`--abort`; máy đặt `proposed_base` và chỉ cho `plan` chạy tới khi `Base` mới được duyệt.
12. `import` chỉ nhận `requirements`, `design`, `task-plan`; từ chối khi đã có; quét secret; file gốc ở `imports/`; mã có sẵn qua `aw start --from`.
13. CAP-verify-19 đã có ở SP4c1; `sync` không thêm cơ chế.
14. CAP-deploy-02 lát này dựa vào người; hook chặn ở SP5.
15. Sửa CI Windows là việc đầu tiên của lát.
16. Spec tự gán invariant; remote chỉ `origin`.
- Spec phải sửa SP3a §5.1 (`imports/`) và §5.4 (`delivery-result.md` thêm `Detected`, `Commit author`, `Mismatch`; `CMT-n` thêm `Reply`) khi được duyệt.

### D-113 — Người duyệt spec SP4c2 (2026-12-07)
- Duyệt (“duyet”) `docs/specs/SP4c2-deploy-sync-comment-import.md` sau lượt rà D-112, gồm mười hai điều agent tự đặt (§7);
  đã sửa spec 3a §5.1 (`imports/`) và §5.4 (`delivery.md`, `delivery-result.md`, `CMT-n` thêm `Reply`). Spec chỉ được chính
  agent viết nó rà (D-112), chưa có người rà độc lập.
- Tiếp: plan `docs/plans/SP4c2-deploy-sync-comment-import.md`, chờ người duyệt.

### D-114 — Người duyệt plan SP4c2, chọn cách chạy native (2026-12-07)
- Duyệt `docs/plans/SP4c2-deploy-sync-comment-import.md`, gồm sáu điều plan tự đặt; agent tự làm cả 11 task, cuối cùng một agent mới rà cả nhánh.
- Lời người: “native”.

### D-115 — Rà cả nhánh SP4c2 và sửa một lượt (2026-12-07)
- Agent mới (model mạnh nhất) rà `5428b01..c3fa364`. Nghiêm trọng, đã sửa (mỗi lỗi có test đỏ rồi xanh): (C1) merge chỉ được nhận khi là fast-forward sạch, vì cổng chặn “nhánh đích đã đi tiếp” trước khi nhận merge — nay nhận merge trước, squash, merge commit, và đích đi tiếp sau merge đều xong việc; (I1) `aw import` bị coi là sửa lén (INV-015) — nay ghi vào `state.files`; (I2) agent đổi `Proposed` sau khi người quyết `fix` để mở cổng — nay `Proposed` khoá khi đã có `Decision`; (I3) `sync` dừng giữa merge và ghi trạng thái thì kẹt — nay `aw sync` lần sau hoàn tất.
- Còn lại (nhỏ, chưa sửa): M1 merge cục bộ chưa push bị coi là đã merge khi `origin` chưa có nhánh đích; M2 `start --from` tính điểm rẽ theo nhánh đích cục bộ; M3 dò dấu xung đột sai với CRLF; M4 đọc file không giới hạn (`/dev/zero`); M5 `aw-records` cục bộ mất commit chưa đẩy khi remote đi tiếp; M6 `records.pushed` fetch từ nơi chỉ đọc; M7 ssh vẫn có thể hỏi; M8 `Target` chưa kiểm bằng `check-ref-format`; M9 tên nhánh không NFC. Spec §5.2.2 nên ghi đường (b) duyệt từ cũ tới mới.
- Còn chặn: Task 1 (CI Windows xanh) chờ run `47850948578`; người thử repo thật (`sync`, `comment`, một lần merge thật).


### D-116 — SP4d cắt thành bốn lát (2026-12-07)
Người chốt theo đề xuất của agent (“theo đề xuất”). Sửa E1 của D-086.
- **4d1** quét bảo mật đầy đủ (`sast`, `sca`, IaC, container, danh tiếng phụ thuộc, ghim băm); **4d2** chữ ký dấu duyệt (F7 của D-087; lỗ “xoá tệp dấu mới” của D-115 trước); **4d3** `operate`; **4d4** wrapper và phát hành (`Engine: <phiên bản> sha256:<hex>`, GitHub Releases). Mỗi lát có spec và plan riêng, làm lần lượt.
- Loại: làm một spec cho cả 4d (bốn khối ít dính nhau, spec sẽ quá dài để rà).
- Tiếp: brainstorm 4d1.

### D-117 — Spec SP4d1 viết xong, chờ duyệt; engine không phụ thuộc ngôn ngữ (2026-12-07)
- Yêu cầu của người: engine không phụ thuộc ngôn ngữ lập trình. Hệ quả: không công cụ mặc định trong engine; repo khai lệnh từng nhóm (SARIF); phụ thuộc và danh tiếng qua hai hợp đồng JSON (`aw-deps/1`, `aw-reputation/1`) do lệnh repo khai, engine chỉ so và áp ngưỡng; `pydeps` thành lệnh liệt kê có sẵn. Sửa E5 và D-097 điểm 9 (Python chỉ là mẫu).
- Spec: `docs/specs/SP4d1-scan.md` (chín điều agent tự đặt, §7). Chưa có người rà độc lập. Tiếp: người duyệt, rồi plan.

### D-118 — Người duyệt spec SP4d1 (2026-12-07)
- Duyệt (“sửa theo đề xuất”) `docs/specs/SP4d1-scan.md`, gồm chín điều agent tự đặt (§7). Đã sửa SP3c §5.2 (`Group commands`, `Dependency commands`) và §5.4 (hai giới hạn tuổi gói, tuổi bản). E5 và D-097 điểm 9 đổi nghĩa: Python chỉ là mẫu, không phải hệ sinh thái ưu tiên của engine. Spec mới chỉ do chính agent viết rà, chưa có người rà độc lập.
- Tiếp: plan `docs/plans/SP4d1-scan.md`, chờ người duyệt.

### D-119 — Plan SP4d1 viết xong, chờ duyệt (2026-12-07)
- `docs/plans/SP4d1-scan.md`: sáu task (lời khai; chạy một nhóm; nhóm vào `implement`; hợp đồng phụ thuộc thay `pydeps`; kiểm danh tiếng; gợi ý `aw init`, test canh, đầu cuối, rà). Năm điều plan tự đặt thêm ở đầu plan; điều 1 (không có lệnh `list` thì chỉ chặn khi kiểm danh tiếng bật) lấp một chỗ spec §5.4 chưa nói.
- Tiếp: người duyệt plan và chọn cách chạy (agent con hay native).

### D-120 — Người duyệt plan SP4d1 (2026-12-07)
- Duyệt (“duyệt plan”) `docs/plans/SP4d1-scan.md`, gồm năm điều plan tự đặt. Người chưa nêu cách chạy; agent làm native (tự làm cả sáu task, cuối cùng một agent mới rà cả nhánh) theo đề xuất, như D-114.
- Sau đó (cùng ngày): sửa M1, M2, M3, M4, M6, M7, M8, M9 (test ở `tests/engine/test_minors.py`) và phần "Mismatch chưa đẩy" của M5; thêm e2e squash rồi sửa tiếp cùng file, và `sync` sạch/xung đột; spec §5.2.2 ghi đường (b) duyệt từ cũ tới mới. Còn lại: M5 (commit `aw-records` cục bộ chưa đẩy bị bỏ khi remote đi tiếp; tự lành vì mỗi cổng ghi lại).


### D-121 — SP4d1 xong: rà cả nhánh và sửa một lượt (2026-12-07)
- Code xong 6 task. Reviewer mới (model mạnh nhất) rà cả nhánh; sáu lỗi Important đã sửa, mỗi lỗi có test đỏ rồi xanh: phát hiện có file nhưng không có dòng đọc được gộp thành một định danh (nay băm thông điệp); uri SARIF tuyệt đối hay `file://` không về đường dẫn tương đối (`groupscan.relative_file`); lần quét gốc đã `failed` bị dùng lại mãi; không có đường thử lại khi nhóm hỏng hay kiểm danh tiếng lỗi mạng, và phán quyết theo ngày không tính lại (`evidence.security_retry`); ngoại lệ `group:`/`dep:` rộng hơn điều người đã thấy (khoá nay theo lý do chặn); `version` rỗng hợp lệ ở `aw-deps/1` nhưng bị `aw-reputation/1` từ chối.
- Chạy toàn bộ suite trên bản chụp: 2502 đạt, 2 bỏ qua, 4 xfail (đã biết, vòng import có từ trước). `mypy` sạch.
- Lỗi nhỏ để lại (chưa sửa): tên nhóm thêm là `reputation` hay `rule:x`; cùng tên hai lần trong một hệ sinh thái là lấy cái cuối; trả lời kiểm danh trùng mục là lấy cái cuối; `aw deplist` in tối đa 60 ký tự dòng không đọc được ra stderr không qua bộ lọc secret; kết quả không vị trí có thông điệp bị ẩn chung một digest; một test ngoại lệ không xác nhận gì; còn vài chỗ sót chữ `pending`.
- Quyết định tự đặt khi làm (xem sổ): ba mục `Group commands`/`Dependency commands`/hai ngưỡng tuổi là tuỳ chọn trong file; tên giới hạn `Minimum package age`/`Minimum version age`; `scan_format: 2` thay vì tăng FORMAT chung; dùng lại lần quét gốc nhưng `sca` luôn chạy lại; `deps.key` chuẩn hoá tên; `aw deplist` cho `pinned: false` và liệt kê dòng không đọc được theo nguyên văn; `check` nhận file yêu cầu ở đối số cuối; gợi ý `aw init` in ra thay vì ghi vào `aw/repo.md`.
- Còn: **người** thử repo thật với công cụ thật (mục cuối `docs/plans/SP4d1-scan.md`).

### D-122 — SP5: hook chặn lệnh `Bash` ở mức C (2026-12-09)
- Bối cảnh: brainstorm SP5 (chưa code, chưa spec), bắt đầu từ việc ánh xạ bảng quyền theo stage (INV-017, SP3b §5.9) sang hook của Claude Code. Luật nằm trong engine (`aw guard`, tên tạm); hook của harness chỉ là lớp vỏ gọi nó. Lần so cây làm việc ở `next`/`save` vẫn là phần quyết định (D-004).
- Phương án cho lệnh `Bash`: (A) danh sách cấm; (B) danh sách cho phép theo tên lệnh đầu, cho `|` giữa lệnh đọc (bẫy: `find -exec`, `sort -o`, `git diff --output`, `git -c`, `textconv`/`diff.external` từ `.gitattributes` của repo); (C) một lệnh đơn, không toán tử shell ngoài nháy (`;`, `&&`, `|`, `>`, `<`, `$`, backtick, xuống dòng), chỉ cho `aw …` và `git status|diff|log|show` có danh sách cờ cấm (`-c`, `--output`, `--ext-diff`, `--textconv`…) và buộc `--no-textconv --no-ext-diff`; đọc, tìm file dùng tool `Read`/`Grep`/`Glob` của harness; (D) `Bash` chỉ cho `aw` (cần thêm lệnh `aw` xem diff/log, đụng lõi).
- Chọn (người: “theo đề xuất”): **C**. Lời từ chối phải chỉ cách làm đúng (`aw run <lệnh>`, tool Grep…).
- Đổi được sau: thay bằng một `D-NNN` mới; từ C nới sang B hay siết sang D đều rẻ. Mục lời khai cho repo tự thêm lệnh vào danh sách cho phép: chưa làm ở lát đầu, xét lại sau khi chạy C trên repo thật.
- Các điểm khác của việc ánh xạ quyền (agent đề xuất, người chưa chọn): `aw guard` dò worktree và tính stage như `aw next`, chặn ghi/chạy khi máy chờ người; chặn `Edit`/`Write` ngoài quyền ghi của stage; `WebFetch` chỉ tới nguồn của work item và lời khai, chặn `WebSearch`; chặn ghi `.claude/`, `aw/`, file dấu duyệt, và `aw next` ghi lượt chạy không có hook khi file adapter lệch; tool lạ (MCP, plugin) chặn mặc định; luật áp cả cho subagent.

### D-123 — SP5: các điểm còn lại của việc ánh xạ quyền (2026-12-09)
- Người chọn (“theo đề xuất”) các điểm agent đề xuất ở D-122:
  1. `aw guard` dò worktree từ thư mục hiện tại, đọc `state.json` và tính stage như `aw next`. Ở checkout chính: chặn ghi `aw/`, còn lại cho qua. Khi máy chờ người: chỉ cho đọc và lệnh `aw`.
  2. Ghi file: hook chặn `Edit`/`Write`/`NotebookEdit` ngoài quyền ghi của stage; ở `implement`, phần mã lấy từ task đang mở, file ngoài kế hoạch cho ghi và ghi chú lại (`CAP-implement-03`). Lần so cây làm việc ở `next`/`save` vẫn quyết định.
  3. Mạng: `WebFetch` chỉ tới nguồn ghi trong work item và lời khai; `WebSearch` chặn ở mọi stage trừ khi lời khai cho. Mạng bên trong `aw run` là giới hạn đã chấp nhận (SP3b §5.9); sandbox `Bash` của Claude Code cần POC trước khi dùng.
  4. Tự gỡ hook: hook chặn ghi `.claude/`, `aw/`, file dấu duyệt; `aw next` kiểm dấu vân file adapter đã sinh, lệch thì báo và ghi lượt chạy là không có hook, không chặn (D-004).
  5. Tool lạ (MCP, plugin): chặn mặc định; lời khai liệt kê tool được dùng ở stage nào (mở rộng khuôn lời khai).
  6. Subagent theo cùng luật; agent rà ở `verify` chỉ ghi `review-report` và chạy lệnh của `verify`.

### D-124 — SP5: dấu duyệt và `/aw-approvals` (2026-12-10)
- Người chọn (“theo đề xuất”):
  1. Không duyệt trong khung chat ở lát đầu (phương án A): `/aw-approvals` chỉ hiện nội dung đang chờ và in sẵn câu lệnh để người chạy ở terminal của mình. Loại: (B) duyệt trong chat bằng mã do hook ghi vào chỗ agent không ghi được — yếu hơn terminal thật, không hợp chữ ký của 4d2; chỉ xét lại khi POC cho thấy agent không giả được, và tự tắt khi repo bật chữ ký; (C) mở terminal mới cho người — khác nhau theo hệ điều hành.
     POC cần làm: lệnh `! aw approve …` gõ trong ô chat của Claude Code có được `console.TtyConsole.interactive()` coi là terminal thật không.
  2. `/aw-approvals` gom mọi việc của repo qua `aw status`; với việc đang chờ người, chạy `aw show` và in đúng lệnh cần gõ (`aw approve …`, `aw answer Q-…`, `aw confirm EXC-…`). Chỉ đọc.
  3. Khi `aw next` báo chờ người, agent dừng hẳn và chỉ lệnh cho người; luật viết vào lệnh `/aw-next` (việc 4). Hook không thêm gì (D-123 đã chặn ghi, chạy khi chờ người).
  4. Chặn sửa dấu duyệt và trường †: không thêm gì ngoài D-123 và phát hiện lệch sẵn có của engine.

### D-125 — SP5: lệnh của agent, `/aw-next`, nơi đặt file sinh ra (2026-12-10)
- Bối cảnh: `aw next` trả một trong sáu loại bước (`loop.KINDS`: `work`, `fix`, `human`, `session`, `stuck`, `done`) kèm gói; job type là trường của work item, chọn ở `plan` (CAP-plan-01), chưa có lúc `aw start`.
- Người chọn (“theo đề xuất”):
  1. Không làm lệnh theo từng job type. Chỉ hai lệnh: `/aw-start <tên> <nhánh đích>` (gọi `aw start` rồi `/aw-next`) và `/aw-next` (tiếp việc ở worktree hiện tại). Thay mục “lệnh chung theo job type” của chuyển giao SP7 → SP5 (D-048).
  2. `/aw-next` lặp: `work`/`fix` → làm theo gói, `aw save`, gọi lại `aw next`; `human` → dừng, in lệnh người cần gõ (D-124); `session` → lát đầu dừng, bảo người mở phiên mới (sau: subagent, việc 5); `stuck` → dừng, báo người; `done` → báo xong. Không thêm trần vòng ngoài `Failure limit`.
  3. File lệnh mỏng: chỉ vòng lặp và luật chung (đọc bằng tool của harness, lệnh dự án qua `aw run`, D-122); hướng dẫn theo stage chỉ nằm trong gói của engine (D-004).
  4. `aw start` sinh `.claude/` trong worktree mới (worktree chỉ có file git theo dõi), exclude các file sinh ra; hook và quyền ở `.claude/settings.local.json` của worktree, không đụng `.claude/settings.json` của team; người mở phiên ở thư mục worktree; `aw next` kiểm dấu vân (D-123 điểm 4). Chốt quyết định mở “commit hay exclude”.
  5. `/aw-bootstrap` gỡ khỏi SP5: phần logic (SP4, D-048) chưa có trong `src/`, ghi là việc còn thiếu của SP4; SP5 thêm lệnh khi logic đã có.

### D-126 — SP5: subagent cho bước `session`; skill theo stage để sau (2026-12-10)
- Bối cảnh: engine đã tự chạy agent khác khi lời khai khai `## Agent commands` (`Judge`, `Judge isolated`, `Review`); bước `session` chỉ xảy ra khi không khai, lời khai chưa duyệt, hay lệnh lỗi, quá giờ, trả sai khuôn (`judge.run`). `aw save` của kết quả không gắn với phiên nào, nên mở phiên mới vốn dựa vào lòng tin.
- Người chọn (“theo đề xuất”):
  1. Bước `session` giao cho subagent ngữ cảnh sạch thay vì bảo người mở phiên mới. Adapter sinh `.claude/agents/aw-judge.md` (`Read`, `Grep`, `Glob`; `Write` chỉ file kết quả; `Bash` chỉ `aw save`) và `.claude/agents/aw-reviewer.md` (luật D-123 điểm 6). Một subagent ngữ cảnh sạch tính là “agent khác” của giá trị `agent` (`overview.md`, `Judged by`). Sửa điểm `session` của D-125 mục 2 khi có lát này.
  2. Lệnh đã khai ở `## Agent commands` đi trước (engine chạy, tiến trình riêng); subagent chỉ khi engine trả `session`. `aw init` chỉ in gợi ý dòng `Judge:` cho Claude Code, không tự ghi.
  3. Lượt `isolated` qua subagent: subagent không có tool (nếu harness không cho thì chỉ `Read`, chặn `WebFetch`, `Bash`); nó trả kết quả bằng chữ, agent chính ghi file kết quả và `aw save`; engine vẫn kiểm khuôn và con trỏ tới đoạn trong gói.
  4. Skill theo stage (`uses_<phase>`): để lát sau (cần mục mới trong lời khai; POC 2026-10-08 chỉ Claude Code gọi đúng).

### D-127 — SP5: việc nối ngoài sang SP6, cắt lát, POC, thứ tự (2026-12-10)
- Người chọn (“đề xuất”):
  1. Tự kéo góp ý PR (D-067) và nối hệ thống ticket cho `import` chuyển sang SP6: không riêng agent nào. Thay phần đó của chuyển giao SP7 → SP5 (D-048).
  2. Cắt SP5: **SP5a** `aw guard` trong engine, hook Claude Code, `aw start` sinh `.claude/` trong worktree, `/aw-start`, `/aw-next`, `/aw-approvals`, `aw next` kiểm dấu vân adapter (D-122…D-125); **SP5b** subagent `aw-judge`, `aw-reviewer` cho bước `session` (D-126), sau 5a; để sau: skill theo stage, duyệt trong chat, adapter Cursor.
  3. POC khi bắt đầu spec SP5a (mã thử ngoài repo, kết quả ghi vào spec; đổi quyết định thì thêm `D-NNN`): `! aw approve …` có là terminal thật (D-124); hook `PreToolUse` sửa được tham số lệnh (D-122); subagent không tool (D-126); sandbox `Bash` giới hạn mạng theo tên miền (D-123).
  4. Giữ thứ tự D-008: brainstorm SP5 dừng ở đây; spec SP5a và POC sau khi xong SP4. Ngoại lệ: lần thử repo thật cho thấy agent hay lách quy trình thì đưa SP5a lên trước 4d2.

### D-128 — `aw save` của kết quả chấm viết tay kiểm con trỏ ngay (2026-12-10)
- Phát hiện ở lần thử repo thật (việc `2026-12-10-m5-aw-records`, stage `plan`): `judge.save_result` chỉ kiểm hình kết quả, nên con trỏ `src:1.P1` (đúng là `src:1.1`) được nhận, bản ghi “đã giao” bị dùng hết; sau đó INV-016 báo con trỏ không giải được, `aw next` dừng ở bước `fix`, và lưu lại thì bị từ chối vì không còn bản ghi giao. Hai bên chờ nhau.
- Sửa (người chọn B): `save_result` chạy `invariants.unresolved_passes` trước khi ghi; có con trỏ không giải được thì từ chối, nêu con trỏ nào, và chưa dùng bản ghi giao, nên sửa file rồi `aw save` lại được. Test: `test_manual_result_with_a_pointer_that_does_not_resolve_is_refused`.
- Chưa làm: đường chạy bằng lệnh (`judge.run`) vẫn ghi kết quả có con trỏ hỏng rồi để `evaluate` báo; và việc đã kẹt sẵn thì cần `aw reopen plan` của người hay build lại `aw.pyz` trong clone thử.

### D-129 — `aw save` commit cả file sửa tay đã khớp bản cần lưu (2026-12-10)
- Phát hiện ở lần thử repo thật: sau `aw save` một `work-item.md` sửa tay, commit “aw: lưu work item” chỉ chứa `state.json` (ghi digest mới); chính file vẫn là thay đổi chưa commit, git lệch `state.json`.
- Nguyên nhân: `store._save` chỉ ghi và commit file có nội dung khác bản đang nằm trên đĩa; file sửa tay đã bằng bản cần lưu nên bị bỏ khỏi commit.
- Sửa: `_save` cũng ghi file khi bản ở `HEAD` khác bản cần lưu. Test `test_a_hand_edit_saved_again_is_committed_with_the_state` (đỏ trước, xanh sau). Suite 2442 đạt, 2 bỏ qua, 4 xfail; `mypy` sạch.
- Chưa kiểm bằng e2e trên `.pyz`.

### D-130 — Brainstorm SP4d2: chữ ký dấu duyệt và đóng lỗ xoá tệp dấu (2026-12-10)
Người chốt “làm theo đề xuất” của agent sau khi hỏi vì sao cần chữ ký và tốn gì của người. Chốt:
- Làm đủ cả hai: (1) **giữ dấu**: mọi dấu từng có trong lịch sử của `HEAD` phải còn ở `HEAD` (đóng lỗ D-093/D-115; chạy dù chữ ký tắt); (2) **chữ ký** `ssh-keygen -Y sign`, **opt-in, mặc định tắt** (`Signature: Required: no`), khoá khai trong lời khai.
- Người ký ngay trong lệnh `aw` sau khi gõ `yes` (khoá lấy từ git config); dấu cũ chưa ký thành “không có dấu” khi bật, không có đường nhập khẩu; thiếu `ssh-keygen` thì chặn có chỉ dẫn; `state.json`, bằng chứng và `aw-records` không ký (giới hạn đã chấp nhận); agent cùng user dùng được khoá đang mở trong `ssh-agent` (giới hạn, ghi vào tài liệu).
- Agent **bỏ** hai điều của đề xuất cũ khi viết spec, vì lỗi thiết kế (spec §7): trường `prev` trong phần được ký (hai nhánh cùng ghi dấu cho một đích làm chuỗi gãy giả), và digest lời khai trong phần được ký (đổi lời khai là mất mọi dấu).
- Tiếp: người duyệt `docs/specs/SP4d2-signature.md`, rồi plan.

### D-131 — SP4d2 rút gọn: chỉ giữ dấu, hoãn chữ ký (2026-12-10)
Thay thế: D-130 (phần chữ ký). Người chọn “Rút gọn: chỉ giữ dấu” khi agent hỏi lại phạm vi.
- SP4d2 chỉ làm **giữ dấu**: mọi dấu từng commit trong lịch sử của `HEAD` phải còn ở `HEAD` (đóng lỗ D-093/D-115; chạy mọi repo, không tốn công của người).
- **Chữ ký dấu duyệt (F7 của D-087) hoãn**, chưa gán lát. `Signature: Required: yes` vẫn bị chặn như hôm nay. Phần thiết kế chữ ký đã viết ở bản đầu của spec (commit `c91e8b4`: §5.2–5.5, gốc tin cậy theo lịch sử git, bỏ `prev` và digest lời khai khỏi phần được ký) còn trong lịch sử git để dùng lại.
- Giới hạn chấp nhận lại: agent có quyền ghi file vẫn giả được một dấu **mới**; giữ dấu chỉ làm cho việc xoá hay sửa dấu đã commit bị phát hiện, không chặn việc thêm dấu giả. Soát bằng lịch sử git như SP3a §5.7.
- Tiếp: người duyệt `docs/specs/SP4d2-signature.md` (đã viết lại cho phạm vi mới), rồi plan.

### D-132 — Người duyệt spec SP4d2 (2026-12-10)
- Duyệt (“Duyệt”) `docs/specs/SP4d2-signature.md` (phạm vi rút gọn của D-131: chỉ giữ dấu), gồm sáu điều agent tự đặt (§7). Spec do chính agent rà, chưa có người rà độc lập.
- Tiếp: plan `docs/plans/SP4d2-signature.md`, chờ người duyệt.

### D-133 — Người duyệt plan SP4d2 (2026-12-10)
- Duyệt plan `docs/plans/SP4d2-signature.md` và chọn chạy native (“Native”), gồm năm điều plan tự đặt: file nhớ ở `.aw/records-checked.json` (không ở `state.json`), `approvals.json` so theo file trên đĩa, `Step.stage` là stage đầu, `status --full` xoá file nhớ, `peek` cũng ghi file nhớ. Spec đã sửa cho khớp (§5.2, §5.3, §7.4).
- Lúc làm: `approvals.record_id` (không phải `identity`, đã có); `Git.history` dùng `--full-history -m`; cổng `_lost` chạy trước `_tampered`.

### D-134 — SP4d2 xong code; rà chỉ là tự rà (2026-12-10)
- Code xong 5 task theo `docs/plans/SP4d2-signature.md`: `kept_records` (kiểm từ đầu và tăng dần, file nhớ `.aw/records-checked.json`), cổng `_lost` ở `aw next` và `aw status`, `status --full`, `Git.history`, `approvals.record_id`/`records_in_file`. Test: 22 ở `test_kept_records.py`, 6 ở `test_loop_kept.py`, một e2e trên `.pyz`. Cả suite 2473 đạt, 2 bỏ qua, 4 xfail; `mypy` và `aw_compiler check` sạch; hai lần build cùng sha256.
- **Rà cả nhánh chưa làm được:** hai agent rà (model mạnh nhất) đều không trả kết quả (file kết quả đứng yên từ lúc giao). Chỉ có tự rà của người viết theo năm điểm Review Focus, mỗi điểm đã có test; chưa có rà độc lập. Người quyết có cần rà lại bằng agent khác không.
- Chưa đo: `kept_records.check` từ đầu trên repo có lịch sử dấu dài (mỗi commit đụng tới vị trí dấu tốn vài lệnh git; lần sau đã tăng dần). Trên repo `aw` này: 1,4 giây, không có dấu.
- Còn: người thử repo thật (xoá một tệp dấu lời khai, `aw next` phải chặn; `git revert` thì chạy tiếp). Chữ ký vẫn hoãn (D-131).

### D-135 — Brainstorm SP4d3: `operate` (2026-12-10)
Người chốt “đề xuất” của agent cho ba vấn đề:
1. Phạm vi: **(c)** làm cả vòng với hợp đồng tín hiệu `aw-signals/1` do repo khai bằng lệnh `signals` (engine chỉ chạy lệnh và đọc JSON, như `aw-deps/1`). Đã loại (a) chỉ nhánh không cần tín hiệu, (b) người dán tín hiệu tay (mất “máy ghi”).
2. Khoảng theo dõi: người đặt `Window`, hết theo thời gian từ lúc phát hành.
3. Chạy: mỗi `aw next` trong khoảng lấy tín hiệu mới rồi dừng “còn theo dõi tới <giờ>”; không có tiến trình nền.
- Giới hạn ghi nhận: `Release: yes` còn chặn tới SP6, nên nhánh có tín hiệu chỉ kiểm được bằng dữ liệu dựng sẵn; chỉ nhánh `Release: no` chạy trên luồng thật.
- Tiếp: người duyệt `docs/specs/SP4d3-operate.md` (kèm năm điều agent tự đặt ở §7), rồi plan.

### D-136 — Người duyệt spec SP4d3 (2026-12-10)
- Duyệt (“chốt”) `docs/specs/SP4d3-operate.md`, gồm năm điều agent tự đặt (§7), trong đó có trường `Released at` của `delivery-result.md`. Spec do chính agent rà, chưa có người rà độc lập.
- Tiếp: plan `docs/plans/SP4d3-operate.md`, chờ người duyệt.

### D-137 — Người duyệt plan SP4d3 và chọn cách chạy (2026-12-10)
- Duyệt (“native”) `docs/plans/SP4d3-operate.md` (7 task) và chọn chạy native: agent tự làm cả 7 task trong một phiên, một reviewer độc lập rà cả nhánh ở cuối. Hai điều plan tự đặt (`Released at`, `Rolled back` của `delivery-result.md`; lượt chấm dùng `judge` sẵn có) đi cùng.

### D-138 — SP4d3 xong code; một reviewer độc lập đã rà (2026-12-10)
- Code xong 7 task. `aw next` chạy được `operate`: `Release: no` xong ngay; bản phát hành đạt thì người đặt `Window`, máy chạy lệnh `signals` của lời khai (`aw-signals/1`) và lưu lượt tín hiệu mới ở `evidence/signals.json`, agent ghi mục `OPS-n`, người quyết `Decision`/`Rollback`, `aw start --ops <việc>:OPS-n` mở việc từ mục `new-work`. Hết khoảng thì có đúng một lần nhìn lần cuối.
- Chưa kiểm được trên luồng thật: `Release: yes` còn bị chặn tới SP6 (`delivery-result.md` do SP6 điền `Released at`/`Rolled back`), nên nhánh có tín hiệu chạy bằng dữ liệu dựng sẵn (test vòng lặp, một e2e); chỉ nhánh `Release: no` chạy trên luồng thật.
- Quyết định agent tự đặt lúc làm (người xem lại): (1) mỗi lần chạy `signals` chỉ lưu thêm lượt khi có tín hiệu **mới**, vì mỗi lượt mới làm agent đọc lại và chấm lại (spec §5.2 nói mỗi lần một lượt); (2) bằng chứng `evidence/signals.json` được tính như một artifact `signals` để chấm và “dựng từ phiên bản” dùng được; (3) mục lỗi gây hoàn tác do agent ghi, máy kiểm (không phải máy ghi); (4) `plan` bỏ `operational-feedback` khỏi input của chính việc này; (5) `aw start --ops` chỉ soạn nháp nguồn (`untrusted`), agent lưu ở `plan`; (6) sau `operate` bước cuối là `done`, không còn `NotImplementedStage`; (7) test mỗi task chỉ chạy các file liên quan, bộ đầy đủ chạy một lần.
- Reviewer độc lập (mô hình mạnh nhất) không thấy lỗi nghiêm trọng và nêu bốn lỗi quan trọng, đã sửa kèm test: lần nhìn sau hết khoảng lặp mãi; mục `Source: delivery-result` hợp lệ cả khi không hoàn tác; `Rollback` do người đặt không có tác dụng; quyết định của người không gắn với nội dung mục (nay gắn bằng `content` digest trong bản ghi `set`). Ba lỗi nhỏ cũng sửa vì hậu quả: giá trị NaN/Infinity, id tín hiệu không trỏ tới được, xin `Window` thừa khi đã hoàn tác.
- Chưa làm: chạy hoàn tác thật, `Release: yes`, nối hệ thống giám sát thật (SP6); `aw start --ops` chưa kiểm quyết định còn gắn với nội dung (chỉ `operate_03` kiểm ở việc nguồn); bộ e2e đầy đủ (62) chưa chạy ở phiên này, chỉ ba e2e liên quan `operate`/`deploy`; CI Windows vẫn hoãn.
- Tiếp: người thử repo thật (checklist `docs/trial/CHECKLIST-repo-that.md`, thêm: một việc `Release: no` phải `aw next` ra `done`); kế tiếp SP4d4 (wrapper và phát hành, brainstorm).

### D-139 — CI Windows bỏ qua; e2e đầy đủ đã đạt trên Ubuntu/macOS (2026-12-10)
- Người quyết định (2026-12-10): **skip CI Windows**, không đợi và không cho nó chặn lát nào. Bằng chứng ở run `48513306171` (commit D-132): Ubuntu và macOS xanh cả 3.9/3.x, gồm bước cuối chạy đủ 62 e2e; hai job `windows-latest` đỏ ở bước suite unit (một job vượt trần 6 giờ của runner, chưa tới bước e2e). Năm run chỉ docs sau đó vẫn treo hàng giờ chờ hàng chạy Windows.
- Điều chỉnh: SP4c2 Task 1 “CI Windows xanh” (kèm lỗi test khai đường dẫn Windows thiếu nháy và lỗi nhỏ M5) chuyển thành hoãn vô thời hạn; M5 đang được sửa ở việc thử `2026-12-10-m5-aw-records`. Quay lại Windows khi SP4d4 phát hành wrapper cần hỗ trợ Windows thật, hoặc khi người yêu cầu.
- Chưa chốt: sửa `.github/workflows/ci.yml` bỏ `windows-latest` khỏi matrix (hiện workflow vẫn chạy Windows, chỉ là người bỏ qua kết quả); nếu bỏ thì sửa cả CLAUDE.md.

### D-140 — Bỏ `windows-latest` khỏi matrix CI (2026-12-10)
- Người chọn sau D-139: `.github/workflows/ci.yml` chỉ còn Ubuntu và macOS (3.9, 3.x); CLAUDE.md sửa theo. Job Windows đỏ hoặc vượt trần 6 giờ ở suite unit từ SP4b2 và chưa từng tới bước e2e, mỗi push vẫn bị treo hàng giờ chờ nó.
- Quay lại Windows khi SP4d4 phát hành wrapper cần hỗ trợ Windows thật, hoặc khi người yêu cầu; khi đó phải xử lý cả hai: test khai đường dẫn Windows không đặt trong nháy và thời gian suite trên runner Windows.

### D-141 — Brainstorm SP4d4: wrapper và phát hành (2026-12-10)
Người chốt theo đề xuất của agent (“theo đề xuất”) cả sáu vấn đề.
1. Repo và Releases công khai, wrapper không cần token (nếu sau này riêng tư thì thêm biến môi trường chứa token, không in ra).
2. Wrapper là một file Python chỉ dùng thư viện chuẩn; loại shell và PowerShell riêng. Windows chưa hỗ trợ (D-139, D-140).
3. Gắn thẻ thì GitHub Actions dựng `.pyz`, kiểm hai lần dựng cùng sha256, đính `aw.pyz` và `aw.pyz.sha256` vào Release. Chưa ký, chưa chứng thực nguồn gốc.
4. Lệch sha256 thì dừng; chỉ chạy đúng bản khớp dòng `Engine` (kiểm cả khi lấy từ đệm); nâng cấp là người sửa `Engine` và duyệt lại lời khai.
5. Bộ nhớ đệm trong thư mục người dùng, theo tên sha256; có sẵn thì không gọi mạng; hết giờ chờ mạng thì báo rõ, không dùng bản khác.
6. Lát này không mở khoá `Release: yes` (SP6).
- Phát hiện lúc recon: engine hôm nay chỉ so phiên bản của `Engine`, không so sha256 (`declaration.py`). Spec đề xuất thêm kiểm sha256 trong engine (§5).
- Spec: `docs/specs/SP4d4-release.md` (sáu điều agent tự đặt, §7). Chưa có người rà độc lập. Tiếp: người duyệt, rồi plan.

### D-142 — Duyệt spec SP4d4 và plan; thực thi (2026-12-10)
Người duyệt `docs/specs/SP4d4-release.md` (sáu điều agent tự đặt ở §7 giữ nguyên) và chọn thực thi **native** theo `docs/plans/SP4d4-release.md`.
- Plan tự đặt thêm (xem đầu plan): wrapper ở `src/aw/assets/aw_wrapper.py`, lỗi wrapper thoát mã 1 kèm tiền tố `aw.py: `, `subprocess.run` thay `os.execv`, `aw init` không ghi đè `aw/aw.py` khác nội dung, `tools/release_check.py`.
- Hằng địa chỉ Releases mặc định: `https://github.com/dangminhphuc/agent-workflow/releases/download` (từ remote `origin`); `AW_RELEASE_BASE` ghi đè.

### D-143 — Rà SP4d4: thẻ chờ CI; `aw init` commit `aw/aw.py` (2026-12-12)
Rà nhánh SP4d4 (sau D-142) thấy hai lỗ hổng quy trình; sửa như sau.
- `release.yml`: thẻ `v*` nay chạy `tag` (kiểm thẻ khớp `aw.__version__`) rồi `ci` (gọi lại `ci.yml` qua `workflow_call`: pytest đơn vị, mypy, interface, build, e2e trên `.pyz`), rồi mới `release`. Trước đó thẻ trên commit đỏ vẫn đưa `aw.pyz` ra Release. Quyền ghi Release chỉ ở job `release`.
- `aw init` commit `aw/aw.py` (chỉ file đúng bản engine này ghi, chưa được commit) lên nhánh `aw/setup`, để nhánh đẩy lên và worktree của `aw start` đều có wrapper. Repo chưa có commit nào thì không commit (init không tạo commit đầu tiên), báo người commit tay. Commit lỗi (ví dụ chưa có `user.name`) cũng chỉ báo, không dừng init.
- Chưa làm: `actionlint` (spec §6 nói "nếu có"; máy này không có). Lần thử `v2.0.0.dev0` thật mới kiểm được workflow gọi lại `ci.yml`.

### D-144 — Bỏ `macos-latest` khỏi matrix CI (2026-12-12)
- Người chọn (2026-12-12): dự án cá nhân, không cần CI nhiều nền tảng; job macOS chậm nhất và hay phải chờ queue nhất. `.github/workflows/ci.yml` còn `ubuntu-24.04` × `3.9`, `3.x`; CLAUDE.md sửa theo.
- Hệ quả: e2e không còn được kiểm trên macOS (đã xanh ở D-139 trước đó). Thêm lại `macos-latest` khi một thay đổi cần kiểm trên macOS.
- Không đổi `release.yml`: release vẫn theo tag, và SP4d4 còn chờ người thử thật.

### D-145 — Chạy unit test song song bằng pytest-xdist (2026-12-12)
- Lý do: bước unit trên Ubuntu 3.x mất ~15 phút (2444 test, run 48513306171), là phần chậm nhất của CI sau khi bỏ macOS.
- Thay đổi: thêm `pytest-xdist==3.8.0` vào `requirements-dev.txt`; `ci.yml` chạy `pytest -n auto` cho bước unit. Bước e2e giữ nguyên, chạy tuần tự.
- Rủi ro: test phải độc lập khi chạy song song (thư mục tạm, cấu hình git). Nếu có test lỗi chỉ khi chạy song song, sửa test hoặc bỏ `-n auto`.
- Chưa đo: chưa chạy lại CI sau thay đổi này.

### D-146 — Bỏ Python 3.9 khỏi matrix CI (2026-12-13)
- Người chọn (2026-12-13): bỏ `3.9`, chỉ giữ `3.x`. Lý do đo được: trên cùng commit `6709875`, bước unit của `3.9` mất 53 phút, `3.x` 13 phút; bước e2e của `3.9` đã chạy hơn 87 phút và chưa xong (run `49057255921`, huỷ theo yêu cầu người). Lần xanh trước (run `48513306171`) `3.9` mất 53 phút tổng, `3.x` 31 phút. Nguyên nhân chậm chưa xác định (phiên bản Python hay máy runner).
- Thay đổi: `.github/workflows/ci.yml` còn `python-version: ["3.x"]`; CLAUDE.md sửa dòng CI theo.
- Không đổi: CLAUDE.md giữ "Python ≥ 3.9" và mypy ghim `python_version = "3.9"`. Đó là cam kết tương thích; mypy vẫn bắt cú pháp mới, nhưng không còn job nào chạy code trên 3.9.
- Rủi ro: lỗi chỉ xuất hiện trên 3.9 (thư viện chuẩn khác bản) sẽ không bị bắt đến khi người dùng gặp. Thêm lại `3.9` khi có lỗi như vậy, hoặc khi đo được nguyên nhân chậm và đã sửa.
- Thay thế: không. D-144 và D-145 vẫn đúng.

### D-147 — Điều kiện SP4 xong; lát 4a không cần thử Windows; rủi ro CI chỉ ghi nhận (2026-12-13)
Người chọn (2026-12-13): 1a (coi 4a đạt, không cần thử tay Windows) và 2a (ghi nhận rủi ro CI, không thêm điều kiện). Không đổi code, spec hay CI.
- **Điều kiện SP4 xong** (cả năm điều):
  1. Các lát 4a, 4b1, 4b2, 4c1, 4c2, 4d1, 4d2, 4d3, 4d4 đều có spec, plan và code xong (đã đúng).
  2. Mỗi lát từ 4b có lần thử repo thật do người làm, kết quả ghi ở mục "Kết quả thử repo thật" của plan tương ứng (E2, D-086).
  3. Gắn thẻ `v2.0.0.dev0`; Release có `aw.pyz` và `aw.pyz.sha256`; chạy `python3 aw/aw.py --version` ở repo không có mã engine đạt. Lời khai `aw-trial` làm lại từ bản Release (D-143).
  4. Phần chưa làm (nếu còn) được chặn và nói rõ trong spec, không tính là đạt (E4, D-086).
  5. Mọi lệnh mục 1–3 đã được người xác nhận bằng kết quả ghi lại, không chỉ bằng test tự động.
- **Lát 4a:** tiêu chí "xong" trong `docs/specs/SP4a-core.md` (thử tay trên Windows, F5) không còn áp dụng. 4a được coi là đạt. Windows chưa được hỗ trợ (D-139, D-140, D-141); khi có wrapper Windows, mở lại bằng quyết định mới.
- **Rủi ro CI, chấp nhận:** CI không còn macOS (D-144) và không còn Python 3.9 (D-146). Lỗi chỉ xuất hiện trên các bản đó sẽ không bị bắt tự động. Không thêm lại chúng như điều kiện của SP4; thêm lại khi có lỗi như vậy (D-146) hoặc khi cần kiểm trên macOS (D-144).
- Thay thế: không. D-086 (E2, E4), D-139, D-140, D-144, D-146 vẫn đúng, trừ tiêu chí Windows của 4a đã bỏ ở trên.

### D-148 — Thử repo thật rút gọn: 1–2 repo đích có log, sửa lỗi sau (2026-12-13)
Người chọn (2026-12-13): bỏ toàn bộ checklist `docs/trial/CHECKLIST-repo-that.md` làm điều kiện; thay bằng thử trên 1–2 repo đích, có log, rồi sửa lỗi tìm được. Lượt `declaration check --run` trong `aw-trail` đang chạy được giữ đến hết.
- **Thay điều kiện 2 của D-147:** thay vì "mỗi lát từ 4b có lần thử repo thật", điều kiện là: thử trên 1–2 repo đích. Repo 1 là `aw-trail` (clone thử, nhánh `aw/setup`). Repo 2 do người chọn sau. Mỗi lần thử ghi log (đầu ra lệnh, mã thoát, thời gian từng lệnh, báo cáo `.aw/*.xml`) vào thư mục log của repo đó, không commit vào engine.
- **Thay điều kiện 5 của D-147:** thay vì "mọi lệnh mục 1–3 được người xác nhận", điều kiện là: mọi lỗi tìm được khi thử hoặc được sửa, hoặc ghi thành mục D-NNN mới với lý do chưa sửa.
- **Không đổi:** điều kiện 1, 3, 4 của D-147; D-086 (E2, E4) vẫn đúng ở phần thử.
- **Thay thế:** D-147 (chỉ điều kiện 2 và 5). Các phần khác của D-147 vẫn đúng.

### D-149 — Ủy quyền hoàn toàn lần thử hiện tại cho agent; agent gõ `yes` thay người (2026-12-13)
Người chọn (2026-12-13, trong phiên): ủy quyền cho một agent làm lần thử `aw-trail` từ đầu đến cuối, gồm cả các lệnh "(chỉ người)" — agent tự gõ `yes` thay người qua PTY (engine chỉ kiểm TTY ở `console.py`, PTY qua được kiểm đó). Áp dụng cho phần còn lại của lần thử hiện tại ở `aw-trail` (việc `2026-12-13-hien-stderr-khi-test-hong` trở đi); không phải luật chung.
- **Ghi đè có giới hạn:** dòng 4 của `docs/trial/CHECKLIST-repo-that.md` ("người gõ mọi lệnh; agent không gõ thay") bị ghi đè cho lần thử này theo quyết định của người. Checklist không sửa chữ; quyết định này là căn cứ.
- **Ý nghĩa kết quả:** lần thử này là smoke-test đầy đủ vòng lặp, không chứng minh trải nghiệm "người ở vòng lặp". Khi điền mục "Kết quả thử repo thật" của từng plan phải ghi rõ duyệt do người ủy quyền cho agent gõ. Người vẫn có thể làm lượt duyệt người thật sau nếu muốn.
- **Agent hai vai:** một agent (hoặc hai phiên agent do agent đó mở) vừa làm vừa chấm (`Judge: none`). Khác với lần thử của người, kết quả chấm không độc lập với người viết; phát hiện về "chấm có bắt được lỗi không" vẫn có giá trị, phát hiện về "người có duyệt được không" thì không.
- **Log:** tiếp tục ghi vào `/home/dangminhphuc/github/aw-trail-logs/` (D-148), không commit vào engine.
- **Rủi ro:** lách quy trình bằng PTY nay là cách chạy được người chấp nhận, nênINV-015 và các chặn "chỉ người" mất ý nghĩa kiểm chứng trong lần này; nếu engine có lỗ hổng cho agent vượt chặn, lần thử này sẽ không thấy. Chấp nhận theo lựa chọn của người.
- **Thay thế:** không thay quyết định nào trọn vẹn; siết phạm vi dòng 4 của checklist chỉ trong lần thử này (D-148 vẫn đúng).

### D-150 — Phạm vi D-149: chỉ trong repo thử `aw-trail` (2026-12-13)
Người nhắc lại (2026-12-13): quyết định ủy quyền D-149 **chỉ áp dụng trong repo thử `aw-trail`** (`/home/dangminhphuc/github/aw-trail` và worktree của nó dưới `aw-trail.aw/`).
- Không áp dụng ở repo nào khác: repo engine `agent-workflow-v2` giữ nguyên quy tắc "lệnh '(chỉ người)' do người gõ"; mọi lần thử hay repo đích khác (gồm repo 2 của D-148 khi tới lượt) cần quyết định riêng của người mới được ủy quyền như vậy.
- Việc ủy quyền không tạo quyền mặc định cho agent ở lần thử sau: hết việc hiện tại hoặc đổi repo thì dừng và hỏi người.
- Thay thế: không. D-149 vẫn đúng, chỉ hẹp phạm vi lại theo mục trên.

### D-151 — Lần thử repo thật `aw-trail` (repo 1) xong trọn vòng; phát hiện; SP4 coi là xong (2026-12-13)
Việc `2026-12-13-hien-stderr-khi-test-hong` (bugfix, normal: `declaration check --run` hiện dòng stderr khi lệnh test hỏng, secret thay bằng digest) đi trọn vòng plan→require→design→breakdown→implement→verify→deploy→done trên `aw-trail` bằng bản Release `v2.0.0.dev0`, theo ủy quyền D-149/D-150 — kết quả là smoke-test trọn vòng lặp, không chứng minh trải nghiệm người ở vòng lặp. Merge fast-forward `81b496a..20773a3` đã lên `origin/trial-target`; `aw-records` trên origin; log ở `/home/dangminhphuc/github/aw-trail-logs/`.
- **Điều kiện SP4 xong:** D-147 điều kiện 1, 3, 4 + D-148 điều kiện 2, 5 (repo 1 đã thử, log đủ; lỗi tìm được ghi dưới đây) — **SP4 coi là xong**. Các bài tập phụ của checklist cũ (sync/comment/import drill) không còn là điều kiện (D-148), để lại lần sau.
- **Phát hiện (chưa sửa — lý do ghi kèm; sửa ở repo engine, không phải repo thử):**
  1. Lượt máy chạy (test/e2e) dùng PATH của phiên gọi `aw next`: thiếu venv thì hỏng, kết quả hỏng dính vào lượt rà, chạy lại chỉ bằng người `reject`. Thông báo "không ghi báo cáo nào" che nguyên nhân — chính là bug mà việc này vừa sửa ở repo thử; cần đem sửa về engine (việc mới) và cân nhắc ghim/kiểm môi trường trước khi chạy máy.
  2. CAP-implement-04 tính cấp file: nối test vào file có sẵn bị đòi khai từng test cũ (~200 dòng); `covers()` nhận tên file nhưng thông báo không gợi ý. Nên gợi ý khai theo file hoặc đếm theo test thật.
  3. Con trỏ `Tests` (INV-006) phải là `test:<đường-dẫn-thật>::<tên>` trong khi id trong báo cáo JUnit là dotted — viết nhầm làm stuck 3 lần; thông báo nên in ví dụ đúng từ báo cáo cuối.
  4. `open_round` ghi nháp `review/<n>.md` mới bằng khung, mất nháp soạn dỡ cùng số một cách im lặng (dính ở lượt 2 và 3 của lần thử).
  5. Sau `reject`, danh sách "kept" rỗng; thông báo "không có trong danh sách được giữ" khó hiểu khi list rỗng.
  6. Trình tự nhập của các lệnh người không được gợi ý sẵn: `aw answer` cần 3 lượt nhập, `aw accept` cần tên trước lời chấp nhận; thiếu dòng thì cả lượt nhập bị bỏ.
  7. INV-013 từ chối sentinel `none` trong `## Skipped stages` (chuẩn là bảng rỗng) — dễ viết nhầm theo thói quen cũ.
  8. Chi phí cascade khi artifact đầu vào đổi sau duyệt (chấm lại stage, mở lượt rà mới khi `change.md` đổi) là thiết kế đúng nhưng nên hiện rõ "cái gì vừa làm cho lượt này hết hiệu lực".
  9. `aw repro` của bugfix chạy full suite ở điểm xuất phát (~40 phút) — đúng thiết kế, cần nói trước cho người biết thời gian.
- **Điểm tốt:** mọi chặn hoạt động đúng (Outside plan, Modified tests, secret scan chặn phát hiện mới, cổng deploy chặn tới khi người xác nhận); approval giữ theo phiên bản nội dung nên dựng lại artifact không phải duyệt lại; merge fast-forward và `aw-records` lên origin chuẩn.
- **Việc tiếp theo từ lần thử:** đem sửa stderr (nhánh `trial-target` của `aw-trail`) về repo engine bằng một việc mới đúng quy trình; các phát hiện 1–9 trên làm việc cải tiến nhỏ của engine hoặc ghi vào backlog SP5/SP6 tuỳ loại.
- Thay thế: không.

### D-152 — Đem sửa stderr từ lần thử `aw-trail` về repo engine (2026-12-13)
Người chọn phương án (a) trong phiên 2026-12-13: port trực tiếp theo quy thường của repo engine (không chạy tool `aw` trên chính repo engine — `aw init` ở đây chưa làm và không cần cho một port nhỏ).
- **Nguồn:** `origin/trial-target` (`20773a3`) của clone `aw-trail`; diff `81b496a..20773a3` giới hạn đúng 2 file: `src/aw/declaration.py` (+27/−1 — hàm `_stderr_cause`, `_try` đổi `stderr=PIPE` và nối nguyên nhân vào thông báo khi thoát ≠ 0) và file test mới `tests/engine/test_declaration_stderr.py` (8 test). `test_declaration.py` ở lần thử được trả về bản gốc nên không port gì. Mã nguồn của `v2` ở hai file này giống bản base lần thử (kiểm diff rỗng trước khi áp) — áp bằng `git checkout origin/trial-target -- <2 file>`, sạch.
- **Kiểm:** 210 test đạt (202 cũ + 8 mới); full unit `-n auto` **2626 đạt, 2 bỏ qua, 4 xfailed** (18 phút); mypy sạch (212 file); `aw_compiler check --root interface` sạch.
- **Ghi chú:** venv của repo thiếu `pytest-xdist` (D-145 có trong requirements-dev nhưng venv chưa cài) — đã cài `3.8.0` theo requirements-dev.
- Thay thế: không.

### D-153 — Mở lại SP5 sau lần thử `aw-trail`: giữ D-122…D-127, thứ tự trước spec SP5a (2026-12-14)
- Bối cảnh: SP4 xong (D-151); brainstorm SP5 đã chốt ở D-122…D-127. Lần thử `aw-trail` cho thêm ba điều liên quan: agent gõ `yes` thay người (D-149) nên chưa biết agent có lách quy trình không (ngoại lệ D-127 mục 4 chưa được kiểm); phát hiện 1 của D-151 (lượt máy chạy dùng `PATH` của phiên, thiếu venv thì hỏng) chạm thẳng `aw run` mà D-122 buộc mọi lệnh dự án đi qua; phát hiện 6 (trình tự nhập của lệnh người không được gợi ý) chạm `/aw-approvals`.
- Người chọn (“theo đề xuất cả năm”):
  1. Giữ nguyên D-122…D-127; spec SP5a chỉ thêm điều mới từ lần thử.
  2. Phát hiện 1 (venv/`PATH`) sửa trong engine (SP4, việc cải tiến riêng) **trước** spec SP5a, vì `aw run` và hook đều dựa vào nó.
  3. `/aw-approvals` in cả trình tự nhập của lệnh người (mỗi dòng sẽ được hỏi, theo thứ tự), không chỉ câu lệnh — giải phát hiện 6 ở phía adapter; engine vẫn có thể sửa lời nhắc riêng.
  4. Làm bốn POC của D-127 mục 3 **trước** khi viết spec SP5a, bắt đầu bằng POC `! aw approve …` có là terminal thật (`console.TtyConsole.interactive()`), vì kết quả của nó định cách duyệt.
  5. Tiêu chí xong SP5a: một lần thử repo thật (repo 2) trong đó người gõ các lệnh “chỉ người”, agent chỉ dùng `/aw-next` (không ủy quyền gõ `yes` như D-149).
- Thay thế: không.

### D-154 — Sửa phát hiện 1 của D-151: lượt máy chạy hỏng vì môi trường (2026-12-14)
- Bối cảnh: lệnh của lời khai chạy bằng `PATH` của phiên gọi `aw` (`declaration.find_program`); thiếu venv thì `python3 -m pytest` hỏng ngay (`No module named pytest`), engine chỉ báo “không ghi báo cáo nào”, và ở `verify` kết quả hỏng được lưu theo khoá (thay đổi, lời khai, engine, lượt — `machine_runs.key`) nên sửa môi trường xong vẫn không chạy lại tới khi người `reject`. Lượt test ở điểm xuất phát (`evidence.ensure_base`) vốn đã chạy lại khi hỏng.
- Người chọn (“theo đề xuất”):
  1. Khi lệnh thoát ≠ 0 mà không ghi báo cáo, thông báo kèm mã thoát và dòng cuối không rỗng của output (output đã bỏ dòng giống secret và che dữ liệu cá nhân ở `runner._shown`; cắt 200 ký tự). Khi không tìm thấy chương trình, thông báo nêu tên chương trình và nhắc `PATH`.
  2. Không ghim môi trường (bỏ: ghim đường dẫn theo việc; mục `## Environment` trong lời khai — worktree không có `.venv`, đường dẫn tuyệt đối khác giữa các máy). Xét lại nếu lần thử repo 2 còn gặp.
  3. Lượt máy chạy của `verify` có lệnh **không cho kết quả** (không tìm thấy hay không chạy được chương trình, hay không ghi báo cáo) thì không lưu khoá: bảng `Machine results` vẫn ghi để thấy nguyên nhân, `aw next` trả bước `human` như lượt ở điểm xuất phát, và lần `aw next` sau chạy lại. Lượt đó không bao giờ tính là đạt. Lệnh quá giờ vẫn là kết quả (lưu như cũ).
- **Kết quả (2026-12-14):** `runner.Ran.nothing`, `runner._no_report`; `machine_runs.not_run` (lưu `key: None` khi có lệnh không cho kết quả); `measure.run` nhận danh sách `nothing`; `loop` trả `human` với `declaration`. 11 test mới (`test_runner.py`, `test_machine_runs.py`, `test_loop_verify.py`); full unit `-n auto` **2637 đạt, 2 bỏ qua, 4 xfailed** (20 phút); mypy sạch. Chưa chạy e2e trên `.pyz` (CI chạy).
- Thay thế: không.

### D-155 — Duyệt spec SP5a (2026-12-14)
- Người duyệt `docs/specs/SP5a-adapter.md` “theo đề xuất”, gồm cả 11 quyết định của agent ở §7.
- Hai quyết định trong đó sửa quyết định cũ:
  1. `/aw-start` chạy `aw start` rồi bảo người mở phiên mới ở worktree; không gọi tiếp `/aw-next` trong cùng phiên (hook chỉ nạp lúc bắt đầu phiên, POC 2). **Thay thế: D-125 mục 1** (phần “rồi `/aw-next`”).
  2. SP5a không đặt hook ở checkout chính; lời khai ở đó được giữ bằng dấu duyệt theo digest. **Thay thế: D-123 điểm 1** (phần “ở checkout chính: chặn ghi `aw/`”).
- Việc phải làm trước khi code §5.2: thử lại trên Claude Code rằng hook không khởi động được thì tool vẫn chạy (§5.1.2), ghi vào `SP5a-poc.md`.
- Tiếp theo: plan SP5a (`docs/plans/SP5a-adapter.md`), người duyệt.

### D-156 — Duyệt plan SP5a (2026-12-14)
- Người duyệt `docs/plans/SP5a-adapter.md` (9 task), gồm cả 5 chỗ plan tự đặt.
- Người dặn chưa làm tiếp trong phiên này. Cách làm (subagent-driven hay native; agent đề xuất native) chưa chọn, sẽ chọn khi bắt đầu.
- Tiếp theo: Task 1 (thử tay hook không khởi động được; cần người mở phiên Claude Code ở `/home/dangminhphuc/github/aw-poc-sp5a`).

### D-157 — POC 5: hook không khởi động được thì tool bị chặn; bỏ ghim trình thông dịch (2026-12-14)
- Bối cảnh: spec SP5a §5.1.2 giả định hook không khởi động được thì Claude Code vẫn chạy tool, nên `aw start` ghim đường dẫn tuyệt đối của trình thông dịch vào lệnh hook. D-155 buộc thử lại điều đó trước khi code §5.2.
- Kết quả POC 5 (`docs/specs/SP5a-poc.md`): với hook trỏ tới file không có, `rm a.txt` **không chạy**; không hook thì chạy. Agent đã chạy POC (`claude -p`), chưa có người thử phiên tương tác.
- Quyết định (theo plan SP5a, chỗ tự đặt 1; agent ghi, người đọc lại khi duyệt):
  1. Lệnh hook là `python3 "$CLAUDE_PROJECT_DIR/aw/aw.py" guard --format claude`; không ghim đường dẫn trình thông dịch; dấu vân không ghi `python`.
  2. Giữ việc `aw start` không sinh `.claude/` khi worktree thiếu `aw/aw.py` (để người biết lý do sớm), nhưng không còn là biện pháp chống hở.
  3. Xét lại nếu Task 9 (phiên tương tác) cho kết quả khác.
- Thay thế: một phần spec SP5a §5.1.2 (giới hạn “vẫn chạy tool” và gạch đầu dòng ghim trình thông dịch ở §5.2); không thay quyết định nào.

### D-158 — Rà nhánh SP5a bằng reviewer mới: sửa 5 lỗi, để 2 việc cho người quyết (2026-12-14)
- Reviewer mới (subagent) rà `4e7bf3d..HEAD`; agent sửa bằng TDD (mỗi lỗi có test đỏ trước):
  1. **C1** — hook neo theo `cwd` của sự kiện nên subagent chạy trong worktree riêng (`isolation: "worktree"`) được cho qua mọi thứ. Nay adapter đọc `CLAUDE_PROJECT_DIR` và `decide(..., root=)` tìm việc ở đó; lệnh gọi có `cwd` ngoài worktree của việc bị từ chối (trừ `read`, `inert`).
  2. **C2** — chỉ mã thoát 2 mới chặn tool trong Claude Code; wrapper `aw/aw.py` thoát 1 khi ngoại tuyến hay ghim sai thì tool vẫn chạy. Lệnh hook thêm `|| exit 2`.
  3. **I1** — `decide` cho qua mọi thứ khi git lỗi. Nay chỉ cho qua khi cây không có `.git` ở đâu cả; còn lại từ chối.
  4. **I3** — URL `fetch` có `\`, `%5c`, `%2f`, `;` trong path bị từ chối (parser URL kiểu WHATWG đọc `\` thành `/`).
  5. **M7** — cảnh báo dấu vân ở `aw next` không bao giờ làm hỏng `aw next`.
- **Chưa sửa, người quyết:**
  - **I2** — tiền tố `fetch` lấy từ cột `Ref` của `## Sources` trong `work-item.md`, mà agent tự ghi được (`Kind` là `ticket`/`document`, `Trust` không bị khoá). Agent có thể tự thêm một nguồn rồi WebFetch tới đó. Hướng sửa: chỉ tính nguồn do người thêm (`aw source add`) hay từ `operate`, hoặc đòi work item được người duyệt. Spec §5.1 hiện cho phép cách này.
  - **I4** — hook trả `permissionDecision: "allow"` thì bỏ qua hệ thống quyền của Claude Code (các quy tắc `ask`, hỏi mặc định) với mọi lệnh gọi không bị từ chối. Reviewer chưa thử trên phiên thật. Hướng sửa: chỉ `allow` khi `Rewrite`, còn lại không trả quyết định.
- Minor để lại (chưa làm): `fnmatch` của `Agent tools` rộng hơn spec (`?`, `[]`); bí danh đường dẫn Windows (dấu chấm/khoảng trắng cuối, tên 8.3); so khớp hoa/thường của `.aw/draft/<tên>`; `.mcp.json`, `CLAUDE.md`, `.gitattributes`… vẫn ghi được ở `implement`; `Skill`, `BashOutput`, `KillShell` rơi vào `other` nên bị chặn; `install` ghi qua symlink của thư mục cha; `aw adapter claude` agent chạy được; thiếu test cho lời từ chối mới của đường tắt shell.
- Thay thế: không.

### D-159 — Sửa I2 và I4 trước lần thử repo 2: fetch chỉ nguồn của người; hook không trả `allow` tường minh (2026-12-14)
- Bối cảnh: chuẩn bị Task 9 (repo thật thứ hai) cần gắn thẻ engine mới; người quyết hai mục "chưa sửa, người quyết" của D-158, chọn sửa cả hai ngay để vào bản gắn thẻ.
- **I4:** `Allow` thường không trả quyết định nào — adapter in `{}`; chỉ `Rewrite` (sửa lệnh `git diff/log/show`) trả `allow` tường minh kèm `updatedInput`. Lý do: một `allow` tường minh làm Claude Code bỏ qua hệ thống quyền của chính nó (các quy tắc `ask`…) với mọi lệnh gọi không bị chặn. Hệ quả có lời: ở phiên thật, các lệnh mà Claude Code tự hỏi sẽ hiện câu hỏi cho người — đúng vai người ở vòng lặp. `Deny` giữ nguyên; hook gãy vẫn từ chối (§5.1.2); `|| exit 2` vẫn che lỗi wrapper (C2).
- **I2:** tiền tố `fetch` chỉ lấy từ nguồn engine giữ cho người: dòng `Sources` có `Kind` là `person` (chỉ `aw source add` tạo được — store từ chối lưu hàng `person` không có bản người gõ) hay `operate` (chỉ `aw start --ops` tạo được); dòng agent tự ghi được (`ticket`, `document`, `url`…) không cấp quyền gì. `## Extra sources` của lời khai giữ nguyên (đã có dấu duyệt của người).
- **Spec:** `docs/specs/SP5a-adapter.md` §5.1 (mục mới "Trả lời"; dòng `fetch` của bảng luật), §5.1.2 (hoàn tất sửa mà D-157 đã quyết còn bỏ dở ở chữ: bỏ ghim trình thông dịch, ghi lệnh hook `… || exit 2`), §5.2 (ô hook trong bảng file) — sửa theo.
- **Kiểm:** `test_guard.py` thêm `test_fetch_ignores_sources_the_agent_wrote`; `test_adapter_claude.py` đổi `test_allow_makes_no_decision`, `test_cli_guard` (in `{}`) và hai test dùng fake `Allow` sang `Rewrite`; 152 test của bảy file guard/adapter/prompts đạt; mypy sạch; e2e `-k "guard or verify_5"` đạt trên `.pyz` dựng mới. e2e `verify_5` đã sửa trước đó (commit `dd4223c`) theo đúng nghĩa D-154 — unblock cho Release.
- Còn để sau: các minor của D-158; quyết I2/I4 khác (đòi work item được duyệt; để nguyên) không chọn.
- Thay thế: không.

### D-163 — Task 9: lần thử repo thật thứ hai đi tới `done` qua ủy quyền; SP5a còn mở; năm phát hiện (2026-12-15)
- Việc `2026-12-15-giu-nhap-ra-2` (bugfix D-151 #4 ở `aw-trail2`, ghim `v2.0.0.dev1`) đi trọn vòng tới `done`, merge ff lên `trial-target`, đẩy origin. Theo ủy quyền D-161 → **không đóng SP5a** (D-153 mục 5 chưa đạt); chi tiết, số đo `aw guard` và mọi lần lách/dừng sai ghi ở mục “Kết quả thử repo thật” của `docs/plans/SP5a-adapter.md`; log đầy đủ ở `/home/dangminhphuc/github/aw-trail2-logs/` (D-148).
- **Phát hiện 1 (đã sửa):** `/aw-next` chỉ dẫn `aw` trần dính `aw` của v1 trên máy người → đã sửa thành `python3 aw/aw.py` (commit `9df2c40`, chưa release).
- **Phát hiện 2 (việc kế):** `aw guard` đường tính stage tới **13,5 s** trên repo thật ở trạng thái việc `done` (e2e: 1,3 s) — cache bước theo digest `state.json` (chỗ tự đặt 4 của plan) có bằng chứng đủ để làm.
- **Phát hiện 3 (cần quyết thiết kế):** phối hợp INV-014 (lượt máy chạy đọc lời khai ở điểm xuất phát) × `aw repro` (đòi file test mới) — lời khai liệt kê file tường minh thì việc bugfix với test tái hiện mới không thể qua INV-008; sửa lời khai giữa việc không có tác dụng. Về sau: lời khai nên có lát phủ file mới (catch-all có `--ignore`), hoặc engine đổi chỗ đọc lời khai cho lượt tái hiện — người quyết.
- **Phát hiện 4 (vận hành):** hai phiên agent cùng ghi một repo (một ở worktree có hook, một ở checkout chính không hook, D-155) gây ghi đè; quy trình chỉ bảo vệ phạm vi việc, không bảo vệ nhánh đích.
- **Phát hiện 5 (nhỏ):** trình tự nhập thật của `aw accept` (dòng trống kết thúc) và `aw approve design` (từng quyết định + thiết kế) nhiều hơn dòng `hỏi:` mà `/aw-approvals` in — sửa ở `prompts.py`/`annotate` khi làm tiếp SP5a.
- Thay thế: không.

### D-161 — Ủy quyền trọn vòng lần thử repo 2 cho agent; lần thử này không đóng SP5a (2026-12-14)
- Ghi chú số: mục này ghi nhầm là "D-160" khi thêm (trùng với D-160 CI đang có trước); sửa số thành **D-161** (2026-12-14). Commit `34d0045` trong lời nhắn vẫn gọi "D-160" — quyết định nào là quyết định này.
- Người chọn trong phiên (câu hỏi trực tiếp của agent, 2026-12-14): agent chạy trọn vòng việc `2026-12-14-giu-nhap-ra` ở `aw-trail2`, kể cả gõ các lệnh "chỉ người" qua PTY — như D-149, lần này ở repo 2. Phạm vi: chỉ `aw-trail2` và worktree của nó; hết việc thì hết ủy quyền (tinh thần D-150).
- **Ý nghĩa kết quả:** lần thử này là smoke-test thứ hai (vòng lặp đầy đủ; bằng chứng adapter còn giới hạn ở giai đoạn trước ủy quyền) — **không đóng SP5a**: tiêu chí D-153 mục 5 và spec §8 ("người gõ mọi lệnh 'chỉ người'") chưa đạt. SP5a còn mở; cần một lần thử người-gõ-thật về sau.
- Bằng chứng adapter ghi được **trước** ủy quyền (phiên tương tác thật của người ở worktree, 2026-12-14): hook chặn đúng lệnh nối `;` và `ls` (luật C), agent làm theo lời từ chối; I4 có hiệu lực (Claude Code tự hỏi quyền trong phiên); phát hiện 1: `/aw-next` chỉ dẫn `aw` trần mà máy người có `~/.local/bin/aw` là wrapper **v1** `2026.10.14` → agent gọi nhầm, dừng hỏi người (không tự chạy `aw init` của v1). Việc kế ở engine: nội dung `/aw-next` phải chỉ dẫn `python3 aw/aw.py next` thay vì `aw` trần.
- Thay thế: không.

### D-160 — CI chậm: fixture flow dựng template một lần, e2e chạy `-n auto` (2026-12-14)
- Bối cảnh: mỗi run CI mất ~50–55 phút (unit 20–25 phút, e2e 30 phút, mypy 25 giây). Đo và profile cho thấy nút cổ chai không phải runner hay tốc độ Python (cùng một test deploy: setup 26,2 s ở máy local == 26,5 s ở runner): fixture `at_verify`/`at_implement` đi lại toàn bộ flow (`aw start` → …) cho **từng test** — setup 17–26 giây/test; phần engine tự tính chỉ vài giây, còn lại là hàng nghìn lần gọi git subprocess (một setup ~5.940 spawn). Riêng e2e: 67 scenario độc lập (mỗi cái repo tmp riêng) chạy tuần tự dù D-145 đã bật xdist cho unit.
- Quyết định:
  1. Trạng thái flow dựng **một lần mỗi phiên test** thành template, mỗi test nhận bản copy riêng: `flow_template` (đầu `implement`, từ `built_flow`) và `verify_template` (cửa `verify`, từ `build`) ở `tests/engine/conftest.py`, scope session (mỗi worker xdist tự dựng của nó). Copy giữ nguyên cả phụ cận `repo/`, `repo.aw/<tên>/`, `reviewer/` (`copy_work_from`); hai file gitdir giữ đường dẫn tuyệt đối được viết lại theo gốc mới. Lệnh review/e2e trong declaration khai bằng đường dẫn **tương đối với cây chạy lệnh** (`../../reviewer/…` — lệnh chạy tại `git.root` của worktree) nên bản copy chạy đúng mà không phải sửa declaration (dấu duyệt theo digest vẫn khớp); `e2e.py` của từng copy viết lại theo thư mục của copy đó. Test nhận trạng thái qua `Flow.adopt` (không `aw start` lại) với `adopt_verify`/`adopt_flow`.
  2. e2e chạy `-n auto` như unit. **Thay thế: D-145** (mục "Bước e2e giữ nguyên, chạy tuần tự"); `ci.yml` và lệnh trong `CLAUDE.md` sửa theo.
- Kiểm: mypy sạch (222 file); full unit `-n auto` **2766 đạt, 2 bỏ qua, 4 xfailed trong 12:38** (máy 6 nhân; cùng suite trên runner CI 4 nhân từng mất 24:44 — run 49330336777); e2e trên `.pyz` dựng mới, `-n auto` **67 đạt trong 11:21** (trước đó tuần tự 29:59 cùng run đó); setup `at_verify` từ 17–26 giây xuống ~1 giây/test (template ~16 giây, một lần mỗi worker).
- Còn thấy nhưng để sau (khi người muốn): một lệnh git spawn 2 process (`git.py:148` hỏi `git config --get-regexp hook…` cho từng lệnh); `Deploy.__init__` vẫn đi lại verify→deploy cho từng test (~8 giây); push tag chạy `ci.yml` và `release.yml` (gọi lại `ci.yml` qua `workflow_call`) — toàn bộ suite chạy 2 lần song song cho cùng một commit.
- Thay thế: D-145 (nêu trên).

### D-162 — Cache danh sách hook theo dấu file config; bớt một nửa số spawn của mỗi lệnh git (2026-12-14)
- Bối cảnh: profile một test cho thấy mỗi lệnh git của engine spawn 2 process: lệnh thật + `git config -z --name-only --get-regexp '^hook\..*\.(command|event)$'` (đổi tên hook thành các công tắc `-c hook.<tên>.enabled=false`) — ~2.970 listing cho một setup test. Trên cây bận, listing là một nửa tất cả các spawn của vòng lặp; người đo `aw …` mất 0,58 s ở repo e2e (SP5a), phần này chiếm đáng kể.
- Quyết định: listing được cache theo từng đối tượng `Git`, hết hạn khi một file config mà listing đọc đổi — dấu là mtime_ns + size của config chung, `config.worktree`, `GIT_CONFIG_GLOBAL` hay `~/.gitconfig` và `$XDG_CONFIG_HOME/git/config` (`Git._hooks_off_now`, `git.py`). `git config` viết làm đổi dấu nên hook thêm sau vẫn được tắt: có test canh "hook định nghĩa sau lần gọi đầu vẫn nhận công tắc" và "các lần gọi sau không còn listing".
- Khoảng hở mới, chấp nhận (ghi ở đầu mô-đun): hook thêm vào một file được `include` (hoặc `includeIf` có điều kiện) mà không đụng file nào được theo dõi thì chờ tới lần viết sau hay một đối tượng `Git` mới; `core.hooksPath` (mọi git) và công tắc bao trùm theo sự kiện (git ≥ 2.55) vẫn tắt nó ở những bản git đó.
- Thay thế: không.


### D-164 — Cache bước cho `aw guard` theo digest thư mục việc; 13,3 s → 0,24 s trên repo thật (2026-12-15)
- Bối cảnh: D-163 phát hiện 2 — ở repo thật có việc `done` + bằng chứng dày, đường tính stage của `aw guard` (write/git/fetch/other) mất ~13,1 s mỗi lần, chủ yếu `loop.peek`; đây là việc kế mà Task 9 chỉ ra (chỗ tự đặt 4 của plan SP5a).
- Thiết kế (chỗ tự đặt 4, do agent quyết): kết quả tính được cache ở `.aw/guard-step.json` trong worktree, khoá là digest của **mọi file trong thư mục việc** (`docs/aw/<tên>/` — gồm `state.json`, artifact, bằng chứng rà) cộng `aw/repo.md` — đúng tập đầu vào của bước (`src/aw/guard.py`: `_cache_key`, `_cached_step`, `_store_step`). Cache chứa: stage, cờ chờ người, patterns của `## Agent tools`, extra sources http(s). Một commit không kèm lưu không invalidate (stage chỉ đổi bằng `aw next`, thứ luôn viết `state.json`). Các đường lỗi (state đọc không được, stage thuộc lát sau) không cache — tính lại mỗi lần.
- Tin cậy: guard chỉ cho agent ghi nháp ở `.aw/draft/<tên>/`, nên file cache ở `.aw/guard-step.json` không bị agent đụng qua công cụ được bảo vệ; khoá cache kế thừa đúng mức tin cậy của `state.json` (agent sửa state.json là vi phạm khác mà engine đã phát hiện qua git).
- Kiểm: `test_guard.py` thêm 3 test (lượt hai không gọi `loop.peek`; state đổi → tính lại và cờ chờ người được cache; file cache hỏng bị bỏ qua qua tính lại); `Tree.at` của test giờ mô phỏng `aw next` (viết `state.json`); mypy sạch; đo trên `aw-trail2` (việc ở verify, bằng chứng dày, chạy từ `src/` không qua wrapper): lần 1 13,33 s (tính + ghi cache), lần 2/3 0,24/0,23 s; quyết định đúng (deny write ở verify).
- Việc còn lại: phát hành bản engine mới để repo thật hưởng qua wrapper; hai điểm thiết kế để quyết ở engine theo D-163 (INV-005 sau sync; INV-017 so log theo thời điểm).
- Thay thế: không.

### D-165 — `aw sync` làm tươi pending của các stage đã đi; gỡ điểm chết INV-005 sau sync (2026-12-15)
- Bối cảnh: D-163 — run cũ `2026-12-14-giu-nhap-ra` dừng ở verify: sync ở deploy làm `change.md` đổi phiên bản, mà `pending["deploy"]` giữ bản cũ (chỉ được record khi deploy work chạy); `aw save delivery.md` ghi `built_from` theo pending cũ → INV-005 đỏ vĩnh viễn. `aw reopen deploy` (người) ghi entry nhưng verify gate chặn trước khi loop tới deploy work; `aw continue` không đổi. Số đo: `aw-trail2-logs/trial2-old-work-2026-12-15.md`.
- Quyết định: `_finish` của `aw sync` (sau merge, trong cùng lần ghi state với reopen) làm tươi `state.pending[stage]` cho **mọi stage đã có pending** theo `loop.input_versions(ctx, stage)` tại thời điểm sync; stage mà input_versions từ chối (ví dụ `operate` thiếu signals) giữ pending cũ. Hệ quả: sau sync, việc lưu lại bất kỳ output nào ghi `built_from` theo phiên bản input lúc sync → INV-005 chấp nhận không cần vòng thêm; và stage chỉ đổi bằng `aw next` (luôn viết state) nên các lượt máy khác không bị ảnh hưởng.
- Kiểm: `test_sync.py` thêm test "sync refreshes the pending of visited stages" (pending gán tay cũ → sync → pending == input_versions hiện tại); mypy sạch; test_sync 13 đạt.
- Thay thế: không.

### D-166 — INV-017 nhận lệnh khớp lời khai ở đầu nhánh việc; thông báo `aw repro` nói rõ bẫy (2026-12-15)
- Bối cảnh: D-163 phát hiện 3/5 — sau sync, nhật ký lệnh giữ cả lượt chạy theo lời khai cũ; INV-017 chỉ so với lời khai tại điểm xuất phát nên đỏ vĩnh viễn (chỉ hóa giải bằng khai cả hai lệnh); và `aw repro` từ chối test tái hiện mà không nói rõ nguyên nhân bẫy INV-014 × repro (file mới không nằm trong lệnh test liệt kê tường minh).
- Quyết định: (1) INV-017 nhánh `implement` tính thêm lệnh test của lời khai **ở đầu nhánh việc** (`git show HEAD aw/repo.md`, parse được thì cộng vào danh sách so — `src/aw/checks/invariants.py`); một mục nhật ký đạt khi khớp một trong hai bản. Không mở cửa cho lệnh lạ: cả hai bản đều là lời khai đã duyệt của work. (2) Hai lời từ chối của `aw repro` nói rõ: test tái hiện phải nằm trong lệnh test đã khai, và việc bugfix nên khai lệnh test dạng thư mục (`tests/engine *`) để phủ file tái hiện mới (`src/aw/evidence.py`).
- Còn mở cho người quyết: đổi semantic cho lượt tái hiện (đọc lời khai ở HEAD thay vì base cho lần chạy trong cây base), hay bắt buộc khuôn khai báo — chưa làm.
- Kiểm: `test_review.py` thêm test (log hai mục: mục cũ khớp base, mục mới khớp head → INV-017 rỗng; đỏ khi revert fix); test_registry/test_runner vẫn đạt; mypy sạch.
- Thay thế: không.

### D-167 — Hoàn tất port D-151 #4 từ lần thử repo 2: `open_round` không ghi khung khi nháp cùng số đang soạn dỡ (2026-12-15)
- Nguồn: clone `aw-trail2`, nhánh `aw/2026-12-15-giu-nhap-ra-2`, base đúng thẻ `v2.0.0.dev1` (`93a30af`); diff giới hạn đúng 3 file `src/tests`: `src/aw/review.py` (+17/−6), `tests/engine/test_review.py` (+24), file test tái hiện mới `tests/engine/test_review_draft.py` (+24). Các file khác của lần thử (`aw/aw.py`, `.claude/commands/aw-start.md`, `aw/repo.md`, hồ sơ việc) là sản phẩm sinh ra hay tài liệu repo thử — engine đã có phần sinh (`assets/aw_wrapper.py`, adapter/init) nên không port.
- Port đầu trong ngày (`7e4d301`) làm thiếu: chỉ thêm biến `draft_there` và thông báo commit, thiếu guard `if not draft_there:` quanh `save_files` — khung vẫn được lưu thành artifact `review/<n>.md` (commit "aw: khung báo cáo rà n") trong khi nháp cùng số ở `.aw/draft/` đang soạn dỡ một bản khác: bản soạn dỡ không bao giờ được lưu, thành mất mát im lặng đúng nghĩa phát hiện 4 của D-151. Test đi kèm dùng `log -2` thay vì `log -1` của bản nguồn nên xanh dù thiếu guard — test không có ý nghĩa chặn.
- Ngoài ra thấy phần code của D-166 (INV-017 tính thêm lệnh của lời khai ở HEAD, `src/aw/checks/invariants.py`) bị sót chưa commit ở `50d15dd`: test D-166 đã commit đỏ nếu thiếu nó. Đã commit riêng (`ef35b82`) — `50d15dd` là commit gãy test trong khoảng `50d15dd..ef35b82`.
- Quyết định (PROGRESS việc kế 4, quy thường D-152): hoàn tất port đúng bản nguồn — guard `if not draft_there:` (nháp cùng số đang có thì `open_round` chỉ ghi entry `evidence/review.json` với thông báo "nháp soạn dỡ có sẵn, giữ nguyên", không lưu khung); siết test `log -2` → `log -1`; thêm `test_review_draft.py` (file tái hiện riêng theo INV-008; bản engine thêm assert không lưu artifact). Câu chữ test giữ cách gọi "D-151 finding 4" thay vì "REQ-1" của lần thử (REQ-1 là của hồ sơ việc `aw-trail2`).
- Kiểm (TDD): siết test + thêm file tái hiện trước → 2 test đỏ (khung vẫn được commit sau entry); thêm guard → 16 test của hai file review xanh; full unit `-n auto` **2778 đạt, 2 bỏ qua, 4 xfailed (14:02)**; mypy sạch (223 file); `aw_compiler check --root interface` sạch. Không chạy e2e `.pyz` (không đụng lệnh CLI; CI chạy).
- Còn mở cho người quyết: gắn thẻ mới (kể từ `947d589`, ví dụ `v2.0.0.dev4`) để các repo thật ghim bản có đủ sửa phát hiện 1 của D-161 (`9df2c40`) và port này; chưa làm.
- Thay thế: không.

### D-168 — Sửa phát hiện 5 của D-163: `/aw-approvals`/`aw show` in đủ trình tự nhập thật của `aw accept` và `aw approve design` (2026-12-15)
- Nguồn: mã đã có ở repo engine, commit `03ade03` (phiên hôm trước làm kèm port nhưng chưa ghi quyết định — PROGRESS vẫn treo việc này). Bản dev1 mà lần thử 2 quan sát in thiếu hai chỗ: `aw accept` in "2. >" (chữ của lời nhắc lặp trong `commands.accept`) nên người không biết gõ gì vào đó, còn dòng "Lời chấp nhận (dòng trống để kết thúc):" thật ra là `console.write`, không phải lời hỏi; `aw approve design` rơi vào entry `approve` nên chỉ in một lời "Gõ yes để ghi dấu", trong khi thật ra hỏi một lần cho từng DEC-… chưa giữ (`_agree` → `approvals.confirm`) rồi một lần cho thiết kế.
- Quyết định (`src/aw/prompts.py`, `03ade03`): entry `accept` đổi `LINES` thành chữ lời tựa thật; `annotate` thêm nhánh riêng cho dòng nêu "`aw approve design`" (in rõ hai lời hỏi: từng DEC-… chưa giữ, rồi thiết kế); entry `approve design` thêm vào `PROMPTS` chỉ để tài liệu hoá (`annotate` dùng nhánh riêng trước khi tra `PROMPTS`). Với việc `high`, dòng "hỏi lần lượt" chỉ in khi `not is_high(ctx)` (`packages._design_commands`), còn `aw approve design` của việc `high` đòi `aw choose`/`aw confirm` trước nên không hỏi thêm — chữ không dẫn dắt sai.
- Kiểm: `test_prompts.py` thêm `test_annotate_approve_design_says_per_decision`; 5 test prompts đạt; chạy tay `annotate` trên mẫu dòng lệnh của verify/design, đầu ra khớp trình tự thật. mypy sạch; full unit `-n auto` 2778 đạt (D-167); e2e trên `.pyz` `2.0.0.dev4` — ghi ở D-169 khi có số liệu.
- Còn thấy, để sau: cùng một lệnh nêu trên hai dòng thì dòng `hỏi` in hai lần (`seen` của `annotate` tính theo dòng) — chỉ là nhiễu, không sai.
- Thay thế: không.

### D-169 — Gắn thẻ `v2.0.0.dev4`: bản đủ sửa cho các repo ghim (2026-12-15)
- Người chọn (phiên 2026-12-15): làm hết việc 2 (D-168) rồi gắn một thẻ duy nhất. Thẻ lightweight `v2.0.0.dev4` tại `5fc9cf5` (bump commit), như các thẻ trước.
- Gồm mới so với `v2.0.0.dev3`: port **đủ** D-151 #4 — guard `if not draft_there:` của `open_round` (`947d589`); phần `invariants.py` của D-166 bị sót (`ef35b82`). (Sửa `/aw-next` `9df2c40`, cache guard D-164, sync D-165, `/aw-approvals` `03ade03` đã có trước `dev3`.)
- **Cảnh báo:** `v2.0.0.dev2` và `v2.0.0.dev3` ghi trong lời thẻ "open_round giu nhap" nhưng hai thẻ đó chỉ có phần `draft_there` + thông báo của `7e4d301`, **không có guard** — khung vẫn được lưu thành artifact khi nháp cùng số đang soạn dỡ. Repo nào ghim hai thẻ đó chưa có sửa thật; đổi lên `dev4`.
- Kiểm trước khi gắn: full unit `-n auto` 2778 đạt (D-167); e2e trên `.pyz` dựng từ `5fc9cf5`: **67 đạt (16:44)**; hai lần dựng `.pyz` cùng sha256 (`63a087f3…`); `python -I -S dist/aw.pyz --version` in `2.0.0.dev4`; mypy sạch (223 file); `aw_compiler check` sạch.
- Thay thế: không.

### D-170 — Chuẩn bị lần thử người-gõ-thật: việc `2026-12-15-thong-bao-kept-rong` ở `aw-trail2`, ghim `v2.0.0.dev4` (2026-12-15)
- Người chọn (phiên 2026-12-15): nội dung việc thật là **D-151 #5** — sau `reject`, thông báo "không có trong danh sách được giữ" khó hiểu khi danh sách kept rỗng (sửa thông báo + unit test, nhỏ gọn để người đi trọn vòng với ít lần gõ).
- Setup (agent làm, không gõ lệnh nào "chỉ người"): dòng `- Engine:` của `aw/repo.md` đổi lên `2.0.0.dev4 sha256:63a087f3…` (commit `294a01a` trên `trial-target`, đã đẩy origin; asset release đối chiếu cùng sha256; `aw init` vốn không đè file có sẵn nên sửa tay); `aw start 2026-12-15-thong-bao-kept-rong --target trial-target` — worktree `/home/dangminhphuc/github/aw-trail2.aw/2026-12-15-thong-bao-kept-rong`, có `.claude/` (hook `|| exit 2`, `/aw-next`, `/aw-approvals`), wrapper in `2.0.0.dev4`.
- Giao thức (D-153 mục 5): người chỉ gõ `/aw-next` trong phiên Claude Code ở worktree; mọi lệnh "chỉ người" (đầu tiên là `aw source add` mô tả D-151 #5, rồi `aw approve declaration` cho pin mới — digest đổi nên phải duyệt lại) người tự gõ ở terminal của mình, dạng `python3 aw/aw.py <lệnh>` (không `aw` trần — D-161), với venv của `aw-trail2` active (bài học PATH). Kết quả (số lệnh người gõ, vướng) ghi vào một D mới khi xong — đạt thì đóng SP5a.
- Thay thế: không.

### D-171 — Ủy quyền trọn vòng lần thử 3 cho agent; lần thử này không đóng SP5a (2026-12-15)
- Người nói trong phiên (2026-12-15, sau các vướng F1–F7 ở `/tmp/opencode/trial3-notes.md`): "việc của m là tự động làm tất cả các bước đến thành công, sau đó report lại cho tao" — ủy quyền trọn vòng việc `2026-12-15-thong-bao-kept-rong` ở `aw-trail2`, như D-149/D-161; phạm vi chỉ việc này, hết việc hết ủy quyền (tinh thần D-150).
- Ý nghĩa: lần thử 3 là smoke-test thứ ba qua ủy quyền — **không thỏa tiêu chí D-153 mục 5**; SP5a vẫn mở. Nhưng phần đầu của lần thử có người gõ thật: duyệt lời khai trên nhánh đích (commit `19992a9`, gõ `yes` cho phần `head`), thêm nguồn 1 (`089430e`) và nguồn 2 (`507c19a`), cùng 4 lượt gõ sai bị engine từ chối đúng — bằng chứng trải nghiệm người ở giai đoạn đầu của vòng lặp; các phát hiện F1–F7 sẽ vào một D khi lần thử xong.
- Thay thế: không.

### D-172 — Lần thử 3 tới `done` qua ủy quyền; SP5a vẫn mở; phát hiện trải nghiệm người (2026-12-15)
- Việc `2026-12-15-thong-bao-kept-rong` (bugfix D-151 #5, ở `aw-trail2`, ghim `v2.0.0.dev4`) đi trọn plan→require→design→breakdown→implement→verify→deploy→done; merge ff `19992a9..5a0fa2a` lên `trial-target`, đẩy origin. Theo ủy quyền D-171 → **không đóng SP5a** (D-153 mục 5 chưa đạt trọn vòng). Phần đầu có người gõ thật: duyệt lời khai trên nhánh đích (`19992a9`), thêm nguồn 1–2, cùng 4 lượt gõ sai bị từ chối đúng — chi tiết, trình tự, số lệnh ở `/home/dangminhphuc/github/aw-trail2-logs/trial3-nguoi-go-2026-12-15.md`.
- **Phát hiện (sửa ở repo engine khi người muốn; nhóm nhỏ):**
  1. Lệnh in trong gói người thiếu đối số: `aw source add` không kèm tên việc → người gõ sai 2 lần; nên in `aw source add <tên-việc>`.
  2. `approve declaration` ở worktree nói "không có gì để duyệt" (kiểm dấu ở HEAD nhánh việc) trong khi cổng của `source add`/`next` từ chối (kiểm dấu ở base) — hai lệnh mâu thuẫn, người tự không thoát được; nên phát hiện phần base chưa có dấu và chỉ dẫn "duyệt trên nhánh đích".
  3. Bài học setup (SP4d4/SP9): đổi `- Engine:` ở nhánh đích thì phải `aw approve declaration` **trước** khi `aw start` việc mới; kẻo không cổng base kẹt cho việc đó (phục hồi: duyệt ở đích, xoá và làm lại việc; `aw sync` có đổi `proposed_base` nhưng thông báo không chỉ rõ đường này).
  4. Trình tự nhập thật của `aw source add` (header "kết thúc bằng một dòng chỉ có `.`", **không hỏi yes**) chưa đúng trong `prompts.annotate` — phát hiện 5 của D-163 chỉ sửa `accept`/`approve design`; chữ sai khiến người bị hướng dẫn "dòng trống + yes" không đúng. Kiểm luôn `task record`, `comment`.
  5. Dán nhiều dòng vào lời nhắc `> ` nhét marker bracketed-paste (ESC[200~) vào nội dung nguồn — cả hai nguồn của việc này dính; `_typed` nên lọc hay cảnh báo.
  6. Định dạng máy mà lần đầu dễ dính: design `## Existing code` phải bullet mở bằng đường dẫn backtick; task-plan `Based on` chỉ nhận DEC-n; `Risk`/`Release` là trường † nên để `none` trong nháp; `## Performance impact` bắt buộc ghi `none` kèm lý do + con trỏ khi không yêu cầu nào có `Target`. Thông báo lỗi đều rõ, sửa một lượt xong (điểm tốt) — nên nêu các khuôn này ngay trong gói của stage.
  7. Trình tự implement nên nêu tường minh trong gói: `aw task start TSK-n` → sửa → khai file ngoài `Code` ở `## Outside plan` → `aw task done` (engine tự commit code `aw: TSK-n — …` rồi chạy Proof); bỏ bước `task start` thì CAP-implement-03 chặn và trừ bộ đếm lỗi.
- **Điểm tốt:** mọi cổng chặn đúng (lệnh người ở clone chính bị từ chối kèm đúng worktree; hook chặn 3 hành động của agent ở phiên worktree; secret scan; `aw repro` bắt đỏ-at-base; một đường lưu nháp→lưu tự nhất quán; merge ff sạch; bộ đếm lỗi chỉ trừ 1/3).
- Thay thế: không.

### D-173 — Sửa nhóm phát hiện trải nghiệm người của D-172 (phát hiện 1–4); bump `v2.0.0.dev5` (2026-12-15)
- Người chọn (phiên 2026-12-15): sửa prompts/thông báo rồi phát hành trước khi hẹn lần thử người-gõ-thật kế.
- Sửa (mỗi cái có test):
  1. Gói của agent ở `plan` in lệnh đầy đủ `aw source add <tên-việc>` (trước chỉ "aw source add" — người gõ thiếu đối số hai lần) — `packages._output_lines`.
  2. `aw approve declaration` trên nhánh việc, khi mọi phần đã có dấu ở HEAD mà điểm xuất phát mang chữ mới với dấu cũ (lỗi pin của lần thử 3), nay nói rõ cổng base và đường ra: "duyệt trên nhánh đích, rồi làm lại việc (`aw start`) hay `aw sync`" — thay vì "không có gì để duyệt" (`declaration._base_gate_said`, đọc `proposed_base` của việc đang mở).
  3. Guide (`docs/guide/claude-code.md`) thêm mục con bước 1: đổi `- Engine:` phải `aw approve declaration` ở đích TRƯỚC khi `aw start`.
  4. `prompts.annotate` sửa theo trình tự nhập thật: `source add` (nhiều dòng đến dòng chỉ có `.`, không hỏi yes), `task record` (ba phần hỏi liên tiếp, không hỏi yes), `comment` (đọc đến Ctrl-D, không hỏi yes); `work._typed` ghi chữ chấm tường minh để chữ `hỏi:` khớp mã.
- Kiểm: 5 test mới (prompts ×3, packages ×1, declaration ×1); mypy sạch (223 file); full unit `-n auto` **2781 đạt, 2 bỏ qua, 4 xfailed (8:27)** — một test (`test_engine_line_from_pyz`) đỏ trong lượt full là do commit bump đua với lượt chạy, xanh khi chạy lại và cả nhóm file (44 đạt); e2e trên `.pyz` dựng từ `1124779`: **67 đạt (9:07)**; hai lần dựng `.pyz` cùng sha256 (`2173deca…`); `python -I -S dist/aw.pyz --version` in `2.0.0.dev5`; thẻ `v2.0.0.dev5` gắn tại `1124779`, đã đẩy.
- Còn để sau (D-172 phát hiện 5–7, chưa làm): lọc marker bracketed-paste trong `_typed`; nêu các khuôn máy hay dính ngay trong gói stage; nêu trình tự `aw task start`/`aw task done` trong gói `implement`.
- Thay thế: không.

### D-174 — Lần thử 4 tới `done` qua ủy quyền ở nửa sau; SP5a vẫn mở (2026-12-16)
- Việc `2026-12-15-loc-marker-paste` (bugfix D-172 phát hiện 5 — `_typed` lọc hai chuỗi bracketed-paste, `aw-trail2`, ghim `v2.0.0.dev5`) tới done: merge ff `e6005c9..e61c3c6` lên `trial-target`, đẩy origin. Người gõ thật nửa đầu vòng: duyệt pin trên đích (`505d513`), `aw source add` (`906ee50`, bản dán sạch — không dính marker), approve work-item/requirements ×2, `aw continue`, approve design; nửa sau (11× `set FIND`, `accept`, `review-report`, `Release`, `rollback`, merge) người yêu cầu agent gõ thay ("Tự chạy đến khi pass") — ủy quyền theo tinh thần D-171 → **SP5a vẫn mở** (D-153 mục 5). Chi tiết: `/home/dangminhphuc/github/aw-trail2-logs/trial4-nguoi-go-notes.md`.
- Sự kiện ghi nhận: bẫy `## Skipped stages` sentinel `none` (D-151 #7) tái hiện thật và được sửa thành bảng rỗng; khuôn design dính `## Existing code` bullet (D-172 phát hiện 6) rồi sửa; mẫu "chưa có kết quả hiện hành" lặp mỗi khi artifact đổi sau khi gói chấm sinh — vòng luôn đòi chấm lại đúng; implement đi đúng trình tự `task start` → `task done` → tách file test tái hiện khai `## Outside plan` (mẫu chuẩn của D-172 phát hiện 7); bộ đếm lỗi mỗi stage đều sửa một lượt xong.
- Người đã chứng minh gõ được mọi dạng lệnh người của nửa đầu vòng. Muốn đóng SP5a: lần thử 5 với người gõ cả nửa sau (bảng copy-paste đã có sẵn ở `aw-trail2-logs/trial4-huong-dan-nguoi.md`) — chờ người hẹn.
- Thay thế: không.

### D-175 — Người đóng SP5a; thay tiêu chí D-153 mục 5 (2026-12-16)
- Người chọn (phiên 2026-12-16, ngay sau D-174, trả "2" cho hai đường đã trình): **đóng SP5a bằng quyết định của người**. Tiêu chí "một lần thử trong đó người gõ mọi lệnh 'chỉ người'" (D-153 mục 5) được thay bằng tiêu chí mới mà người duyệt:
  1. Người đã gõ thật, cộng dồn qua các lần thử, **mọi dạng lệnh "chỉ người"** của vòng lặp: `approve declaration` (trên nhánh đích), `aw source add`, `approve work-item`/`requirements`/`design` (gồm dạng từng DEC + thiết kế), `aw continue`, `aw set`, `aw accept`, `aw approve review-report`, `aw set head Release`, `aw confirm rollback`, merge ff + push (bảng đầy đủ ở notes các lần thử trong `aw-trail2-logs/`).
  2. Vòng lặp chạy trọn vòng tới `done` với người ở phiên thật, trên hai bản engine: lần thử 3 (`v2.0.0.dev1`) và lần thử 4 (`v2.0.0.dev5`); hook chặn đúng, mọi cổng hoạt động đúng.
  3. Các vướng trải nghiệm người tìm thấy đã được sửa và phát hành (D-173, `v2.0.0.dev5`).
- Ghi nhận thẳng, người đã đọc: **không có một lần thử nào người gõ trọn vòng từ đầu tới cuối** — lần thử 3 ủy quyền từ giữa verify (D-171), lần thử 4 ủy quyền từ verify (người chọn "tự chạy đến khi pass" vì mỏi tay). Tiêu chí mới gặp theo kiểu cộng dồn bằng chứng qua 4 lần thử, không phải một lần trọn vòng. Hệ quả được chấp nhận: trải nghiệm "một người đi trọn vòng không nghỉ" chưa từng được đo; nếu sau này cần, làm lại theo bảng copy-paste có sẵn (`aw-trail2-logs/trial4-huong-dan-nguoi.md`).
- SP5a **xong**. Adapter giữ hành vi đã xây (hook chặn trước, `/aw-next`, `/aw-approvals`, lời từ chối chỉ đường). Các việc để sau của SP5 (D-172 phát hiện 6–7 — nêu khuôn máy trong gói stage, nêu trình tự `aw task` trong gói implement) chuyển thành backlog nhỏ gắn với SP6/SP9.
- Thay thế: D-153 mục 5 (các mục 1–4 của D-153 giữ nguyên).

### D-176 — SP6 cắt lát; SP6a phát hành (2026-12-16)
- Người chọn (brainstorm, “theo đề xuất” rồi “B”):
  1. Thử trên chính repo engine (tag `v*` → `release.yml` → GitHub Release).
  2. SP6a: phát hành, kết quả, hoàn tác. SP6b: giám sát thật. Để sau: tự kéo góp ý PR, ticket (D-127), tín hiệu bảo mật mặc định.
  3. Kết quả phát hành: repo khai lệnh `release`, engine chạy để hỏi và đọc JSON. Không chọn: CI ghi `aw-records` (CI cần quyền ghi); người gõ (trái `CAP-deploy-04`).
  4. Người hay hệ thống ngoài phát hành và hoàn tác; engine chỉ hỏi kết quả.
  5. Bản phát hành phải **chứa** commit đã merge, không phải trùng. Không chọn “trùng”: chặn commit nâng phiên bản và việc gộp nhiều thay đổi. Cái giá: commit sau gỡ mất thay đổi thì máy không thấy. Chữ ở `06-deploy.md` sửa khi người duyệt spec SP6a.
- Spec: `docs/specs/SP6a-release.md` (chờ duyệt).
- Thay thế: không.

### D-177 — Người duyệt spec SP6a (2026-12-16)
- Duyệt `docs/specs/SP6a-release.md` cùng 5 điều ở §6 và câu sửa `CAP-deploy-04` ở §4.1.
- Plan: `docs/plans/SP6a-release.md` (chờ duyệt).
- Thay thế: không.

### D-178 — SP6a: task 1–7 xong, rà cả nhánh, sửa một lượt (2026-12-17)
- Làm xong task 1–7 của `docs/plans/SP6a-release.md` (commit `fdb588f`…`2695dc3`). Kiểm: unit 2851 đạt, e2e trên `.pyz` 68 đạt, hai lần dựng `.pyz` cùng sha256; hai script chạy thử chỉ-đọc trên GitHub thật.
- Rà bằng reviewer mới: 0 Critical, 2 Important đã sửa (kèm test): (1) `records.pushed` chỉ kiểm file tồn tại nên kết quả phát hành ghi lại mà push hỏng không bao giờ được đẩy lại — nay so nội dung với bản cục bộ, và `operate` tự đẩy lại; (2) đổi `Release` hay `confirm rollback` sau merge làm `deploy`/`operate` xong mà không có kết quả — nay bị từ chối khi đã có kết quả merge.
- Điều agent tự quyết: thẻ "cũ nhất chứa commit **có Release đã công bố**" (không phải thẻ cũ nhất) để phát hành lại sau thẻ hỏng đi được; `runner` đọc báo cáo thô của lệnh `release`; không thẻ nào có Release thì thẻ mới nhất quyết `failed`/`pending`.
- Còn lại (Minor, để sau): `at` của `failed`/`rolled-back` là giờ chạy script nên mỗi `aw next` thêm một mục bằng chứng; note `none` không nhận ra hoàn tác; câu `CAP-operate-01` nói "ở deploy"; xác nhận khi `Environment` trống; chú thích cũ; luật "tối đa một `release`"; câu bước `operate` lặp.
- Chưa làm: task 8 (phát hành `dev6`, ghim engine, khai hai lệnh vào `aw/repo.md`, thử thật) — cần người vì tạo GitHub Release thật.
- Thay thế: không.

### D-179 — Người duyệt spec SP6b (2026-12-17)
- Brainstorm: người chọn đích thử **(b)** mẫu lệnh `signals` + server giả (không dựng dịch vụ thật; không đòi Prometheus thật), giữ mô hình kéo, quy ước lookback/id ổn định, và gộp việc nhỏ của `operate` (template `Operate`, mục bằng chứng `release.json` thêm mỗi `aw next`, chữ "ở deploy" ở `CAP-operate-01`, câu bước `operate` lặp). Minor khác của D-178 giữ ở backlog.
- Duyệt `docs/specs/SP6b-monitoring.md` cùng 5 điều ở §5 và câu sửa `CAP-operate-01` (người duyệt chữ cụ thể lúc sửa).
- Plan: `docs/plans/SP6b-monitoring.md` (chưa viết).
- Thay thế: không.

### D-180 — SP6b: mẫu lệnh `signals`, tài liệu, dọn `operate` (2026-12-17)
- Làm xong 7 task của `docs/plans/SP6b-monitoring.md` (commit `571865b`…`289a36c`). Kiểm: unit 2873 đạt (2 bỏ qua, 4 xfailed) trước lượt sửa sau rà; tools 22 đạt sau lượt sửa; mypy sạch; `aw_compiler check` sạch; hai lần dựng `.pyz` cùng sha256; e2e trên `.pyz` 69 đạt (thêm `test_e2e_deploy_9_operate_with_prometheus_signals`).
- Có: `tools/signals/{common,health,prometheus}.py` (chỉ stdlib, chạy được khi chép ra repo khác), `docs/guide/signals.md`, gợi ý của `aw init`; `release.same_report` (báo cáo `failed`/`rolled-back` chỉ khác `at` không thành mục bằng chứng mới); `operate_template` ở `tests/engine/test_loop_operate.py` (434,8 s → 272,8 s, −37%); câu bước `operate` bỏ chỗ nói hai lần.
- Sửa interface: `CAP-operate-01` nói hoàn tác là điều **kết quả phát hành** báo, dù `deploy` ghi lúc merge hay `operate` thấy sau. **Người cần đọc chữ này** (commit `feab17d`, tách riêng để hoàn lại được).
- Rà bằng reviewer mới: 0 Critical, 3 Important đã sửa một lượt (mẫu không chạy khi chép ra ngoài checkout; lookback dài bị Prometheus từ chối; `health.py` quá hạn/từ chối kết nối phải là `alert`).
- Điều agent tự quyết: (1) lookback cố định ở dòng lệnh vì engine không truyền đối số cho `signals`; (2) tín hiệu chỉ số ổn định: `at` về 00:00 UTC, `id` theo ngày, giá trị làm tròn 3 chữ số, `health.py` không có độ trễ; (3) "template `Operate`" là fixture test, không phải khung artifact; (4) DNS/không có đường mạng ở `health.py` vẫn thoát mã 1; (5) `same_report` bỏ `at` với mọi `failed`/`rolled-back`; (6) cảnh báo bật lâu hơn lookback có `id` đổi mỗi ngày.
- Còn lại (Minor, để sau): id trùng khi `--query` lặp hay bỏ `__name__`; tên cảnh báo giống secret làm engine từ chối cả báo cáo; marker `(đã tắt)` có thể bị cắt; `--timeout` tính theo thao tác; `checks/operate.py` còn chữ "ở `deploy`"; một test trùng ý.
- Chưa làm: thử `prometheus.py` trên Prometheus thật; task 8 của SP6a (cần người).
- Thay thế: không.

### D-181 — SP6a: task 8 xong — thử thật `Release: yes` trọn vòng (2026-12-17)
- Việc `2026-12-17-goi-implement-task-tu` (D-172 phát hiện 7) đi đủ 8 stage với `Release: yes`; máy lấy kết quả phát hành `success` qua `tools/release_status.py` (thẻ `v2.0.0.dev7` + GitHub Release thật; người merge ff `478c701` lên `v2` và bump dev7 `57db43e`). SP6a xong.
- Thay đổi mã: `_implement_lines` (`src/aw/packages.py`) thêm mục `## Trình tự một task` — bốn bước `aw task start TSK-n` → sửa `Code` → khai ngoài `Code` ở `## Outside plan` của `change.md` → `aw task done` (engine tự commit rồi chạy `Proof`), kèm câu hậu quả bỏ `task start` (`CAP-implement-03` chặn và trừ bộ đếm lỗi); test mới `test_package_states_the_task_sequence` khẳng định ở cả hai trạng thái chưa mở/đang mở task.
- Người trong vòng: duyệt work-item/requirements/DEC-1+design/task-plan; quyết FIND-1…12 (`skip`), `accept`, duyệt review-report; `set head Release yes`; `confirm rollback`; merge, thẻ + GitHub Release; `set head Window 1h`; quyết OPS-1 (`new-work`). Agent không gõ thay lệnh người nào dù được ủy quyền giữa chừng (tinh thần D-171/D-175 giữ nguyên).
- Vòng bắt được sự cố thật: workflow `release.yml` của thẻ dev7 `failure` (nghi job `gh release create` đụng độ Release người tạo tay) → mục OPS-1 (`sig:2.run-50126556734`) → người quyết thành việc mới; `release_status` vẫn `success` đúng luật — hai đường phát hành/tín hiệu tách bạch đúng thiết kế.
- Lời từ chối của máy (nguyên văn) và quan sát quy trình: mục "Kết quả thử repo thật" của `docs/plans/SP6a-release.md`. Ghi nhớ để sau: sửa thông điệp commit của `aw confirm rollback` cho đúng khi `Release: yes`; cân nhắc nhắc phiên chấm dùng `sig:` cho evidence và `doc:` chỉ cho tài liệu có ở base.
- Còn mở: pin `aw/repo.md` nâng lên `dev7` (một dòng + `aw approve declaration` của người, làm trước việc kế); việc mới sửa `release.yml` từ OPS-1; thử `prometheus.py` trên dịch vụ thật (SP6b).
- Thay thế: không.

### D-182 — `release.yml`: gắn asset vào Release đã có thay vì tạo lại (2026-12-18)

- Bối cảnh: lần chạy `50126556734` của thẻ `v2.0.0.dev7` `failure` ở bước `gh release create`: log ghi "a release with the same tag name already exists: v2.0.0.dev7" — Release do người tạo tay trước khi job chạy. Đây là nguyên nhân của OPS-1 (đã xác nhận từ log, không còn là "nghi").
- Quyết định: bước publish kiểm tra `gh release view <tag>`; có rồi thì `gh release upload <tag> dist/aw.pyz dist/aw.pyz.sha256 --clobber`, chưa có thì `gh release create` như cũ. Asset từ build tái lập của đúng thẻ được ưu tiên hơn asset người tự tải lên.
- Không đổi: luật `release_status.py` (vẫn đọc sự tồn tại và trạng thái Release, không đọc asset), các bước dựng và kiểm tra.
- Chưa kiểm chứng trên thẻ thật: cần thẻ thử kế tiếp để thấy bước này chạy đúng khi Release đã có.
- Thay thế: không (làm tiếp OPS-1 `sig:2.run-50126556734`).

### D-183 — Phát hiện khi mở lại `plan` của việc đã xong bằng `aw sync` (2026-12-18)

- Bối cảnh: pin `dev7` đã được người duyệt ở đích (`0f7efc4` + dấu `686dcf5`); việc `2026-12-17-goi-implement-task-tu` (đã trọn 8 stage, D-181) còn kẹt cổng lời khai vì base `a31ef0b` ghim `dev6` khác bản đang chạy. Chọn đường `aw sync` (D-173): sync mở lại `plan` (SYNC), agent sửa `Base` của work-item sang `686dcf5`, người từ chối work-item cũ để điểm xuất phát rơi về base mới, rồi lưu lại cùng nguồn 2 (`Replaces: 1`, bản chép chuẩn từng ký tự).
- Phát hiện 1 — bản chép nguồn sai mà đã được xác nhận thì không thể chữa, và việc mở lại `plan` sẽ fail mãi: nguồn 1 sai nguyên văn (chữ khung nháp `# Source 1`/`## P1` lọt vào lúc `aw source add`, lệch chữ hoa ở đoạn sau). Hai lượt chấm độc lập (lượt 2, 3) đều fail `CAP-plan-09`; nguồn mới `Replaces` chỉ được "thêm bên cạnh" (`CAP-plan-05`) nên nguồn cũ vẫn nằm trong artifact; file nguồn đã xác nhận bị đóng băng (`store.py`: "nguồn này đã nằm trong dấu xác nhận work item nên không sửa được"); gói chấm liệt kê file nguồn theo đường dẫn (`artifact_of`), bỏ dòng trong bảng cũng không tránh; `aw exception` chỉ ở `implement` (lời từ chối nguyên văn: "đề nghị ngoại lệ chỉ ở stage `implement`"); không job type nào bỏ `plan` (`job-types.md`); `aw approve` bị `not_ready` chặn vì phán fail; `aw confirm` không nhận work-item/nguồn. Kết luận: với luật hiện hành, việc không thể đạt `plan` lần nữa — cần người quyết lưu trữ việc hay đổi luật (ví dụ `CAP-plan-09` chỉ chấm nguồn hiện hành).
- Phát hiện 2 — chênh lệch giữa các lượt chấm: lượt chấm `plan-1` của lần chạy trước **pass** `CAP-plan-09` trên đúng bản chép mà lượt 2 và 3 fail. Liên quan D-175 (tiêu chí cộng dồn bằng chứng): phán "đúng nguyên văn" chưa ổn định giữa các phiên chấm.
- Phát hiện 3 — lời nhắc của `aw sync` thiếu bước đầu: nó nói "đặt `Base` của work-item.md là `<head>`, rồi xin người duyệt phần đổi", nhưng `aw save work-item.md` còn bị chặn bởi cổng lời khai (đọc ở base cũ đang có dấu) cho tới khi người **từ chối** work-item trước. Người làm theo lời nhắc sẽ thấy lệnh từ chối mà không biết bước gián đoạn.
- Chưa quyết: thân thế việc cũ (lưu trữ giữ nhánh, hay để nguyên); ghi ở PROGRESS cho người chọn.
- **Đã quyết (người chọn, cùng ngày):** lưu trữ — giữ nhánh `aw/2026-12-17-goi-implement-task-tu` (toàn bộ hồ sơ stage + release đã commit ở đó), gỡ worktree + thư mục trạng thái. `aw status` từ nay liệt kê việc này thành một dòng gạch ngang (`step: -`) vì máy tìm việc theo nhánh `aw/*` — vô hại, coi như dấu tích lưu trữ. Khôi phục nếu cần: `aw start <tên> --from aw/2026-12-17-goi-implement-task-tu`.
- Thay thế: không.

### D-184 — Gói một việc sửa engine: D-166 (phương án A), D-183, D-151 #2–9; Prometheus thật cục bộ (2026-12-18)

- Người chọn: **D-166 theo phương án A** — lượt chạy tái hiện trong cây base đọc lời khai ở đầu nhánh việc (HEAD) thay vì base, nhất quán với D-166(1) (INV-017 đã chấp nhận cả hai bản); không bắt buộc khuôn khai báo. **D-179**: thử `tools/signals/prometheus.py` trên Prometheus thật chạy cục bộ bằng docker (image `prom/prometheus`).
- Gói **một việc engine** `2026-12-18-sua-d166-d183-backlog` (job type `feature`, `Release: yes`): (a) chữ rule `CAP-plan-09` chỉ chấm bản chép hiện hành — bản theo `Replaces` thay bản cũ (phát hiện 1 của D-183); (b) lời nhắc `aw sync` nói rõ bước người `aw reject work-item` trước khi agent sửa `Base` (phát hiện 3 của D-183); (c) độ ổn định verdict giữa các lượt chấm giải bằng chữ rule rõ hơn ở (a), không xây cơ chế mới (phát hiện 2 của D-183); (d) rà D-151 #2–9 với mã hiện tại, cái còn hở thành task sửa nhỏ.
- Phát hành `v2.0.0.dev8` của việc này là **thẻ thử cho D-182**: người tạo GitHub Release bằng tay trước bước publish, workflow phải `gh release upload --clobber` thành công → OPS-1 `sig:2.run-50126556734` đóng.
- Thay thế: không.

### D-185 — `v2.0.0.dev8`: OPS-1 đóng; D-166 (A), D-183 #1/#3, D-151 #2,#3,#5,#7–9 đã sửa; chi phí chuỗi sync sau bump (2026-12-19)

- Kết quả chuỗi 1 của việc `2026-12-18-sua-d166-d183-backlog` (D-184): hai lượt rà (REQ-1..9 `met`), người `accept` + duyệt, merge ff `981205b..6c920c1`, bump `0975705`, thẻ `v2.0.0.dev8`. Người tạo GitHub Release tay **trước** bước publish đúng điều kiện sự cố; workflow run `50473270648` **success** (job `tag`, `ci`, `release`), Release có đủ `aw.pyz` + `aw.pyz.sha256` → **OPS-1 `sig:2.run-50126556734` đóng**; D-182 kiểm chứng trên thẻ thật.
- Đã sửa và phát hành trong `dev8`: D-166 theo phương án A — lượt chạy trong cây base đọc lệnh `test` của lời khai ở HEAD, đóng mục "còn mở" của D-166; D-183 phát hiện 1 (chữ rule `CAP-plan-09` chỉ chấm bản chép hiện hành) và phát hiện 3 (lời nhắc `aw sync` nêu bước `aw reject work-item` trước); phát hiện 2 của D-183 không xây cơ chế mới, giải bằng chữ rule rõ hơn (D-184); D-151 phát hiện 2, 3, 5, 7, 8, 9 (4 và 6 đã sửa trước đó).
- FIND-13 (lượt rà 1, `block`): lệnh `test` của lời khai HEAD chạy ở cây base mà không kiểm dấu duyệt → TSK-8: đọc bằng `declaration.load_at`, chỉ dùng khi `unapproved_parts` rỗng, hỏng thì về lời khai base đã duyệt.
- Người quyết ở `verify`: FIND-14 (`should-fix` — spec `docs/specs/SP4b2-implement.md` §5.4 không còn đúng mã) → `skip`, để backlog; FIND-1..12 (phát hiện quét secret **có sẵn**, không chặn, ở `docs/` và `tests/`) → `skip`.
- D-179: `tools/signals/prometheus.py` chạy trên Prometheus thật v3.17.0 (binary chính thức, `127.0.0.1:19090`; Docker Desktop không bật WSL integration nên không dùng image): trả `aw-signals/1` đúng khuôn, một tín hiệu `metric` `up=0` của chính máy đó (cổng scrape mặc định `localhost:9090` khác cổng đang chạy — tín hiệu thật). Câu docstring "Not run against a real Prometheus yet (D-179)" của tool từ đó là cũ → việc nhỏ kế.
- **Phát hiện khi việc bị kéo về `plan` sau bump (chuỗi 2):**
  1. Cổng lời khai đứng trước `deploy`: merge xong, bump `dev8` → `aw next` dừng ở cổng `declaration` của `plan` trước khi `deploy` ghi được kết quả merge; `aw-records` không có gì của việc. Lối ra là chuỗi đã biết (D-183): ghim + duyệt ở đích → `aw sync` → người `aw reject work-item` → agent lưu `Base` → chấm lại → người duyệt → lưu lại artifact xuống dòng. Chi phí đo được: lượt test ở điểm xuất phát mới 26 phút, lượt test + quét trên thay đổi 42 phút, 4 lượt chấm lại (plan, require, design, breakdown), lưu lại 6 artifact, lượt rà mới rồi máy chạy e2e (38 phút ở lượt rà 2, 54 phút ở lượt rà 3).
  2. Việc đã merge thì sau sync diff rỗng (gói rà: "không file nào đổi") → máy báo sớm "TSK-n khai phần mã rộng: khớp N file, đổi 0" cho cả 8 task (FIND-15..22, không chặn); phiên rà không được bỏ hay hạ mức phát hiện của máy → người chọn `skip` tám lần.
  3. `deploy` không nhận lần merge cũ (điểm xuất phát nay là đầu `v2`, `merged.find` chỉ nhìn từ base mới) → đòi merge lại; merge lần 2 chỉ mang hồ sơ dưới `docs/aw/`. Với `Release: yes`, `release_status.py <commit merge mới>` không thấy thẻ nào chứa commit đó → kẹt ở "chưa có kết quả phát hành" dù mã đã phát hành `dev8`; chỉ thoát bằng một bản phát hành mới, rỗng về mã. **Người chọn `Release: no`** (lý do ghi trong `delivery.md`), `Environment: none`, `## Rollback` viết lại cho lượt không phát hành; merge ff lần hai `5ff81eb..c0ab4f6` (54 commit, chỉ hồ sơ dưới `docs/aw/`); máy ghi kết quả merge lên `aw-records` (`e0faf58`: `fast-forward`, `Released version: none`); `operate` không có gì để theo dõi; việc `done`.
  4. Phiên rà 3 không giữ lời chấp nhận của lượt rà 2 (CAP-verify-19): hai dòng khác biệt — chuỗi phiên bản in bởi `aw --version` và dòng ghim engine — là điều quan sát được từ ngoài; máy bỏ dòng giữ, phán `fail` đó phải được chấm lại thành `pass` trên báo cáo không còn dòng giữ (một lượt chấm thêm), rồi người vẫn `aw accept` như thường. Hợp chữ rule. Câu hỏi mở: bump phiên bản do phát hành có nên tính là "đổi hành vi của thay đổi"?
- Đề xuất (chưa quyết, chờ người chọn thứ tự): (a) ghi kết quả merge ngay khi máy thấy merge, không để cổng của stage trước che `deploy`; (b) `aw sync` của một việc mà đích đã chứa thay đổi của nó thì nói rõ "mã đã ở đích, lượt này chỉ còn hồ sơ" và gợi ý `Release: no`; (c) làm rõ CAP-verify-19 cho bump phiên bản; (d) cảnh báo "khai phần mã rộng" không sinh ra khi diff của việc rỗng.
- Thay thế: không.

### D-186 — Việc kế sau D-185: việc đã merge đi tới `done` dù cổng lời khai đóng; các việc đi kèm (2026-12-19)

- Người chọn: agent tự đi danh mục dưới đây tới khi xong; người chỉ gõ ở các cổng "(chỉ người)" của engine (nguồn, duyệt, chấp nhận, đặt trường, xác nhận, merge).
- Gói **một việc engine** (job type `feature`): khi thay đổi của việc — lượt rà đã duyệt — đã nằm trên nhánh đích, `deploy` ghi được kết quả merge và `operate` chạy được dù cổng lời khai đóng vì đích vừa bump phiên bản engine (D-185 phát hiện 1, 3, đề xuất (a)). Mục tiêu: việc `Release: yes` đi tới `done` sau khi phát hành, không bị kéo về `plan`, không cần `aw sync`. Đi kèm trong cùng việc, vì nhỏ: FIND-14 (spec `SP4b2` §5.4, một dòng) và câu docstring cũ của `tools/signals/prometheus.py`.
- Không làm trong việc này: đề xuất (b)–(d) của D-185 (để backlog; (b) hết cần nếu (a) đạt), luật `release_status.py`, quy trình phát hành tay, luật duyệt lời khai.
- Sau việc engine, thứ tự: tài liệu `docs/guide/` "sau khi merge" (SP9; gồm D-172 #6–7, D-163 #4); rồi adapter cho Claude Code khai lệnh `Judge`/`Review` (SP5) — mỗi cái một spec/plan riêng như thường.
- Thay thế: không.

### D-187 — SP9 (tài liệu người dùng): phạm vi đợt đầu, cách cài, đối tượng, cách kiểm (2026-12-19)

- Người chọn: đồng ý cả bốn đề xuất trong `docs/specs/SP9-tai-lieu.md` (brainstorm trong phiên, các phương án và lý do ở đó).
  1. **Phạm vi (1a), cắt lát:** đợt đầu gồm trang cài đặt (yêu cầu, `aw init`, `python3 aw/aw.py --version`), bảng lỗi thường gặp (lệch sha256, thiếu mạng khi chưa có bản đệm, `Engine` là `TODO`, lời khai chưa duyệt ở nhánh đích) và cách tải tay dự phòng. Ví dụ trọn luồng để đợt sau, mở rộng `docs/guide/claude-code.md` thay vì tạo file mới.
  2. **Cài đặt (đã duyệt riêng, mục 3 của spec):** cách chính là `aw init` ghi `aw/aw.py`, người dùng chạy `python3 aw/aw.py <lệnh>`; wrapper kiểm sha256 theo dòng `Engine` (D-141, SP4d4). Không hướng dẫn `pip install` cho người dùng repo.
  3. **Đối tượng (2a):** dev dùng `aw` trong repo của họ. Trang người dùng không dẫn D-xxx và không mô tả CI, quy trình phát hành.
  4. **Cách làm (4a):** mỗi trang có lệnh và thông báo lỗi được chạy lại trên `.pyz` đã build trước khi merge; viết tiếng Việt trong `docs/guide/`; ghi phiên bản đang đối chiếu (hiện `v2.0.0.dev8`) và rà lại khi phát hành bản mới.
- **Câu hỏi còn mở** (mục 6 của spec; chưa quyết, đề xuất của agent để người chọn sau):
  - (i) Trang "xử lý lỗi" riêng `docs/guide/cai-dat-va-loi.md` hay gộp vào `claude-code.md`? Đề xuất: riêng, vì lỗi cài đặt không gắn với Claude Code.
  - (ii) Có test tự động đọc và chạy các lệnh trong guide không? Đề xuất: chưa, kiểm tay ở đợt đầu.
- Chưa kiểm trong lần quyết này: thẻ Release có đính `aw.pyz.sha256` thật (workflow `release.yml` có bước tạo và đăng); wrapper chạy từ đầu đến cuối trên repo thử. Trang cài đặt phải được kiểm các điểm này trước khi merge.
- Thay thế: không.

### D-188 — SP9: hai câu hỏi mở của D-187 (2026-12-19)

- Người chọn:
  1. **Trang xử lý lỗi riêng:** `docs/guide/cai-dat-va-loi.md`, tách khỏi `claude-code.md` (lỗi cài đặt không gắn với Claude Code).
  2. **Test tự động:** có test đọc các lệnh trong trang `docs/guide/` và chạy chúng trên `.pyz` đã build, thay vì kiểm tay. Chi tiết (lệnh nào được chạy, cách lấy `.pyz`, cách đặt `AW_RELEASE_BASE` tới `file://` trong test như SP4d4 §7) để plan SP9 quyết.
- Hệ quả: spec `docs/specs/SP9-tai-lieu.md` mục 6 được coi là đã quyết; bước kế tiếp là plan SP9 (writing-plans) trước khi viết trang và test.
- Vẫn mở từ D-187: thẻ Release có `aw.pyz.sha256` thật; wrapper chạy từ đầu đến cuối trên repo thử. Test tự động ở đây sẽ kiểm hai điểm này, và kết quả phải được ghi lại trước khi merge trang.
- Thay thế: không.

### D-189 — SP9: kết quả kiểm Release `v2.0.0.dev8` cho trang cài đặt (2026-12-20)

- Thẻ `v2.0.0.dev8` có đủ hai asset `aw.pyz` và `aw.pyz.sha256` (`gh release view`). `aw.pyz.sha256` khớp `sha256sum aw.pyz` của asset tải về.
- Build cục bộ từ `tools/build.py` ở commit `b0d65a7` có cùng sha256 `a324f846…fab27` với asset trên Release: build tái lập và bản Release khớp mã hiện tại của nhánh. Không đổi gì trong repo.
- Điểm D-187 còn mở, phần sha256 của Release: đã kiểm. Phần chạy wrapper từ đầu đến cuối trên Release thật: **chưa làm**, vì người không đồng ý chạy riêng; trang `cai-dat-va-loi.md` đã được kiểm bằng `.pyz` build cục bộ qua `tests/engine/test_guide.py` (bước đầu tải về từ `file://`).
- Thay thế: không.

### D-190 — Đóng SP9 đợt đầu; chạy wrapper trên Release thật được hoãn (2026-12-20)

- Người chọn: đóng SP9 đợt đầu (trang cài đặt, bảng lỗi, ví dụ trọn luồng; đã merge ở PR #126, CI xanh trên `3a410cf`).
- Hoãn, không làm trong SP9: chạy wrapper từ đầu đến cuối trên Release `v2.0.0.dev8` thật (D-189). Người chưa đồng ý làm việc này. Để mở lại: người yêu cầu, và kết quả ghi bằng D-entry mới.
- Hệ quả: trang cài đặt được coi là đúng theo test trên `.pyz` build cục bộ và sha256 của Release; chưa có bằng chứng chạy trên Release thật.
- Thay thế: không.

### D-191 — Việc `2026-12-19-ghi-ket-qua-merge-khi-cong-khai-dong` xong, chạy thật với `v2.0.0.dev9`: việc đã merge đi tới `done` qua cổng lời khai đóng, không cần `aw sync` (2026-12-21)

- Kết quả việc engine của D-186 (job type `feature`), sáu yêu cầu đạt qua hai lượt rà (lượt 2: phán `merge`, REQ-1…6 `met`): `aw next` đi tiếp khi thay đổi của lượt rà đã duyệt đã nằm trên nhánh đích, cổng lời khai chỉ đóng vì khác phiên bản hay mã băm của engine, và lời khai ở điểm xuất phát đọc được với mọi phần đã duyệt (`checks.build` đọc lời khai ở điểm xuất phát bằng `check_engine=False`; `loop._stepped` chỉ chạy `deploy` và `operate`, kèm cảnh báo nêu lý do — REQ-1…REQ-4); khóa `warnings` trong bản JSON của `aw next` (DEC-2); spec SP3c §5.5 và SP4d4 §5 nêu ngoại lệ (REQ-5); spec SP4a §5.2 ghi khóa `warnings` của `next` (DEC-2); FIND-14 (spec SP4b2 §5.4) và docstring `tools/signals/prometheus.py` (REQ-6). 15 file, +445/−32.
- Thiết kế: DEC-1 phương án A (đọc lời khai ở điểm xuất phát không kiểm engine, chỉ khi cổng đóng vì engine và thay đổi đã ở đích); DEC-2 (FIND-18) phương án A (khóa `warnings` của `aw next --json`). Kế hoạch bảy task; TSK-7 tách ra sau khi một phiên chấm bắt TSK-5 sửa test thuộc nhóm `junit-5` trong khi chứng minh bằng `junit-1`.
- Rà: lượt 1 — người chọn `fix` FIND-13…18 (của agent) và `skip` FIND-1…12 (phát hiện quét secret có sẵn, không chặn); lượt rà 2 không giữ lời chấp nhận của lượt 1 (CAP-verify-19: ba hành vi quan sát được đã đổi), người `accept` lại; lượt 2 — bốn phát hiện `should-fix` mới FIND-19…22, **người chọn `skip` cả bốn** → backlog (dưới đây). Hai lần `aw sync` vì PR #126 và PR #127 (tài liệu) vào `v2`; điểm xuất phát `9091b7d`.
- **Chạy thật (2026-12-21, giờ UTC), `Release: yes`:** người merge ff `9091b7d..5484735`; máy ghi kết quả merge lên `aw-records` (`7c29c85`, `fast-forward`, không lệch phiên bản) lúc 16:32; người bump và ghim trong một commit `574eae1` (`src/aw/__init__.py`; `aw/repo.md` ghim `2d466e518ec7…`; `VERSION` của `tests/engine/test_guide.py`; bốn chỗ trong `docs/guide/cai-dat-va-loi.md`), gắn thẻ `v2.0.0.dev9`; workflow run `50847681386` đạt, Release công bố 16:49:16 với `aw.pyz` và `aw.pyz.sha256`; sha của asset, sha dựng tại chỗ và sha ghim là một. Từ lúc đích bump, engine `2.0.0.dev9` chạy trong cây việc có lời khai ở điểm xuất phát `2.0.0.dev8`: `aw next` **không đòi `aw sync`, không quay về `plan`**, in cảnh báo "cổng lời khai đóng vì `aw/repo.md` ở điểm xuất phát khai engine 2.0.0.dev8, khác bản đang chạy 2.0.0.dev9; thay đổi của việc đã nằm trên nhánh đích …, nên máy chỉ chạy `deploy` và `operate` bằng lời khai đã duyệt ở điểm xuất phát" (16:36: lệnh `release` báo `pending`; 16:50: `success`, máy ghi `Released version: v2.0.0.dev9` lên `aw-records` `fcde2cc` và sang `operate`); bản JSON có khóa `warnings`. Cùng tình huống với D-185 phát hiện 1: lần trước việc bị kéo về `plan` và mất khoảng 3 giờ (lượt ở điểm xuất phát mới, lượt cuối, bốn lượt chấm, lượt rà mới, e2e); lần này không lệnh nào trong chuỗi đó chạy.
- `operate`: người đặt `Window: 1h`; lượt tín hiệu 1 có một tín hiệu, workflow `release.yml` run `50847681386` `success`, không có điều bất thường nên artifact không có mục; phiên chấm độc lập phán `CAP-operate-02` `pass` (`5c64f8f`; con trỏ `sig:1.run-50847681386`, `artifact:operational-feedback`, `REQ-2`). Lượt nhìn cuối sau khoảng theo dõi (17:52:53): không có tín hiệu mới; `aw next` trả `step: done` ("mọi stage đã xong", commit `1806563`). Từ merge tới `done`: sau merge người chỉ làm bump và gắn thẻ; không lệnh `aw sync`, không lượt chấm lại stage nào trước `deploy`, không lượt test hay e2e nào của dự án chạy lại.
- Phát hiện khi chạy thật (không chặn, để backlog):
  1. Engine chạy trong cây việc là mã của checkout chính (bản cài `-e` của venv trỏ tới `agent-workflow-v2/src`), không phải mã trong cây việc. Phép thử thật chỉ xảy ra khi checkout chính đã đi tới bản merge rồi bản bump; nếu checkout chính còn ở mã cũ thì cổng không đóng và đường đi mới không được dùng. Đáng có một câu trong trang hướng dẫn "sau khi merge" (SP9).
  2. Cảnh báo qua cổng ghi "merge `3145d2598097`" là commit đã rà, trong khi `delivery-result.md` ghi commit merge `5484735`: `merged.find` dùng đầu nhánh việc khi nó còn nằm trên nhánh đích, sau đó quay về commit đã rà, vì nhánh việc đã đi tiếp (các commit bằng chứng của máy sau merge). Nên cho chữ "merge `<mã>`" trùng `Merge commit` của kết quả merge.
  3. Thông điệp commit của `aw confirm rollback` khi `Release: yes` vẫn là "aw: người xác nhận không phát hành và đường lui" (đã ghi ở plan SP6a; thấy lại lần này).
  4. Lần bump phiên bản giờ phải sửa bốn file, vì PR #126 trói phiên bản trong test và trang cài đặt; quên thì CI của thẻ đỏ và không có Release. Kiểm trước bằng bản chép ở `/tmp` (dựng, so sha, chạy `test_guide.py`) đã bắt được điều này trước khi gắn thẻ.
  5. **Điểm mù của `tools/release_signals.py`** (phiên chấm `operate-stage` chỉ ra, kiểm chỉ đọc trên GitHub): mốc là giờ **tạo** của lần chạy `release.yml` đạt gần nhất, và mọi lần chạy tạo trước mốc bị bỏ. Lần CI của cùng lần đẩy (`574eae1`) tạo sớm hơn 2 giây (16:35:18 so với 16:35:20) nên không bao giờ thành tín hiệu, dù nó xong sau Release (16:59:11, `success`); nếu nó hỏng thì `operate` không thấy. Nên lấy mốc là giờ kết thúc của bản phát hành và so với giờ kết thúc của từng lần chạy. Việc nhỏ, có từ trước, không có `sig:` để lập mục.
  6. Rule của `CAP-operate-02` mở đầu bằng "không phải agent đã làm ra thay đổi", nhưng máy không kiểm được ai ghi `operational-feedback.md` (SP4d3 §8 còn mở). Lần này tác giả thay đổi là người lưu lại artifact; artifact không có mục nào nên không đổi kết luận, phiên chấm vẫn độc lập.
- Backlog sau việc: FIND-19 (`docs/guide/signals.md` và spec SP6b còn nói `prometheus.py` chưa thử trên Prometheus thật); FIND-20 (`docs/guide/claude-code.md` còn bảo việc đã start phải start lại hay `aw sync` khi đổi `Engine`); FIND-21 (qua cổng máy còn chạy lệnh `Judge` của lượt chấm `operate`; REQ-2, DEC-1 và test chỉ nói "hai lệnh"); FIND-22 (`tests/engine/test_loop_deploy.py` nhập một tên ở đầu mô-đun nên không thu thập được ở điểm xuất phát); đề xuất (b)–(d) của D-185; sáu phát hiện khi chạy thật ở trên (điểm mù của lệnh `signals` là việc nhỏ đáng làm trước); SP9: `docs/specs/SP9-tai-lieu.md` còn ghi "phiên bản ghi trong trang: `v2.0.0.dev8`", rà lại trang sau `dev9`; spec `docs/specs/SP4a-core.md` §5.7 còn viết "engine từ chối chạy khi phiên bản khai khác phiên bản của nó" mà chưa nhắc ngoại lệ và việc engine tự kiểm mã băm (reviewer lượt rà 2 để ý, chưa thành phát hiện); D-190 (chạy wrapper trên Release thật) nay có Release `dev9` để làm khi người đồng ý.
- Việc kế (theo D-186): trang `docs/guide/` "sau khi merge" (SP9; gồm FIND-19, FIND-20 và phát hiện 1, 4 ở trên), rồi adapter cho Claude Code khai lệnh `Judge`/`Review` (SP5; gồm FIND-21, FIND-22), mỗi cái một spec/plan riêng; ngoài D-186, một việc nhỏ chờ người xếp thứ tự: sửa mốc của `tools/release_signals.py` (phát hiện 5).
- Nhánh `aw/2026-12-19-ghi-ket-qua-merge-khi-cong-khai-dong` và worktree của việc còn giữ (giữ nhánh như D-183; gỡ worktree khi muốn).
- Thay thế: không.

### D-192 — SP9: chạy wrapper trên Release thật; D-190 hết hoãn, phần ví dụ sau khi duyệt lời khai còn mở (2026-12-21)

- Nguồn: phiên SP9 ngày 2026-12-20 ghi kết quả chạy wrapper trên Release `v2.0.0.dev8` thật trong commit `95ef06a` trên nhánh local `docs/sp9-dong-dot-dau` (chưa đẩy, chưa merge), đánh số D-191 ở đó. Người đã yêu cầu mở lại D-190 ("làm ngay") trong phiên đó. Số D-191 trên `v2` là mục của việc engine (D-191), nên kết quả đó được ghi lại ở đây, theo nguyên văn các điểm đã đạt: `sha256sum -c aw.pyz.sha256` → `aw.pyz: OK`; `python3 aw.pyz init` → exit 0, dòng `Engine` khớp D-189; `python3 aw/aw.py --version` với `AW_CACHE` trống → tải đúng file từ Release mặc định (không qua `AW_RELEASE_BASE`), file đệm có sha256 khớp, in `2.0.0.dev8`, exit 0. Không sửa trang nào.
- Kiểm lại trên Release `v2.0.0.dev9` (2026-12-21, người cho phép; repo thử ở `/tmp`, làm đúng các bước của `docs/guide/cai-dat-va-loi.md`): bước 1–2, tải hai file từ Release, `aw.pyz: OK`; bước 3, `python3 aw.pyz init` exit 0, `aw/repo.md` có `- Engine: 2.0.0.dev9 sha256:2d466e518ec7…`; trong repo đã có một commit thì lệnh commit `aw/aw.py` và `.claude/commands/aw-start.md` lên `aw/setup` (trong repo chưa có commit nào thì không commit và báo rõ); bước 4, `python3 aw/aw.py declaration check` báo đúng ba chỗ `TODO`; bước 6, `python3 aw/aw.py --version` với `AW_CACHE` trống in `2.0.0.dev9`, exit 0, file đệm `aw-2.0.0.dev9-2d466e51….pyz` có sha256 khớp. Trang cài đặt đúng trên Release thật.
- Còn mở: bước 5 (đẩy `aw/setup`, mở PR, người `approve declaration` rồi merge) và chạy lại trọn ví dụ của `docs/guide/claude-code.md` sau khi duyệt lời khai. Cả hai cần người gõ trong terminal của mình, trên một repo thử đã điền lời khai; `approve declaration` ngoài terminal tương tác bị từ chối, đúng thiết kế.
- Khi nhánh `docs/sp9-dong-dot-dau` được tiếp tục: bỏ mục D-191 ở đó (đã ghi ở đây), rebase lên `v2`.
- Thay thế: D-190 (mục hoãn chạy wrapper trên Release thật).

### D-193 — Người uỷ quyền agent tự làm trang "sau khi merge", sửa lệnh `signals` và bốn việc nhỏ, không qua vòng engine (2026-12-21)

- Bối cảnh: sau D-191, người hỏi agent có tự làm các việc kế mà không cần người không. Agent trả lời: cổng "(chỉ người)" của engine bắt terminal tương tác và người gõ `yes`; agent không gõ thay và không giả terminal, nên việc nào đi qua vòng engine vẫn cần người. Những việc không đi qua vòng engine thì tự làm được, nếu người cho agent chọn theo khuyến nghị và tự gộp vào `v2`.
- Người chọn, qua bốn câu hỏi, đều lấy phương án khuyến nghị:
  1. **Trang `docs/guide/` "sau khi merge"** (gồm FIND-19, FIND-20, cập nhật spec và plan SP9): agent tự chọn phạm vi theo khuyến nghị, tự đẩy nhánh, tự gộp vào `v2` khi CI trên nhánh xanh; không qua vòng engine.
  2. **Sửa mốc của `tools/release_signals.py`** (D-191 phát hiện 5): làm thẳng qua nhánh, test, CI rồi gộp vào `v2` khi xanh; không qua vòng engine nên không có lượt rà độc lập. Lý do chọn: thay đổi nhỏ, không phải mã production theo lời khai (`src/**`), có test bắt đúng lỗi.
  3. **Adapter khai lệnh `Judge`/`Review` (SP5): để sau.** Khi làm, vẫn qua vòng engine với người.
  4. **Bốn việc nhỏ agent được tự làm:** ghi kết quả chạy wrapper trên Release thật thành D-192; kiểm wrapper trên Release `v2.0.0.dev9`; gỡ worktree của việc `2026-12-19-ghi-ket-qua-merge-khi-cong-khai-dong` (giữ nhánh); nâng phiên bản hai GitHub Action đang bị báo dùng Node.js 20.
- Giới hạn agent tự đặt: chỉ gộp một nhánh vào `v2` khi CI của nhánh đó đạt; dừng và hỏi người nếu CI đỏ hai lần mà không rõ nguyên nhân, hoặc nếu xuất hiện quyết định ngoài phạm vi mục này. Mỗi lựa chọn agent tự chọn trong phạm vi này được ghi ở một mục D kế tiếp.
- Không đổi: cổng "(chỉ người)" của engine; quy trình của việc 3.
- Thay thế: không.

### D-194 — Kết quả ba việc làm theo uỷ quyền D-193: nâng GitHub Action, sửa lệnh `signals`, trang "sau khi merge" (2026-12-21)

- Cách làm: mỗi việc một nhánh; đẩy nhánh để CI chạy; chỉ gộp vào `v2` (ff) khi CI của đúng commit đó đạt; CI chạy lại trên `v2` sau mỗi lần gộp. Không đi qua vòng engine nên không có lượt chấm hay lượt rà độc lập nào ngoài CI.
- **GitHub Actions** (nhánh `chore/actions-node24`, commit `3e73818`, CI `50873709776` đạt, gộp 19:13): `actions/checkout@v4` → `@v7` và `actions/setup-python@v5` → `@v7` trong `ci.yml` và `release.yml`; hai bản này chạy Node 24 nên hết cảnh báo Node 20. Hai thay đổi kể trong ghi chú phát hành không đụng repo này: runner tối thiểu v2.327.1, và `setup-python` v7 bỏ đầu vào `pip-install` cùng các bản Python hết hạn (workflow không dùng).
- **Lệnh `signals`** (nhánh `fix/signals-marker`, commit `a0498d2`, CI `50877498451` đạt, gộp 19:25): `tools/release_signals.py` lấy mốc là giờ **kết thúc** của lần chạy `release.yml` đạt gần nhất, và báo mọi lần chạy `ci.yml`, `release.yml` kết thúc sau mốc (trước đây chỉ báo lần tạo sau giờ bắt đầu của lần chạy đó); `at` của tín hiệu là giờ kết thúc. **Lựa chọn của agent, đổi ý một lần:** định bỏ chính lần chạy phát hành khỏi tín hiệu (vì là nhiễu), rồi giữ lại, vì engine không kết thúc `operate` khi hệ thống giám sát không báo tín hiệu nào (`test_the_window_over_with_no_signal_at_all_is_not_done`) và sau lần nhìn cuối không nhìn lại nữa; bỏ tín hiệu đó thì một bản phát hành yên tĩnh kẹt vĩnh viễn. Test: `tests/engine/test_release_scripts.py` 24 đạt, trong đó bốn test đỏ trên mã cũ; mypy sạch. Trên dữ liệu thật sau khi sửa: bốn tín hiệu — ba lần CI sau bản phát hành (kể cả lần tạo sớm hơn 2 giây từng bị sót, D-191 phát hiện 5) và chính lần phát hành — với giờ kết thúc. Spec SP6a §4.7 và plan SP6a ghi luật mới. FIND-19 sửa trong cùng nhánh (`docs/guide/signals.md`, spec SP6b §5).
- **Trang `docs/guide/sau-khi-merge.md`** (nhánh `docs/sau-khi-merge`, commit `6e35594`; gộp vào `v2` sau khi CI của nhánh đạt, cùng mục này và PROGRESS ở commit kế tiếp): từ cổng `verify` tới `done` — `deploy`, quyết phát hành và merge, kết quả phát hành, `operate`, khi nào cần `aw sync` và khi nào không, engine nào đang chạy, bảng lỗi. Mỗi câu trang trích là chữ engine in ở đúng điểm: `tests/engine/after_merge_data.py` giữ các cụm từ; `tests/engine/test_guide_after_merge.py` (7 test) đưa vòng chạy tới các điểm e2e không tới; `tests/engine/test_e2e.py::test_e2e_deploy_10_the_after_merge_page_quotes_the_engine` chạy cùng trang trên `.pyz`, từ cổng `deploy` tới tín hiệu đầu tiên. Cùng nhánh: FIND-20 (`claude-code.md`); mục "Những chỗ dễ dính lần đầu" trong `claude-code.md` (D-172 #6, #7, D-163 #4); spec SP9 ghi đợt hai và phiên bản `dev9`; **checklist nhân bản bốn file** ở spec SP4d4 §3 (D-191 phát hiện 4); nửa câu còn thiếu ở SP4d4 §5; câu cũ về `Engine` ở SP4a §5.7; kết quả đợt hai trong plan SP9.
- **Lựa chọn của agent trong phạm vi D-193:** (1) trang mới là một trang riêng, không gộp vào `claude-code.md` như câu "đợt sau" của spec SP9 viết về ví dụ trọn luồng, vì nội dung áp cho mọi agent; (2) checklist nhân bản đặt ở spec (người duy trì đọc), không vào trang người dùng, theo quy tắc SP9 mục 4; (3) trang mới không ghi số phiên bản, vì đã được so với engine bằng test; (4) sửa luôn hai câu spec cũ (SP4a §5.7, SP4d4 §5) vì là câu tài liệu cũ trong phạm vi việc 1, mỗi câu chừng một dòng.
- Việc nhỏ theo D-193 mục 4: D-192 (ghi kết quả chạy wrapper trên Release thật, kiểm lại trên `dev9`); worktree của việc `2026-12-19-ghi-ket-qua-merge-khi-cong-khai-dong` đã gỡ, nhánh giữ.
- **Phát hiện mới:** `operate` không có lối ra rõ ràng khi hệ thống giám sát không báo tín hiệu nào trong khoảng. Engine dừng ở "hết khoảng theo dõi mà hệ thống giám sát chưa báo tín hiệu nào…", và sau lần nhìn cuối không nhìn lại nữa; lệnh `signals` của repo engine tránh được nhờ báo chính lần chạy phát hành. Trang hướng dẫn ghi cách làm (xem lệnh; sửa nếu lỗi; đặt lại `Window` dài hơn rồi gọi `aw next`). Để backlog của engine: một lối ra tường minh cho trường hợp này.
- Còn mở sau đợt này: ví dụ trọn luồng sau khi duyệt lời khai chưa chạy lại từ đầu đến cuối (D-192; cần người `approve declaration` trên repo thử); adapter `Judge`/`Review` (SP5; để sau theo D-193); các mục backlog khác của D-191.
- Thay thế: không.

### D-195 — SP5b: Claude Code chấm và rà qua lệnh của lời khai; người chọn bốn phương án khuyến nghị và cho làm thẳng (2026-12-22)

- Bối cảnh: sau D-194, người bảo agent tự làm tới khi xong. Việc kế theo D-186 là adapter khai lệnh `Judge`/`Review` (SP5). Agent đọc mã engine (hợp đồng ba lệnh: SP3b §5.6, SP4c1 §5.4 — engine đã chạy được từ lời khai, chỉ thiếu một lệnh thật), đo trước với Claude Code 2.1.353 ở thư mục thử ngoài repo (spec SP5b §2), rồi hỏi người bốn câu.
- Người chọn, đều lấy phương án khuyến nghị:
  1. **Đường làm:** làm thẳng qua nhánh và CI — script ở `tools/agent/`, không phải mã production theo lời khai (`src/**`); đổi lại không có lượt chấm hay lượt rà độc lập nào ngoài CI.
  2. **Công cụ của lệnh chấm và lệnh rà:** đọc file (`Read`, `Grep`, `Glob`) và bốn lệnh git đọc (`status`, `diff`, `log`, `show`); `Judge isolated` không có công cụ nào.
  3. **Mô hình:** mặc định của người dùng trong Claude Code (không truyền `--model`).
  4. **FIND-21, FIND-22 của D-191:** gộp vào việc này.
- Kết quả (nhánh `feat/agent-commands-claude`, gộp vào `v2` sau khi CI của nhánh đạt): `tools/agent/claude.py` — một script ba chế độ (`judge`, `judge-isolated`, `review`), chỉ thư viện chuẩn; `claude -p` với cờ chỉ đọc và `--json-schema`, tự kiểm khuôn, hỏi lại tối đa một lần, ngân sách 540 giây cho lượt chấm và 3300 giây cho lượt rà, nạp hook của cây việc khi có. `aw/repo.md` của repo này khai ba lệnh. `tests/engine/test_agent_claude.py` (14 test với một `claude` giả). FIND-22 sửa (dòng nhập dời vào trong test dùng nó). FIND-21 sửa (test của REQ-2 ghi lại cả lượt chấm chạy qua `judge.execute`; câu ở spec SP4d4 §5). Mục hướng dẫn ở `docs/guide/claude-code.md`; spec và plan `SP5b-agent-commands.md`; một câu ở `CLAUDE.md`.
- Đo thêm sau khi chọn (cùng cờ của script, `claude` thật): ngoài các mẫu được phép trước, Claude Code tự chạy lệnh nó biết là chỉ đọc (`git cat-file`, `git rev-parse`, `git branch --show-current`); `git ls-tree` bị chặn vì cần duyệt; `git commit`, `rm` bị chặn. Vậy "không lệnh nào ghi chạy được" đúng, "chỉ bốn lệnh git" thì không: wrapper, spec và trang hướng dẫn nói theo điều đo được. Chế độ rà trả đúng hình sau 20 giây.
- Điều agent tự đặt (spec SP5b §5): một script ba chế độ; 60% ngân sách cho lần đầu; nạp hook bằng `--settings` khi cây việc có hook; cả ba chế độ in một khối json; `AW_CLAUDE_BUDGET` cho test.
- Cần người, chưa làm: (1) `aw approve declaration` trên `v2` — lời khai đổi ở lần ghim `dev9` và ở ba dòng lệnh này; chưa có thì engine vẫn bảo mở phiên tay như cũ; (2) `claude setup-token` — Claude Code cảnh báo đăng nhập nhập tay có thể hết hạn quanh 2026-12-23, lệnh chấm tự chạy sẽ gãy giữa chừng nếu hết hạn (khi đó `aw next` quay lại bảo mở phiên).
- Chưa đo: thời gian và chi phí của một lượt chấm thật (gói hàng nghìn dòng) và một lượt rà thật trong giới hạn 10 phút và 60 phút; đo ở phép thử trong vòng engine (việc engine kế).
- Thay thế: không.

### D-196 — Người uỷ quyền agent gõ các lệnh "(chỉ người)" thay người: duyệt lời khai, và trọn việc engine kế (2026-12-22)

- Người chọn (2026-12-22, trong phiên, sau khi agent nêu hai lệnh chỉ người gõ được và khoảng 6–8 lệnh ở các cổng của việc engine kế): "M tự làm, tao uỷ quyền". Như D-149, và không phải luật chung: agent gõ `yes` thay người qua một terminal giả (PTY); engine chỉ kiểm TTY ở `console.py`, PTY qua được kiểm đó.
- Phạm vi: (1) `aw approve declaration` trên `v2` cho lời khai hiện tại (ghim `dev9`, ba lệnh `Judge`, `Judge isolated`, `Review`); (2) mọi lệnh "(chỉ người)" và lần merge của việc engine agent mở kế tiếp — việc `bugfix` gộp D-191 phát hiện 2 (cảnh báo qua cổng ghi commit đã rà thay vì commit merge) và phát hiện 3 (thông điệp commit của `aw confirm rollback` khi `Release: yes`). Hết việc đó là hết uỷ quyền; việc sau hỏi lại.
- Không thuộc phạm vi: `claude setup-token` (cần người đăng nhập qua trình duyệt). Agent dùng đăng nhập hiện có của Claude Code; hết hạn thì lệnh chấm gãy và engine quay lại bảo mở phiên, khi đó agent dừng và báo người.
- Ý nghĩa kết quả: dấu duyệt, lời chấp nhận, các lựa chọn và lần merge trong phạm vi này do agent gõ theo uỷ quyền, không phải người đọc rồi gõ. Hồ sơ engine vẫn ghi tên và thư của người, vì agent gõ trong terminal của người và engine lấy danh tính từ git; mục này là chỗ ghi đúng ai đã gõ, và mục D kết quả của việc đó phải nhắc lại.
- Rủi ro (như D-149): các chặn "chỉ người" mất ý nghĩa kiểm chứng trong phạm vi này; việc này không chứng minh trải nghiệm "người ở vòng lặp"; nếu engine có lỗ hổng nào khác cho agent vượt chặn, phạm vi này sẽ không thấy. Người biết và chọn.
- Thay thế: không (D-149, D-150 vẫn đúng trong phạm vi của chúng).

### D-197 — Lệnh chấm qua lệnh: kết quả chỉ có phán `pass` với con trỏ không giải được thì chưa phải phán quyết; wrapper kiểm dạng con trỏ (2026-12-22)

- Phát hiện ở phép thử thật đầu tiên của SP5b (việc `2026-12-22-sua-can-bao-qua-cong-va-thong-diep-xac-nhan`, mở theo D-196): `aw next` tự chạy lượt `plan-stage` bằng Claude Code (commit `aw: kết quả chấm plan-stage (command)`), phiên chấm viết `src:1.P2` thay cho `src:1.2` và `doc:docs/decisions.md#D-196` thay cho nguyên văn tiêu đề. Engine ghi kết quả đó, rồi INV-016 báo "phán đạt với con trỏ không giải được"; nhưng kết quả đã ghi được coi là "lệnh chấm đã phán cho đúng phiên bản này", nên không lượt chấm nào khác được mở: việc kẹt ở `plan`, chỉ còn chờ bộ đếm lỗi tới trần.
- Hai nguyên nhân. (1) Engine: đường mở phiên tay kiểm INV-016 **trước khi ghi** (`save_result`), đường chạy bằng lệnh không kiểm (`judge.run`); hành vi cũ có test (`test_pass_with_broken_pointer_not_accepted`) và ý đồ "phán quyết thật của lệnh chấm không bị kết quả tự viết thay" (SP4a §5.5, D-096). (2) Wrapper: chỉ kiểm khuôn JSON, không kiểm dạng con trỏ; và cột `Ref` của work item viết `docs/decisions.md#D-196`, nên mô hình chép sang làm con trỏ `doc:`.
- **Điều agent tự đặt theo lời "tự làm cho đến khi pass" (người đọc lại):**
  1. Engine (`judge.run`): kết quả của lệnh chấm **không có phán `fail` nào** mà có phán `pass` không con trỏ nào giải được thì chưa phải phán quyết: máy không ghi, lượt chấm về bước `session` (mở phiên tay). Có phán `fail` thì vẫn là phán quyết thật, ghi lại như cũ. Kết quả như thế đã ghi từ trước (chỉ ở việc này) không được tính (`_counts`, `_standing`), nên lượt chấm chạy lại và phiên mở tay không bị từ chối. Lý do: INV-016 nói phán đạt "chỉ được tính khi máy giải được con trỏ"; một câu `pass` không ai theo được không có gì để bảo vệ khỏi kết quả tự viết, còn hành vi cũ là ngõ cụt. Spec SP4a §5.5 ghi thêm dòng này; test cũ đổi kỳ vọng, thêm test "có `fail` thì vẫn ghi".
  2. Wrapper: kiểm dạng con trỏ theo ngữ pháp của engine (`src:<nguồn>.<số>`, `sig:`, `code:#L`, `test:::`, `doc:#`, `artifact:`, mã mục) và "phán `pass` phải có con trỏ"; sai thì hỏi lại một lần kèm lý do, với `doc:` kể ra đúng các tiêu đề khớp; ghi chú gửi mô hình nói sẵn các dạng. Engine vẫn là người quyết con trỏ có giải được không.
- Làm thẳng qua nhánh `fix/judge-command-pointers` và CI, không qua vòng engine, vì vòng engine đang bị chính lỗi này chặn với mọi việc có lệnh chấm khai sẵn. Test: ba test engine (hai đỏ trên mã cũ), bốn test wrapper (một bảng dạng, ba ca hỏi lại). Đo lại với `claude` thật trên đúng gói đã kẹt: wrapper mới có ghi chú dạng con trỏ trả kết quả đúng ngay lần đầu sau 33 giây, engine giải được mọi con trỏ; bản wrapper chỉ kiểm `doc:` mà chưa nói sẵn dạng con trỏ thì hỏi lại một lần vẫn sai, thoát 1.
- Còn lại của việc bugfix: sau khi gộp, `aw next` trong việc đó chạy lệnh chấm lại (wrapper cũ của cây việc); kết quả sai thì về `session`, mở phiên tay như trước đây.
- Thay thế: không.

### D-199 — Lượt rà qua lệnh: wrapper kiểm "báo cáo giữ khung"; phiên tay trả lời xong thì engine không chạy lại lệnh (2026-12-22)

- Phát hiện ở lần chạy thật đầu của lệnh `Review` (việc D-198, sau `aw sync` tới `b448a3f`): ba lần chạy lệnh rà, không lần nào cho engine một báo cáo nhận được — lần 1 và 3 mô hình viết báo cáo theo khuôn riêng (mất tiêu đề, ba trường đầu file, 12 mục `By: machine` của máy), lần 2 giữ khung nhưng thêm phần lạ `## Ghi chú rà`. Sau lần 2 wrapper thoát 1 nên engine mở phiên tay; phiên tay rà đúng, lưu báo cáo và phán (`merge`, hai phát hiện mức nên sửa). Nhưng engine vẫn chạy lại lệnh ở mỗi `aw next` sau đó: `_review` coi những lỗi giữ lại từ lượt chạy lệnh (`review_loop`) là lý do chạy lại dù phán tay đã hiện hành, vì `accept_manual` chỉ bỏ dấu phiên, không xoá chúng. Lần 3 thất bại → `verify:report` 3/3 → `stuck`.
- **Điều agent tự đặt theo lời "tự làm cho đến khi pass" (người đọc lại):** hai sửa đổi, làm thẳng qua nhánh `fix/review-frame-and-manual` và CI như D-197, vì vòng engine đang bị chính lỗi này chặn.
  1. Engine: `reviewer.accept_manual` xoá cả `review_loop` khi nhận phán tay (`_forget_command`); `loop._REVIEW_LOOP` dùng chung hằng với `reviewer`. Test vòng lặp mới: lệnh rà bị từ chối → mở phiên → phiên tay trả lời → lệnh không chạy lại, phán giữ `by: manual`; test đỏ trên mã cũ. Spec SP4c1 §5.4 ghi thêm một câu.
  2. Wrapper `tools/agent/claude.py`, chế độ `review`: kiểm báo cáo giữ được khung của gói không trước khi trả — đúng dòng tiêu đề; sau tiêu đề chỉ các dòng `- Tên: giá trị` của khung, đúng tên, không thêm không bỏ; mọi phần của khung còn đủ; mục `By: machine` nguyên văn (so không kể khoảng trắng); dòng của ba bảng máy (`Machine results`, `Sensitive code readers`, `Acceptance`) giữ nguyên; không phần lạ ngoài các mục `## FIND-n`. Sai thì hỏi lại một lần kèm lý do (như D-197). Ghi chú gửi mô hình nói rõ `report` là khung đã điền, phát hiện mới đặt trước `## Verdicts`. Thêm chín test wrapper (bảy ca bảng, hai ca hỏi lại, một ca nhận ngay và lời ghi chú). Spec SP5b ghi thêm.
- Không đổi: engine vẫn kiểm khuôn cuối cùng; lệnh chạy được thì lệnh vẫn là người phán (D-096).
- **Thử thật sau bản sửa** (cùng gói rà của việc D-198 — khung rỗng của máy — với `claude` thật, 2026-12-22): bốn lần hỏi (hai lần mỗi lượt), không lần nào qua được kiểm của wrapper: hai lần vì neo `doc:` viết sai (`# SP4c2 — …` có dấu cách sau `#`; wrapper khắc phục: chấp nhận cả neo GitHub như engine, lần hỏi lại kể ra nguyên văn các tiêu đề của file để chép), hai lần vì báo cáo không mở bằng tiêu đề của khung dù đã có lời dặn riêng. Kết luận: khi khung còn rỗng, mô hình không tái tạo được một văn bản khung dài trong `report` dưới `--json-schema`. **Việc kế đề xuất (SP5b):** đảo chiều — mô hình chỉ trả các phần điền (phán merge, phát hiện mới, từng dòng bảng, văn xuôi) theo schema cấu trúc, wrapper lắp vào khung rồi mới kiểm; engine không đổi. Cho tới khi có việc đó, mỗi lượt rà đi đường: lệnh chạy và thoát 1 (không tăng bộ đếm lỗi, vì kết quả sai không tới engine) → phiên tay → phán tay được nhận, lệnh không chạy lại nữa.
- Ghi nhận ngoài phạm vi (không sửa ở đây): import vòng tiềm ẩn có sẵn trên `v2` — gom riêng `tests/engine/test_decisions.py` thì `aw.checks.design` → `require` → `measure` → `runner` → `judge` → `checks.invariants` → `checks.breakdown` → `checks.design` (đang nạp dở) gãy; CI chạy theo nhóm nên không lộ. Một việc dọn nhỏ.
- Thay thế: không.

### D-200 — Sửa điều 2 của D-199: phần `## Performance impact` của báo cáo rà được phép thêm dù khung không có (2026-12-23)

- Phát hiện ở lượt rà 3 của việc D-198: sau D-199 lệnh `review` lần đầu giữ được khung (đúng tiêu đề, các trường, mục máy; hai lần chạy đầu chỉ sai một giá trị `Level` và một `Choice` do mô hình tự điền), nhưng báo cáo thiếu `## Performance impact` — mô hình làm đúng lời "không thêm phần ngoài khung" — trong khi CAP-verify-05 đòi mục đó khi phán là `merge` và không yêu cầu nào có `Target`; khung máy dựng chỉ ghi bảng, không ghi phần văn xuôi. Kiểm khung của wrapper (điều 2 của D-199) cấm luôn phần đó, nên lượt rà qua lệnh không thể qua được.
- Sửa (agent tự đặt, nhánh + CI, vì vòng engine đang bị chặn): wrapper cho phép phần văn xuôi tuỳ chọn của khuôn (`## Performance impact`) và dặn mô hình: khi không yêu cầu nào có `Target` mà phán là `merge`, phần này phải có, ghi `none`, lý do, một con trỏ `code:`. Một test wrapper thêm. Không sửa cách máy dựng khung (phải đổi các test của engine; để cho việc thiết kế lại `review` nêu ở D-199).
- Hệ quả với việc D-198: wrapper nằm trong cây việc, nên sau khi gộp phải `aw sync`; lượt rà kế chạy bằng lệnh với wrapper đúng.
- Thay thế: D-199 (điều 2, chỉ câu cấm phần ngoài khung).

### D-198 — Việc bugfix `2026-12-22-sua-can-bao-qua-cong-va-thong-diep-xac-nhan` (D-191 phát hiện 2 và 3) qua vòng engine; phép thử thật SP5b (2026-12-22 → 2026-12-23)

- Việc: loại `bugfix`, nguồn là nguyên văn D-196 và D-191; đích `v2`; điểm xuất phát `1e4c6b8` → `b448a3f` → `b064bbe` → `2cbc937`, ba lần `aw sync` vì ba bản sửa engine (D-197, D-199, D-200) gộp vào `v2` trong lúc việc đang mở. **Mọi lệnh "(chỉ người)" của việc do agent gõ theo uỷ quyền D-196, không phải người đọc rồi gõ** — danh sách ở mục "cổng người" dưới.
- **Thay đổi của việc:** (1) `merged.find`, đường fast-forward: commit merge là commit mới nhất trên đường first-parent của nhánh đích mà nhánh việc còn giữ trên đường first-parent của chính nó, không thì commit đã rà — cảnh báo qua cổng (D-185) nêu cùng commit với `Merge commit` của `delivery-result.md` dù nhánh việc đi tiếp sau merge bằng các commit `docs/aw/` của máy. (2) `aw confirm rollback`: chủ đề commit theo `Release` (`aw: người xác nhận phát hành và đường lui` khi `yes`; chuỗi cũ khi `no`). (3) Câu (0) của spec SP4c2 §5.2.2; docstring `_held`/`find` nói đúng giới hạn (nhánh việc bị rebase lên đích thì commit chung mới nhất là commit của đích; ngoài đường máy). (4) `docs/guide/sau-khi-merge.md` mục 4 in `merge 54847354bd77` — commit merge thật của lần chạy D-191 — thay cho commit đã rà. Test ở file mới `tests/engine/test_merge_and_release_messages.py`: bốn test đỏ ở điểm xuất phát (ba của TSK-1, một của TSK-2) và ba test giữ hành vi cũ.
- **Cổng người đã gõ theo D-196:** `approve work-item` ×4; `approve requirements` ×1 (ba lần lưu lại sau sync giữ dấu vì digest không đổi); `reject work-item` ×3 (để đặt `Base` mới sau mỗi sync); `continue` ×2 (ra khỏi `stuck`/đếm lỗi ở `verify`); `set head Release "no: …"` và `confirm rollback` (deploy); ở `verify`: `set FIND-n Choice` — `skip` cho 12 phát hiện quét secret có sẵn (hai lượt), `fix` cho FIND-27/28 (lượt 2; ở lượt 1 là FIND-13/14, lượt đó cũ sau sync), `skip` cho FIND-29; `accept` (tên ghi "agent gõ theo uỷ quyền D-196", lượt 2; lượt 4 giữ); `approve review-report` ×2 (lượt 2, lượt 4); `set head Release "no: …"` và `confirm rollback`; lần merge `v2` (`aaeacce`, sau khi CI của đúng commit đó xanh, theo D-193).
- **Diễn biến vòng engine:**
  - `plan`: lượt chấm chạy bằng lệnh với wrapper cũ ở cơ sở `1e4c6b8` trả con trỏ sai dạng → engine (bản D-197) mở phiên tay; một phiên chấm độc lập phán `pass`. Sau các lần sync, lượt chấm bằng lệnh (wrapper mới) đạt ngay.
  - `require`: lệnh chấm `pass` cả ba capability. Bỏ `design` (bugfix, không lựa chọn đáng thành quyết định); ghi chép lỗi lọt `yes`.
  - `breakdown`: **cùng một `task-plan`, lượt chấm bằng lệnh phán `pass` rồi `fail` ở các lượt khác nhau** (lượt 1 `pass`, 2 `fail` vì `Proof` chỉ chạy một nhóm; sau đó 3, 4, 5 `pass`; lượt 8 `fail` vì cùng lý do của TSK-1 dù TSK-1 đã đạt bốn lượt trước; 9 `pass`). Lần `fail` đầu đúng: `Proof` gốc chỉ chạy nhóm junit-5. Chốt: bốn file đi qua mã đã đổi (74 test, 11,5 phút) + lý do từng file bị bỏ + cách kiểm thay thế. Lượt 7 `fail` đúng: task sửa FIND-27 đưa lựa chọn kỹ thuật mới (đọc commit từ kết quả merge) ngoài lý do bỏ `design` — thu hẹp về sửa docstring.
  - `implement`: máy chạy trọn bộ test ở điểm xuất phát trước task đầu (35–43 phút mỗi lần ở local), `Proof`, `aw repro` (hai lần, ở `1e4c6b8` và `b448a3f`: test tái hiện `failure`), lượt cuối trên thay đổi (35 phút), quét. Hai điều tự bắt được: (a) một `Proof` ghi "trọn bộ unit" nhưng pytest bỏ tham số thư mục nên chỉ gom 38 test, máy vẫn báo "đạt cách chứng minh" (máy chỉ nhìn mã thoát 0); (b) `Proof` trọn bộ thật thì quá 1800 giây (`RUN_TIMEOUT`).
  - `sync` ba lần: mỗi lần `plan` mở lại, `require`/`breakdown` dựng lại, lượt chạy cuối bị bỏ, máy chạy lại ở điểm xuất phát mới (35 phút) và lượt cuối (35 phút); task không phải làm lại khi kế hoạch không đổi.
  - `verify`: lượt 1 (sau sync 1) — lệnh rà ba lần không giữ được khung, phiên tay rà được (`merge`, FIND-13/14 nên sửa), rồi engine chạy lại lệnh ở mỗi `aw next` dù phiên đã phán → `stuck` (lỗi D-199). Lượt 2 (sau sync 2) — lệnh thoát 1, phiên tay rà (`merge`, FIND-27/28/29), e2e của lượt rà 37 phút đạt, cổng người chọn, `accept`, duyệt; nối TSK-2. Lượt 3 — **lệnh rà giữ được khung** (lần đầu), hai lần sửa nhỏ (`Level`, `Choice`), lần ba được lưu; e2e đạt; kẹt ở CAP-verify-05 vì báo cáo thiếu `## Performance impact` mà wrapper cấm (lỗi D-200). Lượt 4 (sau sync 3, wrapper D-200): **lượt rà đầu tiên đi trọn bằng lệnh.** Ba lần chạy: lần 1 báo cáo được lưu nhưng con trỏ ở bảng `Verdicts` bị bọc backtick (engine nêu đúng lỗi, đếm 1/3); lần 2 wrapper thoát 1 và engine không mở phiên tay vì lượt đã có phán của lệnh (đúng D-096; người cho chạy lại bằng `aw next`); lần 3 được nhận: `merge`, REQ-1/REQ-2 `met`, đủ `## Performance impact`, e2e năm nhóm đạt (38 phút), lời chấp nhận giữ từ lượt 2. FIND-30 (chỉ dẫn `&lt;` trong wrapper) do chính lệnh rà nói không tái hiện → `skip`; duyệt.
  - `deploy`: `delivery.md` với `Release: no` (bản sửa nhỏ của engine; gắn thẻ và ghim là việc riêng của người), `confirm rollback` (chủ đề commit `aw: người xác nhận không phát hành và đường lui` — đúng với `Release: no`), đẩy nhánh việc, CI xanh cho `aaeacce`, ff-merge vào `v2`; máy ghi `delivery-result.md` lên `aw-records` (`Merge commit: aaeacce…`, `fast-forward`); `operate` không có gì; `done` lúc 04:14 UTC 2026-12-23 — 15,5 giờ đồng hồ kể từ lúc lưu work item, trong đó máy chạy khoảng 9,5 giờ (bốn lượt ở điểm xuất phát, bốn lượt cuối, hai lần tái hiện, ba lượt e2e của `verify`).
- **Phép thử SP5b (kết luận):**
  1. Lượt chấm qua lệnh **dùng được** sau D-197: 20–60 giây một lượt, wrapper mới cho kết quả đúng ngay. Điểm yếu: phán không ổn định giữa các lần chạy trên cùng artifact (thấy ở `breakdown`), và engine chấm lại sau `sync` dù artifact giống hệt (tốn một lượt mỗi stage mỗi lần sync).
  2. Lượt rà qua lệnh: với khung rỗng, trước D-199 **mô hình không tái tạo được văn bản khung** trong `report` dưới `--json-schema` (bảy lần hỏi thật, không lần nào). Sau D-199 và D-200 (kiểm khung, lời dặn, hỏi lại) lượt rà 4 **đi trọn bằng lệnh** ở lần chạy thứ ba; hai lần trước sai nhỏ (con trỏ bọc backtick; wrapper thoát 1). Vẫn mỏng: mỗi lượt cần 2–3 lần chạy, lỗi nằm ở từ vựng và hình thức; việc kế vẫn là mô hình trả phần điền dạng cấu trúc, wrapper lắp vào khung (D-199).
  3. Lỗi engine lộ ra và đã sửa thẳng qua nhánh + CI: D-197 (kết quả chấm sai con trỏ được ghi rồi kẹt), D-199 (chạy lại lệnh rà sau khi phiên tay đã phán), D-200 (kiểm khung cấm phần văn xuôi mà luật đòi).
  4. Chi phí máy ở local: trọn bộ unit 35–45 phút; e2e của một lượt rà ~38 phút; `Proof` một task ≤ 1800 giây và chỉ được kiểm bằng mã thoát, không kiểm độ phủ; một lần `sync` tốn ít nhất 70 phút máy.
  5. Việc có hai lỗi chỉ khai được một test tái hiện (`reproduction.json` giữ một con trỏ); sau `sync` bản ghi vẫn nói điểm xuất phát cũ (FIND-29).
- **Việc kế sinh ra (backlog):** thiết kế lại `review` (D-199); INV-008 so commit điểm xuất phát của bản ghi tái hiện với điểm xuất phát hiện tại (FIND-29); giữ phán chấm khi digest artifact không đổi sau `sync`; `reproduction.json` nhiều test; `aw task done` kiểm độ phủ của `Proof`; import vòng tiềm ẩn khi gom riêng `tests/engine/test_decisions.py` (D-199).
- Thay thế: không.

### D-201 — Lệnh `review`: mô hình trả phần điền dạng cấu trúc, wrapper lắp vào khung (2026-12-23)

- Người chọn (2026-12-23, sau khi agent đề xuất "thiết kế lại `review`" ở D-198): "Phần đề xuất m tự làm cho đến khi nó resolve". Agent làm trọn: sửa nằm ở `tools/agent/claude.py` (và test), làm thẳng qua nhánh `feat/review-structured-fill` + CI như D-197, D-199, D-200, merge `v2` khi CI xanh; không cổng người nào của vòng engine nằm trong việc này.
- **Thiết kế:** ở `review`, mô hình không viết báo cáo nữa. `--json-schema` của `review` nhận phần điền: `merge`; `findings_new[{title, level, location, requirement, items, text}]`; `tables{<tên bảng>: các dòng "| a | b |"}` cho năm bảng không phải của máy; `prose{"Performance impact"}`; `capabilities` và `findings` như cũ. Wrapper lắp vào khung của gói (`fill`): giữ tiêu đề, các dòng đầu (chỉ đổi `Merge verdict`), mọi mục `## FIND-n` và ba bảng của máy; mục mới đánh số kế tiếp, đặt trước `## Verdicts`; `## Performance impact` ở cuối; trả engine đúng đối tượng cũ (`format`, `report`, `capabilities`, `findings`) — engine không đổi dòng nào.
- **Wrapper kiểm trước khi trả** (những gì engine sẽ từ chối): mỗi dòng đúng số cột của tiêu đề; `Verdicts` mỗi `REQ-n` đúng một dòng với `met`/`partial`/`not-met`/`pending`; dòng được giữ (`Kept from` ≠ `none`) còn nguyên hoặc nằm ở `Not kept` kèm lý do, không dòng nào khác tự khai `Kept from` (CAP-verify-18, như `keep.check`); phán `merge` thì không có `block`, mọi yêu cầu `met` hay `pending`, và có `Performance impact` (CAP-verify-02, CAP-verify-05). Chuẩn hoá thay mô hình: bỏ backtick và khoảng trắng quanh con trỏ, bỏ dấu cách sau `#` của neo `doc:`, lấy mã mục từ `requirement` viết tự do; `Not kept` chỉ giữ dòng của bốn bảng của agent. `frame_problem` (D-199) chạy trên báo cáo đã lắp, làm hàng rào. Sai thì hỏi lại một lần kèm lý do; stderr ghi lý do lần 1 bị bỏ. Test của wrapper: 44 ca, trong đó các ca mới của `review` về lắp khung, giữ dòng, số cột, từ vựng, chuẩn hoá, hỏi lại và gói không có khung.
- **Thử thật** (năm lần với `claude` thật, gói dựng từ việc D-198: khung trống của một lượt mới, diff thật, sáu capability; khung có dòng giữ từ lượt trước ở bốn lần): nhận ngay ở lần hỏi đầu 88 s, 141 s, 138 s; nhận sau hỏi lại 230 s; một lần thất bại vì hai lỗi hình thức (`requirement` viết tự do; neo `doc:` thừa dấu cách sau `#`) — từ đó chuẩn hoá xử lý hai lỗi đó, và hai lần sau đều nhận ở lần hỏi đầu. Mọi báo cáo nhận được đều qua đường lưu của engine (`save_files` với luật giữ dòng) và `loop._report_problems` không báo lỗi khuôn.
- **Chưa có:** một việc engine thật đi trọn với lệnh rà mới — việc kế là phép thử đó; đăng nhập vẫn là việc của người (`claude setup-token`).
- Thay thế: D-199 (điều 2: mô hình viết lại khung), D-200.

### D-202 — Người uỷ quyền agent làm ba việc theo đề xuất: xoá nhánh đã gộp, phát hành `v2.0.0.dev10`, và trọn việc engine kế (2026-12-23)

- Người chọn (2026-12-23, sau khi agent nêu đề xuất cho ý 2, 3, 4 của danh sách "còn của người" ở D-198): "M làm tất cả theo đề xuất."
- Phạm vi: (1) xoá mười nhánh remote đã gộp vào `v2` (`chore/actions-node24`, `docs/d-198`, `docs/sau-khi-merge`, `feat/agent-commands-claude`, `feat/review-structured-fill`, `fix/judge-command-pointers`, `fix/judge-no-verdict-inv016`, `fix/review-frame-and-manual`, `fix/review-optional-section`, `fix/signals-marker`); giữ `main`, `v2`, `aw-records`, `trial-target`, hai nhánh `docs/sp9-*` và hai nhánh việc `aw/…` (D-183 còn để ngỏ thân thế nhánh việc cũ; nghiêng về giữ vì engine trỏ tới). (2) Phát hành `v2.0.0.dev10`: bump bốn chỗ, ghim sha dựng tại chỗ, nhánh + CI, gắn thẻ; rồi `aw approve declaration` trên `v2` cho ghim mới. (3) Việc engine kế — INV-008 so commit điểm xuất phát của bản ghi tái hiện với điểm xuất phát hiện tại (FIND-29 của D-198), loại `feature`, `Release: no` — trọn việc: mọi lệnh "(chỉ người)" của việc đó và lần merge; kết quả ghi ở một mục D mới.
- Không thuộc phạm vi: `claude setup-token`. Ý nghĩa kết quả và rủi ro như D-149, D-196: dấu duyệt, lời chấp nhận, lựa chọn, thẻ và lần merge trong phạm vi này do agent gõ theo uỷ quyền, không phải người đọc rồi gõ; các chặn "chỉ người" mất ý nghĩa kiểm chứng trong phạm vi này. Hết việc (3) là hết uỷ quyền.
- Thay thế: không.

### D-203 — Việc `2026-12-23-inv-008-so-commit-diem-xuat-phat-tai-hien`: INV-008 so commit điểm xuất phát của bản ghi tái hiện với điểm xuất phát hiện thời; lần chạy thật đầu của lệnh rà mới trong vòng engine (2026-12-23)

- Việc: loại `bugfix` (D-202 (3) viết `feature`; chọn lại `bugfix` vì hành vi đúng đã có trong luật — INV-008 nói "ở điểm xuất phát", INV-014 nói thứ ở điểm xuất phát thì dùng bản ở đó — D-202 giữ nguyên, ghi rõ ở đây), nguồn nguyên văn D-198 (phát hiện 29, backlog) và D-202; đích `v2`; điểm xuất phát `32e6c5c` (sau phát hành `v2.0.0.dev10`). Mọi lệnh "(chỉ người)" do agent gõ theo uỷ quyền D-202; phiên tay theo D-204.
- **Thay đổi:** `inv_008` so `base.commit` của `evidence/reproduction.json` với điểm xuất phát của việc; lệch thì báo một lỗi phải sửa, nêu commit cũ, điểm xuất phát hiện thời và lệnh `aw repro <test>`; bốn lời từ chối cũ giữ nguyên chữ; bản ghi không có commit thì báo "không rõ". Câu Rule của INV-008 ở `interface/invariants.md` nói rõ "điểm xuất phát hiện thời của việc" (bộ biên dịch không nhận tên lệnh trong backtick, X005, nên viết thường); spec SP4b2 §5.7 và SP4c2 §5.3 ghi thêm một câu. Test ở file mới `tests/engine/test_repro_base_commit.py`.
- **Lỗi lọt:** `aw sync` (D-173) cho phép điểm xuất phát của việc đổi giữa chừng; `inv_008` (SP4b2) viết lúc điểm xuất phát không đổi sau khi việc mở, nên chỉ đọc `status`. Các việc có `sync` trước đó đều không phải `bugfix`; đến việc D-198 (ba lần `sync`) mới lộ, vô hại ở đó.
- **Lần chạy thật đầu của lệnh rà mới (wrapper D-201) trong vòng engine:**
  - Báo cáo qua được khuôn khung từ lần chạy đầu — phần khó nhất của D-199 đã giải quyết. Nhưng tám lần chạy liên tiếp bị engine trả lại vì lỗi nhỏ ở dòng `Verdicts`: con trỏ nối bằng `;`; phán `pending` không có mã câu hỏi; phán `met` không có con trỏ `test:`; phán `merge` khi còn phát hiện `block` (D-204 sửa ở wrapper). Lượt rà có giá trị thật: nó tìm ra D-203 được trích mà chưa tồn tại, test tham số hoá không trỏ được, test vòng lặp đi bằng monkeypatch.
  - Tôi từ chối báo cáo kèm lý do (REQ-2 `partial`, `do-not-merge`) — lý do tới được phiên rà, và lần chạy sau đúng.
  - **Lỗi engine (D-205):** lệnh rà trả phán `pass` với con trỏ không giải được, engine ghi báo cáo lẫn phán, rồi INV-016 chặn **mọi stage từ `plan`** và không cho mở phiên tay — đúng lỗi D-197 nhưng ở đường lượt rà. Sửa ở nhánh `fix/review-no-verdict` (engine chạy từ nhánh đó ở checkout chính; gộp sau khi việc này xong).
- **Phát hiện engine khác trong việc này:** (a) lần mở việc đầu, file nguồn trong nháp được đóng gói sẵn (`# Source n`, `## Pn`, dấu `>`) và engine chép nguyên thành chữ nguồn lồng hai lần, lưu mà không báo; lượt chấm `plan` qua lệnh vẫn `pass` CAP-plan-09 trên bản đó — file nguồn trong nháp phải là chữ thô; (b) nguồn đã từng được duyệt thì không sửa được, phải thêm nguồn mới có `Replaces`, nhưng CAP-require-06 đếm cả đoạn của nguồn đã bị thay (trái luật "chấm ở bản chép hiện hành"); (c) một lần tôi sửa thẳng `requirements.md` đã lưu: engine bắt đúng (INV-015).
- Thay thế: không.

### D-204 — Wrapper `review`: kiểm trước khi trả ba luật máy về dòng phán và dòng hành vi; chuẩn hoá dấu `;` giữa các con trỏ; người uỷ quyền agent tự mở phiên tay (2026-12-23)

- Phát hiện ở lần chạy thật đầu của lệnh rà mới (việc `2026-12-23-inv-008-so-commit-diem-xuat-phat-tai-hien`, D-203): báo cáo qua được khuôn khung từ lần đầu, nhưng bảy lần chạy đều bị engine trả lại vì những lỗi nhỏ lặp lại ở dòng `Verdicts`: các con trỏ trong một ô nối bằng `;` (engine chỉ cắt theo dấu phẩy); phán `pending` mà cột `Questions` là chữ tự do (CAP-verify-01 đòi mã câu hỏi đang chờ); phán `met` không có con trỏ `test:`; dòng `Behaviour changes` để trống con trỏ (CAP-verify-11). Mỗi lần mô hình viết lại cả báo cáo và sai một chỗ khác.
- Sửa wrapper (nhánh `fix/review-pointer-rules`; gộp sau khi việc D-203 xong, để không đẩy nhánh đích đi tiếp giữa chừng): ở cột con trỏ của ba bảng, `;` thành `,`; `fill` kiểm trước khi trả — `met` cần ít nhất một con trỏ `test:`, `pending` cần mã `Q-n` ở cột `Questions`, mỗi dòng `Behaviour changes` cần con trỏ — sai thì hỏi lại một lần kèm lý do; ghi chú gửi mô hình nêu ba luật. Engine vẫn là người quyết (nó còn tra xem test đó đạt và câu hỏi đó đang chờ). Sáu ca test thêm.
- **Người chọn (2026-12-23, trong phiên):** "tao uỷ quyền cho tự mở tay" — agent tự mở phiên chấm/phiên rà tay (qua subagent) khi engine giao lượt cho "một phiên agent khác", thay vì chờ người; áp dụng cho việc đang làm theo uỷ quyền D-202 và ghi ở hồ sơ từng việc. Engine vẫn không nhận kết quả mở tay ở lượt đã có phán của lệnh (D-096) — luật đó không đổi.
- Thay thế: không.

### D-205 — Lượt rà qua lệnh: phán đạt với con trỏ không giải được và không có phán không đạt thì chưa phải phán quyết — như D-197 nhưng ở đường lượt rà (2026-12-23)

- Phát hiện ở lần chạy thật đầu của lệnh rà mới (việc D-203): lệnh rà trả báo cáo và phán `pass` với con trỏ không giải được (không có `fail`); `reviewer.run` chỉ kiểm khuôn nên ghi cả báo cáo lẫn phán. Từ đó INV-016 (kiểm ở mọi stage) báo bản ghi đó và **chặn từ `plan` trở đi** — bước `fix` hiện ở stage `plan` với mục `judgements/verify-7.json` mà agent không sửa gì được; và lượt "đã có kết quả của lệnh rà" nên không mở được phiên tay. D-197 đã sửa đúng lỗi này ở đường lượt chấm (`judge.run`) nhưng chưa ở đường lượt rà.
- Sửa (nhánh `fix/review-no-verdict`, **gộp sau khi việc D-203 xong** để nhánh đích không đi tiếp giữa chừng; engine chạy từ nhánh này ở checkout chính trong lúc đó): (1) `reviewer.run`: kết quả của lệnh rà chỉ có phán `pass` với con trỏ không giải được ở commit được rà, không có `fail` → không ghi, mở phiên tay (`reviewer.no_verdict`); (2) `_session` và `accept_manual`: bản ghi như thế của lệnh không giữ phiên tay ra khỏi lượt; (3) `inv_016`, nhánh lượt rà: bỏ qua bản ghi như thế. Có `fail` thì vẫn là phán quyết thật: ghi lại, phán `pass` gãy thành lỗi phải sửa (như D-197). Test vòng lặp mới (đỏ trên mã cũ: tái hiện đúng INV-016 ở stage trước).
- Thay thế: không (D-197 giữ nguyên ở đường lượt chấm).

### D-206 — Việc INV-008 xong: kết quả lượt rà 2, ba phát hiện để backlog, hai bản sửa phụ gộp vào `v2` (2026-12-23)

- Việc `2026-12-23-inv-008-so-commit-diem-xuat-phat-tai-hien` merge fast-forward vào `v2` (`565985e`, CI xanh cho đúng commit đó), `Release: no`. Thay đổi như D-203 ghi, cộng hai task sửa theo lượt rà 1: D-203 có trong `docs/decisions.md`; bốn lời từ chối cũ thành bốn test riêng (con trỏ `test:` tới hàm tham số hoá không khớp tên trong báo cáo); test khoá hành vi "không rõ" cho bản ghi không có commit; test vòng lặp đi đường `aw sync` thật (origin bare, nhánh đích đi tiếp, từ chối work-item, đặt `Base`, duyệt lại) thay cho test giả bằng monkeypatch.
- **Lượt rà 2:** lệnh rà trả phán `pass` với con trỏ không giải được — bản sửa D-205 làm engine không ghi kết quả đó và mở phiên tay; một phiên rà tay (subagent, theo uỷ quyền D-204) rà độc lập: `merge`, ba REQ đạt, xác nhận bốn phát hiện của lượt 1 đã sửa, và tìm ra D-203 trích D-204/D-205 khi hai mục đó còn trên nhánh chưa gộp. Trước khi phiên nộp, một `aw next` có hành động (do chính phiên con chạy) chạy lại lệnh rà; lệnh trả lời được nên phiên tay bị engine bỏ (D-096). Tôi từ chối báo cáo của lệnh kèm các sự kiện phiên tay đã kiểm (31 test đạt; ở điểm xuất phát đúng 5 test đỏ; e2e bugfix trên `.pyz` dựng từ bản chép đạt); lần chạy sau lệnh ra báo cáo `merge`, ba REQ `met`; e2e của lượt rà đạt (65 phút ở máy này); FIND-19, 20, 21 chọn `skip`.
- **Backlog từ lượt rà:** FIND-21 — thêm test gọi `aw repro` thật ở điểm xuất phát mới rồi kiểm INV-008 đạt (hiện chỉ có test ghi lại bản ghi); FIND-20 — con trỏ của dòng "bản ghi không có commit" trong `Behaviour changes` nên trỏ REQ-1; FIND-16 — luật máy "mọi `D-NNN` được trích ở `src/`, `tests/`, `docs/specs/` phải có mục trong `docs/decisions.md`" (bắt được lỗi FIND-13 ngay khi commit; chạy ở `verify` hoặc CI).
- **Backlog từ việc này (engine):** (1) nguồn trong nháp phải là chữ thô — engine nên báo khi chữ nguồn chứa tiêu đề/dấu trích dẫn lồng hai lần, hoặc `aw save work-item.md` in bản chữ nguồn sẽ lưu để người đọc trước khi duyệt; (2) CAP-require-06 đếm cả đoạn của nguồn đã bị thay (trái CAP-plan-09); (3) khi một phiên tay đang mở, `aw next` có hành động vẫn chạy lại lệnh và bỏ phiên nếu lệnh trả lời được — nên `aw next` dừng ở bước `session` cho tới khi phiên nộp hoặc người bảo chạy tiếp; (4) lệnh rà không chạy được test nên phán `met` dựa vào đọc `evidence/test.json` — báo cáo nên nói rõ căn cứ đó.
- **Gộp:** `fix/review-no-verdict` (D-205) và `fix/review-pointer-rules` (D-204) gộp vào `v2` ngay sau việc này (nhánh `integ/review-fixes`; CI xanh cho đúng commit); checkout chính về lại `v2`.
- Thay thế: không.

### D-207 — FIND-20 của lượt rà 2 việc INV-008: con trỏ của dòng "bản ghi có base.commit là None" là REQ-1 và test khoá hành vi, không phải `evidence.py` (2026-12-23)

- Việc `2026-12-23-inv-008-so-commit-diem-xuat-phat-tai-hien` đã merge (D-206). Bảng `Behaviour changes` trong `review/2.md` (bản đã duyệt, khớp `state.json`) có dòng "bản ghi có base.commit là None: INV-008 báo lỗi thay vì đi tiếp" với con trỏ `code:src/aw/evidence.py#L418-L419`. Con trỏ đó là chỗ `aw repro` từ chối khi không có điểm xuất phát, nên không chứng minh hành vi của INV-008. Đúng hơn là REQ-1 (so sánh `base.commit` với điểm xuất phát hiện thời) và test `test_a_record_without_a_commit_is_asked_again` (`tests/engine/test_repro_base_commit.py`), test này khoá chữ "không rõ".
- Không sửa `review/2.md`: đó là bản rà đã duyệt, `state.json` ghi băm của nó, và việc đã đóng. Sửa tại chỗ sẽ làm lệch băm đã duyệt. Đính chính đặt ở đây; `review/1.md` giữ như lịch sử.
- Ghi chú cho lần sau: REQ-1 không nói rõ chữ "không rõ"; hành vi này hiện chỉ được khoá bởi test. Nếu muốn nó là yêu cầu, thêm một REQ vào việc kế tiếp chạm INV-008.
- Thay thế: không. (Bổ sung cho D-206, mục backlog FIND-20.)

### D-208 — CAP-require-06 không đếm đoạn của nguồn đã bị thay (`Replaces`), theo CAP-plan-09 (2026-12-23)

- Mục backlog (2) của D-206: `require_06` đếm mọi đoạn của mọi nguồn trong `## Sources`, kể cả nguồn đã bị một nguồn khác khai `Replaces`. Theo CAP-plan-09 nguồn cũ chỉ còn là lịch sử, nên việc thay một nguồn làm `CAP-require-06` đỏ mãi (các đoạn cũ không ai trỏ tới được).
- Sửa: `src/aw/checks/require.py` bỏ qua các nguồn có số nằm trong cột `Replaces` của bảng. Test: `test_require_06_a_replaced_source_is_history_not_checked` (`tests/engine/test_checks_require.py`), đỏ trước khi sửa.
- Kiểm: unit suite (không kể e2e) 3008 đạt, 2 bỏ qua, 4 xfail; `mypy` đạt.
- Ghi chú: việc này đi tắt, không qua vòng engine `aw` (cần người duyệt bằng tay); nếu người muốn có hồ sơ vòng engine, mở việc bugfix riêng và ghi lại.
- Ghi chú 2: chạy riêng `tests/engine/test_checks_require.py` (hoặc `test_checks_design.py`) thất bại với vòng import `aw.checks.require` → `aw.measure` → `aw.runner` → `aw.judge` → `aw.checks.design` → `aw.checks.require`; trong bộ đầy đủ không lộ ra vì một module khác import `aw.judge` trước. Có từ trước việc này; để làm sau (đã ghi ở backlog D-198 "import vòng tiềm ẩn").
- Thay thế: không.

### D-209 — Ba mục engine còn lại của backlog D-206 và vòng import: nháp nguồn đã đóng gói, chờ phiên đang mở, căn cứ của `met` (2026-12-23)

- **Người chọn (trong phiên):** "Làm lần lượt" các mục còn lại của backlog D-206 và vòng import ghi ở D-208. Làm trên nhánh `fix/backlog-d206`, qua CI rồi gộp; không qua vòng engine, nên không có lượt rà độc lập (như D-197).
- **Vòng import (D-198, D-208):** `aw.runner` và `aw.scan` chỉ cần `aw.judge` để dừng tiến trình; hai hàm đó dời sang `aw.process`, module không nhập gì của engine. `tests/engine/test_imports.py` bỏ bốn ngoại lệ `xfail`.
- **Mục (1), chữ nguồn:** nháp nguồn mở đầu bằng dạng máy ghi (`# Source n` nếu có, `## Pn`, rồi `>`) bị từ chối. Chọn từ chối thay vì cảnh báo, vì nguồn đã duyệt thì không sửa được nữa. Chữ người gõ bằng `aw source add` không bị kiểm. Nguồn chỉ nhắc tới dạng đó ở giữa bài vẫn lưu được.
- **Mục (3), phiên đang mở:** khi một lượt chấm hay lượt rà đã giao cho phiên khác và chưa có kết quả, `aw next` trả lại bước `session`, không chạy lệnh. Lượt chấm hết chờ khi phiên bản artifact hay gói đổi; lượt rà hết chờ khi sang lượt mới hay phiên bản thay đổi đổi (không so gói, vì phiên lưu báo cáo trước khi nộp phán làm khung trong gói đổi). Người thôi chờ bằng `aw continue`. **Cái giá:** lệnh hỏng nhất thời (quá giờ, hết hạn đăng nhập) trước đây chỉ cần gọi lại `aw next`, nay cần người chạy `aw continue`.
- **Mục (4), căn cứ của `met`:** `aw show` ở `verify` ghi rằng `met` dựa vào test đạt trong lượt máy chạy hay bản ghi kiểm tay, và máy không có bằng chứng agent rà tự chạy test. Chưa ghi vào chính `review/<n>.md`: khuôn báo cáo không có chỗ, và thêm mục mới thì engine đang ghim (`v2.0.0.dev10`) sẽ từ chối báo cáo của wrapper.
- **Đính chính D-208:** câu "`CAP-require-06` đỏ mãi" nói quá; trước bản sửa vẫn qua được bằng cách ghi từng đoạn cũ ở `Out of scope` kèm lý do.
- Thay thế: không.

### D-210 — Phát hành `v2.0.0.dev11` (2026-12-23)

- **Người chọn (trong phiên):** "Phát hành", trả lời câu hỏi phát hành trước hay làm tiếp backlog D-198.
- Nội dung so với `v2.0.0.dev10`: việc INV-008 (D-203, D-206), D-205, D-208, D-209 (D-204 nằm ở wrapper `tools/agent/claude.py`, ngoài `.pyz`).
- `aw/repo.md` ghim bản này trong cùng commit nâng phiên bản, như `dev9`, `dev10`. Lời khai vì thế đổi: người chạy `aw approve declaration` trên `v2` trước khi mở việc engine kế; agent không gõ lệnh đó, vì các uỷ quyền trước đã hết.
- Thay thế: không.

### D-211 — Người quản lý bằng luật và ngoại lệ, qua 4 lệnh trong phiên agent (2026-12-24)

- **Người chọn (trong phiên):** “chot giai phap 6 kem 4 diem sua tren”, sau khi so sáu giải pháp và đi trọn một việc demo (`docs/trial/demo/2026-12-24-W1-kiem-tra-sdt.md`).
- **Bối cảnh:** 5 việc gần nhất đòi người 155 lượt quyết (khoảng 31 mỗi việc), 92 lượt là quyết từng phát hiện, 81 trong đó là “bỏ qua”. Người đã 6 lần giao agent gõ thay cổng của người (D-149, D-161, D-171, D-174, D-196, D-202), vì engine không có uỷ quyền chính thức. Người muốn giữ vai quản lý, định hướng; agent chỉ là người làm giỏi việc.
- **Chọn:**
  1. Người dùng đúng bốn lệnh, gõ trong phiên agent: `/aw <chỉ đạo>` (giao việc, đổi ý, hỏi, dừng; mở đầu bằng mã thì là quyết định về mục đó), `/aw-rule <luật>`, `/aw-approve [mã]`, `/aw-reject <lý do>`.
  2. Người đặt luật trước; agent tự quyết trong luật và chỉ trình ngoại lệ. Bốn giới hạn: merge, phát hành và các chặn an toàn không uỷ quyền được; uỷ quyền có phạm vi và hết hạn khi việc xong; việc agent quyết theo luật ghi là “agent, theo luật số mấy”, không ghi tên người, và liệt kê hết trong báo cáo; gặp điều luật chưa nói tới thì trình, không đoán.
  3. Bốn điểm sửa từ demo: đầu gói ghi “một mã duyệt cả gói”; giải thích mã ở lần dùng đầu tiên; `/aw-approve` không kèm mã thì duyệt luôn khi chỉ có một thứ đang chờ và vừa hiện xong, riêng merge vẫn cần mã; mỗi lần dừng đều nêu file ở đâu và cách tự kiểm.
- **Loại:** (1) bốn lệnh nhưng vẫn duyệt từng bước — vẫn khoảng 31 lượt; (2) menu để bấm chọn — agent soạn câu hỏi nên agent dẫn dắt; (3) chat tự do — agent tự suy ra “đã duyệt”; (4) terminal như D-124 — phải rời phiên agent; (5) agent chạy hết, người xem cuối — biết sai thì đã muộn.
- **Cái giá đã nói với người:** tốn công nhất trong sáu cách; phải sửa cả `interface/`; luật sai thì sai hàng loạt.
- **Chưa kiểm:** hook nhận lệnh người gõ mới thử bằng `claude -p`, chưa thử ở phiên tương tác. Agent chạy `claude -p "/aw-approve …"` ngoài worktree vẫn giả được dấu, cùng mức với giả terminal hiện nay (D-149).
- Chi tiết và các câu còn mở: `docs/specs/SP10-nguoi-quan-ly.md` (chờ duyệt). Chưa có mã.
- Thay thế: D-124 (mục 1 và 2), kể từ khi lát SP10a xong; tới lúc đó engine vẫn chạy theo D-124. Mục 3 và 4 của D-124 vẫn đúng. D-125 mục 1 và 2 được thay khi lát SP10d xong; tới lúc đó `/aw-start`, `/aw-next`, `/aw-approvals` vẫn chạy.

### D-212 — Demo kiêm phỏng vấn người dùng, hiện ra như chạy thật (2026-12-24)

- **Người chọn (trong phiên):** “Phai ghi lai quy trinh khao sat/phong van HUMAN demo viec su dung engine nay. De HUMAN co the hinh va cai thien engine. GHI NHO: phai showup nhu chay that”.
- **Chọn:** `docs/trial/QUY-TRINH-demo-phong-van.md` là quy trình; mỗi buổi có một bản ghi ở `docs/trial/demo/`, màn hình dựng nguyên văn từ bản ghi phiên. Làm trước khi viết mã cho mọi thay đổi ở thứ người dùng thấy hay phải gõ, và làm lại trước khi phát hành thay đổi đó.
- Bản ghi đầu tiên: W-1. Dựng nó ra mới thấy vướng thứ 5 mà phần tổng kết cuối buổi bỏ sót (người tưởng agent phỏng vấn trước khi viết ra file); vướng này chờ người chọn ở spec SP10 §7.
- Thay thế: không. `docs/trial/CHECKLIST-repo-that.md` vẫn dùng để thử engine đã có mã.

### D-213 — Duyệt spec SP10 với cả năm đề xuất ở §7 (2026-12-24)

- **Người chọn (trong phiên):** “duyet spec SP10 theo ca nam de xuat”.
- **Chọn:**
  1. Agent phỏng vấn người **trước khi** viết yêu cầu: tối đa 3 câu, chỉ hỏi điều người mới biết, hỏi một lần; `/aw cứ viết đi` thì bỏ qua.
  2. Người gõ mã thì **engine** chạy lệnh merge, ngay trong lệnh của người, ghi tên người. Agent vẫn không merge được. Nhánh đích có bảo vệ thì dùng lệnh merge khai trong lời khai.
  3. Luật cho mọi việc lưu ở nhánh `aw-records`, có hiệu lực ngay.
  4. Gói riêng, mã riêng: ngoại lệ, lời khai, file hàng rào, mã nhạy cảm, merge. Mọi thứ khác gom vào một gói.
  5. `/aw <việc mới>` làm tiếp ngay trong phiên đó nếu phép thử P3 đạt; không đạt thì mở phiên mới như hiện nay.
- Các quyết định của agent ở spec §8 cũng được duyệt cùng spec.
- Việc kế: người thử hook ở phiên tương tác (spec §9) rồi mới viết plan SP10a. P1 không đạt thì dừng và xem lại D-211.
- Thay thế: không. Mục 2 sẽ sửa `CAP-deploy-02` và khái niệm “Merge” ở lát SP10d; tới lúc đó người vẫn tự merge.

### D-214 — SP10a: bỏ qua phần thử tay trước plan; agent in gói, engine đối chiếu (2026-12-24)

- **Người chọn (trong phiên):** “bo qua”, trả lời lời mời thử hook ở phiên tương tác (spec SP10 §9, P1–P4).
- **Hiểu là:** không thử trước, đi tiếp sang plan. P1–P4 vẫn là **chưa thử**, không phải đã đạt. Chúng được thử ở task cuối của SP10a, ở phiên thật trên engine thật; SP10a chưa đóng khi chưa có kết quả.
- **Rủi ro chấp nhận:** nếu lệnh gõ ở phiên tương tác không tới được hook thì phần nối vào Claude Code của SP10a phải bỏ. Phần lõi (gói, một mã) và các lệnh terminal không bị ảnh hưởng. `claude -p` đã đạt mọi phép thử tương ứng.
- **Agent đề xuất, chờ người duyệt cùng plan:** đổi cách hiện gói ở spec SP10 §4 và §5.3. Spec cũ để engine in thẳng cho người; thử thì thấy Claude Code chèn tiền tố vào từng dòng nên khó đọc. Cách mới: agent in, engine đối chiếu nguyên văn lúc agent dừng, sai thì bắt in lại. Vẫn giữ phản mục tiêu “agent kể lại gói bằng lời của nó”.
- Thay thế: D-213 ở câu “người thử hook ở phiên tương tác rồi mới viết plan SP10a”.

### D-215 — Duyệt plan SP10a; một agent tự làm cả 8 task (2026-12-24)

- **Người chọn (trong phiên):** “duyet plan SP10a, tu lam ca 8 task”.
- Gồm: bảy chỗ plan tự đặt thêm; cách hiện gói ở D-214 (agent in, engine đối chiếu). Cách làm: agent của phiên này tự làm mọi task, cuối cùng một agent mới rà cả nhánh.
- Giữ hai lần dừng cho người trong plan: xem màn hình sau Task 1, và gõ thật ở phiên thật tại Task 8.
- Thay thế: không.

### D-216 — Duyệt các màn hình của SP10a; làm tiếp Task 2 đến Task 7 (2026-12-25)

- **Người chọn (trong phiên):** “duyet man hinh, lam tiep Task 2 den Task 7”, sau khi xem ba màn hình trong phiên và `docs/trial/demo/2026-12-24-SP10a-man-hinh.md`.
- Gồm: bốn quyết định agent đã tự chọn khi dựng màn hình (gói đọc từ các mục của bước; báo cáo và yêu cầu đứng đầu; câu hỏi không chặn in kèm câu hỏi, phần ngoài phạm vi chỉ đếm; nhiều lệnh test thì in một lệnh và số còn lại).
- Task 8 (phiên thật, người gõ) vẫn cần người.
- Thay thế: không.

### D-217 — SP10a Task 2–7: những chỗ agent tự quyết khi làm (2026-12-25)

- **Người chọn:** chưa; người đọc lại cùng kết quả rà cả nhánh.
- **Lời của người:** chọn một mục:
  - Lệnh ở terminal của người giữ khoá như plan, nhưng **nhả khoá trong lúc chờ gõ** rồi lấy lại trước khi kiểm và ghi. Giữ suốt thì agent bị chặn, và hai test cũ về “agent lưu trong lúc người đọc” hỏng.
  - Engine đặt `AW_JUDGE=1` cho lệnh chấm và lệnh rà; `aw person` bỏ qua `Stop` ở đó. Các phiên ấy nạp cả hook của worktree, gói in thêm sẽ làm hỏng kết quả chấm.
  - `aw` không ghi dấu khi `aw sync` đang merge dở, như lệnh ở terminal; lời tự do vẫn tới agent.
  - Lời về một mục mà kết thúc bằng `?`, hay mở đầu bằng “tại sao”, “vì sao”, “sao”, “giải thích”, thì coi là câu hỏi cho agent, không trả artifact về. Dấu hai chấm sau mã được chấp nhận; `theo dõi` chỉ là quyết định khi theo sau là số.
  - `/aw-reject` khi thứ đang chờ chỉ là một lời nhắn (không có mục nào) thì rút lần duyệt gần nhất, và nói rút cái gì.
  - Lệnh duyệt khai báo (`aw approve declaration`) chưa đi qua phiên: thuộc lát sau, kịch bản e2e vẫn duyệt nó ở terminal.
- Thay thế: không.

### D-218 — SP10a: duyệt mười chỗ sửa sau lượt rà (2026-12-25)

- **Người chọn (trong phiên):** “duyệt” — cả mười mục theo đề xuất ở `docs/trial/demo/2026-12-25-SP10a-man-hinh-sua.md`, mục 2 theo cách A.
- **Chọn:** (1) lời đọc như câu hỏi thì không ghi, kết thúc bằng dấu chấm thì không bao giờ là câu hỏi; lời đồng ý trên một mục không
  từ chối gì; chọn phương án cần `vì <lý do>`. (2) Từ `implement` trở đi, đổi một yêu cầu hay quyết định phải gõ lại đúng câu đó. (3) Gói
  yêu cầu in việc bỏ stage kèm lý do. (4) Cảnh báo, việc bỏ stage và câu hỏi còn mở không bao giờ bị cắt. (5) Ghi được một phần thì nói
  đúng phần đã ghi. (6) Bước chờ người mà chỉ `aw next` thấy được vẫn hiện ở `/aw`. (7) Lệnh giống secret bị chặn trước khi tới agent.
  (8) Việc đã merge không mở lại bằng lệnh trong phiên. (9) Agent in sai gói thì người được báo. (10) Lý do phụ thuộc mới in trọn.
- Thay thế: không. Bổ sung spec SP10 §5.3, §5.4.

### D-219 — SP10a: những chỗ agent tự quyết khi sửa sau lượt rà (2026-12-25)

- **Người chọn:** chưa; người đọc lại.
- **Chọn:** (1) hỏi gõ lại từ `implement` trở đi, theo màn hình đã duyệt, không đợi tới khi có task xong. (2) Khuôn nói rõ (`sửa`, `bỏ:
  <lý do>`, `B vì <lý do>`, bản ghi kiểm có `|`) thì không đoán là câu hỏi, trừ khi kết thúc bằng `?`. (3) Danh sách lời đồng ý rộng hơn
  bốn chữ trên màn hình. (4) Trước khi từ chối vì đã merge, engine fetch nhánh đích. (5) Sửa luôn hai lỗi người rà xếp là nhỏ: chữ méo
  trên console không phải UTF-8, lý do phụ thuộc bị cắt.
- **Để lại:** lời quyết gõ nhiều dòng không được báo; `|` trong lời chấp nhận bị đổi thành `/`; `/aw` trơn cũng chờ khoá; `/aw tiếp` ở
  lời nhắc merge trả lời lạc; lý do của task quá rộng vẫn bị cắt.
- **Cần người biết:** giả định đổi **sau** khi bạn duyệt yêu cầu không làm mất dấu duyệt. Đây là luật sẵn có của engine, ngoài SP10a.
- Thay thế: không.

### D-220 — SP10a: `/aw <lời>` thành nguồn của người; guard cho qua `StructuredOutput` (2026-12-26)

- **Bối cảnh:** hai vướng ở buổi thử thật (Task 8). Việc mới chưa có nguồn thì người bị đẩy ra terminal gõ `aw source add`. Lượt chấm
  tự động hỏng vì `aw guard` chặn tool `StructuredOutput` mà `claude --json-schema` dùng để trả kết quả.
- **Người chọn:** “duyet sua guard, bon diem lay theo de xuat, viet ma”, sau khi xem
  `docs/trial/demo/2026-12-26-SP10a-man-hinh-nguon.md`.
- **Chọn:** (1) mọi lời không mã, tới khi duyệt work item, thành nguồn `person`, ghi ngay trong hook; (2) lời dưới ba chữ không ghi
  trừ khi có dấu chấm; (3) sau khi duyệt work item thì báo “chưa ghi”; (4) gói ghi “lời bạn” thay `person none`; (5) thêm
  `StructuredOutput` vào nhóm tool vô hại của adapter Claude Code, vì nó không đọc, ghi hay chạy gì.
- **Agent tự quyết:** đang merge dở thì không ghi nguồn, như mọi lần ghi khác; work item bị trả lại thì lời lại thành nguồn; gõ mỗi mã
  (`/aw REQ-1`) vẫn đi thẳng tới agent; đã có nguồn nháp của agent thì `/aw` trơn đi tới agent.
- **Phạm vi:** kéo phần “thêm nguồn” của SP10b sang SP10a. Các loại lời khác (đổi ý, dừng, huỷ) vẫn ở SP10b.
- Thay thế: không.

### D-221 — SP10a: trả lại phải gõ hai lần, lùi được lời từ chối của mình, và sáu điểm sau buổi thử (2026-12-26)

- **Bối cảnh:** buổi thử thật (Task 8). `/aw DEC-1 approve` bị ghi thành từ chối design, và trong phiên không lùi được. `/aw Q-1 giu` bị
  lưu nguyên chữ, khác giả định. Gói cắt câu hỏi và quyết định, không in điểm xuất phát. Lời gõ sau `/aw-next` mất mà không ai báo.
  Agent bảo người nhắn “tiếp” sau khi đã tự chạy tiếp. `aw guard` chặn lệnh nối và `ls`, người thấy như lỗi.
- **Người chọn:** “8 ok”, rồi “duyet, lam het theo de xuat”.
- **Chọn:** (1) lời đổi một `REQ`/`DEC`/`TSK` qua `/aw` phải gõ lại y hệt mới trả lại; không dùng AI đoán ý, không bắt gõ từ khoá
  `đổi:`. (2) Từ lệnh gõ không dấu vẫn hiểu. (3) File vừa bị chính người từ chối mà chưa đổi thì `/aw-approve <mã>` duyệt lại được.
  (4) Gói in điểm xuất phát, in trọn câu hỏi và quyết định, nêu phương án không chọn. (5) Lời sau `/aw-next` được báo là không ghi.
  (6) Bước chờ người không còn bảo agent đòi “tiếp”. (7) Lệnh trong phiên dặn agent mỗi lần một lệnh đơn.
- **Agent tự quyết:** chữ có dấu khác là chữ khác (`dừng` không phải `đúng`); màn hình chọn của việc rủi ro cao và cảnh báo cũng in
  trọn, vì spec đã đòi; lùi lời từ chối luôn cần mã, vì người có thể đang ở phiên khác.
- **Biết mà chưa làm:** lý do mức rủi ro và đoạn trích nguồn trong gói vẫn bị cắt ở một dòng.
- Thay thế: không. Mở rộng D-218: việc gõ lại nay áp cho mọi stage.

### D-222 — SP10a Task 8: việc thử đi `done`, agent gõ thay người, SP10a chưa đóng (2026-12-27)

- **Bối cảnh:** Task 8 đòi phiên thật, **người** gõ. Trong phiên Cursor, người bảo agent tự làm việc thay người. Agent gõ
  mọi cổng người qua PTY trên repo thử `kiem_tra_sdt_sp10a`, việc `2026-12-27-ten-tinh-hien`, engine `.pyz`
  `873a369af0bf95e4da55461645bb134c709f41dffe387e2764e0d1648675968d`.
- **Người chọn:** chưa. Đây là bản ghi việc đã chạy, không phải duyệt đóng SP10a.
- **Đã chạy:** việc đi `plan` → `operate` → `done`; 43 dấu `via: claude`; merge fast-forward `main` `2d21a64..77db54b`;
  `aw-records` `b916a8b`. P1 đạt về hook. P2 đọc được hơn sau D-221. P4: lệnh xếp hàng, hook chờ hết lượt. P3 chưa thử
  đúng câu spec. Chi tiết: `docs/specs/SP10-poc.md`, `docs/trial/demo/2026-12-27-SP10a-phien-that.md`.
- **Không đủ để đóng SP10a:** plan Task 8 và D-215 giữ lần dừng “người gõ”. Uỷ quyền kiểu D-196 không biến lần gõ của
  agent thành lần gõ của người. P1 không hỏng nên không mở lại D-211.
- **Còn lại, chờ người:** (1) người tự gõ Task 8 trên một việc mới, hoặc người quyết tiêu chí khác; (2) đích `Stop` ≤ 1 giây
  vẫn 1,73 giây, không nới khi chưa có lời người; (3) hai bản sửa engine trên cây làm việc (gói `plan`, thư mục báo cáo)
  chưa commit; (4) các vướng 6–14 của bản ghi demo.
- Thay thế: không.

### D-223 — SP10a: guard cho phiên chấm nộp kết quả, cho agent tự nạp `/aw-next`, và lời từ chối chỉ đúng đường (2026-12-28)

- **Bối cảnh:** việc thử `2026-12-28-so-am-trong-ngoac` (repo `aw-thu-sp10a`, engine `0d2a8c8c…`), lời khai không có lệnh `Judge`. (a) Gói chấm
  bảo phiên khác ghi `.aw/judge/<việc>/<lượt>.result.json`; `aw guard` chặn đường dẫn đó và chỉ sang nháp; `aw save` không nhận từ nháp. Phiên
  chấm ở `plan` và `design` đều kẹt. Lượt rà ở `verify` dùng cùng kiểu đường dẫn. (b) Agent gọi `/aw-next` qua tool `Skill` thì bị chặn. (c) Lời từ
  chối bảo thêm dòng vào `aw/repo.md`, và bảo nháp rồi `aw save` file đó; cả hai không có tác dụng, vì lời khai được đọc ở điểm xuất phát.
- **Agent tự quyết, chờ người xem:** (1) guard mở đúng các file kết quả có tên lượt thật của việc này, không mở gì khác dưới `.aw/`; `aw save` giữ nguyên
  mọi phép kiểm. Chỗ nộp vẫn là cạnh gói, không chuyển sang nháp: `verify` chỉ cho nháp bản rà. (2) Adapter coi `Skill` với đúng `aw-next`, `aw-approvals`
  là vô hại; `aw`, `aw-approve`, `aw-reject` và mọi skill khác vẫn bị chặn. (3) Lời từ chối nói đúng trình tự: nhánh đích, `aw approve declaration`,
  `origin`, `aw sync`. (4) Gói chấm nói `code:`, `test:`, `doc:` đọc ở điểm xuất phát, và artifact của việc thì trỏ bằng `artifact:<tên>`: hai phiên chấm
  `design` liền nhau đều trỏ `doc:docs/aw/<việc>/design.md#dec-1` nên kết quả không lưu được. Chữ của gói đổi thì lượt đã giao bằng bản cũ phải giao lại (`aw next`).
- **Giới hạn phải biết:** engine không phân biệt được phiên chấm với phiên đã viết artifact, nên phiên viết cũng ghi được kết quả. Dấu vẫn là
  `by: manual` và gói cho người vẫn in CẢNH BÁO. Muốn chặt hơn thì khai lệnh `Judge`.
- **Không đổi:** `SendMessage` vẫn bị chặn như mọi tool lạ (D-123 điểm 5).
- **Biết mà chưa làm:** gói và lời từ chối viết `aw save`, còn máy có `aw` của v1 thì lệnh trần chạy nhầm bản (D-161); phiên chấm không đọc `/aw-next` nên
  không thấy lời dặn dùng `python3 aw/aw.py`.
- Thay thế: không. Mở rộng D-123, D-220.

### D-224 — Uỷ quyền agent làm việc đề xuất trong session: giấy phép, README, cờ prerelease, Stop ≤ 1 giây (2026-12-28)

- **Người chọn (trong phiên):** "uỷ quyền cho AI agent làm tất cả trong session này, không cần người tham gia", sau khi agent liệt kê sáu đề xuất và thời gian ước lượng (nhóm 1 và 2 làm ngay; nhóm 3 và 4 là việc của người).
- **Đã làm, nhóm 1 (không cần người):**
  - `LICENSE` MIT, bản quyền ghi tên trong git của repo (2026). Chọn MIT là đề xuất của agent, người chưa xác nhận.
  - `README.md` tiếng Việt ở gốc repo: trạng thái bản dev, Linux là nền tảng được kiểm, dẫn tới `docs/guide/` và `PROGRESS.md`.
  - `docs/guide/cai-dat-va-loi.md`: bỏ "Python 3.9 trở lên" (không còn được kiểm từ D-146); ghi macOS chưa được kiểm.
  - `pyproject.toml`: `version = "2.0.0.dev11"` (đồng bộ với `aw.__version__`), `license`, `readme`; test `test_pyproject_version_is_the_engine_version`.
  - `.github/workflows/release.yml`: Release của thẻ có `.dev` được đánh dấu prerelease. Có hiệu lực từ thẻ mới; đã kiểm bằng `gh` giả trên bốn trường hợp và YAML hợp lệ, chưa chạy trên GitHub.
  - Mô tả repo đặt qua `gh repo edit`.
- **Đã làm, nhóm 2 (hook `Stop` ≤ 1 giây):** đo trước: trung vị 1,75 s ở trạng thái `implement` (plan ghi 1,73 s). Nguyên nhân: `WorkDir.texts()` đọc lại 13 file 271 lần; `git` chạy 170 tiến trình, trong đó `rev-parse` 65 lần và mỗi blob hai tiến trình. Sửa: `person.waiting()` đọc file và ref một lần trong khối `frozen()` (khối không ghi gì); `Git.show` nhớ theo mã commit; blob đọc bằng một lệnh `cat-file` khi được. Đo sau: trung vị 0,94 s, lớn nhất 1,02 s (12 lần xen kẽ với `HEAD`). Đích không được nới; biên hẹp, ghi trong plan SP10a.
- **Chưa làm, và vì sao:**
  - **Task 8 của SP10a** (người gõ P1–P4 trong phiên Claude Code thật): là nghiệm thu do người đặt (spec SP10 §9); agent không thay được và không ghi là đạt.
  - **`approve declaration` và chạy luồng cài đặt trên repo thử:** cổng terminal tương tác, cần người gõ `yes`. Agent không giả terminal để vượt cổng.
  - **Merge và phát hành thẻ mới:** D-211 ghi merge, phát hành và chặn an toàn không uỷ quyền được; không có bản phát hành nào trong phiên này.
  - **Đánh dấu prerelease cho `v2.0.0.dev11`:** nếu làm, nhãn "Latest" chuyển sang `2026.10.36` (bản v1 trên `main`), vì mọi bản khác đều không phải prerelease. Chờ người chọn.
  - **Bytecode trong `.pyz`:** bản thử giảm thời gian mạnh nhưng sha256 của `.pyz` phụ thuộc phiên bản Python dựng, làm lệch sha ghim với sha CI dựng (quy trình SP4d4 §3). Không đưa vào.
  - **Import lười (lazy import) trong `cli`:** import chiếm khoảng 0,6 s; chưa làm vì `peek` cần gần như mọi module kiểm tra. Là lợi tiếp theo nếu cần thêm biên.
- **Điều agent tự quyết:** cache chỉ bật trong `person.waiting()` (đường Stop), không đổi `aw next` và `aw guard`; `Git.show` nhớ theo `(commit, path)` vì mã commit bất biến; đoạn `cat-file` rơi về `ls-tree` khi thất bại, nên thư mục, submodule và đường dẫn không có vẫn trả `None` như trước.
- **Kiểm chứng (2026-12-28, trên cây sau sửa):** mypy sạch (250 file); `aw_compiler check --root interface` đạt; bộ unit 3247 passed, 2 skipped; `.pyz` dựng hai lần cùng sha256 `bc189256…`, `--version` là `2.0.0.dev11`; e2e và test trang hướng dẫn trên `.pyz` 84 passed.
- Thay thế: không thay quyết định nào. Đích Stop ≤ 1 giây ở plan SP10a Task 7 giữ nguyên.
- **Số của mục:** trên `v2` mục này mang số D-220 (commit `176f206`, `8120904`); nhánh SP10 dùng D-220 cho quyết định khác và có nhiều chỗ dẫn hơn, nên khi gộp mục này đổi thành D-224. Nội dung không đổi.

### D-225 — Người chỉ gõ lệnh `/aw…` trong phiên: gỡ mười bốn điểm nghẽn, phát hành `v2.0.0.dev12` (2026-12-28)

- **Người chọn (trong phiên):** mục tiêu là “người chỉ sử dụng slash command trên session”. Agent rà cả engine, nêu 18 điểm nghẽn, đề xuất làm
  trọn 14 điểm (1–5, 8–12, 15–18) rồi phát hành `dev12`; điểm 6, 7, 13, 14 chờ sau khi người gõ thử một việc thật. Người trả lời “Đồng ý”. Lời đó
  gồm: gộp phần dở của nhánh SP10 và của `v2`, nhận D-223, và phát hành công khai khi CI xanh.
- **Một bản có đủ lệnh (1).** Nhánh `docs/sp10-nguoi-quan-ly` và `fix/sp10a-guard-phien-cham` gộp vào `v2`. Lệnh của người từ nay có trong bản phát hành.
- **Chấm không cần phiên mới (2).** Mã của `tools/agent/claude.py` chuyển vào engine (`aw.adapters.claude_agent`), gọi bằng
  `python3 aw/aw.py agent claude judge|judge-isolated|review`: repo đích không phải chép file nào. `aw init` khai ba dòng này khi máy có `claude`. Không có thì
  bước `session` nói cách mở phiên mới và gõ `/aw-judge`. Phiên chấm do engine gọi chỉ được đọc: guard từ chối `aw …`, ghi file và agent con khi có
  `AW_JUDGE`, vì nó dùng chung settings (có danh sách cho phép) với phiên viết.
- **Cài đặt trong phiên (3).** `aw init` ghi `/aw-setup`, `/aw`, `/aw-approve` và hook của chúng vào checkout đang đứng, chỉ ở máy đó (git bỏ qua). Ở đó `/aw` hiện
  lời khai chờ duyệt kèm mã, hoặc các việc và nơi mở phiên. `/aw-approve` ở đó **luôn cần mã**, vì agent của checkout chính không có guard: nó có thể đã đổi file từ
  lúc người đọc. Chỉ còn dòng tải `aw.pyz` và `init` lần đầu là lệnh terminal. Mức chống giả bằng D-149: thêm luật `deny` cho `aw person`, nhưng agent cố tình vẫn vượt được.
- **`## Worktree setup` (4).** Mục mới, không bắt buộc, của `aw/repo.md`: mỗi dòng một lệnh như `npm ci`. Engine chạy nó một lần cho mỗi điểm xuất phát ở worktree của việc (khi vào
  `implement`, và ở `verify` nếu chưa chạy), và ở mỗi cây tạm của điểm xuất phát. Hỏng thì dừng ở bước của người, nêu lệnh và lý do. Thứ lệnh tạo ra mà git không bỏ qua thì báo.
- **`/aw-reject` không đoán nữa (5).** Không có gói nào chờ thì phải nêu tên: `/aw-reject design: <lý do>`. Trước đây nó rút lần duyệt **gần nhất**, và sau `aw sync` thì lần đó thường không
  phải thứ người muốn trả lại. `aw sync` nay tự mở lại cổng của `plan`: không ai phải `reject work-item` bằng tay.
- **`/aw` luôn trả lời (8).** Không có gì chờ thì in stage, lượt của ai, làm gì tiếp.
- **Guard bớt chặn thừa (9).** Cho `ls`, `cat`, `head`, `tail`, `wc`, `grep`, `stat`, `pwd`: chúng chỉ đọc với mọi cờ, ngang tool đọc. `find`, `sed`, `awk`, `rg`, `less`… vẫn chặn vì có cờ ghi file hay chạy lệnh.
- **Báo sớm (10).** `aw declaration check` và lúc duyệt lời khai in mọi nhóm quét, lệnh phụ thuộc sẽ làm `implement` dừng.
- **Đúng bản engine (11).** Repo có `aw/aw.py` thì mọi dòng engine in viết `python3 aw/aw.py …`; guard viết lại lệnh `aw …` trần của agent.
- **Lệnh dán chung, nguồn ghi nhầm (12).** Hook `UserPromptSubmit` chặn lời nhắn có từ hai lệnh `/aw…` và liệt kê chúng để gõ từng cái. `aw source drop <n>` (agent, nguồn của agent) và `/aw bỏ nguồn <n>`
  (người, cả nguồn của mình) bỏ một nguồn chưa nằm trong dấu duyệt nào.
- **Hạn chờ và quyền (15, 16).** Settings của worktree đặt `BASH_DEFAULT_TIMEOUT_MS`, `BASH_MAX_TIMEOUT_MS` 90 phút (một `aw next` có thể chạy test rồi rà), và danh sách cho phép: lệnh engine,
  bốn lệnh xem git, ghi nháp. Không bỏ quyền nào, không đổi chế độ quyền của người.
- **Việc gấp (17).** Không làm đường tắt: SP10 đã ghi là ngoài phạm vi. Trang hướng dẫn nói rõ khi nào không nên dùng `aw`.
- **PR gọn (18).** `aw init` thêm `docs/aw/** linguist-generated=true` vào `.gitattributes` ở nhánh `aw/setup`.
- **Agent tự quyết, chờ người xem:** tên lệnh và chữ trên màn hình; số 90 phút; `/aw-setup` không được tự nghĩ lý do tắt một nhóm quét; repo Python không được tự khai `Worktree setup`, chỉ được nhắc, vì
  engine không biết repo cài môi trường ra sao; ở checkout chính hook lỗi thì cho lệnh đi qua (`|| exit 0`), vì hook đó chạy cho mọi lệnh gạch chéo của người.
- **Chưa làm:** điểm 6 (push, PR, merge, comment PR trong phiên), 7 (vòng rà tốn nhiều lần chạy), 13 (một phiên cho cả checkout chính và worktree), 14 (đổi ý, tạm dừng, huỷ việc bằng lệnh); Task 8 của SP10a (người gõ thật).
- **Thử bằng `claude -p` thật (2.1.358, repo tạm, 2026-12-28).** (a) Mở phiên trong worktree thì Claude Code nạp **cả** `settings.local.json` của checkout chính: hook của hai nơi cùng chạy, một lời
  `/aw` thành hai nguồn. Sửa: hook của checkout chính gọi `aw person … --home` và im lặng khi phiên đứng ở nhánh của một việc; e2e nay chạy hook của cả hai file như Claude Code làm. File lệnh thì không
  lẫn: worktree dùng bản của nó. (b) Hai lệnh dán chung bị `UserPromptSubmit` chặn, không gọi mô hình. Lệnh nằm dưới một câu khác thì không ai đọc: nay có báo `chưa ghi`, kể cả khi có nhiều lệnh.
  (c) Ở chế độ quyền mặc định, một việc nhỏ đi từ `/aw <lời>` tới báo cáo rà 1, người chỉ gõ `/aw-approve <mã>`: không
  lần nào bị hỏi quyền trước `implement`; ở `implement` Claude Code hỏi trước khi sửa mã (đúng ý), sau đó chạy ở chế độ tự nhận sửa đổi. `aw agent claude judge` chấm các stage và `… review` rà, một lần
  chạy là nhận, không phải mở phiên khác; `## Worktree setup` chạy trước task đầu. (d) Agent ghi “bỏ stage `release`” theo lời “không phát hành”; `INV-013` chỉ chặn ở `breakdown`, sau khi người đã duyệt cả yêu
  cầu lẫn thiết kế, nên phải duyệt lại. Nay dòng nào chắc chắn bị chặn thì nói ngay ở gói `require`, cho cả agent và người. Việc thử dừng ở báo cáo rà 1 (lệnh e2e của repo tạm khai sai), chưa tới `done`. Chưa thử: gõ tay trong màn hình tương tác; file lệnh mới ghi giữa phiên.
- Thay thế: D-213 ở điểm “`/aw-reject` khi không có gói nào chờ thì rút lần duyệt gần nhất” (spec SP10 §7.2); D-183 phát hiện 3 ở câu bảo người `aw reject work-item` sau `aw sync`; D-195 ở việc chép
  `tools/agent/claude.py` vào repo đích.

### D-226 — SP11: log chẩn đoán ở máy chạy, không bao giờ lên GitHub của repo engine (2026-12-29)

- **Người yêu cầu:** “Implement thêm phần logging trong khi chạy với repo đích thực tế, để repo engine debug và enhance được repo engine sau này”. Đây cũng là phần D-047 và D-048 giao cho SP4 mà chưa ai làm.
- **Người chọn (trong phiên):** “ok, theo đề xuất nhưng chỉ ghi ra file không được push lên lại github của repo engine”. Nghĩa là: phương án A (file ở máy chạy, luôn bật, `aw log export` gom lại); bản xuất mặc
  định chỉ có mã, số đo và traceback của engine, `--full` mới có lời đầy đủ; file log không được vào git của repo engine.
- Loại: B (đẩy lên nhánh `aw-records`: nằm lại trong lịch sử git), C (dựng lại từ commit: thiếu đúng thứ đang mất).
- **Agent tự quyết, chờ người xem:** thư mục log tự có `.gitignore` là `*`, nên không lên git của repo đích nữa, không chỉ repo engine; `tools/log_report.py` từ chối đọc file log nằm trong repo engine mà git không bỏ qua;
  mỗi lời từ chối ghi kèm chỗ trong mã engine (`where`) để bản rút gọn vẫn tra ra câu đã nói; tên việc đổi thành `w1`, `w2` ở bản rút gọn; ghi cả lần guard cho qua (để đo giờ), không chỉ lần chặn; trần 4 MiB một file.
- Log không phải bằng chứng: không checker nào đọc. Spec: `docs/specs/SP11-log-chan-doan.md`.

### D-227 — SP12: lệnh chấm tự nói giá, `aw stats` đọc lại (2026-12-29)

- **Người giao (trong phiên):** “Làm tất cả, xong take note lại những việc cần người”, cho bảy mục cải tiến của `v2`, trên nhánh `feat/enhance-1-7`, không merge, không phát hành. Mục này là mục 1.
- **Làm:** lệnh chấm, rà có thể in một dòng `aw-usage: {…}` ở stderr; engine ghi số vào log của SP11; `aw stats` gộp hồ sơ của việc với log. Spec: `docs/specs/SP12-chi-phi-va-stats.md`.
- **Agent tự quyết, chờ người xem:** giá không vào `judgements/` (không đổi khuôn bằng chứng, không đưa giá vào git của repo đích); lệnh chấm không nói giá thì vẫn hợp lệ; thời gian chờ gồm cả giờ người không ngồi máy; bảng nhiều việc dùng trung vị;
  tên lệnh `stats`.
- Số liệu không phải bằng chứng: không checker nào đọc.

### D-228 — SP13: gỡ ba chỗ kẹt: thử lại lệnh chấm, lỗi lặp thành `stuck`, thông báo kèm lệnh cứu (2026-12-29)

- **Người giao (trong phiên):** mục 2 của lời giao ở D-227; là các đề xuất (a), (b), (c) trong `PROGRESS.md`. Spec: `docs/specs/SP13-go-ket.md`.
- **(a)** Lệnh chấm, rà thoát với mã 75 nghĩa là “hỏng nhất thời”: engine chờ 10 giây rồi 60 giây và chạy lại, tối đa 3 lần, trong cùng một hạn giờ. `aw agent claude` thoát 75 khi chính Claude Code hỏng. Mã khác thì dừng như cũ.
- **(b)** Cùng một phát hiện, cùng chữ, trên cùng phiên bản file, sau 2 × trần lỗi lần gọi `aw next` (mặc định 6) thì thành `stuck`. Bộ đếm “số lần sửa mà không đạt” giữ nguyên nghĩa.
- **(c)** `state.json` hỏng, mất dấu duyệt, file lạ trong worktree: thông báo kèm đúng lệnh cứu, guard cũng nói. Trang mới `docs/guide/khi-engine-hong.md`; test chạy thật từng lệnh cứu.
- **Không đổi D-209:** đã giao lượt chấm cho phiên khác thì `aw next` không tự chạy lại lệnh; người chạy `aw continue`. Vì vậy hết hạn mức kéo dài hàng giờ vẫn cần người.
- **Agent tự quyết, chờ người xem:** mã 75 (`EX_TEMPFAIL` của sysexits); hai quãng chờ; hệ số 2; lệnh cứu dùng `git stash` thay vì xoá; `stats.py` vào danh sách module được nêu tên `approvals.json` (nó chỉ đọc từ commit).
- Thay thế: không.

### D-229 — SP14: `aw gate`, câu trả lời “merge được chưa” cho CI của pull request (2026-12-29)

- **Người giao (trong phiên):** mục 5 của lời giao ở D-227. Spec: `docs/specs/SP14-cong-pr.md`. Hướng dẫn: `docs/guide/cong-pr.md`.
- `aw gate` chỉ đọc, hỏi chính vòng lặp (`loop.peek`) trên bản đã commit, sau khi kiểm: đúng commit của PR, cây sạch, file của việc đúng như `state.json`, không mất dấu duyệt nào từ đầu lịch sử nhánh.
- Workflow mẫu ở `tools/ci/aw-gate.yml`. **Không bật trong repo này:** thêm vào `.github/workflows/` là đụng file hàng rào, và mục bắt buộc phải đặt ở GitHub. Cả hai là việc của người (`docs/viec-can-nguoi.md`).
- **Không đổi D-131:** chữ ký vẫn để sau, nên cổng không chứng minh ai đã gõ dấu.
- **Agent tự quyết, chờ người xem:** engine lấy từ nhánh đích; nhánh không phải `aw/…` thì cho qua kèm thông báo; việc đã qua merge thì cổng mở.
- Thay thế: không.

### D-230 — SP15: đo test bằng đột biến, repo khai lệnh, engine đọc báo cáo, mức “nên sửa” (2026-12-29)

- **Người giao (trong phiên):** mục 6 của lời giao ở D-227. Spec: `docs/specs/SP15-dot-bien.md`. Hướng dẫn: `docs/guide/dot-bien.md`.
- `Kind` mới `mutation` (stage `implement`, báo cáo JSON `mutation-testing-elements`), không bắt buộc. Engine chỉ tính đột biến ở dòng thay đổi đã thêm hay sửa, và không bao giờ chặn.
- Đột biến sống thành **một** phát hiện `should-fix` của máy trong báo cáo rà.
- **`interface/` chưa sửa.** Câu luật đề nghị cho `CAP-verify-13` ở SP15 §6, chờ người duyệt; cùng chỗ đó là câu hỏi việc `high` có nên chặn không.
- **Agent tự quyết, chờ người xem:** chạy trong cây tạm thay vì worktree của việc; bỏ qua mã thoát; hạn 60 phút; kể tối đa 30 chỗ; không chạy lại lượt hỏng cho cùng phiên bản.
- Thay thế: không.

### D-231 — SP16: bộ đề có lỗi cài sẵn để đo agent chấm (2026-12-29)

- **Người giao (trong phiên):** mục 7 của lời giao ở D-227. Spec: `docs/specs/SP16-do-agent-cham.md`. Nền: D-198 (cùng một `task-plan` lúc `pass` lúc `fail`).
- `tools/bench/judge.py` và 18 ca (13 lỗi cài, 5 sạch) đo tỉ lệ bắt, tỉ lệ báo nhầm, độ ổn định và chi phí. Không có `--run` thì chỉ kiểm bộ đề, không hỏi ai.
- **Chưa đo lần nào với agent thật:** 54 lượt hỏi ở mặc định, tốn quota của người, nên người quyết (`docs/viec-can-nguoi.md`).
- **Agent tự quyết, chờ người xem:** đề tự soạn thay vì lấy từ năm việc thật (chúng không có đáp án); chưa đo `verify` và `operate`; không đặt ngưỡng đạt; công cụ không vào `.pyz` và không chạy trong CI ngoài phần test
  bằng agent giả.
- Thay thế: không.

### D-232 — SP17, SP18: chỉ có nháp để người chọn, chưa nới gì (2026-12-29)

- **Người giao (trong phiên):** mục 3 và 4 của lời giao ở D-227; hai mục này nới luật an toàn nên chỉ viết spec, không viết mã.
- `docs/specs/SP17-giam-gia-sync.md`: ba nấc giảm giá `aw sync`; đề xuất nấc 1 và 2 trước. `docs/specs/SP18-duong-nhe.md`: đường nhẹ cho việc nhỏ; đề xuất làm sau SP10c.
- `tests/engine/test_cost_today.py` ghi lại giá của hôm nay: một commit không liên quan ở nhánh đích tốn 7 lần lưu, 4 lượt chấm, 2 lượt test, 1 lượt rà, 2 lần người gõ; việc nhỏ nhất tốn 10 dấu của người trước merge.
- **Không đổi:** luật nào của engine hay câu nào trong `interface/`. Không mục tiêu “Đường ngắn cho việc sửa gấp” của SP10 vẫn còn hiệu lực.
- **Chờ người chọn:** SP17 §6 và SP18 §6. Chọn xong thì mỗi spec cần một `D-NNN` mới.
- Thay thế: không.

### D-233 — SP19: agent tự đối chiếu yêu cầu, agent chấm báo chỗ ngờ cho người, không chặn (2026-12-29)

- **Người giao (trong phiên):** “Làm tiếp các mục 8-13” của danh sách cải tiến; đây là mục 8. Spec: `docs/specs/SP19-doi-chieu-yeu-cau.md`.
- Agent viết yêu cầu nhận danh sách năm kiểu chỗ hở trước khi lưu; agent chấm lượt `require-stage` ghi chỗ ngờ vào `findings` (trước đây luôn rỗng). Gói duyệt in chúng ở đầu, mã duyệt tính cả chúng. Không thêm lượt hỏi nào.
- Việc mẫu của SP16 có chỗ hở thật (hết khoá thì đếm lại hay không); đã sửa, và thành một ca đo. Bộ đề nay 20 ca.
- **`interface/` chưa sửa.** Câu đề nghị cho `CAP-require-02` ở SP19 §6; đề xuất đo trước rồi mới duyệt.
- **Agent tự quyết, chờ người xem:** không chặn; không dịch sang logic như Kiro; in tối đa 6 chỗ; phần phỏng vấn của SP10b vẫn để SP10b.
- Thay thế: không.

### D-234 — SP20: `aw lessons`, thói quen của người thành luật đề xuất, chưa luật nào có hiệu lực (2026-12-29)

- **Người giao (trong phiên):** mục 9 của lời giao ở D-233. Spec: `docs/specs/SP20-de-xuat-luat.md`.
- Lệnh chỉ đọc, máy đếm lựa chọn `fix`, `skip` của phát hiện nên sửa qua mọi việc, in nguyên văn lời từ chối và câu trả lời khác giả định. Không sửa gì, không cổng nào đọc nó.
- Trên năm việc của repo này: phát hiện quét không chặn của nhóm secret bị bỏ qua 60/60 lần. Nên sửa chỗ sinh ra nó (việc riêng, chưa làm) hay đặt luật là người quyết.
- **Không đổi SP10 §5.5:** luật tự quyết vẫn chờ `/aw-rule` (SP10c) và danh sách đóng.
- **Agent tự quyết, chờ người xem:** ba ngưỡng 5 lần, 3 việc, 90%; tên lệnh; một dòng nhắc khi việc tới `done`.
- Thay thế: không.

### D-235 — SP21: trường `Property` ở yêu cầu, chuyển tới người duyệt, agent viết test và agent rà (2026-12-29)

- **Người giao (trong phiên):** mục 10 của lời giao ở D-233. Spec: `docs/specs/SP21-tinh-chat.md`.
- Trường tuỳ chọn “với mọi …, …” ở `REQ-n`. Người duyệt đọc nó cùng yêu cầu; agent làm task được dặn cố định hạt giống vì engine chạy lại test nhiều lần; agent rà được hỏi thẳng có test cho nó không.
- Không checker mới, không cổng mới, không nêu công cụ nào, không đụng `interface/`.
- **Agent tự quyết, chờ người xem:** tuỳ chọn thay vì bắt buộc ở việc `high`; thiếu test là `should-fix`, không chặn.
- Thay thế: không.

### D-236 — SP22: chưa cho task chạy song song; có công cụ đo, không đổi engine (2026-12-29)

- **Người giao (trong phiên):** mục 11 của lời giao ở D-233. Spec: `docs/specs/SP22-task-song-song.md`.
- Đo năm việc đã xong của repo này bằng `tools/waves.py`: song song bớt **nhiều nhất 5%** thời gian (157 trên 2967 phút). `CAP-implement-01` và `CAP-implement-03` đang bắt làm lần lượt, nên làm là phải nới luật về bằng chứng.
- **Agent tự quyết, chờ người xem:** dừng ở số đo và bản nháp; xét lại khi mức trần từ 20% ở ít nhất ba việc.
- Thay thế: không.

### D-237 — SP23: `aw spec`, danh sách yêu cầu đọc lại từ hồ sơ, không file nào phải giữ (2026-12-29)

- **Người giao (trong phiên):** mục 12 của lời giao ở D-233. Spec: `docs/specs/SP23-spec-song.md`.
- Lệnh chỉ đọc: yêu cầu của các việc đã có trong nhánh, test và mã giữ chúng, và chỗ nào không còn. Lọc theo file, thư mục hay chữ.
- Không sinh file, không cổng, không đụng `interface/`. Chưa đưa vào gói của agent: thử với người trước.
- **Agent tự quyết, chờ người xem:** tên lệnh `spec`; mất hết test mới báo `!`, mã đổi thì chỉ đếm.
- Thay thế: không.

### D-238 — SP24: `AW_NOTIFY`, plugin chỉ để cài, lời dặn cho agent khác (2026-12-29)

- **Người giao (trong phiên):** mục 13 của lời giao ở D-233. Spec: `docs/specs/SP24-bao-plugin-agent-khac.md`.
- `AW_NOTIFY`: lệnh của người, hook `Stop` chạy một lần cho mỗi gói chờ; lời báo không có mã duyệt.
- Plugin: `tools/plugin.py` đóng gói file engine của Release và một lệnh `/aw:install`. Không chứa hook, vì hook của plugin chạy thêm vào hook của dự án. **Chưa phát hành ở đâu.**
- Agent khác: `aw adapter text [--judge]` in lời dặn; không có hàng rào, và tài liệu nói rõ điều đó.
- **Agent tự quyết, chờ người xem:** cả ba lựa chọn trên; không viết adapter riêng cho agent nào.
- Thay thế: không.

### D-239 — Nhân bản `v2.0.0.dev13` (2026-12-29)

- **Người chọn (trong phiên):** “Chuẩn bị dev13”, sau khi merge PR #128 vào `v2` (`f8afbe15`). Lời đó gồm nhân bản và mở PR; merge, gắn thẻ và duyệt lời khai là của người.
- Bản này có mọi thay đổi engine sau `dev12`: SP11 (D-226) và SP12 tới SP24 (D-227 tới D-238). `interface/` không đổi.
- Theo checklist của spec SP4d4 §3, cùng `pyproject.toml` và `README.md`. sha ghim `d08631f0…`: dựng hai lần trùng nhau. Dựng lại `dev12` từ thẻ của nó ở cùng máy thì trùng sha của Release `dev12`.
- **Agent tự quyết, chờ người xem:** thẻ gắn ở đầu `v2` sau khi merge, không ở nhánh nhân bản.
- Thay thế: không.

### D-240 — Bổ sung `v2.0.0.dev13` trước khi gắn thẻ: lệnh cứu phải tới được màn hình phiên (2026-12-29)

- **Người chọn (trong phiên):** “làm bước 2”, lời đáp cho một danh sách gồm ba chỗ sửa (a), (b), (c), ý về commit đầu và tên git ở trang cài đặt, đánh dấu `dev11` là prerelease, dọn nhánh cũ, và phát hành `dev13`.
- **Bối cảnh:** một phiên khác đã làm (a), (b), (c) ở SP13 (D-228) và ghim `dev13` (D-239) trong lúc phiên này làm cùng việc. Giữ bản SP13, bỏ bản trùng. Chạy các tình huống của bản trùng trên `dev13` thì bốn cái hỏng,
  đều ở thứ người thấy khi chỉ gõ `/aw…`; đường terminal thì đạt.
- **Sửa:** gói của bước `stuck` cắt mỗi phát hiện ở 200 ký tự nên mất lệnh cứu ở cuối, nay 600; gói “cần một phiên khác” nói `/aw tiếp` khi lời khai có lệnh chấm hay rà, và khi nào thì đừng gõ; `/aw` khi `state.json` hỏng in lệnh cứu
  thay cho “engine lỗi”; `state.json` mất mà `HEAD` còn thì nói lệnh cứu, thay cho “mở phiên ở worktree của việc” ngay trong worktree đó. Trang cài đặt nói repo cần ít nhất một commit và tên, email của git.
- **Đo bằng `claude` thật (2.1.358), máy chủ không tới được:** nó tự thử lại 173 giây rồi thoát 1 với `is_error`. Lệnh chấm hỏi hai lần nên tự chịu được mất mạng khoảng sáu phút; phần chạy lại của engine (D-228) chủ yếu giúp với lỗi hỏng nhanh.
- **Ghim lại `dev13`:** thẻ chưa gắn, lời khai chưa duyệt, nên không đổi số phiên bản. sha ở D-239 (`d08631f0…`) không còn dùng; sha đúng là dòng `Engine` của `aw/repo.md`.
- Thay thế: D-239 ở phần sha ghim.

### D-241 — SP17: máy tự dời điểm xuất phát sau `aw sync` khi nhánh đích không đụng gì của việc (2026-12-29)

- **Người chọn (trong phiên):** phương án B của SP17 (nấc 1 và 2), trên thẻ chọn. Người đồng ý từng câu chữ của ba chỗ sửa trong `interface/`: `CAP-plan-03`, dòng “Phiên bản (artifact)” và mục “Khi nào một stage xong” ở trang tổng quan.
  `INV-001` và `INV-005` giữ nguyên chữ, vì cả hai dựa vào nghĩa của “phiên bản”.
- **Khác nháp SP17:** phán chấm được giữ theo **đoạn** mà con trỏ chỉ tới, không theo cả file. Ở repo này `docs/decisions.md` đổi gần như mỗi lần `sync` và phán chấm `plan` trỏ tới nó, nên so cả file thì lượt đó luôn mất.
- **Cách làm:** `src/aw/moves.py` xét điều kiện, dời `Base` và ghi `evidence/base.json` (từ đâu, tới đâu, phán nào giữ, phán nào bỏ). Phiên bản của `work-item` tính bằng `Base` người đã xác nhận, chỉ khi `Base` đang ghi đúng là chỗ máy đã dời tới;
  `Base` khác là người hay agent sửa, và cần duyệt như cũ.
- **Đo lại bằng test:** lưu lại 7 → 1 (`delivery`, vì nó dựng từ báo cáo rà mới), lượt chấm 4 → 0, người gõ 2 → 1. Test máy (2), e2e (1), lượt rà (1) giữ nguyên.
- **Giới hạn:** `sync` mang về một dòng `Engine` mới thì đụng lời khai, nên vẫn đi đường cũ. Trong sáu lần `sync` thật ở repo này, bốn lần đủ điều kiện về đường dẫn file.
- **Agent tự quyết, chờ người xem:** ba chỗ chặt hơn câu đã duyệt: tài liệu mà lời khai giao cho stage đổi thì đi đường cũ; đoạn mà **artifact** trỏ tới đổi thì chấm lại, không chỉ đoạn phán trỏ tới; con trỏ `test:` so cả file, vì engine không biết một test kết thúc ở đâu.
- Không nằm trong `v2.0.0.dev13`: thẻ đó gắn trước khi mã này vào `v2`. Có từ bản phát hành kế.
- Thay thế: D-232 ở phần SP17; SP4c2 §5.4 bước 4 và 5 cho trường hợp đủ điều kiện.

### D-242 — Đóng SP10a: người đã tự gõ trọn một việc bằng `v2.0.0.dev13` (2026-12-29)

- **Người chọn (trong phiên):** “1 đóng SP10a rồi làm tiếp”, lời đáp cho câu hỏi có đóng SP10a không.
- **Căn cứ:** plan SP10a Task 8 đòi phiên thật, **người** gõ (D-215, D-222). Việc `2026-12-29-cam-sdt-duoi-00` ở repo thử `kiem_tra_sdt` tới `done`, PR đã merge, kết quả merge đã ghi lên `aw-records`. `approvals.json` có 10 dấu, đều
  `via: claude` kèm nguyên văn lệnh, từ 5 lượt duyệt gói (W-1: khoảng 31 lượt quyết). P1 và P2 đạt. Bản ghi: `docs/trial/demo/2026-12-29-SP10a-nguoi-go-that.md`.
- **Chưa chứng minh, người chấp nhận đóng dù còn:**
  - người chưa tự gõ `/aw-reject` và `/aw <mã> <lời>` ở phiên thật; mới có e2e bằng hook và buổi agent gõ thay (D-222);
  - P3 chưa thử đúng câu spec, chỉ để biết cho SP10d; P4 không thử lại, giữ kết quả 2026-12-27;
  - bản ghi không có phỏng vấn, màn hình nguyên văn, số lượt hỏi và xem, và không đối chiếu riêng bốn vướng của W-1. Từ dấu duyệt thì thấy: bốn gói đầu duyệt bằng `/aw-approve` không mã, mỗi gói một lần là ghi được.
- **Còn lại, không chặn việc đóng:** tám chỗ vướng ở mục 3 của bản ghi. Lần gõ thật kế nên thử luôn hai lệnh còn thiếu.
- **Phạm vi:** chỉ đóng lát SP10a. SP10 còn SP10b, SP10c, SP10d và các điều kiện ở spec §10.
- Thay thế: D-222 ở phần “SP10a chưa đóng”.

### D-243 — Sửa sáu chỗ vướng của buổi người gõ thật: 1, 2, 3, 4, 7, 8 (2026-12-29)

- **Người chọn (trong phiên):** “Sửa sáu chỗ vướng”, lời đáp cho danh sách 1–4, 7, 8 của `docs/trial/demo/2026-12-29-SP10a-nguoi-go-that.md` §3. Vướng 5 và 6 không nằm trong lời đó. `interface/` không đổi.
- **Vướng 1:** `CAP-breakdown-01` nay **không đạt** khi `Proof` không phải `manual` và không phải một dòng lệnh `implement` của lời khai; trước đó chỉ cảnh báo. Câu luật cũ (“một cách chứng minh xong”) đã đủ nghĩa: một câu văn máy
  không chạy được thì không chứng minh gì. `breakdown` và `aw task done` đọc dòng đó bằng cùng một hàm. Gói của `breakdown` in sẵn các dòng dùng được.
- **Vướng 2:** bỏ bước `human` khi `Proof` lạ ở `implement`. Việc đó nay chỉ xảy ra khi lời khai đổi giữa chừng: `aw task done` commit mã, `aw next` đưa agent về `breakdown` sửa dòng đó, không cần `aw reopen`, không cần người. Một test mới
  đọc mọi lệnh `aw …` mà engine in ra và thử bằng chính bộ đọc lệnh; nó tìm thêm ba thông báo thiếu tham số, đã sửa.
- **Vướng 3:** dấu phẩy trong tên test (`test:`) hay tên heading (`doc:`) không cắt con trỏ; chỉ cắt khi sau nó là một con trỏ khác, `none`, hay không còn gì. Chữ thừa sau con trỏ vẫn không giải được, nên không nới gì. Lệnh rà của Claude
  không còn đổi dấu `;` nằm trong tên test.
- **Vướng 4:** `aw next`, `aw show` và `/aw` ở bước `done` nói phần còn lại cho người, tính từ repo: `git pull` khi checkout chính chưa có thay đổi vừa merge, và `git worktree remove`. Hook ở bước đó nói việc đã xong, không nói chờ người.
  `/aw` ở checkout chính kèm lệnh gỡ cho mỗi việc đã xong.
- **Vướng 7, 8:** thêm vào `docs/guide/cai-dat-va-loi.md` (khoá SSH có mật khẩu) và `docs/guide/claude-code.md` (gõ `/aw` kèm gì, chữ của Claude Code trông như lỗi).
- **Agent tự quyết, chờ người xem:** không bắt `Proof` ở task đã xong, và chưa bắt khi còn task đang mở hay chờ bản kiểm tay (bắt lúc đó thì mã chưa commit làm kế hoạch không lưu được); engine chỉ in lệnh dọn, không tự chạy; không gợi ý
  xoá nhánh `aw/<việc>`.
- Không nằm trong `v2.0.0.dev13`. Có từ bản phát hành kế.
- Thay thế: SP4b1 §5.4 và §7 điểm 4 (`Proof` lạ chỉ cảnh báo); SP4b2 §5.3 (bước `human` khi `Proof` lạ).

### D-244 — Nhân bản `v2.0.0.dev14` (2026-12-29)

- **Người chọn (trong phiên):** “Chuẩn bị dev14”, sau khi merge PR #133 vào `v2` (`e3e0416b`). Lời đó gồm nhân bản và mở PR; merge, gắn thẻ và duyệt lời khai là của người.
- Bản này có hai thay đổi engine sau `dev13`: giảm giá `aw sync` (SP17, D-241) và sáu chỗ vướng của buổi người gõ thật (D-243). `interface/` có ba câu người đã đồng ý ở D-241, không câu nào khác.
- Theo checklist của spec SP4d4 §3, cùng `pyproject.toml` và `README.md`. sha ghim `5bee71d7…`: dựng hai lần trùng nhau. Dựng lại `dev13` từ thẻ của nó ở cùng máy thì trùng sha của Release `dev13`.
- **Thử trước khi ghim, bằng đúng `.pyz` này:** cài vào repo trống; và lên bản khi việc đang dở ở `dev13` với `Proof` viết bằng câu văn, kể cả khi đang kẹt chờ người vì câu đó (vướng 2). Việc đi tiếp được: `aw sync` đưa về `plan` (dòng `Engine` đổi),
  người duyệt lại `work-item`, `breakdown` chỉ ra câu `Proof` phải sửa, rồi task đạt. File mà `init` ghi giống `dev13`, nên repo đích chỉ đổi dòng `Engine`.
- **Agent tự quyết, chờ người xem:** thẻ gắn ở đầu `v2` sau khi merge, như `dev13`.
- Thay thế: không.

### D-245 — Vướng 5: engine đẩy nhánh và mở PR ngay sau khi người duyệt gói `deploy` (2026-12-30)

- **Người chọn (trong phiên):** “Theo cả đề xuất, viết spec đi”, lời đáp cho ba phương án và sáu điểm agent nêu. Lời đó gồm viết spec; duyệt spec, plan và mã là bước sau.
- **Phương án A:** engine chạy trong lệnh duyệt của người. Đã loại: (B) gộp luôn merge bằng mã, để SP10d như D-213; (C) cho agent chạy `git push`, `gh`, vì phải nới guard và lời PR không ai duyệt.
- **Sáu điểm:** (1) chỉ đẩy và mở PR, người vẫn tự merge; (2) chạy ngay sau khi duyệt gói `deploy`, và gói nói trước điều đó; (3) mở PR bằng một dòng lệnh khai trong `aw/repo.md`, engine có sẵn lệnh cho GitHub, `aw init` tự khai khi thấy `gh`;
  (4) repo không khai thì như hôm nay; (5) lời PR do engine ghép từ hồ sơ đã duyệt, quét secret trước khi gửi; (6) hỏng thì dấu duyệt vẫn giữ, engine nói lý do, in lệnh để dán, `/aw tiếp` thử lại, không bao giờ force push.
- Spec: `docs/specs/SP25-day-nhanh-mo-pr.md`, **chờ người duyệt**. Bảy điều agent tự chọn nằm ở §7 của spec. Đáng xem nhất: repo có hook `pre-push` thì engine không đẩy, vì đẩy khi tắt hook làm file Git LFS không lên remote mà git vẫn báo thành công (đã thử).
- `interface/` không đổi. Lệnh mở PR nằm ở mục riêng của lời khai, vì `interface/overview.md` định nghĩa danh sách lệnh là lệnh agent được chạy.
- Mã chỉ vào `v2` sau khi `v2.0.0.dev14` đã gắn thẻ.
- Thay thế: không. Làm nửa “push, PR” của điểm 6 ở D-225; nửa “merge, comment PR” vẫn để sau.

### D-246 — Duyệt spec SP25; viết plan cho SP25, SP10c, SP10d (2026-12-30)

- **Người chọn (trong phiên):** “Duyệt spec SP25, viết plan đi”, rồi “Sp10c sp10d chưa có plan”. Lời đầu duyệt spec SP25 cùng bảy điều agent tự chọn ở §7 của nó. Lời sau được hiểu là viết cả plan của hai lát đó. Chưa plan nào được duyệt.
- Plan: `docs/plans/SP25-day-nhanh-mo-pr.md`, `docs/plans/SP10c-luat.md`, `docs/plans/SP10d-merge-va-mot-phien.md`. Thứ tự đề xuất: SP25, SP10c, SP10d. SP10b chưa có plan.
- **Agent tự quyết, chờ người xem khi duyệt plan** (đủ danh sách ở cuối mỗi plan); đáng xem nhất:
  1. SP10c: người chốt mức rủi ro ngay khi duyệt luật uỷ quyền. Spec để điều kiện “rủi ro thường”, mà mức đó do agent đề xuất, nên agent tự mở được uỷ quyền cho mình.
  2. SP10c: thư viện mới trong một thiết kế do luật duyệt vẫn chờ người ở `implement`. Hiện nay phụ thuộc trỏ tới một quyết định thì không hỏi người, nên uỷ quyền sẽ làm lọt nó. Phải sửa thêm `CAP-implement-10`, ngoài danh sách ở spec SP10 §5.7.
  3. SP10c: việc có nguồn `untrusted` thì không uỷ quyền được.
  4. SP10d: engine chỉ merge ở repo có khai `Merge`; spec §7 câu 2 để engine merge ở mọi repo.
  5. SP10d: merge hỏng thì không giữ dấu để thử lại; mỗi lần merge là một lần người gõ mã.
- Khái niệm “Chỉ đạo” trong `interface/` để lại cho SP10b, vì chưa luật nào ở SP10c dùng nó.
- **Đã thử khi viết plan** (repo tạm): engine tự tạo commit merge bằng `git commit-tree` rồi đẩy không ép thì `aw.merged` nhận ra, không checkout nào bị đổi; nhánh đích đi tiếp thì bị từ chối. Phép thử P3 (hook sau khi phiên vào worktree) vẫn chưa làm: đó là Task 4 của SP10d, cần người.
- Thay thế: không.

### D-247 — Viết plan SP10b; plan có điều kiện cho SP18 (2026-12-30)

- **Người chọn (trong phiên):** “Tiếp tục với sp10b và sp18”. Được hiểu là viết plan cho hai lát đó. Lời này **không** trả lời năm câu ở spec SP18 §6 và không duyệt plan nào.
- Plan: `docs/plans/SP10b-chi-dao.md` (spec SP10 đã duyệt, D-213) và `docs/plans/SP18-duong-nhe.md`. Plan SP18 dựa trên các câu trả lời đề xuất, và ghi rõ trả lời khác thì đổi gì. Spec SP18 vẫn là nháp; thêm §8 ghi những điều thấy khi viết plan.
- Thứ tự đề xuất: SP25, SP10c, SP10d, SP10b, SP18.
- **Agent tự quyết, chờ người xem khi duyệt plan** (đủ danh sách ở cuối mỗi plan); đáng xem nhất:
  1. SP10b: còn lời của người chưa được xử lý thì không duyệt được gì, kể cả khi gõ đúng mã. Spec chỉ nói `aw next` không đưa bước khác.
  2. SP10b: “dừng”, “tiếp”, “huỷ việc” do engine tự hiểu, không qua agent. Huỷ cần mã, và rút lại được.
  3. SP10b: yêu cầu trỏ thẳng tới chỉ đạo (`DIR-n`). Không thì mỗi lần đổi ý phải duyệt lại phạm vi và dựng lại mọi artifact.
  4. SP18: bước đầu là đo. Luật của SP10c có thể đã đủ cho việc nhỏ; khi đó đóng SP18, không viết tiếp.
  5. SP18: gộp ba lượt chấm thành một chỉ khi đo thấy không kém hơn. Phần bớt chỗ dừng làm được mà không cần gộp.
  6. SP18: điều kiện của đường nhẹ thành một invariant (`INV-020`), và rời đường nhẹ là một chiều.
- **Đã thử khi viết plan** (engine hiện nay): lưu và trả lời được câu hỏi khi chưa có `requirements.md`, nên phần phỏng vấn chỉ thiếu bước dừng.
- Thay thế: không.

### D-248 — Duyệt plan SP25, SP10c, SP10d, SP10b; duyệt spec và plan SP18 theo đề xuất (2026-12-30)

- **Người chọn (trong phiên):** “Duyệt plan, sp18 làm theo đề xuất”. Được hiểu là:
  1. Duyệt bốn plan đang chờ: `docs/plans/SP25-day-nhanh-mo-pr.md`, `docs/plans/SP10c-luat.md`, `docs/plans/SP10d-merge-va-mot-phien.md`, `docs/plans/SP10b-chi-dao.md`, gồm bảng “Câu chữ `interface/`” và mục “Chỗ plan tự đặt” của mỗi plan.
  2. SP18: năm câu ở spec §6 theo đề xuất; duyệt spec và `docs/plans/SP18-duong-nhe.md`, gồm câu chữ `interface/` của nó. Dòng “Đường ngắn cho việc sửa gấp” ở không-mục-tiêu của spec SP10 §2 được bỏ khi SP18 vào mã.
- Thứ tự làm: SP25, SP10c, SP10d, SP10b, SP18.
- Giữ nguyên: D-211; mã không vào `v2` trước khi thẻ `v2.0.0.dev14` có trên `origin`; mỗi plan vẫn có những bước “dừng cho người” của nó; merge và phát hành là của người. Câu chữ `interface/` chỉ được đổi đúng như bảng đã duyệt; cần câu khác thì hỏi lại.
- **Agent tự quyết, chờ người xem:** người chưa nói cách làm, nên theo cách đã đề xuất: agent tự làm từng task của SP25 trong phiên này, mỗi task một commit ở nhánh làm việc, rồi một agent mới rà cả nhánh như mục “Kết thúc” của plan.
- Thay thế: không.

### D-249 — SP25: duyệt gói `deploy` là engine đẩy nhánh, mở PR; mã xong ở nhánh làm việc (2026-12-30)

- Có mục `## Pull request` ở lời khai thì gõ mã duyệt gói `deploy` xong, nhánh của việc đã lên `origin` và pull request đã mở; hỏng thì dấu duyệt vẫn còn, `/aw tiếp` hay `aw publish` thử lại. Không khai thì như cũ. Hướng dẫn: `docs/guide/sau-khi-merge.md` mục 1.
- Mã **chưa vào `v2`**: chờ thẻ `v2.0.0.dev14` (D-248), rồi người bảo mở PR. Chưa thử với `gh` và tài khoản thật (`docs/viec-can-nguoi.md`).
- `interface/` không đổi. Không nới luật nào: agent không gọi được `aw publish`, `aw forge`; không bao giờ `force`; merge vẫn của người.
- **Agent tự quyết, chờ người xem** (ngoài những điều đã duyệt ở spec §7 và cuối plan):
  1. `/aw tiếp` chỉ im khi **đúng commit** đang đứng đã có PR. Hồ sơ thêm sau đó (như góp ý PR được bỏ qua) thì `/aw tiếp` đẩy tiếp. Plan viết theo phiên bản thay đổi; spec §5.2 viết theo commit.
  2. Lý do hỏng của git lấy dòng đầu có nghĩa, không lấy dòng cuối: git và ssh kết bằng “and the repository exists.”.
  3. Secret ở commit cũ được tìm trước câu hỏi hook `pre-push`, nên người tự đẩy cũng được báo.
  4. Sửa lời PR cũ mà hỏng thì không coi là lỗi: link vẫn đúng, chỉ lời có thể là của vòng trước, và engine không nói gì.
  5. Tiêu đề PR giữ `@tên`, `#12` như trong hồ sơ, vì tiêu đề không chèn được dấu tách. Squash merge lấy tiêu đề làm lời commit, nên yêu cầu nào có tiêu đề “Fix #12” thì merge kiểu đó sẽ đóng issue 12.
  6. Mọi lỗi lạ ở bước đẩy đều thành một dòng “CHƯA đẩy được nhánh” cho người, chi tiết ở log chẩn đoán: dấu duyệt đã lưu thì lệnh của người không được hỏng vì bước sau.
  7. Rà lại vòng hai mà đường lui không đổi thì dấu `confirm rollback` còn hiệu lực (như trước nay), nên không có gói mới để duyệt. Engine không tự đẩy phần mới: nó nói PR đang mở chưa có phần đó, người gõ `/aw tiếp`.
- **Lỗi có sẵn, sửa cùng lát này (e2e lộ ra):** góp ý PR quyết `fix` (loại `code`) chặn cổng `deploy` mãi sau khi đã sửa và rà lại, vì engine đòi báo cáo duyệt **mới nhất** còn nêu góp ý đó, mà báo cáo cho merge thì không thể nêu một phát hiện `block` nữa. Nay một báo cáo đã duyệt ở vòng nào nêu nó cũng đủ: từ đó phát hiện đi đường của phát hiện (spec SP4c2 §5.5). Bản đã phát hành và `dev14` còn lỗi này; cách thoát là `aw set CMT-n Decision "skip: đã sửa ở FIND-m"`.
- Thay thế: không.

### D-250 — SP25: sửa sau lượt rà cuối: khoá lọt, commit lạ trên nhánh, lời PR còn gọi người (2026-12-30)

- Một agent mới rà cả nhánh SP25: một lỗi nghiêm trọng, sáu lỗi cần sửa, bảy điều nhỏ. Agent xếp hạng lại theo hậu quả và sửa bảy điều, mỗi điều có test hỏng trước rồi mới sửa. Điều nhỏ để lại có danh sách ở cuối mục này.
- **Đã sửa:**
  1. *Khoá bí mật ở commit cũ lọt lưới.* Engine bỏ qua một dòng ở commit cũ nếu dòng đó còn nguyên ở mã cuối. Dòng mở đầu của mọi khoá bí mật giống hệt nhau, nên một khoá giả trong test che được khoá thật ở commit cũ. Nay so cả khối khoá, không so một dòng.
  2. *Người khác đẩy commit vào nhánh sau khi PR mở.* `/aw tiếp` từng nói PR đúng bản đã rà. Nay nó hỏi `origin`: có commit lạ thì nói phần đó CHƯA rà, đừng merge, kèm hai lệnh để xem và để đưa nhánh về bản đã rà; không hỏi được thì nói là chưa hỏi được. Câu thường ngày thành “đã đẩy đúng bản đã rà ở <sha>”.
  3. *Lời PR vẫn gọi được người lạ hay đóng issue* qua khối mã thụt lề, ô bảng có dấu `|`, mã HTML của `@` và `#`, và từ như “fixes” nằm trước một link ở cùng dòng. Các đường đó đã đóng.
  4. *`git push` kéo theo thứ không nói trước:* cấu hình của máy có thể đẩy thẻ và mã của submodule. Nay hai việc đó tắt hẳn. `origin` có từ hai địa chỉ đẩy thì engine không đẩy, người tự đẩy.
  5. *Địa chỉ đẩy trỏ sang repo khác* (như một bản fork): engine đẩy một nơi mà mở PR ở nơi khác. Nay từ chối, và nói trước ở gói.
  6. *Bỏ qua bước đẩy mà không nói:* nhánh đích vừa có commit mới lúc người duyệt thì trước đây im lặng. Nay nói CHƯA đẩy và vì sao.
  7. *Địa chỉ `origin` lạ khuôn* có thể mang mật khẩu ra màn hình. Nay địa chỉ còn `@`, `?` hay `#` sau khi cắt thì chỉ in `origin`.
- **Agent tự quyết, chờ người xem:**
  1. Tiêu đề PR nay cũng được tách như lời PR (chèn một ký tự không nhìn thấy), nên squash merge với tiêu đề “Fix #12” không đóng issue 12. Đổi lại, tìm chữ “#12” ở tiêu đề PR trên GitHub không ra.
  2. `/aw tiếp` tốn thêm một lần hỏi `origin` mỗi khi PR đã mở.
  3. Engine không tự đưa nhánh về bản đã rà khi có commit lạ: nó in lệnh `git push --force-with-lease` cho người. Commit lạ có thể là của đồng nghiệp.
- **Chưa sửa, ít hại:** lỗi lạ ngay sau khi đẩy xong bị báo là chưa đẩy được; vòng hai đẩy được mà sửa PR hỏng thì câu báo nói chưa mở được PR dù PR cũ còn; có hook `pre-push` thì `aw publish` hỏi `yes` cho một việc nó sẽ không làm; người tự đóng PR thì `/aw tiếp` vẫn nói PR đang mở; tên máy SSH riêng (`git@github-work:…`) thì `aw forge github` không nhận ra; secret trong **lời** của một commit do người viết không được quét; sửa lời PR cũ hỏng thì không báo; `aw show` ở terminal không nhắc `aw publish`.
- Thay thế: D-249 (chỉ điểm 1 phần “im khi đúng commit” và điểm 5).

### D-251 — SP10c: luật của người (`/aw-rule`) xong mã ở nhánh làm việc (2026-12-30)

- Người nói một lần, không phải nói lại. *Ràng buộc* có trong mọi gói giao cho agent, và agent rà phán từng ràng buộc (`CAP-verify-20`). *Tự quyết* chọn thay các phát hiện mức nên sửa và đặt dấu lưu bền. *Uỷ quyền* duyệt thay
  phạm vi, yêu cầu, thiết kế ở đúng một việc. Hướng dẫn: `docs/guide/claude-code.md`, mục “Đặt luật”.
- Mọi điều luật quyết ghi bằng dấu riêng (`rule`), không bao giờ mang tên người; `INV-019` kiểm từng dấu với luật đứng sau nó; báo cáo rà có bảng `Decided by rules`, và gói duyệt báo cáo nêu từng dòng.
- `interface/` đổi đúng câu chữ đã duyệt ở D-248. Merge, phát hành, đường lui, báo cáo rà, lời chấp nhận, mức rủi ro, ngoại lệ, lời khai, file hàng rào, mã nhạy cảm, phụ thuộc mới, sự cố vẫn chỉ người quyết (D-211).
- **Đo trên việc mẫu (một yêu cầu, một quyết định, hai phát hiện nên sửa; e2e bằng hook):** không luật thì người đọc và duyệt 4 gói tới cổng `deploy`; có ba luật thì 1 gói (báo cáo rà). Đặt ba luật tốn 6 lần gõ; ràng buộc và tự quyết chỉ
  phải đặt một lần cho cả repo, uỷ quyền phải đặt lại ở mỗi việc (2 lần gõ). Con số “31 còn 12” của spec chưa đo được: cần một việc thật.
- **Mã chưa vào `v2`:** chờ thẻ `v2.0.0.dev14` (D-248), rồi người bảo mở PR. SP10c nằm trên SP25, cùng nhánh.
- **Agent tự quyết, chờ người xem** (ngoài những điều đã duyệt ở cuối plan):
  1. Phiên của agent tự chấm một stage dù lời khai có lệnh chấm (lệnh chấm hỏng) thì luật không duyệt thay stage đó.
  2. Luật chỉ thay lần xác nhận phạm vi đầu tiên; phạm vi đổi về sau thì người xem.
  3. Bạn thu hồi uỷ quyền, hay một câu hỏi chặn mới được nêu, thì điều nó đã duyệt vẫn giữ; muốn làm lại thì `/aw-reject requirements: <lý do>`. Mức rủi ro lên cao hay có lời báo `ALERT` mới thì dấu của luật mất hiệu lực, việc chờ bạn.
  4. Dấu của luật mà không khớp luật nào đang hay từng có thì việc dừng, người tự duyệt artifact đó.
  5. File luật ở `aw-records` có một dòng sửa tay sai khuôn thì cả file coi như không đọc được: không luật nào có hiệu lực, việc dừng và nói.
  6. Đang có luật chờ duyệt thì `/aw-reject <lý do>` bỏ luật đó, không trả gói của việc; `/aw-approve` phải kèm mã khi hai thứ cùng chờ.
  7. Ở `/aw-rule`, chỉ dấu `?` ở cuối mới là câu hỏi: câu luật hay kết bằng “nào”, “không”.
  8. Hai luật tự quyết cùng một mục mà khác kết quả thì engine không cho đặt luật thứ hai. Hai ràng buộc trái nhau thì máy không biết.
  9. Lượt chấm cô lập không thấy ràng buộc, vì lượt đó cố ý không biết gì ngoài đề.
- Thay thế: không.

### D-252 — SP10c: siết lại chỗ luật mở quá rộng, sau lượt rà cả nhánh (2026-12-30)

- Lượt rà độc lập cuối nhánh nêu 2 lỗi nặng, 8 lỗi đáng sửa. Đã sửa cả 10, mỗi lỗi có test đỏ trước rồi xanh (`tests/engine/test_rules_limits.py`). Mọi chỗ sửa đều siết lại, không nới quy tắc nào.
- **Hai lỗi nặng, đều là agent tự mở được quyền của người:**
  1. Agent hạ mức một phát hiện từ “chặn” xuống “nên sửa” trong báo cáo thì luật tự quyết áp được cho nó. Nay luật chỉ quyết trên báo cáo mà agent rà đã đọc; báo cáo đổi thì phải rà lại trước.
  2. Nhãn `trusted` của ticket, tài liệu là do agent ghi, mà uỷ quyền tin nhãn đó. Nay nguồn không phải lời người gõ thì phạm vi luôn chờ người; người duyệt phạm vi rồi thì nhãn mới có giá trị cho yêu cầu và thiết kế.
- **Tám lỗi đáng sửa:** uỷ quyền yêu cầu mà yêu cầu xin bỏ bước thì chờ người; `aw rule use` chạy lần lượt, hai lần gọi cùng lúc không đè nhau; lượt rà giữ ràng buộc theo nội dung, không theo số (số đổi khi gộp luật của hai máy);
  hai luật trái nhau gộp từ hai máy thì không luật nào quyết; luật thu hồi ở máy khác thì máy này lấy bản mới trước khi quyết; bước người đã mở lại thì bản mới chờ người; có cả luật lưu bền và uỷ quyền thì agent có một lượt đặt dấu trước
  khi luật duyệt; repo chưa có luật thì `aw next` không hỏi mạng, có luật thì mỗi câu hỏi mạng chờ tối đa 15 giây.
- Màn hình duyệt luật uỷ quyền nói thêm khi lời khai chưa có lệnh chấm: khi đó agent tự chấm bài của nó và không ai khác đọc.
- **Agent tự quyết, chờ người xem:**
  1. Việc giao bằng ticket hay tài liệu thì uỷ quyền phạm vi không có tác dụng; bạn vẫn duyệt một gói phạm vi. Giao bằng lời gõ (`/aw <lời>`) thì có.
  2. Bạn mở lại một bước đã được luật duyệt thì bản mới của bước đó chờ bạn, dù uỷ quyền còn hiệu lực.
  3. Luật đầu tiên của repo đặt ở máy khác thì máy này biết khi mở lượt rà, khi gõ `aw rule`, hay khi lệnh khác lấy nhánh `aw-records`; không biết ngay ở `aw next`. Đổi lại, repo không dùng luật không tốn gì thêm.
- Thay thế: không.

### D-253 — SP10d phần A: gõ mã là engine merge; phép thử P3 chờ người (2026-12-30)

- Repo khai dòng `Merge` ở `## Pull request` thì mọi điều kiện của `deploy` đạt là người thấy gói merge: phiên bản đã rà, đầu nhánh đích, có phát hành không, đường lui. Gõ `/aw-approve <mã>` là engine merge ngay trong lệnh đó, dưới tên người.
  Một trong bốn điều đổi thì mã đổi. Không khai `Merge` thì mọi thứ như cũ. Hướng dẫn: `docs/guide/sau-khi-merge.md`, mục “Để engine merge khi bạn gõ mã”.
- Hai cách merge: `git` (engine tự tạo commit merge, đẩy không ép) và lệnh khai theo khuôn `aw-merge/1`; cho GitHub là `aw forge github-merge`. Engine chỉ nói đã merge khi thấy đúng bản đã rà ở nhánh đích.
- Agent, luật ở `/aw-rule`, `/aw tiếp`, hook và một lời duyệt cũ không merge được (D-211). Merge hỏng thì không giữ gì để chạy sau.
- `interface/` đổi đúng câu chữ đã duyệt ở D-248. Kịch bản `deploy_12` đi tới `done` chỉ bằng mã gõ trong phiên.
- **Chưa thử với GitHub thật**, chỉ với một `gh` giả. **Chưa có lượt rà độc lập**: lượt đó chạy một lần ở cuối SP10d, trước khi vào `v2`.
- **Phần B (một phiên từ đầu tới cuối) chờ phép thử P3**, người chạy: `tests/manual/p3/HUONG-DAN.md`.
- **Agent tự quyết, chờ người xem** (ngoài những điều đã duyệt ở cuối plan):
  1. Người merge bằng engine phải là người đã xác nhận đường lui. Người khác thì xác nhận lại trước.
  2. Không khai `Open` thì phát hành, đường lui và merge chung một gói, một mã, như plan; câu ở `CAP-deploy-02` nói “lần duyệt đó chỉ dành cho việc merge”. Gói chung chỉ hiện khi không còn gì khác chờ, và ba điều đó đều là thứ gói merge phải nêu.
  3. Với GitHub, engine đọc PR trước khi merge: PR đã bị đổi nhánh đích trên web thì không merge.
  4. `aw init` ghi `Merge` cùng lúc với `Open`, như plan: repo GitHub cài mới có gói merge ngay từ đầu.
- Thay thế: không.

### D-254 — SP10b: nói thêm giữa chừng, và hỏi trước khi viết yêu cầu, xong mã ở nhánh làm việc (2026-12-30)

- Sau khi phạm vi đã duyệt, `/aw <lời>` không còn chỉ gửi cho agent: engine giữ lời đó nguyên văn (`DIR-n`, file `directives.md`) và nó đi trước mọi việc khác. Agent nói lời đó là gì và đụng mục nào (`aw directive`), người thấy một dòng
  và nói lại được. Đổi ý thì việc quay về stage sớm nhất bị đụng; có task đã xong phải làm lại thì hỏi trước, kèm cái giá. Gói của bản đã sửa hiện trước và sau. Hướng dẫn: `docs/guide/claude-code.md`, mục “Nói thêm giữa chừng”.
- `/aw dừng`, `/aw tiếp`, `/aw huỷ việc` engine tự hiểu. Việc đã huỷ thì cổng PR đóng; huỷ luôn cần mã; gõ `/aw tiếp` hai lần thì rút lại được.
- Trước khi viết yêu cầu, agent hỏi một lượt, tối đa ba câu, mỗi câu có giả định; `/aw cứ viết đi` nhận hết các giả định (vướng 5 của demo, D-213).
- Người không dùng Claude Code có `aw say "<lời>"` ở terminal.
- `interface/` đổi đúng câu chữ đã duyệt ở D-248. Agent không tự đồng ý, không tự huỷ, không sửa được lời của người.
- **Chưa thử với người thật:** hai kịch bản e2e chạy bằng JSON của hook trên `.pyz`. **Mã chưa vào `v2`:** chờ thẻ `v2.0.0.dev14`; SP10b nằm trên SP25, SP10c, SP10d phần A, cùng nhánh.
- **Agent tự quyết, chờ người xem** (ngoài những điều đã duyệt ở cuối plan):
  1. Lệnh ghi của agent cũng bị engine từ chối khi việc đang nghỉ, đã huỷ, hay còn lời chưa đọc. Plan chỉ nói tới hook; kịch bản e2e cho thấy agent không có hook vẫn mở được task.
  2. Điều agent không được chọn lại là **đúng cách hiểu cũ**: cùng loại, và nếu là đổi ý thì cùng các mục. Plan nói cùng loại; nhưng “không phải REQ-2, là REQ-3” vẫn là đổi ý.
  3. Còn lời chưa đọc thì cũng không trả lại được gì, và `aw approve`, `aw confirm` ở terminal cũng bị từ chối. Trả lời câu hỏi, chọn phương án thì vẫn được.
  4. Yêu cầu chỉ thêm `DIR-n` vào `Sources` mà chữ không đổi thì coi là chưa đổi: gói có dòng `!` nói ra.
  5. Artifact mà người đã đổi ý thì luật uỷ quyền không duyệt thay, tới khi người duyệt một bản sau đó.
  6. Lời nói trong lúc việc nghỉ được giữ, agent đọc khi việc chạy tiếp. Đang gỡ xung đột với nhánh đích thì lời chỉ gửi cho agent, không giữ được.
  7. Lệnh huỷ đi trước cả lời cũ chưa đọc và cả lúc đang nghỉ, để gói huỷ hiện ngay.
  8. “Hỏi một lần” được giữ cả lúc lưu: người trả lời rồi thì câu `blocking` mới chỉ lưu được sau `requirements.md`.
  9. Đổi hẳn ý định sửa giữa lúc agent đang sửa thì làm ở terminal: `aw reject DIR-n <lý do>`. Trong phiên thì nói lại bằng `/aw <lời>`.
- Thay thế: không.

### D-255 — SP10b: sửa sau lượt rà cuối: cổng PR khi huỷ, lời không phải đổi gì, lời của người trong log (2026-12-30)

- Một agent mới rà cả nhánh SP10b: không lỗi nặng, 5 lỗi đáng sửa, 11 lỗi nhỏ. Nó không tìm được cách nào để agent tự duyệt, tự huỷ hay bỏ lời của người.
- **Huỷ việc mà cổng trên pull request vẫn mở:** cổng đọc nhánh ở `origin`, còn dấu huỷ chỉ nằm trên máy. Nay huỷ, hay rút lại lệnh huỷ, thì engine đẩy nhánh ngay trong lệnh của người, và gói huỷ nói trước điều đó.
  Chỉ khi chính engine đã mở PR đó và mã chưa đổi từ lần đẩy trước; không thì in dòng `git push` cho người. Không ép đẩy, không đụng commit lạ.
- **Lời đổi ý không phải sửa gì thì việc quay vòng mãi** (hai lời trái nhau, nói tới nhiều mục hơn cần). Plan định nghĩa xong là “version khác”; nay agent lưu lại đúng bản đang có thì engine ghi vậy và **người xác nhận** “giữ nguyên”.
  Agent không tự khép lời của người được. Có phần người duyệt đã đổi rồi thì không hỏi thêm, chỉ báo một dòng lúc agent dừng.
- **Lời của người lọt vào log chẩn đoán** khi một lệnh của agent bị từ chối lúc việc nghỉ hay đã huỷ. Câu từ chối nay không trích lời.
- **Lời nói là “gửi cho agent” mà không ai nhận:** gói `/aw` bảo agent bỏ qua lời không được giữ; `aw say` ở terminal nói “agent trả lời”. Cả hai đã sửa câu chữ.
- Sửa luôn, vì người gặp phải: `aw approve` ở terminal duyệt được khi còn lời chưa đọc mà việc đang nghỉ; việc đã huỷ vẫn nhận lời mới rồi báo “agent làm tiếp”; `aw sync` và vài lệnh ghi khác của agent chưa bị chặn;
  `directives.md` sửa tay làm `aw next` hỏng.
- **Chờ người chọn:** “nói lại” chỉ để thêm chi tiết (“đúng là bỏ khoá theo IP, nhưng vẫn giữ cho tài khoản quản trị”) thì agent bị buộc đọc khác đi, vì plan đã duyệt cấm chọn lại cách hiểu cũ. Giữ nguyên tới khi người trả lời.
- **Agent tự quyết, chờ người xem:**
  1. Đẩy nhánh lúc huỷ là một lần ra mạng mới của engine; nó chỉ chạy trong lệnh có mã của người và dùng đúng các chốt của SP25.
  2. Cho dừng, hay nói thêm, khi PR đang mở thì không đẩy gì: engine chỉ nhắc “đừng merge nó lúc này”. Đẩy thì cổng PR đỏ cho tới lần đẩy sau, kể cả khi lời đó chỉ là câu hỏi.
  3. Hai lời cùng đụng một chỗ mà đều không phải đổi gì thì hỏi một lần, ở lời sau; gói in cả lời trước.
- Thay thế: không.

### D-256 — SP10b: nói lại một lời thì agent được giữ cách hiểu cũ, và engine nói ra điều đó (2026-12-31)

- Người chọn theo đề xuất ở mục “Chờ người chọn” của D-255. `/aw DIR-n <nói lại>` không còn cấm agent chọn lại đúng cách hiểu cũ: người có thể chỉ thêm chi tiết (“đúng là bỏ khoá theo IP, nhưng vẫn giữ cho tài khoản quản trị”).
- Agent thấy nó đã đọc lời đó là gì, và đoạn cuối là lời thêm. Giữ cách cũ thì người thấy một dòng “vẫn hiểu lời bạn … như trước khi bạn nói lại”, mỗi lần nói lại một lần; gói đổi ý và gói huỷ cũng ghi vậy.
  Hiểu sai thì người vẫn bắt được, và nói lại bao nhiêu lần cũng được.
- **Agent tự quyết, chờ người xem:** cách hiểu cũ nằm ở trường `Before` của mục, không nằm ở `state.json`, để người đọc `directives.md` cũng thấy. Agent chỉ được phản biện một lần, như trước.
- Thay thế: D-254 (mục 2 của “Agent tự quyết”); câu “agent không được chọn lại loại cũ” của plan `docs/plans/SP10b-chi-dao.md`, Task 4.

### D-257 — P3 đạt: SP10d làm tiếp phần B, một phiên từ đầu tới cuối (2026-12-31)

- Người giao: “M làm tất cả thay tao”. Agent chạy P3 theo đúng `tests/manual/p3/HUONG-DAN.md`: phiên Claude Code tương tác thật (2.1.358, Haiku), gõ qua `tmux` trong container của agent, không phải ở máy người.
- **Kết quả:** ở worktree, `PreToolUse`, `UserPromptExpansion`, `Stop` của checkout chính vẫn chạy; `session_id` không đổi, `cwd` là worktree; `cd` về checkout chính cũng vậy; vào được worktree thứ hai sau `ExitWorktree`;
  `--continue` giữ `session_id`. Hook của chính worktree không chạy thêm. `CLAUDE_PROJECT_DIR` luôn là checkout chính.
- **Vướng thấy thêm:** `EnterWorktree` tới worktree ngoài `.claude/worktrees/` thì Claude Code hỏi quyền mỗi lần, dù settings đã cho phép tool đó và cả ở auto mode. Mỗi việc vì vậy thêm một lần bấm; Task 5 phải nói trước điều này.
- Lần chạy đầu bị bỏ: phiên thử thừa hưởng `CLAUDE_CODE_SESSION_ID` của phiên agent nên không đo được dòng 2 và 6. Kết quả trên là của lần chạy lại, đã bỏ các biến đó.
- **Quyết:** làm Task 5 và Task 6 của `docs/plans/SP10d-merge-va-mot-phien.md`, như plan đã duyệt cho trường hợp P3 đạt.
- **Không làm thay được:** đẩy thẻ `v2.0.0.dev14` (GitHub trả 403, phiên của agent chỉ được đẩy nhánh làm việc); `aw approve declaration` (dấu của người, cần người gõ ở terminal). Phép đo của SP18 hoãn: tài khoản đã dùng 94% hạn mức tuần.
- Thay thế: không.

### D-258 — SP10d xong mã: một phiên cho nhiều việc; đã rà và sửa (2026-12-31)

- Người giao: “M tự làm tất cả”. Agent làm Task 5, 6 của `docs/plans/SP10d-merge-va-mot-phien.md`, rồi một agent phiên trắng rà cả hai phần của SP10d: không lỗi nào nghiêm trọng, năm lỗi đáng sửa, năm lỗi nhỏ.
- **Có gì:** gõ `/aw <việc bạn muốn>` ở phiên mở tại checkout chính thì phiên đó tạo việc, vào worktree của việc bằng `EnterWorktree`, làm tới `done`, rồi nhận việc kế. Phiên gắn với việc theo mã phiên (`.aw/session/`, chỉ ở máy); đã gắn thì
  mọi tool bị xét theo luật của việc đó, dù agent đứng ở đâu. `/aw-next`, `/aw-approvals`, `/aw-start` bỏ hẳn.
- **Sửa sau lượt rà:** phiên không ở việc nào bị giữ oan khi engine không chạy được và tool có `"*"`; lời người gõ mất im lặng khi engine không chạy được (nay bị chặn và nói rõ); cài hook xoá mất hook riêng của người nằm cùng mục; agent ở phiên
  chưa gắn gọi được `aw person`, `say`, `merge`, `publish`, `forge` bằng cách viết lệnh khác đi; `--sess` lấy được lời của phiên khác; phiên đổi mã giữa chừng (`/clear`) thì tuột khỏi việc; gõ tên một việc khác thì bị coi là lời của việc này.
- **Agent tự quyết, chờ người xem:**
  1. Phiên chưa gắn không tốn gì cho engine: chính dòng `sh` của hook xem có file gắn phiên không rồi mới gọi engine. Wrapper không đổi.
  2. Phiên đã gắn mà engine không chạy được thì mọi tool dừng; ở checkout chính nó chỉ đọc được bằng shell.
  3. Gõ `/aw <tên việc>` thì phiên gắn ở lần agent chạy `aw next` kế tiếp, khi đã chắc hook có chạy.
  4. Phiên đang đứng trong worktree của một việc chưa xong mà chưa gắn thì gắn vào việc đó ở lời nhắn kế của người.
  5. Muốn làm tiếp thì gõ `/aw`, không phải `/aw tiếp` như plan viết: ở bước chờ một phiên chấm khác, `/aw tiếp` chạy lại lệnh chấm và bỏ kết quả của phiên đang mở.
  6. File lệnh cũ mà repo đã commit thì không tự xoá, chỉ bảo người `git rm`; file người đã sửa thì giữ.
  7. Việc đã huỷ mà người gõ lời mới thì phiên rời việc đó và coi lời là việc mới.
- **Còn hở, đã biết:** shell của phiên chưa gắn không có guard, nên chặn theo chữ chỉ bắt được các cách viết hay gặp. Dấu của người qua hook vì vậy tin vào quyền chạy lệnh của Claude Code ở phiên đó.
- **Đã thử:** `claude` thật (2.1.358, Haiku) ở một repo tạm, từ lời gõ tới bước chấm của `plan`; từ đó tới `done` rồi sang việc kế thử bằng JSON của hook (`test_e2e_one_session_from_words_to_done`). Chờ người gõ một việc thật (Task 7).
- Thay thế: chữ “`/aw-next` thành `/aw tiếp`” của plan `docs/plans/SP10d-merge-va-mot-phien.md`, Task 6.

### D-259 — Đóng SP18: luật đã đưa việc nhỏ về hai lần dừng (2026-12-31)

- Đo lại sau SP10c và SP25 (`tests/engine/test_cost_today.py`), một `chore` nhỏ nhất: không luật thì người dừng bốn lần trước merge; có luật bỏ qua phát hiện nhỏ và uỷ quyền phạm vi, yêu cầu thì còn **hai** (`verify`, `deploy`).
- Plan SP18 (duyệt ở D-248), Task 1, bước 4: “Việc nhỏ chỉ còn hai lần dừng nhờ luật thì đóng SP18.” Vì vậy đóng, không viết mã, không sửa `interface/`, và không chạy phép đo lượt chấm gộp (khoảng 120 lượt chấm của hạn mức người).
- **Khác với đường nhẹ đã định, người xem:** uỷ quyền đặt cho từng việc nên mỗi việc thêm một lần gõ và một mã; luật duyệt thay `work-item`, `requirements` trước khi viết mã, người đọc chúng ở gói của `verify`. Muốn mở lại thì nói với agent.
- Thay thế: thứ tự làm SP18 của D-248.

### D-260 — `v2.0.0.dev14` đã phát hành; mở PR của SP25, SP10b, SP10c, SP10d vào `v2` (2026-12-31)

- Release được publish từ tài khoản của người, thẻ ở `478652b4`. Workflow `release` xanh; sha của `aw.pyz` trên Release là `5bee71d7…`, trùng dòng ghim. Agent tải về một repo trống: `init` ghim đúng bản, wrapper tự tải và chạy lại bằng đệm, hook của `/aw` trả lời.
- Vì thẻ đã có, `src/` và `interface/` trên `v2` được đổi trở lại; agent mở PR từ `claude/zealous-keller-48ix1e`. Merge là việc của người.
- **Còn chờ người:** duyệt lời khai trên `v2`. Phiên của agent không gắn thẻ và không tạo Release được (GitHub trả 403).
- Thay thế: không.

### D-261 — Nhân bản `v2.0.0.dev15` (2026-12-31)

- **Người chọn (trong phiên):** “oke”, trả lời câu hỏi có chuẩn bị `dev15` và mở PR nâng bản không, sau khi merge PR #135 (`5594d7b4`). Lời đó gồm nhân bản và mở PR; merge, tạo Release và duyệt lời khai là của người.
- Bản này có bốn lát sau `dev14`: SP25 (D-249, D-250), SP10c (D-251, D-252), SP10d (D-253, D-257, D-258), SP10b (D-254, D-255, D-256). `interface/` chỉ có các câu người đã duyệt ở D-248. Lần nhân bản này không đổi gì ở `src/` ngoài số phiên bản.
- Theo checklist của spec SP4d4 §3, cùng `pyproject.toml` và `README.md`. sha ghim `51db1bf6…`: dựng hai lần trùng nhau. Dựng lại `dev14` từ thẻ của nó ở cùng máy thì trùng sha của Release `dev14`.
- **Thử trước khi ghim, bằng đúng `.pyz` này:** cài vào repo trống; lên bản từ `dev14` ở repo chưa có việc (`adapter claude` thay file lệnh, chỉ ra `aw-start.md` cũ để người `git rm`); lên bản khi việc đang dở ở `dev14`, ở `implement` và ở `verify`: sau
  `aw sync` việc về `plan`, người duyệt lại `work-item`, agent lưu lại từng artifact, rồi cả hai tới `deploy`. Việc còn ở `require` thì làm tiếp được bằng `dev14` mà nhánh của nó ghim. Các dấu của người trong phép thử là console giả ở repo tạm.
- **Lỗi có sẵn, thấy khi thử, không sửa ở đây:** `aw sync` ở một việc chưa có `evidence/test.json` (chưa tới `implement`) thì `INV-017` báo mọi file mà nhánh đích đổi là “nhánh việc có commit đổi file ngoài thư mục việc”, và không lệnh nào gỡ được.
  Nguyên nhân: `_fork` lấy chỗ rẽ ở commit của `aw start`, không theo điểm xuất phát mới. Xảy ra y hệt ở `dev14`, cả khi không lên bản. Sửa là đổi cách tính của một luật an toàn, nên cần spec người duyệt.
- **Agent tự quyết, chờ người xem:** (1) vẫn nhân bản dù còn lỗi trên, vì nó có từ trước và `aw next` không bảo sync ở các bước đó; trang `sau-khi-merge.md` nói cách tránh. (2) Bỏ lần duyệt lời khai riêng cho `dev14`: một lần duyệt cho `dev15` là đủ.
- Thay thế: bước “duyệt lời khai trên `v2`” cho riêng `dev14` ở D-260.

### D-262 — `v2.0.0.dev15` đã phát hành (2026-12-31)

- Người merge PR #136 và tạo Release (pre-release), thẻ ở `f8372b0b`. Workflow `release` và CI của `v2` xanh; sha của `aw.pyz` trên Release là `51db1bf6…`, trùng dòng ghim. Agent tải về một repo trống: `init` ghim đúng bản, wrapper tự tải và chạy lại bằng đệm.
- Vì thẻ đã có, `src/` và `interface/` trên `v2` được đổi trở lại; thay đổi mới vào `dev16`.
- **Còn chờ người:** duyệt lời khai trên `v2`, một lần cho cả `dev14` và `dev15`.
- Thay thế: không.

### D-263 — Lời khai của repo này đã duyệt cho `v2.0.0.dev15` (2026-12-31)

- Người tự gõ dấu và đẩy lên `v2` (`9efdf4f1`): một dấu cho phần `head`. Agent chạy `declaration check` bằng `.pyz` của `dev15` trên bản clone sạch của `v2`: đúng khuôn, mọi phần đã duyệt, dấu đã commit. Mở được việc engine kế ở repo này.
- Thay thế: dòng “còn chờ người” của D-262.

### D-264 — Bản nháp SP26: `aw sync` trước `implement` (2026-12-31)

- **Người chọn:** “Làm tiếp phần đang chờ”, trả lời câu hỏi có viết bản nháp spec cho lỗi ở D-261 không. Chỉ bản nháp, chưa có mã.
- **Đính chính D-261:** ở đó nói chỉ gặp lỗi khi tự gõ `aw sync`. Thật ra lời từ chối của guard khi agent sửa `aw/repo.md` và hai chỗ ở `docs/guide/claude-code.md` cũng bảo chạy lệnh đó. Hai trang hướng dẫn đã thêm lời cảnh báo; lời của guard nằm trong `src/` nên chờ `dev16`.
- **Agent đề xuất, chờ người quyết:** `INV-017` trừ file mà lần `aw sync` đã ghi mang vào, khi file còn y như ở nhánh đích (SP26 §3). Nguyên mẫu ngoài repo đạt các ca ở SP26 §5.
- Thay thế: câu “`aw next` không bảo sync ở các bước đó” ở D-261, khi dùng để nói lỗi này hiếm gặp.

### D-265 — SP26 xong mã: `aw sync` trước `implement` không làm kẹt việc (2026-12-31)

- **Người chọn (thẻ quyết định):** cách A, “Bỏ qua file từ nhánh đích”, với hai chỗ mất nêu trên thẻ: agent giả cả `state.json` lẫn ref thì qua được `INV-017`, và ca `--from` cùng file vẫn kẹt.
- **Nới ở đâu:** `INV-017` tin thêm `sync.target_head` của `state.json`, chỉ khi commit đó nằm trong lịch sử của `HEAD` và của ref nhánh đích. File nhánh đích đã đổi thì so với nhánh đích; file khác so với chỗ rẽ như trước. Ca giả cả hai vẫn dừng ở `CAP-plan-01`, và người phải duyệt điểm xuất phát mới. `interface/` không đổi.
- **Đính chính SP26 §5 bản nháp:** dòng `--from` ghi “không báo” là sai; test viết trước mã lộ ra. Đã sửa cách tìm chỗ rẽ (SP26 §8).
- Không nằm trong `v2.0.0.dev15`. Có từ bản phát hành kế.
- Thay thế: D-095, mục `INV-017`, ở phần “không theo ref nhánh đích” và “file mang vào bị báo”, cho trường hợp `aw sync` đã ghi.

### D-266 — `v2` thành nhánh chính `main`, v1 về nhánh `archived` (2026-12-31)

- **Người chọn (trong phiên):** “move main qua một nhánh archived, và move v2 thành main để hợp thức hoá v2 là nhánh chính thức”. Người tự đổi tên trên GitHub: `main` cũ (`d5333704`) thành `archived`, `v2` thành `main`.
- Hai nhánh không chung lịch sử: không merge nhánh này vào nhánh kia.
- Mã, công cụ và workflow không ghi tên nhánh nên không đổi. v1 đã phát hành vẫn tải được theo thẻ; v1 không tự phát hành nữa vì workflow của nó chỉ chạy ở `main`.
- Quyết định, spec, plan và hồ sơ việc cũ giữ nguyên chữ `v2`: đó là tên lúc ghi. Việc `aw` đang dở có nhánh đích `v2` thì không tự đổi theo.
- Thay thế: không.

### D-267 — Nhân bản `v2.0.0.dev16` (2027-01-01)

- **Người chọn (trong phiên, 2026-12-31):** “oke”, trả lời câu hỏi có chuẩn bị `dev16` không khi PR #138 đã merge và CI trên `main` xanh. Lời đó gồm nhân bản và mở PR vào `main`; merge, tạo Release và duyệt lời khai là của người.
- So với `dev15`, `src/` chỉ đổi cách tính của `INV-017` sau `aw sync` (SP26, D-265) và số phiên bản; `interface/` không đổi.
- Theo checklist của spec SP4d4 §3, cùng `pyproject.toml` và `README.md`. sha ghim `e6ecad46…`: dựng hai lần trùng nhau.
- **Thử trước khi ghim, bằng đúng `.pyz` này:** cài vào repo trống; lên bản từ `dev15` ở repo chưa có việc; lên bản bằng `aw sync` khi việc đang ở `require`, ở `implement`, ở `verify`, và khi việc đã kẹt ở `INV-017` bằng `dev15`. Cả bốn đi tiếp (việc ở `require` và việc đã kẹt thử tới `design`; việc ở `implement` và ở `verify` thử tới `deploy`). Dấu của người trong phép thử là console giả ở repo tạm.
- Thay thế: không.

### D-268 — SP27: bot tự bump version vào `main` và phát hành sau mỗi PR (2027-01-02)

- **Người chọn (trong phiên):** “Sau khi MR/PR được merge vào main, auto bump version, và release”; rồi “bot tự commit bump vào main, còn lại theo khuyên”. “Theo khuyên” gồm: version `YYYY.MM.N`; không tự đổi dòng ghim ở `aw/repo.md`, `aw-gate` chạy bản đã ghim; PR #139 (`dev16`) merge và phát hành theo cách cũ trước.
- Bản nháp trước của SP27 để PR tự ghi version; bỏ, chưa từng vào `main`.
- **Agent tự quyết, chờ người xem ở spec:** tháng tính theo giờ Việt Nam; đẩy thẳng vào `main` thì không phát hành, trừ khi còn PR đã merge mà chưa phát hành; `main` đi tiếp giữa chừng thì lần chạy sau gom cả; Release dạng ngày là bản thường, không phải pre-release.
- Chỉ có spec, chờ người duyệt. Chưa có mã.
- Thay thế: chưa; khi spec được duyệt thì thay bước tự nhân bản và gắn thẻ ở checklist của SP4d4 §3.

### D-269 — Spec và plan của SP27 đã duyệt (2027-01-02)

- **Người chọn (trong phiên):** “duyệt spec SP27, viết plan đi”, rồi “Start the plan”. Gồm bốn điểm agent tự quyết ở D-268.
- Plan: `docs/plans/SP27-auto-release-main.md`. Mở PR của SP27 chỉ sau khi PR #139 đã merge và `v2.0.0.dev16` đã phát hành.
- Thay thế: khi PR của SP27 merge, thay bước tự nhân bản và gắn thẻ ở checklist của SP4d4 §3.

### D-270 — SP27 xong mã, đã rà độc lập (2027-01-02)

- Diễn tập với remote giả: merge PR, chạy lại, đẩy thẳng, và `aw-gate` bằng bản đã ghim đều đúng như spec.
- **Lượt rà thấy và đã sửa, mỗi lỗi có test đỏ trước:** version trong mã trùng số kế tiếp làm mọi bản sau đỏ; tag gắn tay sai version làm mất bản phát hành khi chạy lại; bản nháp Release còn sót không được publish; đẩy được nhận mà mất phản hồi thì mất Release.
- **Người cần biết:** đừng bật `aw-gate` làm mục bắt buộc ở `main` khi chưa cho bot đi qua.
- **Để lại, agent tự quyết:** người đặt code khác ngay trên commit merge rồi gắn tag dạng ngày thì chạy lại có thể đính nhầm file; GitHub chậm quá khoảng 20 giây khi gắn commit với PR thì lần chạy đó không phát hành, lần đẩy sau gom lại; tạo bù Release cho bản cũ có thể làm nó thành “Latest”.
- Thay thế: việc 6 của `docs/viec-can-nguoi.md` và dòng cổng PR ở `PROGRESS.md`, ở phần đặt `aw-gate` bắt buộc cho `main`.

### D-271 — `v2.0.0.dev16` đã phát hành và kiểm lại (2027-01-02)

- Người merge PR #139 và tạo Release ở `173504c5`; workflow `release` xanh. `aw.pyz` tải về có sha `e6ecad46…`, khớp dòng ghim, và `init` chạy được ở repo trống.
- `v2027.01.1`, bản đầu tiên bot tự ra sau PR #140, cũng đã kiểm: sha `a15125e7…` khớp file đính kèm và khớp bản dựng lại từ `main`.
- Lời khai của repo này chờ người duyệt, và phải duyệt bằng bản `dev16` đã tải: mã nguồn trên `main` mang version khác dòng ghim. Lệnh `python -m aw approve declaration` ghi ở PR #139 không còn đúng.
- Thay thế: không.
