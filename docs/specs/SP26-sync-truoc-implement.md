# SP26 — `aw sync` không làm kẹt việc chưa tới `implement`

Trạng thái: **người đã chọn cách A** (2026-12-31, D-265); mã xong, đã merge (PR #137), phát hành cùng `v2.0.0.dev16` (D-267). §1 tới §5 là lúc viết nháp; chỗ khác nháp ở §8. Nền: D-095, D-261, SP4c2 §5.4, SP17, `INV-017`.

## 1. Vì sao

Việc chưa tới `implement` mà chạy `aw sync` thì đứng hẳn: `INV-017` coi mọi file nhánh đích vừa mang vào là “nhánh việc có commit đổi file ngoài thư mục việc”, và không lệnh nào của engine gỡ được. Chỉ còn cách bỏ việc, mở lại.
Có ở `dev14`, `dev15`, cả khi không lên bản và cả khi máy tự dời được điểm xuất phát.

Dễ gặp hơn D-261 đã ghi. `aw next` không bảo sync ở các bước đó, nhưng hai chỗ khác thì có:

- lời từ chối của guard khi agent sửa `aw/repo.md` (`_REDECLARE` ở `src/aw/guard.py`);
- `docs/guide/claude-code.md`, hai mục nói về đổi lời khai và mở thêm tool.

**Nguyên nhân.** `INV-017` so đầu nhánh việc với chỗ rẽ lúc `aw start` (`_fork`). D-095 chọn mốc đó vì agent dời được ref của nhánh đích, và ghi rõ “`aw sync` (SP4c) phải xử lý”. SP4c2 làm `aw sync` mà chưa xử lý phần này.
Test `test_inv_017_a_merge_of_the_target_keeps_the_fork_and_reports_its_files` cũng ghi điều đó.

**Mục tiêu:** sau `aw sync`, file đúng như nhánh đích có thì không bị tính cho việc. Việc đang kẹt sẵn cũng đi tiếp được khi lên bản mới.

**Không mục tiêu:** đổi luật ở `implement` và `verify`; cho agent tự `git merge` nhánh đích.

**Phản mục tiêu:** agent sửa mã trước `implement` mà `INV-017` không còn báo.

## 2. Các cách

| | Cách | Được | Mất |
|---|---|---|---|
| A | Trừ file mà lần `aw sync` đã ghi mang vào, khi file ở nhánh việc còn y như ở nhánh đích | gỡ đúng lỗi, gỡ cả việc đang kẹt | nới cách tính của `INV-017` (§4) |
| B | Từ chối `aw sync` trước `implement` | không nới luật, sửa nhỏ | việc đang dở không nhận được lời khai mới hay bản engine mới, phải bỏ và mở lại; việc đang kẹt vẫn kẹt |
| C | Dời hẳn mốc so sang đầu nhánh đích | ngắn nhất | việc mở bằng `--from` bị báo oan: mã có sẵn của nhánh nguồn thành “agent đổi” |

**Đề xuất: A.** B chỉ nên dùng nếu bạn không muốn nới gì ở `INV-017`.

## 3. Cách A làm gì

Gọi *rẽ* là chỗ rẽ như nay, *đích* là `sync.target_head` trong `state.json`, *chung* là tổ tiên chung của hai commit đó.

`INV-017` chỉ dùng *đích* khi đủ ba điều; thiếu một điều thì tính như nay:

1. *đích* là một commit có thật và nằm trong lịch sử của `HEAD`;
2. *đích* nằm trong lịch sử của ref nhánh đích mà engine vẫn đọc (`aw.target.ref`: của `origin` khi có `origin`);
3. *rẽ* và *đích* có tổ tiên chung.

Khi đó, với mỗi file ngoài thư mục việc:

| Nhánh đích có đổi file (từ *chung* tới *đích*) không | Bị báo khi |
|---|---|
| không | `HEAD` khác *rẽ* (như nay) |
| có | `HEAD` khác *đích* |

Dòng thứ hai bắt được cả hai kiểu: agent sửa thêm lên file nhánh đích mang vào, và agent đưa file đó về bản cũ.

Phần còn lại của `INV-017` (cây chưa commit, nhật ký lệnh) giữ nguyên. `interface/` không đổi: câu luật nói về quyền của stage, không nói mốc so.

## 4. Luật an toàn nới ở đâu

Nay `INV-017` không tin gì do agent dời được. Cách A tin thêm bản ghi `sync` trong `state.json`, kèm ref của nhánh đích.

- **Dời ref mà không sửa `state.json`:** vẫn bị báo, vì `aw sync` lấy lại ref từ `origin` rồi mới ghi.
- **Sửa cả `state.json` lẫn ref:** lách được `INV-017` (đã thử). Việc vẫn dừng ở `CAP-plan-01`, đòi `Base` là commit đó, và người phải duyệt lại `work-item`. D-095 đã chấp nhận giới hạn cùng loại (“agent sửa cả `state.json` cho khớp”). Ở phiên có hook, guard chặn ghi `docs/aw/` và chặn lệnh git ngoài danh sách. Agent không có hook thì không có lớp này.
- **Repo không có `origin`:** `aw sync` từ chối, nên không có bản ghi `sync` và không có gì đổi.

## 5. Đã thử bằng nguyên mẫu

Nguyên mẫu ở bản chép ngoài repo, chạy trên `.pyz` dựng từ nó, khoảng 25 dòng mã:

| Ca | Kết quả |
|---|---|
| sync ở `require`, rồi sync lần hai với file cũ đổi tiếp | đi tiếp cả hai lần |
| việc đã kẹt ở `dev15` | `INV-017` hết báo |
| agent commit mã sau khi sync; agent commit mã trước khi sync | báo đúng file của agent, không báo file của nhánh đích |
| agent sửa file nhánh đích mang vào; agent đưa nó về bản cũ | báo |
| agent dời ref `origin/main` lên commit của mình, có và không gọi `aw sync` | báo |
| agent tự `git merge` nhánh đích | báo, như nay |
| agent giả cả `state.json` lẫn ref | `INV-017` không báo; `CAP-plan-01` chặn (§4) |
| việc mở bằng `--from`, nhánh đích đổi file khác | không báo |

40 test hiện có của `test_registry.py` và `test_sync.py` vẫn đạt. Chưa chạy cả bộ, chưa thử việc lên bản khi lời khai đổi bằng nguyên mẫu này.

**Còn hở:** việc mở bằng `--from` mà nhánh nguồn và nhánh đích cùng đổi một file thì file đó vẫn bị báo sau `aw sync`, vì bản ghép khác cả hai bên. Ít gặp; xem câu 2 ở §7.

**Đính chính sau khi làm:** dòng `--from` của bảng trên sai. Phép thử nguyên mẫu dừng trước khi `INV-017` chạy, nên không chứng minh gì; test viết sau đó cho thấy nguyên mẫu báo oan mã có sẵn. Đã sửa, xem §8.

## 6. Kiểm chứng khi làm

- Mỗi dòng của bảng §5 thành một test, viết trước mã; thêm ca giả cả `state.json` lẫn ref để ghi rõ giới hạn ở §4.
- Một e2e: việc ở `require` bằng bản cũ, nhánh đích đổi dòng `Engine`, `aw sync`, đi tới `implement`.
- Gỡ đoạn cảnh báo ở `docs/guide/sau-khi-merge.md`, `docs/guide/claude-code.md` và `docs/viec-can-nguoi.md` §5; ghi một `D-NNN` nói rõ chỗ nới.
- Vào `dev16`.

## 7. Người quyết

| # | Câu hỏi | Đề xuất |
|---|---|---|
| 1 | A hay B? | A, chấp nhận chỗ nới ở §4 |
| 2 | Ca `--from` cùng file ở §5: làm luôn hay để hở? | để hở, thông báo nói rõ lý do và cách bỏ việc mở lại |

**Đã trả lời (D-265):** cách A; ca `--from` cùng file để hở, thông báo chỉ cách mở lại.

## 8. Khác nháp

- **Chỗ rẽ của việc mở bằng `--from`.** Commit merge của `aw sync` cũng “thêm” `state.json` so với phía nhánh đích, nên `_fork` lùi về trước chỗ rẽ thật và mã có sẵn của nhánh nguồn bị báo. Nay khi có *đích* dùng được, cha của một commit **merge** mà nằm trong
  lịch sử của *đích* thì không tính. Commit của `aw start` không phải merge, nên luôn được tính, và chỗ rẽ không thể mới hơn nó.
- **Ca `--from` cùng file:** `INV-017` nói tên file và bảo người bỏ việc, gộp nhánh đích vào nhánh nguồn, rồi mở lại.
- **Test:** `tests/engine/test_sync_early.py`; e2e `test_e2e_deploy_13_sync_before_implement_goes_on`. E2e dùng một lời khai đổi thay cho dòng `Engine` đổi, vì nó chỉ có một bản `.pyz`.
