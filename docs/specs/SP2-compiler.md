# SP2 — Trình biên dịch interface

- Trạng thái: đã duyệt (2026-11-28, D-063); SP2 xong (2026-11-29, D-065)
- Ngày: 2026-11-28
- Quyết định liên quan: D-005, D-006, D-011…D-014, D-016 (khuôn và luật kiểm), D-061…D-063 trong `docs/decisions.md`;
  khuôn hiện hành ở `docs/specs/SP1-interface.md` §4–§5. File này là **bản hiện hành** cho SP2.

## 1. Mục tiêu và vì sao

`interface/` là nguồn duy nhất, người viết và đọc (D-005). Trình biên dịch biến nó thành:

1. **Lỗi theo dòng** khi file người sai khuôn hay mâu thuẫn — thay cho việc kiểm tay và `grep` ở SP1.
2. **`interface/generated/overview.md`** — bảng tra cho người đọc, commit, CI chặn khi lệch (D-013).
3. **Hợp đồng máy** (`contract.json`) — thứ agent lúc chạy (SP3) và checker (SP4) đọc thay cho trang người
   viết (D-011). Không commit; sinh lúc test và lúc phát hành, đóng vào `.pyz` (D-013).

Vì sao: người chỉ hiểu và duyệt file người; máy cần dữ liệu có cấu trúc. Biên dịch tất định giữ hai bên không
lệch, và mỗi luật khuôn thành một test thay vì một thói quen.

## 2. Mục tiêu / không mục tiêu / phản mục tiêu

**Mục tiêu**
- Hiện thực mọi luật chặn và cảnh báo của SP1 §5, cộng các luật ở §6 dưới đây; mỗi luật có mã lỗi và unit test.
- Chạy trên `interface/` thật: 0 lỗi chặn (sau khi sửa những gì nó tìm ra, §9).
- Kết quả tất định: cùng đầu vào → cùng byte đầu ra.

**Không mục tiêu**
- Không chạy ở repo đích; repo đích không tự thêm hay sửa interface (D-062). Mọi thứ repo đích chỉnh được
  (ngưỡng, lệnh, mã nhạy cảm) nằm ở lời khai của repo — SP3/SP4.
- Không kiểm artifact của một việc thật (`work-item`, `task-plan`…) — đó là checker của SP4.
- Không sinh test từ Fail example — SP4 (hợp đồng chỉ đưa chúng ra kèm mã ổn định).
- Không tự sửa file người. Agent chỉ đề xuất sửa; người đồng ý (D-006).
- Không CI đa hệ điều hành, không đóng gói `.pyz` — SP4.

**Phản mục tiêu** (chạy được nhưng vẫn là thất bại)
- Trình biên dịch chấp nhận Markdown ngoài khuôn rồi bỏ qua lặng lẽ: phần đó sẽ không vào hợp đồng mà người viết
  không biết.
- Hợp đồng chứa thứ không có trong file người (luật suy diễn mà người chưa duyệt), trừ phần "suy ra" ghi rõ ở §7.
- Thông báo lỗi chỉ người viết trình biên dịch hiểu.

## 3. Ràng buộc

- Python, cú pháp chạy được trên `python3 ≥ 3.9` (không `match`, dùng `from __future__ import annotations`).
- Chỉ thư viện chuẩn trong mã trình biên dịch. Công cụ dev (pytest, mypy) chỉ dùng ở test/CI.
- `mypy --strict` sạch.
- Đầu ra: UTF-8, xuống dòng LF, kết thúc bằng một dòng trống; JSON `sort_keys=True`, `ensure_ascii=False`, `indent=2`;
  phần tử mảng theo thứ tự trong file nguồn (stage theo số `NN` trong tên file).

## 4. Phương án (D-062)

- **A. Tự viết bộ đọc cho đúng tập Markdown của khuôn — chọn.** Heading, bảng ống `|`, dòng trường `- Field: …`,
  danh sách gạch, danh sách số, đoạn văn, khối code. Cấu trúc ngoài tập này → lỗi chặn. Mọi phần tử giữ số dòng.
  Được: không phụ thuộc; lỗi nói theo khuôn; bộ đọc chính là định nghĩa khuôn. Mất: tự viết phần đọc bảng.
