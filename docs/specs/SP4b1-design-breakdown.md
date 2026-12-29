# SP4b1 — Engine: `design`, `breakdown`

Trạng thái: **đã duyệt** (D-098). Quyết định nền: D-086, D-097 (`docs/decisions.md`). Luật của quy trình: `interface/`.
Dữ liệu: `docs/specs/SP3a-data.md`. Vòng chạy: `docs/specs/SP3b-run.md`. Repo đích: `docs/specs/SP3c-repo.md`.
Khung đã có: `docs/specs/SP4a-core.md`.

## 1. Mục tiêu và vì sao

SP4a dừng sau `require`. Lát này thêm hai stage chỉ viết artifact, để việc đi được tới một kế hoạch task đã đủ điều
kiện làm. Nó thử khung SP4a với những thứ chưa có: người duyệt từng mục, thứ tự riêng của việc `high`, bỏ stage, làm
lại khi input đổi, tri thức bền vững. `implement` (SP4b2) là loại stage khác (mã, lệnh, bằng chứng) nên tách riêng.

**Xong lát này** nghĩa là: trên repo mẫu, ở Linux, macOS, Windows, bản `.pyz` đi tiếp từ `require` đã duyệt →
`design` được duyệt → `breakdown` xong → `next` nói `implement` chưa làm, thuộc SP4b2.

## 2. Mục tiêu / không mục tiêu / phản mục tiêu

Mục tiêu:
- Mọi luật của `design`, `breakdown` được giữ bởi máy, agent chấm hay dấu của người, đúng như `Judged by`.
- Người không phải nhớ thứ tự lệnh: `show` nêu lệnh cho từng thứ đang chờ.
- Yêu cầu hay thiết kế đổi thì thấy rõ mục nào phải làm lại, mục nào giữ.

Không mục tiêu: `task`, `run`, test, quét, bằng chứng, ngoại lệ, phụ thuộc mới (SP4b2); phát hiện của `verify` và
việc nối task (SP4c); `sync`, `comment` (SP4c).

Phản mục tiêu: như SP4a §2; thêm — việc `high` mà agent chọn hộ hay gợi ý được máy ghi nhận.

## 3. Ràng buộc
Như SP4a §3.

## 4. Phương án

| Chỗ | Chọn | Đã loại, và vì sao |
|---|---|---|
| cắt SP4b | 4b1 (`design`, `breakdown`) rồi 4b2 (`implement`) | một lát: to bằng cả SP4a hai lần, tới cuối mới thử được |
| duyệt từng quyết định | một lệnh `approve design` hỏi lần lượt từng `DEC` rồi cả thiết kế | một lệnh cho mỗi `DEC`: người phải nhớ và gõ nhiều lần |
| việc `high` | lệnh `choose`, rồi `confirm` để giữ sau phản biện | dùng `set` cho `Chosen`, `Reason`: lý do nhiều dòng, và hai trường phải ghi cùng lúc |
| danh sách làm lại | máy tính từ liên kết sẵn có trong artifact | agent tự kê: sót mà không ai thấy |

## 5. Thiết kế

### 5.1 Khuôn

Thêm vào `formats`, theo SP3a §5.4:
- `design.md`: `## Existing code`, `## Knowledge`, `## DEC-n`, `## DES-n`, `## Trust boundaries`.
- `task-plan.md`: `## TSK-n`, thứ tự trong file là thứ tự làm.
- `## Existing code` là danh sách gạch đầu dòng, mỗi dòng bắt đầu bằng mẫu đường dẫn trong backtick; hoặc `none`.
- Khuôn không bắt `design.md` đã có `DES` hay `Trust boundaries` (việc `high` lưu dở ở bước chọn); checker bắt.
- Trường †: `Durable` dùng cho cả `REQ` và `DEC`; thêm `Chosen` và `### Reason` của `DEC` ở việc `high`. Ở việc
  `normal`, `Chosen` do agent ghi.
- `aw/knowledge/*.md` theo SP3c §5.7 (đọc, kiểm phần đầu).

### 5.2 Lệnh

