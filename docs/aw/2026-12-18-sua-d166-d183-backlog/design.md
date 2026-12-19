# Design

## DEC-1 — Nguồn danh sách lệnh test cho lượt chạy tái hiện trong cây base
- Serves: REQ-1
- Chosen: A
- Durable: no

### Problem
Lượt chạy test ở điểm xuất phát (`ensure_base` → `run_tests`) dùng danh sách lệnh của `ctx.declaration` — lời khai đọc tại base. File test tái hiện mới của việc bugfix không nằm trong lệnh của lời khai base nên lượt base không chạy tới nó, việc chứng minh "đỏ ở base" kẹt (D-166). Cần chọn nguồn danh sách lệnh cho lượt chạy trong cây base.

### Option A
Lượt chạy trong cây base dùng danh sách lệnh `test` của lời khai **ở đầu nhánh việc (HEAD)** (`git show HEAD:aw/repo.md`, parse được thì dùng, hỏng thì quay về lời khai base như cũ). Đánh đổi: một Semantic mới — lượt chạy base dùng lệnh của một bản lời khai khác bản của cây đang chạy; đổi lại nhất quán với INV-017 sau D-166(1) (nhật ký đạt khi khớp một trong hai bản), người không phải khai cả hai lệnh, và đúng lựa chọn phương án A người đã chốt (D-184).

### Option B
Giữ lệnh của lời khai base cho lượt base, bắt buộc khuôn khai báo theo thư mục/mẫu ngay ở base (bắt buộc khuôn — phương án B của D-166). Đánh đổi: không đổi semantic chạy; nhưng mọi repo phải khai lệnh test dạng thư mục ngay từ đầu, người khai phải nhớ luật, và các lời khai hiện có (khai theo nhóm file cụ thể) vẫn kẹt với file tái hiện mới.

## DEC-2 — Cách thể hiện "chỉ chấm bản chép hiện hành" cho `CAP-plan-09`
- Serves: REQ-2
- Chosen: A
- Durable: no

### Problem
Hai lượt chấm độc lập fail `CAP-plan-09` vì rule hiện chữ "mỗi nguồn" bao cả bản chép cũ đã bị `Replaces` thay (D-183 phát hiện 1). Cần chọn cách làm cho lượt chấm chỉ đánh giá bản chép hiện hành.

### Option A
Đổi chữ rule trong `interface/stages/00-plan.md`: bản chép được chấm là bản **hiện hành** — bản mới theo `Replaces` thay bản cũ, bản cũ chỉ còn là lịch sử. Đánh đổi: chỉ đổi chữ hợp đồng (sinh lại `interface/generated`, hợp đồng đổi nên repo phải duyệt lại lời khai ở lần pin kế); đổi lại đúng nguyên nhân, không thêm cơ chế, bản chép cũ vẫn giữ nguyên trong artifact (CAP-plan-05 không đổi).

### Option B
Giữ nguyên chữ rule; engine loại file nguồn bị thay khỏi gói chấm và khỏi phiên bản artifact (máy lọc theo bảng `Replaces`). Đánh đổi: chữ rule không đổi; nhưng thêm cơ chế lọc mới ở `judge.py`/`packages.py`, lệch với CAP-plan-05 ("bản mới được thêm bên cạnh") và với mã hiện có (`artifact_of` theo đường dẫn), phải đổi nhiều chỗ đụng phiên bản và dấu duyệt.

## DES-1 — Đọc lời khai HEAD cho lượt chạy base (`REQ-1`)
- Serves: REQ-1

`src/aw/evidence.py`: thêm hàm dựng lời khai từ HEAD (`git show HEAD:aw/repo.md`, parser như `load_at` đang dùng; parse hỏng thì trả None). `ensure_base` khi `ctx.base is not None` chạy `run_tests` với danh sách lệnh `test` của lời khai HEAD (None thì dùng `ctx.declaration` như cũ); masking lấy từ bản lời khai đang dùng. Khóa cache `base_key` cộng thêm digest của bản lời khai HEAD để đổi lời khai ở HEAD thì lượt base chạy lại. Log lượt base ghi kèm phiên bản lời khai đã dùng; INV-017 (đã chấp nhận cả hai bản từ D-166(1)) không cần đổi. Test mới trong `tests/engine/test_repro.py`: khai thêm lệnh phủ file tái hiện ở HEAD, base không có → lượt base chạy tới file đó và báo test đỏ ở base; revert thì đỏ.

## DES-2 — Chữ rule mới và sinh lại hợp đồng (`REQ-2`)
- Serves: REQ-2

Sửa rule của `CAP-plan-09` trong `interface/stages/00-plan.md` theo DEC-2 Option A (giữ các dòng Rule/Judged by/Artifact/Fail example, chỉ đổi câu Rule); chạy `python -m aw_compiler generate --root interface` sinh lại `interface/generated/overview.md`; `python -m aw_compiler check --root interface` phải đạt. Test mới: gói chấm stage `plan` dựng từ hợp đồng thật chứa chữ "hiện hành" (khẳng định bằng tìm chuỗi trong gói, cạnh test gói hiện có trong `tests/engine/`).

## DES-3 — Chữ lý do SYNC nêu đủ trình tự (`REQ-3`)
- Serves: REQ-3

`src/aw/sync.py` `_finish`: chữ `reason` của reopen entry SYNC sửa thành nêu đủ ba bước theo thứ tự — (1) người `aw reject work-item` (bắt buộc trước, vì cổng lời khai còn đọc ở base cũ đang có dấu), (2) agent đặt `Base` của `work-item.md` sang đầu nhánh đích vừa kéo về và lưu lại, (3) người duyệt lại work-item. Test mới trong `tests/engine/test_sync.py` khẳng định chữ chứa `aw reject work-item` và thứ tự trên.

