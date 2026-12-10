# SP4d2 — Engine: giữ dấu duyệt và chữ ký

Trạng thái: **chờ duyệt** (D-130). Quyết định nền: D-087 (F7), D-093, D-115, D-116, D-130. Dữ liệu: `docs/specs/SP3a-data.md` §5.7; lời khai: `docs/specs/SP3c-repo.md` §5.2 (`Signature`), §5.5. Khung đã có: `approvals.py` (`Record.signature`, `in_force`, `valid`), `declaration.py` (`approve`, `_records_at`, `SIGNATURE_REFUSAL`). Không đổi hợp đồng `interface/` (không capability hay invariant nào nói tới chữ ký).

## 1. Mục tiêu và vì sao

Dấu duyệt là một dòng JSON gắn với digest. Hôm nay (a) agent có quyền ghi file tự viết được một dấu giả, và (b) xoá tệp dấu mới nhất thì dấu cũ của người “sống lại” (D-093, D-115). Lệnh `aw approve` đòi terminal thật chỉ chặn đường lệnh, không chặn đường ghi file.

**Xong lát này:** (1) engine phát hiện và chặn khi một dấu từng được commit biến mất khỏi lịch sử; (2) repo bật `Signature: Required: yes` thì chỉ dấu có chữ ký `ssh-keygen` đúng của một khoá đã khai mới được tính; (3) repo không bật thì người không phải làm thêm gì.

## 2. Mục tiêu / không mục tiêu / phản mục tiêu

Mục tiêu: hai khối ở §1; một cửa duy nhất để đọc dấu (mọi nơi đọc `approvals.json` hay `docs/aw/repo/approvals/` đi qua nó); lỗi nói rõ dấu nào, vì sao, sửa thế nào.

Không mục tiêu: ký `state.json`, bằng chứng, `aw-records`, commit; quản lý khoá (tạo, xoay, thu hồi bằng cách khác ngoài sửa bảng khoá và duyệt lại); chứng thực người ký ngoài bảng khoá của lời khai; hỗ trợ khoá GPG hay `key::`; cache kết quả kiểm giữa các lần chạy.

Phản mục tiêu:
- Một dấu thiếu chữ ký, chữ ký sai, hay ký bằng khoá ngoài bảng mà vẫn được tính khi `Required: yes`.
- Dấu đã biến mất khỏi lịch sử mà `aw next` vẫn chạy tiếp.
- Bật chữ ký làm người của repo không bật chữ ký tốn thêm công.
- Mã engine có khoá, đường dẫn hay lệnh ký gõ cứng của một công cụ ngoài `ssh-keygen`.

## 3. Ràng buộc

Như SP4a §3 (Python ≥ 3.9, thư viện chuẩn, `mypy --strict`, ba hệ điều hành, lệnh bằng danh sách tham số, không shell). `ssh-keygen` chỉ cần khi `Required: yes`. Bản ghi cũ phải còn đọc được; trường `signature` đã có (`null` hay chuỗi).

## 4. Phương án

| Chỗ | Chọn | Đã loại, và vì sao |
|---|---|---|
| Đóng lỗ xoá tệp dấu | so với lịch sử git: dấu từng có phải còn | chuỗi `prev` trong bản ghi: xoá bản mới nhất thì chuỗi vẫn liền, và hai nhánh cùng ghi dấu cho một đích làm chuỗi gãy giả; nhận lỗ hổng: D-116 đã xếp việc này vào lát này |
| Ký | `ssh-keygen -Y sign` ngay sau `yes` | người ký ngoài rồi dán: thêm bước tay, dễ ký nhầm nội dung; GPG: spec SP3a đã chọn ssh |
| Gốc tin cậy của khoá | bảng khoá của lời khai ở commit cha của commit đưa dấu vào (§5.4) | bảng khoá ở `HEAD`: agent sửa bảng, thêm khoá của mình, tự ký duyệt phần `Signature` |
| Cache kết quả kiểm | không | cache trong `state.json` hay `.aw/`: cùng user với agent, giả được |

## 5. Thiết kế

### 5.1 Giữ dấu (chạy dù chữ ký tắt)

