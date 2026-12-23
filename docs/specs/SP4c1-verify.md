# SP4c1 — Engine: `verify` và đo hiệu năng

Trạng thái: **đã duyệt** (D-108). Quyết định nền: D-107. Luật: `interface/stages/05-verify.md`, `interface/invariants.md`.
Dữ liệu: `docs/specs/SP3a-data.md` §5.4–5.7. Vòng chạy: `docs/specs/SP3b-run.md` §5.6, 5.7. Khung đã có: SP4a, SP4b1, SP4b2.

## 1. Mục tiêu và vì sao

Sau `implement`, một agent khác rà thay đổi, máy kiểm báo cáo, người xác nhận. Thiếu lát này thì agent viết mã cũng là
agent chấm mã.

**Xong lát này:** trên repo mẫu, bản `.pyz` ở Linux, macOS, Windows chạy được hai đường:
- báo cáo `merge` được xác nhận → `next` nói `deploy` thuộc SP4c2;
- báo cáo `do-not-merge` → `breakdown` nối task sửa → `implement` → rà lượt 2, giữ được kết luận cũ còn đúng.

## 2. Mục tiêu / không mục tiêu / phản mục tiêu

Mục tiêu:
- Mọi capability của `verify` và `INV-002, 005, 007, 011, 018` có nơi giữ (§5.9).
- Người chỉ dừng khi báo cáo đã qua mọi kiểm của máy.

Không mục tiêu: `deploy`, `sync`, `comment`, `import` (SP4c2); sast, sca và `operate` (SP4d); chứng minh phiên rà mở tay
là phiên mới; hook chặn lệnh (SP5). Kiểm “nhánh việc chứa đầu nhánh đích” trước khi rà cũng ở SP4c2, vì cần `sync`.

Phản mục tiêu:
- “Nên merge” được tính khi thiếu một kết quả do máy chạy.
- Agent tự giữ một kết luận mà máy không cho giữ.
- Agent rà sửa được mã.

## 3. Ràng buộc
Như SP4a §3. Chỉ thư viện chuẩn. Lệnh không qua shell. Code làm trước lần thử repo thật (D-110).

## 4. Phương án

| Chỗ | Chọn | Đã loại, và vì sao |
|---|---|---|
| cắt lát | 4c1 rồi 4c2 | một lát: quá lớn để rà kỹ |
| khởi agent rà | lệnh `Review`, không có thì phiên mở tay | chỉ lệnh: agent không có lệnh không giao diện thì kẹt; chỉ tay: người phải làm nhiều hơn |
| đo hiệu năng | có mục tiêu thì máy luôn đo | agent chọn có đo không: bỏ sót được cả khi đã có mục tiêu |
| giữ kết luận | làm ngay | rà lại hết mỗi lượt: sửa nhỏ tốn như lượt đầu |

## 5. Thiết kế

### 5.1 Lệnh

| Ai | Lệnh | Làm gì |
|---|---|---|
| máy | (trong `next`) | mở lượt, dựng khung, khởi agent rà, chạy kiểm |
| agent rà | `save review/<n>.md`, `save <kết quả chấm>` | như mọi artifact; chỉ khi rà bằng phiên mở tay |
| người | `set FIND-n fix\|skip` | chọn cho phát hiện `should-fix` |
| người | `accept` | ghi tên người yêu cầu và lời chấp nhận |
| người | `read-sensitive` | ghi tên người đã đọc mã nhạy cảm |
| người | `confirm EXC-n`, `approve touched`, `approve review-report` | như các stage trước |

Lệnh của người đòi terminal thật.

### 5.2 Thứ tự trong `next`