| Ai | Lệnh | Làm gì ở lát này |
|---|---|---|
| người | `approve design` | việc `normal`: in từng `DEC` chưa có dấu khớp, hỏi `yes` cho từng cái (một dấu `confirm` mỗi `DEC`), rồi hỏi duyệt cả thiết kế. Một `DEC` không `yes` thì dừng, không duyệt thiết kế |
| người | `choose DEC-n` | việc `high`: in vấn đề và phương án, hỏi chữ phương án và lý do (nhiều dòng, dòng trống để kết), ghi `Chosen`, `### Reason` cùng dấu |
| người | `confirm DEC-n` | việc `high`: giữ lựa chọn sau khi đọc `### Critique`. Muốn đổi thì `choose` lại |
| người | `confirm TSK-n` | xác nhận lý do vượt ngưỡng |
| người | `set DEC-n Durable yes\|no` | đặt hay bỏ dấu cần lưu bền, trước khi duyệt thiết kế |
| người | `reject design` / `reject task-plan` | kèm lý do; cũng là cách đòi thêm hay sửa phương án |
| agent | `redo add <mã> <lý do>` | thêm mục vào danh sách làm lại |
| ai cũng được | `knowledge <đường dẫn…>` | liệt kê tri thức liên quan |

### 5.3 Vòng chạy `design`

- Việc `normal`: như `require` (viết → kiểm máy → chấm → người).
- Việc `high`, trước mọi kiểm của stage (`CAP-design-07`), `next` tính bước từ file và dấu:

| Tình trạng | Bước |
|---|---|
| chưa có `design` | `work`: trình quyết định, không đề xuất, không xếp hạng, `Chosen: none`, chưa có `### Critique` |
| có `DEC` chưa được người chọn | `human`: `choose` |
| có `DEC` đã chọn, chưa có `### Critique` | `work`: viết phản biện |
| có `DEC` chưa được người giữ sau phản biện | `human`: `confirm` hay `choose` |
| mọi `DEC` đã giữ, chưa có `DES` | `work`: viết phần còn lại |
| còn lại | ba bước thường |

- Sửa một `DEC` (trừ `Critique`) làm dấu chọn hết khớp: đường lưu cho agent đặt lại `Chosen: none` và bỏ `Reason`, và
  chỉ trong trường hợp đó. `Critique` cũ phải bỏ cùng lúc.
- `DEC` thiếu phương án thứ hai hay có `Serves` không giải được thì về lại agent, không trình người: dấu của người buộc
  vào chữ, sửa sau khi chọn là mất dấu (D-101).
- Chưa `DEC` nào có dấu chọn thì đường lưu không nhận `### Critique`: phản biện trước khi chọn là đề xuất (D-100).
- Thiết kế không có `DEC` nào vẫn phải được duyệt.

### 5.4 `breakdown`

- Máy đếm file ở điểm xuất phát (trừ `docs/aw/`) khớp `Code` của mỗi task; vượt `Max files per task` thì đòi
  `Over threshold reason` và bước `human`. Dấu phủ `Code` và lý do.
- Không task nào vượt ngưỡng thì stage không dừng chờ người.
- Mẫu `Code` là tên một thư mục ở điểm xuất phát (không khớp file nào): **cảnh báo**, nêu cách viết `<thư mục>/**`
  (D-102).
- `Proof` không phải `manual` và không khớp dòng lệnh nào của `implement` trong lời khai: **không đạt**, lời báo nêu các
  dòng dùng được (D-243, trước đó chỉ cảnh báo). Không bắt ở task đã xong, và chưa bắt khi còn task đang mở hay chờ
  bản kiểm tay. Gói của `breakdown` in sẵn các dòng đó.
- `Fixes` chưa giải được ở lát này (chưa có báo cáo rà): không đạt.

### 5.5 Bỏ stage

- Thứ tự stage của một việc bỏ stage mà loại việc `Skipped`, và stage `Optional` mà `requirements` đã duyệt ghi ở
  `## Skipped stages`.
- `INV-013` (kiểm ở `breakdown`): ghi bỏ một stage không `Optional` là không đạt; `bugfix`, `refactor` mức `high` mà
  bỏ `design` là không đạt; stage `Optional` không chạy mà không ghi là không đạt.
- Việc `high` loại `bugfix`, `refactor` ghi bỏ `design`: cảnh báo ngay ở `require`, cả trong gói người duyệt (D-102).
- Việc bỏ `design` mà cần một quyết định: mở lại `require` (SP3b §5.7).
- Việc bỏ `design` mà còn `design.md` chưa duyệt (lưu trước khi bỏ): stage sau dừng ở bước `human` (vì `INV-001`) kèm
  hai lối ra: người `aw approve design` (không chạy kiểm hay chấm cho stage đã bỏ, màn hình nói rõ), hoặc mở lại `require`.
  `aw reopen` một stage việc không chạy bị từ chối (D-100).