- Mỗi bản ghi có **định danh** = sha256 của JSON chuẩn hoá của bản ghi (§5.2, gồm `signature`).
- Vị trí xét: `docs/aw/<việc>/approvals.json` của việc đang chạy và mọi tệp ở `docs/aw/repo/approvals/`.
- Luật: mọi bản ghi xuất hiện ở một commit tổ tiên của `HEAD` (lịch sử của các đường dẫn trên) phải còn ở cây của `HEAD`. Thiếu bản nào thì `aw next` và `aw status` dừng với một phát hiện chặn nêu đích, `at` và `kind` của bản ghi thiếu (không in giá trị trường †). Hết chặn khi bản ghi được trả lại; **không có đường nào khác**.
- Thu hồi dấu là việc của bản ghi `reject`, không phải xoá. Engine không bao giờ xoá bản ghi; plan kiểm mã (`redo`, `reopen`, `drop`) không có đường xoá.
- Chỉ xét tổ tiên của `HEAD`: dấu ở nhánh khác không tính. Squash và rebase giữ nội dung tệp nên không bị coi là xoá.
- Tính tăng dần: nhớ commit đã kiểm xong ở `state.json` (`records_checked`) và chỉ duyệt các commit sau nó (còn là tổ tiên của `HEAD`, không thì kiểm lại từ đầu). `state.json` không ký nên đây chỉ để chạy nhanh, không để tin; `aw status --full` kiểm lại từ đầu (tên cờ do plan chốt).

### 5.2 Chữ ký

- **Phần được ký:** JSON chuẩn hoá của bản ghi bỏ trường `signature`: khoá sắp theo thứ tự, `separators=(",", ":")`, `ensure_ascii=True`, UTF-8, không xuống dòng cuối. Một hàm `canonical(record)` dùng cho cả ký lẫn kiểm.
- **Lưu:** `signature` là chuỗi `-----BEGIN SSH SIGNATURE-----…` do `ssh-keygen` sinh.
- **Khi nào ký:** trong mọi chỗ gọi `approvals.record` của lệnh người (`approve`, `confirm`, `answer`, `set`, `reject`, và `aw approve declaration`), sau `confirm` (đã gõ `yes`) và trước khi ghi. Đi qua một hàm `approvals.sign(record, git)`; nơi gọi không tự xử lý chữ ký.
- **Khoá:** `git config aw.signingkey`, không có thì `user.signingkey` khi `gpg.format` là `ssh`. Giá trị là đường dẫn tới khoá riêng, hoặc tới `.pub` khi khoá nằm ở `ssh-agent`. Không có khoá: từ chối, chưa ghi gì, kèm lệnh đặt khoá.
- **Chạy:** `ssh-keygen -Y sign -f <khoá> -n aw-approval <tệp tạm>`; terminal thừa kế để passphrase hỏi trực tiếp người dùng; tệp tạm trong thư mục tạm của engine. Ký hỏng (sai passphrase, huỷ) thì từ chối, không ghi gì, chạy lại được.
- **Khi `Required: no`:** không ký, `signature` là `null`, không kiểm.

### 5.3 Kiểm

- Một cửa: `approvals.trusted(records, keys)` trả những bản ghi có chữ ký đúng khi `Required: yes`, và trả nguyên khi `no`. Mọi nơi nạp dấu (`checks/__init__.py` nạp `ctx.records`, `store.sources_in`, `declaration._records_at`, `current_records`) gọi nó trước `in_force` và `valid`. Test canh: không chỗ nào trong `src/aw` gọi `approvals.load` mà không qua cửa (như test canh của SP4d1).
- Bản ghi không qua kiểm bị **bỏ khỏi tập**, như chưa từng có; kèm một ghi chú không chặn (“bỏ N dấu không có chữ ký đúng”) ở `status`. Bản mới giả bị bỏ thì dấu thật cũ vẫn là dấu hiệu lực: đúng điều người đã duyệt.
- Chữ ký đúng khi `ssh-keygen -Y verify -f <allowed_signers tạm> -I <by.email> -n aw-approval -s <chữ ký>` đạt trên đúng phần được ký. `allowed_signers` sinh từ bảng khoá (một dòng mỗi khoá: email, `namespaces="aw-approval"`, khoá công khai). Người ký phải là chủ khoá của đúng `by.email`: bản ghi ký bằng khoá của người khác, hay ghi `by` khác chủ khoá, bị bỏ. Email so đúng từng ký tự.
- `Public key` ở lời khai được kiểm khi đọc: kiểu `ssh-ed25519`, `ecdsa-sha2-*`, `sk-ssh-ed25519@openssh.com`, `ssh-rsa`; sai hình thì là một vấn đề của lời khai.
- Thiếu `ssh-keygen` (`shutil.which`) khi `Required: yes`: mọi lệnh cần dấu từ chối, nói cài OpenSSH client hay tắt `Required`. Không tự cài.

### 5.4 Gốc tin cậy của khoá