| Bước | Tình trạng | Kết quả |
|---|---|---|
| 1 | chưa có lượt cho phiên bản thay đổi và input hiện tại | máy mở `review/<n>.md` (§5.3) |
| 2 | agent chưa rà xong | chạy `Review`, hoặc bước `session` (§5.4) |
| 3 | báo cáo sai khuôn, thiếu mục, phán quyết không khớp | `fix`, giao lại agent rà; đếm vào trần lỗi |
| 4 | báo cáo ghi `merge`, chưa có kết quả máy | máy chạy e2e, đo, quét động (§5.5) |
| 5 | có kết quả máy không đạt mà chưa thành phát hiện hay ngoại lệ | `fix`, giao lại agent rà |
| 6 | chờ người | `human`, gom một gói (§5.8) |
| 7 | người từ chối phần bị đụng, ngoại lệ hay báo cáo | `fix`, giao lại agent rà |
| 8 | báo cáo đã duyệt, còn phát hiện cần sửa chưa có task | stage kế: `breakdown` |
| 9 | báo cáo đã duyệt, `merge` | xong; `deploy` thuộc SP4c2 |

- Mã đổi ngoài `docs/aw/` ở stage này thì không đạt (`INV-017`).
- Phát hiện cần sửa: mọi `block`, và `should-fix` mà người chọn `fix`. Người chọn `fix` ở báo cáo `merge` thì việc
  quay lại `breakdown`, chưa được merge.
- `do-not-merge` mà mọi phát hiện `block` đã có task: đi tiếp theo thứ tự stage; hết `implement` thì mở lượt mới.
- `do-not-merge` mà không có phát hiện nào phải sửa là báo cáo không hợp lệ: nó không chỉ ra đường đi tiếp. Riêng khi
  lý do là câu hỏi mở đang chờ thì hợp lệ; bước kế là `human`: trả lời câu đó.

### 5.3 Mở lượt và khung
Máy ghi `evidence/review.json` (SP3a §5.5) rồi điền sẵn vào khung:
- `Change version`, `Base`, mọi `REQ-n`;
- phát hiện máy của `CAP-verify-13`, `By: machine`: agent không sửa hay xoá được; nhiều mục cùng luật và file gom vào
  một phát hiện;
- phát hiện chưa được sửa của lượt trước;
- kết luận được giữ (§5.7).

### 5.4 Agent rà
- Gói rà: luật của stage theo loại việc, input, diff với điểm xuất phát (lượt sau: thêm diff với lượt trước), quy ước,
  tri thức liên quan, lời nhắc nội dung không tin cậy là dữ liệu.
- **Lệnh `Review`:** gói vào stdin. Agent đọc cây việc, trả ra stdout một JSON: nội dung báo cáo và phán từng capability
  `agent`. Máy kiểm khuôn rồi lưu. Giới hạn 60 phút. Kết quả chỉ có phán `pass` với con trỏ không giải được và không có
  phán `fail`: chưa phải phán quyết — không ghi, lượt về bước `session`; bản ghi như thế đã có từ trước không tính
  (D-205, như D-197 ở đường lượt chấm).
- **Mở tay:** lệnh trống hay hỏng thì bước `session`. Phiên mới ghi nháp và `save`. Báo cáo ghi `manual`; gói cho người
  cảnh báo rõ. Lượt đã có kết quả bằng lệnh thì không nhận kết quả mở tay (như D-096). Phiên tay trả lời xong thì
  những lỗi giữ lại từ lượt chạy lệnh trước được xoá: từ D-199 (ở lần chạy thật của D-198 engine còn chạy lại lệnh ở
  mỗi `aw next` dù phiên đã phán, tới khi việc `stuck`). Trong lúc chờ phiên, `aw next` không chạy lại lệnh rà; người
  thôi chờ bằng `aw continue` (D-209).
- Gói cho người nói căn cứ của phán `met`: test đạt trong lượt máy chạy (`evidence/test.json`) hay bản ghi kiểm tay; máy
  không có bằng chứng agent rà tự chạy test (D-209).
- Cả hai đường: cây mã và `HEAD` phải y nguyên sau khi agent rà chạy; khác thì kết quả bị bỏ, người xử lý.
- Phán `agent` ghi vào `judgements/verify-<n>.json`; `pass` cần con trỏ giải được (`INV-016`). `CAP-verify-09` theo
  từng tài liệu (SP3c §5.8).

### 5.5 Kết quả do máy chạy
Chỉ chạy khi báo cáo ghi `merge`. Ghi ở `## Machine results` và `evidence/review.json`, theo phiên bản thay đổi, lời
khai và engine; trong cùng lượt thì dùng lại, sang lượt khác thì chạy lại.