- **B. markdown-it-py rồi duyệt token.** Đủ mọi lề Markdown, nhưng chấp nhận cả thứ khuôn không cho → vẫn phải viết
  lớp chặn; hai lớp, số dòng khó giữ. Loại.
- **Đổi nguồn sang YAML/front matter.** Trái D-005 (người đọc và viết Markdown). Loại.
- **Phạm vi hợp đồng (D-061):** chọn B của người — mọi phần mang tính luật, gồm cả các mục luật của `overview.md`;
  loại A (chỉ phần có cấu trúc) vì SP3 sẽ phải chép quyền và nguyên tắc chung sang hướng dẫn agent, thành hai nguồn.

## 5. Kiến trúc

```
đọc (lexer theo dòng) → khối có số dòng → dựng mô hình (dataclass) → kiểm (mỗi luật một hàm) → sinh
                                                                                        ├─ generated/overview.md
                                                                                        └─ contract.json
```

- **Đọc:** một file → danh sách khối: `Heading(level, text)`, `Table(header, rows)`, `FieldLine(name, value)`,
  `ListItem(ordered, text)`, `Paragraph(text)`, `CodeBlock(text)`; mỗi khối và mỗi ô bảng có số dòng. Dòng trống
  ngăn khối. Đoạn văn nhiều dòng liên tiếp gộp làm một (giữ xuống dòng).
  - **Dòng trường** chỉ được nhận khi tên trường nằm trong tập tên đã biết của ngữ cảnh: trong khối `### CAP-…` là
    `Rule`, `Judged by`, `Artifact`, `Fail example`, `Pass example`; trong khối `### INV-…` là `Rule`, `Checked at`,
    `Warned from`, `Only for`, `Fail example`, `Why`. Ở mọi chỗ khác, `- X: …` là gạch thường (gạch "Đã loại: …" của
    Rationale, gạch "`feature`: …" của Why). Trong khối CAP/INV, một gạch không phải trường đã biết → lỗi.
  - **Dòng thụt vào** (≥ 2 khoảng trắng) sau một gạch, một mục danh sách số hay một dòng trường thuộc về phần tử đó: mở bằng `- ` thì là
    gạch con, còn lại là dòng nối tiếp. Giá trị trường và gạch vì vậy có thể nhiều dòng và có danh sách con
    (`CAP-implement-05`, `CAP-implement-08`, `CAP-verify-13` đang như vậy). Hợp đồng giữ nguyên Markdown của giá trị,
    bỏ phần thụt chung.
  - **Văn xuôi** = đoạn văn, danh sách gạch, danh sách số (kể cả gạch con, dòng nối), chữ đậm/nghiêng/backtick trong
    dòng. Không được: heading lạ, bảng, khối code ở chỗ khuôn không cho.
  - **HTML** chỉ bị chặn khi một dòng mở bằng `<` + chữ cái (khối HTML). `<stage>` giữa dòng là chữ thường.
- **Dựng mô hình:** theo khuôn từng loại file (§6.1). Sai khuôn → lỗi, dựng tiếp phần còn lại để báo được nhiều lỗi
  một lần.
- **Kiểm:** mỗi luật là một hàm `(model) -> list[Diagnostic]`. `Diagnostic(code, severity, path, line, message)`.
- **Sinh:** chỉ khi không có lỗi chặn.

Vị trí mã (quyết định của agent, xem §11): gói `src/aw_compiler/`, test ở `tests/compiler/`, fixture ở
`tests/compiler/fixtures/`.

### 5.1 Lệnh

```
python -m aw_compiler check     [--root interface]   # đọc + kiểm + so generated/; mã thoát 1 nếu có lỗi chặn
python -m aw_compiler generate  [--root interface]   # ghi interface/generated/overview.md
python -m aw_compiler contract  --out PATH           # ghi contract.json
```

