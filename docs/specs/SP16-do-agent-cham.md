# SP16 — Đo agent chấm bằng bộ đề có lỗi cài sẵn

Trạng thái: **công cụ và bộ đề đã làm trên nhánh `feat/enhance-1-7`; chưa đo lần nào với agent thật** (D-231), vì mỗi lượt tốn quota của người. Quyết định nền: D-096 (lệnh chấm là người phán), D-198 (phán không ổn
định), SP12 (dòng `aw-usage:`). Mã: `tools/bench/judge.py`, `tools/bench/cases.json`, `tools/bench/base/`.

## 1. Vì sao

Bốn stage đầu dựa vào lời phán của một agent. D-198 ghi: cùng một `task-plan`, lượt này `pass`, lượt sau `fail`. Chưa ai biết agent chấm bắt được bao nhiêu lỗi, báo nhầm bao nhiêu, và đổi mô hình hay lời dặn thì tốt lên
hay kém đi. Không đo thì mọi thay đổi ở phần chấm là đoán.

**Mục tiêu:** một lệnh cho ba con số: tỉ lệ bắt lỗi, tỉ lệ báo nhầm, độ ổn định; kèm chi phí.

**Không mục tiêu:** đo agent rà (`verify`) và `operate` — hai lượt đó cần một việc đã có mã, bằng chứng và khung báo cáo, để đợt sau; chạy trong CI; đặt ngưỡng đạt.

**Phản mục tiêu:** chỉnh lời dặn cho khớp đúng bộ đề này.

## 2. Phương án

| | Được | Mất |
|---|---|---|
| **A. Một việc mẫu tốt, mỗi ca cài đúng một lỗi (chọn)** | biết chắc đáp án; ca sạch đo được báo nhầm | là đề tự soạn, dễ hơn việc thật |
| B. Dùng năm việc thật ở `docs/aw/` | việc thật | không có đáp án: chỉ có lời phán của chính agent đang bị đo |
| C. Một mô hình khác chấm lại lời phán | không phải soạn đề | thêm một người chấm cũng chưa được đo |

## 3. Bộ đề

- `base/`: một repo nhỏ (đăng nhập) và việc “khoá tài khoản sau 5 lần sai” từ `work-item.md` tới `task-plan.md`. File mã mang đuôi `.txt` để công cụ của repo này không nhận nhầm là mã của nó.
- `cases.json`: 20 ca. 15 ca cài một lỗi (hai ca là chỗ ngờ của SP19, không phải capability), 5 ca sạch (mỗi bước chấm một ca). Mỗi ca ghi các chỗ sửa trên `base/`, mã hay đoạn phải bị đánh, và vì sao.
- Mọi mã mà agent chấm ở `plan`, `require`, `design`, `breakdown` có ít nhất một ca, trừ `CAP-design-10` (chỉ có ở việc `high`).
- Chữ cần thay phải có đúng một chỗ ở `base/`; không thì công cụ báo bộ đề hỏng. Sửa `base/` không thể làm một ca âm thầm thành ca sạch.
- Test chạy các checker của máy trên từng ca: lỗi cài phải là lỗi **chỉ agent chấm thấy được**.

## 4. Đo

```
python tools/bench/judge.py            # kiểm bộ đề, nói sẽ hỏi bao nhiêu lượt; không hỏi ai
python tools/bench/judge.py --run --runs 5 --out ket-qua.json
```

- Gói chấm do chính `judge.package` dựng, câu trả lời do chính `judge.parse_result` đọc. Con trỏ không giải được ở một câu trả lời toàn `pass` thì lượt đó không tính, như engine làm.
- Mặc định gọi `tools/agent/claude.py`; `--judge`, `--isolated` để đo lệnh khác; `--only` để chạy vài ca.
- **Bắt được:** mọi mục đã cài đều bị đánh. Mục khác bị đánh thêm ở ca có lỗi cài chỉ được kể, không tính là báo nhầm: một lỗi có thể kéo theo lỗi khác.
- **Báo nhầm:** có mục bị đánh ở ca sạch.
- **Ổn định:** mọi lượt của một ca đánh cùng các mục.
- Lượt không có lời phán (quá giờ, sai hình, thoát lỗi) đếm riêng, không tính là bắt hay lọt.
- Kết quả `aw-judge-bench/1` ghi dấu vân tay của bộ đề và của lệnh, để hai lần đo chỉ được so khi cùng bộ đề.

## 5. Giá của một lần đo

Mặc định 20 ca × 3 lượt = 60 lượt hỏi. Muốn biết tiền trước thì chạy một ca một lượt (`--only plan-sach --runs 1`): dòng cuối in ước tính của Claude Code cho lượt đó.

## 6. Giới hạn

- Ca sạch là “sạch” theo người soạn. Agent chấm báo một lỗi có thật ở `base/` thì phải sửa `base/`, không phải trách agent: đọc `notes` trong file kết quả trước khi tin con số báo nhầm.
- 15 lỗi cài là ít. Con số cho biết hướng (trước và sau một thay đổi), không phải chất lượng tuyệt đối.