Bảng khoá dùng để kiểm một bản ghi **không** lấy ở `HEAD` (agent sửa được):
- Bản ghi của việc (`approvals.json`): bảng khoá của lời khai ở **điểm xuất phát** của việc (đã duyệt, SP3c §5.5).
- Bản ghi của lời khai (`docs/aw/repo/approvals/*`): bảng khoá của `aw/repo.md` ở commit **cha** của commit đưa tệp dấu vào. Nếu lời khai ở commit cha có `Required: no` (lần bật đầu) thì dùng bảng khoá của chính bản lời khai đang được duyệt; người thấy bảng khoá đó trong màn hình duyệt (§5.5) trước khi gõ `yes` và ký.
- Hệ quả: thêm hay đổi khoá, hay tắt chữ ký, phải được ký bằng một khoá đã được tin từ trước. Agent không tự thêm khoá của mình.
- Commit đưa tệp vào = commit đầu tiên trong tổ tiên của `HEAD` chứa tệp đó (cùng lần duyệt lịch sử của §5.1).

### 5.5 Với người

- Chữ ký tắt (mặc định): không thay đổi gì ở cách dùng. Chỉ có phép kiểm §5.1, không tốn công.
- Chữ ký bật: mỗi lệnh ghi dấu thêm một lần passphrase hay chạm khoá. Màn hình `aw approve declaration` hiện bảng khoá (tên, email, dấu vân tay) khi phần `Signature` ở trong các phần chờ duyệt, để người xác nhận trước khi ký.
- Lần bật đầu: dấu cũ chưa ký thành “không có dấu”; lời khai phải duyệt lại trước (người ký bằng khoá vừa khai), rồi từng artifact của việc đang chạy. Không có đường nhập khẩu dấu cũ.
- `aw init` gợi ý bật chữ ký (dòng chú thích kèm lệnh `ssh-keygen`), không bật hộ.

### 5.6 Hết chỗ “chưa làm”

`SIGNATURE_REFUSAL` và nhánh `Refused` ở `parse_declaration` bị bỏ. Thông báo, `docs/` của lời khai và `aw init` cập nhật.

## 6. Để người làm quyết

- Ngưỡng hiệu năng: nếu kiểm chữ ký từng bản ghi mỗi lần `next` quá chậm (nhất là Windows), plan đề xuất cách gộp (một `allowed_signers`, kiểm song song); không cache giữa các lần chạy (§4).
- Tên cờ kiểm đầy đủ ở §5.1, và `records_checked` nằm ở đâu trong `state.json`.

## 7. Quyết định của agent (người đọc lại khi duyệt)

1. **Bỏ `prev` khỏi phần được ký** (lệch đề xuất lúc brainstorm): hai nhánh cùng ghi dấu cho một đích có cùng `prev` nên chuỗi gãy giả sau khi gộp; và nó không đóng được lỗ xoá bản mới nhất, việc ấy là của §5.1.
2. **Bỏ digest lời khai khỏi phần được ký** (lệch đề xuất): đổi lời khai sẽ làm mất mọi dấu.
3. **Gốc tin cậy theo lịch sử git (§5.4)** thay vì bảng khoá ở `HEAD`; cái giá là phụ thuộc vào lần duyệt lịch sử của §5.1.
4. **Khoá lấy từ `aw.signingkey` hay `user.signingkey`**, không thêm khai trong lời khai (khoá riêng là việc của máy người, không phải của repo).
5. **Dấu không qua kiểm bị bỏ, không chặn** (§5.3): chặn sẽ cho agent một đường làm repo kẹt chỉ bằng cách ghi một dòng giả.
6. **Không cache kết quả kiểm** (§4).
7. **Giới hạn ghi vào tài liệu:** khoá đang mở trong `ssh-agent` thì agent cùng user ký được; chữ ký chắc nhất với khoá có passphrase hỏi mỗi lần hay khoá phần cứng.

## 8. Xong SP4d2 khi

- Test: xoá tệp dấu mới (`approvals.json` và `docs/aw/repo/approvals/`) bị chặn; squash, rebase, merge không bị chặn giả; trả bản ghi lại thì hết chặn; hết chặn không cần cờ.
- Test với `ssh-keygen` thật (bỏ qua khi thiếu): ký và kiểm đạt; dấu không ký, ký bằng khoá ngoài bảng, ký khoá người khác, sửa một trường sau khi ký đều bị bỏ; agent thêm khoá của mình vào bảng rồi tự duyệt phần `Signature` vẫn không qua (§5.4); lần bật đầu; tắt chữ ký cần chữ ký cũ.
- Test: không có khoá, ký hỏng, thiếu `ssh-keygen` đều từ chối mà không ghi gì; `Required: no` không gọi `ssh-keygen`.
- Test canh một cửa đọc dấu. `mypy` sạch. e2e trên `.pyz`: bật chữ ký, duyệt, một dấu giả bị bỏ.
- CI Windows (khi chạy lại): `ssh-keygen` của OpenSSH client.