- `check` gồm luật 8 của SP1 §5: `generated/overview.md` khác kết quả sinh → lỗi chặn `G001`.
- Định dạng lỗi, một dòng mỗi lỗi, sắp theo file rồi dòng:
  `interface/stages/03-breakdown.md:12: error S020: bảng Input thiếu cột Required`
  Cảnh báo dùng `warning`. Thông báo bằng tiếng Việt, mã bằng tiếng Anh.
- Mã thoát: 0 không lỗi chặn (cảnh báo không làm hỏng), 1 có lỗi chặn, 2 lỗi dùng lệnh.

## 6. Khuôn đọc và luật kiểm

### 6.1 Khuôn từng file

**Trang stage** `interface/stages/NN-<id>.md` — SP1 §4.2. Thêm cho trình biên dịch:
- `<id>` trong tên file trùng `# Stage: <id>`; `NN` liên tiếp từ `00`.
- Bảng Input đúng cột `Artifact | Required | Used for`; Output đúng `Artifact | Approval | Description`.
- Mỗi capability: dòng trường theo thứ tự `Rule`, `Judged by`, `Artifact`, `Fail example`, `Pass example` (tuỳ chọn);
  trường thiếu, thừa, sai thứ tự, hay lặp → lỗi. `Artifact` là danh sách cách dấu phẩy.
- Mã `CAP-<id>-NN` có `<id>` trùng stage, `NN` tăng dần trong trang (cho phép nhảy số — capability đã bỏ giữ chỗ trống).
- `Not in this stage`, `Rationale`: chỉ danh sách gạch; gạch `Rationale` mở bằng "Đã loại:".

**Thư mục:** `interface/` chỉ chứa `overview.md`, `invariants.md`, `job-types.md`, `stages/NN-<id>.md`, và
`generated/overview.md`. File khác → lỗi chặn (không để file nằm đó mà không vào hợp đồng).

**`invariants.md`** — SP1 §4.3: `# Invariants`, văn xuôi mở đầu (vào hợp đồng nguyên văn: nó định nghĩa nghĩa các
trường, gồm "báo nhưng không chặn" của Warned from), rồi các `### INV-NNN — <tên>` với trường theo
thứ tự `Rule`, `Checked at`, `Warned from` (tuỳ chọn), `Only for` (tuỳ chọn), `Fail example`, `Why`. `NNN` tăng dần.

**`job-types.md`** — `# Job types`, văn xuôi mở đầu (vào hợp đồng nguyên văn), `## Job types` bảng
`Job type | Definition | Optional | Skipped`, `## Added artifacts` văn xuôi (vào hợp đồng nguyên văn) + bảng
`Job type | Artifact | Produced by | Consumed by | Description`, `## Why` danh sách gạch.

**`overview.md`** — giữ heading tiếng Việt đang có (đổi sang tiếng Anh thì phải duyệt lại cả file mà không được gì).
Mục theo đúng thứ tự:

| Mục | Khuôn | Vào hợp đồng |
|---|---|---|
| `# Interface SDLC — tổng quan` | văn xuôi | không |
| `## Khái niệm` | bảng `Khái niệm \| Nghĩa` | có |
| `## Luồng` | khối code (sơ đồ) + bảng `Stage \| Một câu` | bảng: có; sơ đồ: có, nguyên văn |
| `## Khi nào một stage xong` | văn xuôi, danh sách | có, nguyên văn |
| `## Nội dung không tin cậy` | văn xuôi, danh sách | có, nguyên văn |
| `## Quyền theo stage` | văn xuôi + bảng `Stage \| Ghi \| Chạy lệnh \| Mạng \| Production` | có, cả văn xuôi nguyên văn |
| `## Giá trị` | bảng `Giá trị \| Dùng ở \| Nghĩa` | có |
| `## Cách đọc một trang stage` | văn xuôi, danh sách | không |
| `## Lý do chung` | danh sách gạch | không |
| `## Kịch bản xuyên suốt` | văn xuôi + bảng `Stage \| Nhận \| Trả \| Người duyệt làm gì \| Nội dung ví dụ` | không |