### 5.6 Làm lại

- Sau khi input được duyệt lại, máy so dấu vân tay từng khúc: `DEC`, `DES` phục vụ một `REQ` đã đổi; `TSK` có
  `Serves` đã đổi hay `Based on` một `DEC` đã đổi → vào `state.redo`.
- Agent chỉ thêm (`redo add`). Gói `work` nêu danh sách cùng mục mới và mục bị xoá; lưu bản dựng từ input mới là cách
  agent nhận đã xét.
- Gói duyệt lại cho người hiện danh sách làm lại và giữ nguyên (D-069). Danh sách đóng khi stage xong lại.
- Test của yêu cầu và trạng thái task: SP4b2.

### 5.7 Kiểm và chấm

| Luật | Cách giữ |
|---|---|
| CAP-design-01, 08, 09 | checker trên khuôn |
| CAP-design-04, 07 | dấu `confirm` từng `DEC` (và dấu chọn ở việc `high`) khớp nội dung, cùng dấu `approve` |
| CAP-design-06 | `Durable` khớp bản ghi của người |
| CAP-design-02, 03, 05, 10 | lượt chấm `design`; gói có tri thức khớp `Existing code` ở điểm xuất phát; `10` chỉ ở việc `high` |
| CAP-breakdown-01, 04, 06 | checker; `06` đối chiếu dấu |
| CAP-breakdown-05 | dấu `confirm` của task |
| CAP-breakdown-02, 03 | lượt chấm `breakdown` |
| INV-003, 004, 013 | checker ở `breakdown` (phần phát hiện của `INV-003` thuộc 4c) |
| INV-005 | cảnh báo từ `design`; phần chặn thuộc 4c |
| INV-001, 014, 015, 016, 017 | mở sang hai stage |

Sổ đăng ký: dòng “chưa làm” của `implement` đổi sang `SP4b2`.

### 5.8 Kiểm thử

Unit test cho từng checker và khuôn. Kịch bản đầu cuối thêm vào bộ của SP4a: `feature` đường thẳng tới hết
`breakdown`; `high` đủ bốn bước, đổi lựa chọn sau phản biện; sửa `DEC` đã chọn; thiết kế không quyết định; `bugfix` bỏ
`design`; `high` `bugfix` không bỏ được; `chore`; task vượt ngưỡng rồi nới phần mã sau xác nhận; mở lại `require` sinh
danh sách làm lại; chấm `design` không đạt.

Repo thật (E2, D-097): người chạy `aw` trên chính repo engine với một thay đổi nhỏ có thật, đích `v2`, tới hết
`breakdown`; SP4b2 làm tiếp chính việc đó.

## 6. Để người làm quyết
Cấu trúc module; tên mã lỗi và câu chữ; trường JSON phụ; cách trình danh sách làm lại.

## 7. Quyết định của agent (người đọc lại khi duyệt)
1. `approve design` hỏi từng `DEC` trong một lệnh (§5.2).
2. Việc `high`: `choose` rồi `confirm`; bảng bước ở §5.3; đường lưu được đặt lại `Chosen` khi `DEC` đổi. **Sửa spec 3b
   §5.1** (thêm `choose`, `redo add`).
3. `## Existing code` là danh sách mẫu đường dẫn (§5.1). **Sửa spec 3a §5.4.**
4. `Proof` lạ chỉ cảnh báo ở `breakdown` (§5.4). **Đã đổi ở D-243: không đạt.**
5. Mục mới hay bị xoá chỉ được nêu trong gói; việc lưu là lời nhận đã xét — máy không chứng minh được hơn (§5.6).
6. Thử repo thật chia hai chặng, chặng đầu thuộc lát này (§5.8).

## 8. Xong SP4b1 khi
- Người duyệt spec và plan.
- Điều ở §1 và kịch bản §5.8 đạt trên CI ba hệ điều hành; không luật nào của `design`, `breakdown` còn “chưa làm”.
- Chặng repo thật ở §5.8 đã chạy, kết quả ghi vào plan.
- Chỗ spec SP3 sai khi hiện thực được ghi thành quyết định và sửa spec.