| Loại | Chạy | Đạt khi |
|---|---|---|
| e2e | mọi dòng `e2e`, trên thay đổi | mã thoát 0, JUnit (nếu khai) có ít nhất một test và không test nào hỏng |
| đo | dòng `performance` của `verify`, khi có mục tiêu | mọi mục tiêu đạt (§5.6) |
| quét động | dòng `dast`, việc `high`, trên thay đổi và điểm xuất phát | không phát hiện mới từ `Blocking severity` trở lên |

- Không khai lệnh cần chạy, lệnh hỏng hay quá 60 phút: không đạt.
- Quét động:
  - Khớp phát hiện hai bên theo luật SARIF và vị trí; không có vị trí thì theo luật và thông điệp. Không khớp là mới.
  - Phiên bản bộ quét hai bên khác nhau, hoặc điểm xuất phát không quét được: mọi phát hiện là mới.
  - SARIF không có `security-severity`: `error` = `high`, `warning` = `medium`, còn lại `low`.
  - Mục chặn có thể có `EXC-n`; mã mục là `dast:<luật>:<vị trí>` hay `dast:not-run`.
- `Machine results` chỉ máy ghi. Nó nằm trong báo cáo người duyệt.

### 5.6 Hiệu năng
- `REQ-n` thêm trường không bắt buộc `Target`: `<metric> <= <số> <đơn vị>`, hoặc `>=`. Bắt buộc khi
  `Kind: performance`. Đọc ở bản yêu cầu đã duyệt.
- Có `Target` thì máy luôn đo. Metric thiếu, trùng hay khác đơn vị: không đạt.
- Không `REQ` nào có `Target`: báo cáo có `## Performance impact` ghi `none` kèm lý do và ít nhất một con trỏ `code:`,
  hoặc có phát hiện `block` đòi quay lại `require` để thêm mục tiêu.
- Yêu cầu đã có `Target` cho một phần, thay đổi lại ảnh hưởng phần khác: agent rà vẫn phải ghi phát hiện `block`.
- **`INV-011` (`perf`, ở `implement`):** máy chạy cùng dòng `performance` của `implement` trên điểm xuất phát và thay
  đổi, ghi `performance.json`. Thiếu một bên, khác tập metric hay đơn vị thì không đạt. Lệnh đọc từ lời khai ở điểm xuất
  phát nên cách đo giống nhau. `implement` chỉ đòi có số; đạt mục tiêu hay không do `verify` phán.

### 5.7 Giữ kết luận từ lượt trước
- Chỉ xét báo cáo đã được duyệt gần nhất, và commit của nó còn đọc được.
- Máy tính đúng điều kiện của `CAP-verify-18`, so file theo blob. Con trỏ `code:` đổi khi cả file đổi.
- `CAP-verify-09`: thêm hay đổi một tài liệu liên quan thì phán lại phần tài liệu đó.
- Agent chỉ bớt, ghi ở `## Not kept`. Thêm hay sửa dòng được giữ thì `save` từ chối.
- Lời chấp nhận chỉ được chép khi agent rà phán `CAP-verify-19` đạt; người đọc mã nhạy cảm theo SP3a §5.7.
- Kết quả máy chạy không bao giờ được giữ.

### 5.8 Gói cho người
`show` in theo thứ tự: phán quyết merge, phát hiện `block`, phán quyết từng yêu cầu, `should-fix` cần chọn, kết quả máy,
kết luận được giữ, cách khởi agent rà, rồi lệnh cho từng việc:
- mọi báo cáo: chọn từng `should-fix`, rồi `approve review-report`;
- thêm khi `merge`: `EXC-n`, phần bị đụng, câu `review-blocking`, đọc mã nhạy cảm, chấp nhận.

`approve review-report` luôn là bước cuối, vì trường người ghi nằm trong báo cáo. Nó bị từ chối nếu còn việc ở trên.

### 5.9 Kiểm