Mục không vào hợp đồng vẫn được kiểm khuôn và kiểm backtick.

### 6.2 Luật

Mã: `P` đọc/khuôn chung, `S` trang stage, `I` invariant, `J` job type, `O` overview, `X` tham chiếu chéo, `G` generated,
`W` cảnh báo. Danh sách mã cuối cùng chốt ở plan; mỗi mã một test.

**Chặn** (SP1 §5 1–8, chi tiết hoá):
1. Thiếu mục, thừa mục, sai thứ tự; mục văn xuôi bắt buộc rỗng; cấu trúc Markdown ngoài tập ở §5 (ví dụ heading
   `####`, bảng lồng, HTML).
2. Giá trị trường hay ô bảng không có trong bảng Giá trị cho đúng "Dùng ở" đó. Trình biên dịch giữ một ánh xạ cố định
   trường → nhãn Dùng ở: `Judged by` → "Judged by"; `Required` → "Required (Input)"; `Approval` → "Approval (Output)";
   `Checked at` → "Checked at (invariant)" (ngoài `all`, các mục còn lại phải là stage). Các nhãn khác ("Mức chặn câu
   hỏi mở", "Mức rủi ro", "Nhãn tin cậy") không gắn trường nào; giá trị của chúng chỉ dùng cho luật backtick. Ô cột
   Giá trị của bảng Giá trị được thêm một dạng: các giá trị trong backtick nối bằng ` / ` (như `` `yes` / `no` ``) —
   ngoại lệ của luật dạng ô dưới đây; mỗi giá trị thành một mục trong `values[]`.
   Ô bảng sai dạng: ở cột tên (Artifact, Job type, Stage, Optional, Skipped, Produced by, Consumed by, Required, Approval,
   Giá trị) ô chỉ được là `—`, một tên, hoặc danh sách tên cách dấu phẩy; tên = `[a-z0-9-]+`, có hoặc không backtick.
   Riêng ô Artifact của bảng Input, trường `Artifact` của capability và trường `Checked at` của invariant không được
   là `—` (xem §11).
   Các cột còn lại là văn xuôi (Used for, Description, Definition, Nghĩa, Một câu, Dùng ở, Khái niệm, các cột của bảng
   Quyền trừ Stage, các cột của bảng Kịch bản trừ Stage).
3. Mã trùng, kiểm riêng từng loại tên (stage và artifact là hai không gian tên — `design` là cả hai): `CAP-`, `INV-`,
   job type, stage; một artifact chỉ do đúng một nơi tạo, trên toàn bộ Output các stage và Added artifacts. Chữ trong backtick ở mọi file của
   `interface/` (trừ `generated/` và khối code) phải là: tên stage, tên artifact (Output của stage hoặc Added artifacts),
   tên job type, mã `CAP-…`/`INV-…` có thật, hoặc giá trị trong bảng Giá trị.
4. Artifact ở Input mà không stage nào tạo (Output hoặc Added artifacts). Input `Required: yes` phải do một stage
   **đứng trước** tạo; Input `Required: no` được do stage đứng sau tạo — đó là vòng lặp (`review-report` vào
   `breakdown`, `operational-feedback` vào `plan`). *Chi tiết hoá SP1 §5.4, vốn sẽ chặn nhầm hai vòng này.*
5. Artifact ở Output không có capability nào ghi nó ở trường `Artifact`. Capability ghi artifact không có trong
   Output của chính stage → lỗi.
6. Artifact Approval `yes` không có capability `Judged by: human` nào nhận nó.
7. `Warned from` không đứng trước mọi stage ở `Checked at`; `Warned from` đi với `Checked at: all` → lỗi.
8. `generated/overview.md` lệch kết quả sinh (`G001`).

**Chặn — thêm ở SP2** (hệ quả trực tiếp của khuôn đã duyệt):
9. Bảng `Stage | Một câu` ở Luồng: đúng các stage của `stages/`, đúng thứ tự. Bảng Quyền: mỗi stage xuất hiện đúng
   một lần (một ô được gộp nhiều stage cách dấu phẩy). Bảng Kịch bản: đúng các stage của `stages/`, theo thứ tự.
   (Không chỗ nào viết cứng số stage.)
10. Job type: `Optional`, `Skipped` chỉ chứa stage có thật hoặc `—`; một stage không vừa Optional vừa Skipped. Added
    artifacts: `Produced by` đứng trước mọi stage ở `Consumed by`; `Produced by` không phải stage Skipped của chính job
    type đó; job type có thật. `Consumed by` khớp hai chiều với Input: mỗi stage ở `Consumed by` có dòng Input
    `Required: no` cho artifact đó, và mỗi dòng Input của một artifact thêm có stage đó ở `Consumed by`.
11. `Only for` chỉ chứa job type có thật.
12. `## Why` của `job-types.md`: mỗi job type có ít nhất một gạch mở bằng `` `<job type>`: ``; gạch chung khác được
    phép (như gạch "Không loại nào bỏ `deploy`").

**Cảnh báo** (giới hạn độ dài, SP1 §4): `## Definition` của trang stage quá 2 câu (không áp cho cột Definition của
job type); Fail/Pass example quá 1 dòng nguồn; `Not in this stage`,
`Rationale` quá 5 gạch; `Why` quá 1 câu. "Câu" = đoạn kết bằng `.`, `!`, `?` theo sau là khoảng trắng hoặc hết dòng,
bỏ qua dấu chấm trong backtick.

## 7. Hợp đồng máy — `contract.json`

```json
{
  "contract_version": 1,
  "concepts":   [{"name": "...", "meaning": "..."}],
  "values":     [{"value": "machine", "used_in": "Judged by", "meaning": "..."}],
  "flow":       {"diagram": "...", "stages": [{"id": "plan", "summary": "..."}]},
  "completion": "<văn xuôi Khi nào một stage xong, Markdown nguyên văn>",
  "untrusted_content": "<văn xuôi, Markdown nguyên văn>",
  "permissions_intro": "<văn xuôi đầu mục Quyền theo stage, Markdown nguyên văn>",
  "invariants_intro": "<văn xuôi mở đầu invariants.md, Markdown nguyên văn>",
  "stages": [{
    "id": "breakdown", "order": 3, "definition": "...",
    "inputs":  [{"artifact": "work-item", "required": true, "used_for": "..."}],
    "outputs": [{"artifact": "task-plan", "approval": false, "description": "..."}],
    "capabilities": [{"id": "CAP-breakdown-01", "name": "...", "rule": "...", "judged_by": "machine",
                      "artifacts": ["task-plan"], "fail_example": "...", "pass_example": null}],
    "not_in_stage": ["..."],
    "permissions": {"write": "...", "run": "...", "network": "...", "production": "..."},
    "derived": {
      "judged_by": ["agent", "human", "machine"],
      "approval_artifacts": [],
      "invariants_checked": ["INV-001", "INV-003", "INV-004"],
      "invariants_warned":  ["INV-005"]
    }
  }],
  "invariants": [{"id": "INV-005", "name": "...", "rule": "...", "checked_at": ["verify"],
                  "warned_from": "design", "only_for": [], "fail_example": "...", "why": "..."}],
  "job_types": {
    "intro": "<văn xuôi mở đầu job-types.md>",
    "added_intro": "<văn xuôi đầu mục Added artifacts>",
    "types": [{"id": "bugfix", "definition": "...", "optional": ["design"], "skipped": [],
               "derived": {"absent_inputs_allowed": [{"stage": "breakdown", "artifact": "design"}]}}],
    "added_artifacts": [{"job_type": "bugfix", "artifact": "reproduction-evidence",
                         "produced_by": "implement", "consumed_by": ["verify"], "description": "..."}]
  }
}
```

- Văn xuôi giữ nguyên Markdown (kể cả backtick), bỏ khoảng trắng đầu/cuối.
- `checked_at: ["all"]` được mở thành danh sách mọi stage trong `invariants[]`; giữ thêm `"checked_at_all": true`.
- **Phần suy ra** (chỉ những gì sau, mỗi thứ suy từ quan hệ người đã viết — SP1 §4.4, §5):
  - `derived.judged_by` của stage: tập `Judged by` của capability.
  - `derived.approval_artifacts`: Output có Approval `yes`.
  - `derived.invariants_checked` / `invariants_warned`: invariant có stage này ở `Checked at`; hoặc stage này nằm từ
    `Warned from` tới trước stage **sớm nhất** ở `Checked at`. Không lọc theo `Only for` (stage không biết job type);
    người dùng hợp đồng lọc bằng `invariants[].only_for`.
  - `derived.absent_inputs_allowed` của job type: Input `Required: yes` mà stage tạo ra nó là Optional/Skipped.
- `contract_version` tăng khi đổi hình hợp đồng; hợp đồng không ghi phiên bản engine (SP4 gắn lúc phát hành).

## 8. `interface/generated/overview.md`

Dòng đầu: `<!-- Sinh tự động bởi aw_compiler — đừng sửa tay. Sửa file trong interface/ rồi chạy generate. -->`.
Rồi các bảng Markdown, không sơ đồ đồ hoạ:
1. **Stage × artifact** — hàng: artifact (theo stage tạo ra); cột: các stage; ô: `tạo`, `đọc` (Required yes),
   `đọc?` (Required no), trống. Artifact thêm của job type ghi kèm job type.
2. **Job type × stage** — ô: `chạy`, `tuỳ chọn`, `bỏ`.
3. **Mỗi stage, khi nào xong** (D-016 D4) — với từng stage: ai phán (máy/agent/người, kèm mã capability), artifact
   cần duyệt, invariant phải đúng khi kết thúc, invariant được báo sớm.
4. **Invariant × stage** — ô: `chặn`, `báo`, trống; cột Only for.

## 9. Kiểm trên `interface/` thật

Lần chạy đầu trên `interface/` gần như chắc sẽ ra lỗi (SP1 kiểm tay). Xử lý theo SP1 §8:
- Lỗi do bộ đọc hiểu sai khuôn đã duyệt → sửa trình biên dịch.
- Lỗi thật trong file người → agent gom đề xuất sửa, hỏi người **một lần**, ghi D-NNN, sửa và commit; người duyệt lại
  phần đổi.
- Luật SP2 chặn một điều trang đã duyệt cố ý làm → đổi luật, ghi D-NNN.

## 10. Test

- **Fixture tối thiểu hợp lệ** `tests/compiler/fixtures/minimal/`: 2 stage, 1 invariant, 1 job type, overview đủ mục;
  biên dịch 0 lỗi.
- **Mỗi mã lỗi/cảnh báo ≥ 1 test:** sửa một chỗ của fixture tối thiểu (trong test, trên bản sao tạm) → đúng mã, đúng
  file, đúng dòng. Một test kiểm mọi mã khai báo đều có test.
- **Bộ đọc:** test riêng cho bảng (ô rỗng, `|` trong backtick, dòng phân cách), dòng trường, đoạn nhiều dòng, khối code.
- **Interface thật:** `check` trên `interface/` → 0 lỗi chặn; `generated/` khớp.
- **Tất định:** sinh hai lần → cùng byte; hợp đồng của `interface/` thật có đủ 8 stage, 18 invariant, 5 job type (số liệu lúc viết spec).
- **Vàng:** `contract.json` của fixture tối thiểu so với file mong đợi đã commit trong `tests/`.
- CI tối thiểu (GitHub Actions, Linux, Python 3.9 và mới nhất): `pytest`, `mypy --strict`, `python -m aw_compiler check`.

## 11. Quyết định của agent (người đọc lại khi duyệt)

- Tên gói `aw_compiler`, vị trí `src/aw_compiler/`, lệnh `python -m aw_compiler`. SP4 dựng CLI `aw`; trình biên dịch
  không vào `.pyz`.
- Heading của `overview.md` giữ tiếng Việt, khớp nguyên văn.
- Luật 4 chi tiết hoá cho vòng lặp; luật 9–11 thêm.
- Không sinh sơ đồ luồng (SP1 §5, D-012 có): sơ đồ người viết ở mục Luồng là nguồn, nó có các vòng lặp mà máy không
  suy ra được từ Input/Output; hợp đồng mang nguyên văn sơ đồ đó, `generated/` có ma trận stage × artifact thay cho sơ đồ.
- Sau lượt rà phiên trắng: thêm văn xuôi luật vào hợp đồng (`permissions_intro`, `invariants_intro`, `added_intro`);
  bỏ mọi chỗ viết cứng số stage; dòng trường chỉ nhận theo tên đã biết trong khối CAP/INV; luật khớp `Consumed by` ↔
  Input; mỗi artifact một nơi tạo; `invariants_warned` tính tới stage sớm nhất ở Checked at; file lạ trong `interface/`
  bị chặn; tham số JSON cố định.
- Không kiểm cột Nhận/Trả của bảng Kịch bản khớp Input/Output (kịch bản là ví dụ, được lược bớt Input không bắt buộc).
- Thông báo lỗi tiếng Việt.
- Sau lượt đọc thử của người làm (agent phiên trắng, đối chiếu file thật): giá trị trường nhiều dòng và có danh sách
  con; văn xuôi gồm cả danh sách; ánh xạ trường → nhãn Dùng ở; ô `` `yes` / `no` `` là hai giá trị; dạng "một tên";
  luật 12 cho `## Why`; HTML chỉ chặn ở đầu dòng. Lượt đọc thử xác nhận `interface/` hiện đạt luật 4–7, thứ tự mục,
  thứ tự trường và luật backtick.
- Ô Artifact của bảng Input không được là `—` (X002): dòng như vậy không biểu diễn được trong hợp đồng.
- Trường `Artifact` của capability và trường `Checked at` của invariant cũng không được là `—` (X002): nếu nhận thì
  nội dung biến mất lặng lẽ khỏi hợp đồng (`Checked at: —` thành invariant không kiểm ở đâu).
- Đầu vào được chuẩn hoá khi đọc: bỏ BOM đầu file, CRLF và CR lẻ thành LF, chuẩn Unicode NFC. Trang
  `generated/overview.md` cũng đọc qua bước này, nên chỉ khác BOM/CRLF không phải G001. `.gitattributes` giữ
  `interface/**` ở LF. Lỗi giải mã UTF-8 báo ở dòng chứa byte hỏng.
- Một artifact lặp ở bảng Input của cùng một stage (hai dòng, hay hai lần trong một ô) là X003 ở lần thứ hai, kể cả
  khi hai dòng mâu thuẫn; Output lặp trong một stage vẫn là X004 (hai nơi tạo).
- Dòng mở bằng `<!--` (kể cả dòng nối thụt lề của đoạn văn hay gạch) là P001: chữ ẩn với người đọc không được vào
  hợp đồng. Khối code sơ đồ Luồng rỗng là O004. Backtick xuống dòng trong cùng đoạn văn hay gạch vẫn được kiểm X005,
  báo ở dòng mở backtick.

## 12. Để người làm quyết

Danh sách mã lỗi cụ thể; cấu trúc module bên trong; cách đặt tên hàm; cách in bảng Markdown của `generated/`
(căn cột hay không, miễn tất định); nội dung chính xác của fixture tối thiểu.

## 13. Xong SP2 khi

- Mọi luật ở §6.2 có mã và test; `pytest` và `mypy --strict` sạch.
- `check` trên `interface/` thật: 0 lỗi chặn; mọi sửa đổi `interface/` đã được người duyệt (§9).
- `interface/generated/overview.md` đã commit; CI chặn khi lệch.
- `contract.json` sinh được, đúng mô tả §7. SP3/SP4 cần thêm trường về sau → D-NNN mới, tăng `contract_version`.
- `PROGRESS.md` cập nhật.
