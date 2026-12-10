# SP4d2 — Engine: giữ dấu duyệt (chữ ký hoãn)

Trạng thái: **đã duyệt** (D-132; viết lại ở D-131, thay phần chữ ký của D-130). Tên file giữ nguyên cho các tham chiếu cũ. Quyết định nền: D-087 (F7), D-093, D-115, D-116. Dữ liệu: `docs/specs/SP3a-data.md` §5.7; lời khai: `docs/specs/SP3c-repo.md` §5.5. Khung đã có: `approvals.py` (`load`, `in_force`), `declaration.py` (`_records_at`, `APPROVALS_DIR`), `checks/__init__.py` (nạp `ctx.records`), `git.py`. Không đổi hợp đồng `interface/`.

Chữ ký (`ssh-keygen -Y sign`, bảng khoá, gốc tin cậy theo lịch sử git) **không nằm trong lát này**; bản thiết kế đầu còn ở commit `c91e8b4`. `Signature: Required: yes` vẫn bị chặn bằng `SIGNATURE_REFUSAL`.

## 1. Mục tiêu và vì sao

Xoá và commit tệp dấu mới nhất thì dấu cũ của người có hiệu lực trở lại (D-093, D-115): nội dung quay về bản đã duyệt từ trước mà không ai duyệt lại. SP3a §5.7 giao lỗ này cho SP4d.

**Xong lát này:** một dấu đã từng commit mà biến mất khỏi lịch sử của `HEAD` thì `aw next` và `aw status` dừng với phát hiện chặn nêu rõ dấu nào, cho tới khi nó được trả lại. Người không phải làm thêm gì.

## 2. Mục tiêu / không mục tiêu / phản mục tiêu

Mục tiêu: phát hiện bản ghi dấu bị xoá hay sửa, ở `approvals.json` của việc và ở `docs/aw/repo/approvals/`; chạy ở mọi repo, không cấu hình; rẻ khi lịch sử dài (tăng dần).

Không mục tiêu: chặn việc **thêm** một dấu giả (cần chữ ký, hoãn); ký, khoá, `ssh-keygen`; kiểm `state.json`, bằng chứng, `aw-records`; kiểm tệp ngoài hai vị trí trên.

Phản mục tiêu:
- Một dấu đã mất khỏi lịch sử mà việc vẫn chạy tiếp.
- Squash, rebase hay merge hợp lệ bị chặn giả.
- Một việc khác, hay nhánh khác, bị chặn vì dấu không thuộc lịch sử của nó.
- Thông báo in giá trị trường † hay secret (`INV-015`).

## 3. Ràng buộc

Như SP4a §3 (Python ≥ 3.9, thư viện chuẩn, `mypy --strict`, ba hệ điều hành, lệnh git bằng danh sách tham số). Bản ghi hỏng hay không đọc được ở một commit cũ không làm cả phép kiểm đổ: bỏ qua nó (không tính là “từng có”).

## 4. Phương án

| Chỗ | Chọn | Đã loại, và vì sao |
|---|---|---|
| Cách phát hiện | so tập bản ghi ở lịch sử với `HEAD` | chuỗi `prev` trong bản ghi: xoá bản mới nhất thì chuỗi vẫn liền, hai nhánh cùng ghi dấu làm chuỗi gãy giả |
| Nhớ đã kiểm | commit kiểm sạch gần nhất ở `.aw/records-checked.json`, chỉ để chạy nhanh | `state.json`: được commit nên mỗi `next` thêm một commit; cache sai chỉ làm bỏ sót, không làm chặn nhầm (cùng mức tin như hôm nay) |
| Khi thiếu | chặn | chỉ cảnh báo: dấu cũ sống lại vẫn mở cổng |

## 5. Thiết kế

### 5.1 Định danh

Định danh một bản ghi = sha256 của JSON chuẩn hoá của nó (`sort_keys`, `separators=(",", ":")`, `ensure_ascii=True`, UTF-8), mọi trường kể cả `signature`. Một hàm `approvals.identity(record)`. `approvals.json` cho nhiều bản ghi; mỗi tệp ở `docs/aw/repo/approvals/` cho một bản ghi (tên tệp theo nội dung, `declaration._record_name`).

### 5.2 Luật