| Luật | Cách giữ |
|---|---|
| CAP-verify-01, 03, 09–12, 19 | phán của agent rà kèm con trỏ; máy kiểm hình và đủ mục |
| CAP-verify-02 | đủ trường; `merge` chỉ khi không `block`, mọi `REQ` là `met` (hay `pending` vì câu `non-blocking`), test và quét cuối đạt trên đúng phiên bản |
| CAP-verify-04, 05, 14 | §5.5, 5.6 |
| CAP-verify-06, 07, 08, 15, 16 | dấu của người (§5.8) |
| CAP-verify-13 | máy ghi phát hiện (§5.3) |
| CAP-verify-17 | như `CAP-implement-14`; thêm mục `notes:<phụ thuộc>` phủ tên và hai phiên bản |
| CAP-verify-18 | §5.7 |
| INV-002, 018 | chặn khi `merge` |
| INV-003 | mở thêm: task `Fixes` trỏ tới `FIND-n` có thật; mọi phát hiện cần sửa có task |
| INV-005, 007 | chặn |
| INV-011 | §5.6 |
| INV-001, 014, 015, 016, 017 | mở sang `verify` |

- Danh mục bảo mật (việc `high`): mỗi hạng mục của lời khai đúng một dòng.
- Phần chưa làm đổi nhãn: `deploy`, `sync`, `comment`, `import` → `SP4c2`; `operate` → `SP4d`.
- `FIND` trong con trỏ giải được.

### 5.10 Kiểm thử
Unit test cho từng checker, bộ đọc SARIF, số đo, luật giữ. Repo mẫu dùng lệnh rà, e2e, đo, quét giả. Kịch bản đầu cuối:
1. `merge` thẳng; rà bằng phiên mở tay; lệnh rà sửa mã → bị bỏ.
2. `merge` dù có `block`, thiếu `REQ`, hay con trỏ hỏng → `fix`.
3. e2e thiếu, hỏng; `do-not-merge` không chạy e2e.
4. Có mục tiêu: đạt, không đạt, thiếu metric. Không mục tiêu: thiếu lý do. Việc `perf` đi hết.
5. Việc `high`: phát hiện động mới, có sẵn, lệnh hỏng; ngoại lệ được xác nhận rồi mã đổi.
6. `do-not-merge` → task sửa → lượt 2 giữ phán quyết cũ; file đổi thì không giữ; agent thêm dòng giữ → từ chối.
7. Người chọn `fix` một `should-fix`; từ chối phần bị đụng; sửa báo cáo sau duyệt.
8. Mã nhạy cảm, lời chấp nhận, câu `review-blocking`.
9. `bugfix` thiếu con trỏ hành vi; `chore` thiếu ghi chú phát hành.

Repo thật: đi tiếp việc của SP4b2 tới báo cáo được xác nhận; người làm bước của người.

## 6. Để người làm quyết
Cấu trúc module, mã lỗi, câu chữ, trường JSON phụ.

## 7. Quyết định của agent (người đọc lại khi duyệt)
1. Agent rà chạy bằng lệnh trả JSON, máy lưu; không tự gọi `next`/`save`. **Sửa spec 3b §5.6.** Lý do: hai tiến trình
   không cùng ghi một việc.
2. Thêm `Target` vào `REQ-n` và `## Performance impact` vào báo cáo. **Sửa spec 3a §5.4.**
3. Giới hạn 60 phút cho lệnh rà, e2e, đo, quét động.
4. File đổi là con trỏ vào file đó hết giữ (chặt hơn so dòng). Cái giá: phán lại nhiều hơn.
5. Người chọn `fix` ở báo cáo `merge` thì chưa được merge.
6. `do-not-merge` phải có phát hiện cần sửa, hay câu hỏi đang chờ.
7. Cách đổi mức SARIF khi thiếu điểm số.
8. Thêm lệnh `accept`, `read-sensitive`. **Sửa spec 3b §5.1.**

Các chỗ “Sửa spec” đã sửa.

## 8. Xong SP4c1 khi
- Người duyệt spec và plan; người đã thử SP4b1, SP4b2.
- §1 và §5.10 đạt trên CI ba hệ điều hành; không luật nào của `verify` còn “chưa làm”.
- Chặng repo thật đã chạy, kết quả ghi vào plan.