## DES-4 — Gợi ý khai theo file trong từ chối `Modified tests` (`REQ-4`)
- Serves: REQ-4

`src/aw/checks/implement.py`: các Finding liên quan thiếu khai báo ở `Modified tests` thêm câu gợi ý "có thể khai theo file — một dòng `Test` là đường dẫn file phủ mọi test trong file đó". Chỉ đổi chữ Finding, không đổi luật `covers()`. Test mới cạnh test `Modified tests` hiện có khẳng định chuỗi gợi ý có mặt trong thông báo.

## DES-5 — Ví dụ con trỏ `Tests` dựng từ báo cáo cuối (`REQ-5`)
- Serves: REQ-5

`src/aw/checks/implement.py` (hai Finding ở `Tests` hiện chỉ nêu dạng chung `test:<file>::<tên>`): khi báo cáo JUnit cuối có test khớp yêu cầu, thông báo in thêm một ví dụ con trỏ đúng dựng từ tên dotted của báo cáo (`a.b.Class::test_x` → `test:<file>::a.b.Class::test_x`). Không có báo cáo thì giữ chữ dạng chung như cũ. Test mới: fixture báo cáo dotted, khẳng định ví dụ có mặt và đúng chuỗi.

## DES-6 — Thông báo kept rỗng nói rõ lý do (`REQ-6`)
- Serves: REQ-6

`src/aw/keep.py`: khi danh sách dòng được giữ rỗng (sau `reject` hay khi artifact đổi), khung báo cáo/thông báo ghi câu trực tiếp "không có dòng nào được giữ — Artifact đã đổi/toàn bộ bị từ chối, lượt rà bắt đầu lại từ đầu" thay vì chỉ im lặng hay thông báo gián tiếp. Test mới trong `tests/engine/test_review.py` cho kịch bản kept rỗng khẳng định câu trên.

## DES-7 — INV-013 chỉ dẫn khuôn bảng rỗng (`REQ-7`)
- Serves: REQ-7

`src/aw/checks/breakdown.py` (`inv_013`/`skip_warnings`): khi thấy sentinel `none` ở `## Skipped stages`, lời từ chối ghi rõ khuôn đúng: giữ dòng header của bảng, không có dòng nào — không nhận `none`. Chỉ đổi chữ, không nhận thêm giá trị. Test mới trong `tests/engine/test_breakdown.py` khẳng định chữ chỉ dẫn có mặt.

## DES-8 — Nêu rõ cái gì hết hiệu lực khi cascade (`REQ-8`)
- Serves: REQ-8

`src/aw/loop.py`/`src/aw/packages.py`: khi một artifact đổi sau duyệt làm mở lại stage/chấm lại hay mở lượt rà mới, gói bước kế thêm một mục liệt kê: artifact vừa đổi (tên file) và các lượt/stage vừa hết hiệu lực. Dữ liệu đã có trong `state.reopen`/`pending` — chỉ cách đọc ra in, không đổi lưu trạng thái. Test mới trong `tests/engine/test_loop_verify.py`: đổi `change.md` sau lượt rà → gói nêu `change.md` và lượt rà mở lại.

## DES-9 — Báo trước thời gian chạy full suite khi khai tái hiện (`REQ-9`)
- Serves: REQ-9

`src/aw/evidence.py` (`repro` và chữ lưu khi ghi tái hiện): thêm câu báo trước "lượt tái hiện chạy cả bộ lệnh `test` đã khai ở điểm xuất phát, có thể mất hàng chục phút" vào kết quả lệnh `aw repro` và vào gói bước kế của việc bugfix ở `implement`. Test mới trong `tests/engine/test_repro.py` khẳng định câu có mặt; revert thì đỏ.

## Existing code

- `src/aw/evidence.py` — `ensure_base`, `run_tests`, `_test_commands`, `base_key`, `repro`: chỗ sửa cho DES-1 và DES-9.
- `src/aw/sync.py` — `_finish` dựng chữ lý do SYNC: chỗ sửa cho DES-3.
- `src/aw/checks/implement.py` — Finding của `Modified tests` và `Tests`: chỗ sửa cho DES-4, DES-5.
- `src/aw/keep.py` — dựng thông báo dòng được giữ: chỗ sửa cho DES-6.
- `src/aw/checks/breakdown.py` — `inv_013`/`skip_warnings`: chỗ sửa cho DES-7.
- `src/aw/loop.py` — gói bước kế và trạng thái reopen: chỗ đọc để in cho DES-8.
- `src/aw/packages.py` — gói bước kế: chỗ đọc để in cho DES-8.
- `interface/stages/00-plan.md` — chữ rule `CAP-plan-09`: chỗ sửa cho DES-2.
- `interface/generated/overview.md` — bản sinh từ interface: sinh lại cho DES-2.
- `tests/engine/test_repro.py` — test cho DES-1 và DES-9.
- `tests/engine/test_sync.py` — test cho DES-3.
- `tests/engine/test_review.py` — test cho DES-6.
- `tests/engine/test_breakdown.py` — test cho DES-7.
- `tests/engine/test_loop_verify.py` — test cho DES-8.
- `tests/engine/test_packages.py` — test gói chấm chứa chữ rule mới cho DES-2.

## Knowledge

none — lời khai repo khai `Knowledge documents: none`, không có tài liệu tri thức bền vững nào về mã bị đụng; thiết kế không dựa vào hay đi ngược tri thức nào.