- Vị trí xét: `docs/aw/<việc>/approvals.json` của việc đang chạy, và mọi tệp `.json` ở `docs/aw/repo/approvals/`.
- Tập “đã từng có” = hợp mọi bản ghi đọc được ở mọi commit là tổ tiên của `HEAD` đã đụng tới các đường dẫn trên (`git log --format=%H -- <đường dẫn>`, rồi `git show` từng commit). Tập “hiện có” = bản ghi của `approvals.json` **trên đĩa** (engine đọc file đó) và của các tệp dấu lời khai ở cây của `HEAD`.
- Đã từng có mà không hiện có → một phát hiện chặn cho mỗi bản ghi thiếu: đích (`target`), `kind`, `at`, tên tệp. Không in `by.email`, `note`, `values` hay `parts`.
- Hết chặn khi bản ghi trở lại cây (trả tệp, thêm lại dòng). Không có đường bỏ qua. Thu hồi một dấu là việc của bản ghi `reject`, không phải xoá; engine không có đường nào xoá bản ghi (plan kiểm `redo`, `reopen`, `drop`, `sync`, `import`).
- Chỉ xét tổ tiên của `HEAD`: dấu ở nhánh khác không tính. Squash và rebase giữ nội dung tệp nên không là xoá; gộp mà một nhánh đã xoá tệp, nhánh kia còn, thì bản ghi còn ở cây gộp là đủ.
- Phát hiện nằm ở bước đầu của `aw next` (trước mọi stage, như cổng lời khai đã duyệt) và ở `aw status`; JSON của hai lệnh có mục này.

### 5.3 Tăng dần

`.aw/records-checked.json` (cục bộ, git bỏ qua) giữ commit `HEAD` ở lần kiểm sạch gần nhất (đổi từ `state.json` ở plan, D-133). Lần sau chỉ duyệt các commit mới hơn nó, và gộp vào tập “đã từng có” những bản ghi cũ **hiện có** ở commit `records_checked` (không cần đọc lại lịch sử cũ vì lúc đó đã đủ). Nếu `records_checked` không còn là tổ tiên của `HEAD` (rebase, đổi nhánh), kiểm lại từ đầu. Ghi `records_checked` chỉ khi kiểm sạch. `aw status --full` luôn kiểm lại từ đầu (tên cờ do plan chốt).

### 5.4 Với người

Không có gì mới ở repo sạch. Khi chặn, thông báo (tiếng Việt) nói dấu nào mất, và cách trả: `git checkout <commit> -- <tệp>` hoặc `git revert` commit đã xoá; kèm commit làm mất (từ `git log`) khi tìm được.

## 6. Để người làm quyết

- Tên cờ kiểm đầy đủ, hình mục ở JSON của `next` và `status`.
- Cách đọc lịch sử cho nhanh (một `git log -p` hay nhiều `git show`).

## 7. Quyết định của agent (người đọc lại khi duyệt)

1. **Chặn, không chỉ cảnh báo** khi thiếu dấu: cảnh báo để dấu cũ sống lại mở cổng.
2. **Định danh gồm `signature`**, để khi chữ ký được làm sau, sửa chữ ký cũng là “mất” bản ghi cũ.
3. **Chỉ tổ tiên của `HEAD`**, không đọc nhánh khác: dấu của việc khác không chặn việc này.
4. **File nhớ `records-checked` chấp nhận được dù không ký**: giả nó chỉ làm bỏ sót một lần kiểm, mà người sửa được `state.json` đã sửa được `approvals.json` (cùng mức tin của SP3a §5.7).
5. **Không có đường bỏ qua**, kể cả khi người cố ý xoá: người trả bản ghi, hoặc ghi `reject` rồi duyệt lại.
6. **`reject` thay cho xoá** là cách thu hồi duy nhất.

## 8. Xong SP4d2 khi

- Test: xoá tệp dấu của lời khai bị chặn; xoá dòng khỏi `approvals.json` bị chặn; sửa một bản ghi (đổi `at` hay `digest`) bị chặn; trả lại thì hết chặn; thêm bản ghi mới không bị chặn; thông báo không chứa `by.email`, `note`, giá trị †.
- Test hình lịch sử: squash, rebase, merge hai nhánh (một nhánh xoá tệp), `start --from`, việc mới sau khi việc cũ có dấu, tệp bản ghi hỏng ở commit cũ; việc khác không bị chặn vì dấu của việc này.
- Test tăng dần: kiểm sạch thì ghi `records_checked`; commit sau thêm dấu; xoá dấu ở commit sau bị bắt dù không đọc lại lịch sử cũ; `records_checked` rời khỏi tổ tiên thì kiểm lại từ đầu; `--full` bắt cả khi `records_checked` bị sửa tay thành `HEAD`.
- Test canh: không đường nào trong `src/aw` xoá hay ghi đè bản ghi (kiểm bằng `appended`/`append` là đường ghi duy nhất của `approvals.json`).
- e2e trên `.pyz`: xoá tệp dấu lời khai, `aw next` chặn; `git revert`, `aw next` chạy tiếp. `mypy` sạch.
