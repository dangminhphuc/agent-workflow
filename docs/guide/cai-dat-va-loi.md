# Cài đặt `aw` và xử lý lỗi thường gặp

Trang này dành cho người dùng `aw` trong repo của mình. Bản đang viết: `v2.0.0.dev14`.

## Yêu cầu

- Python 3 (`python3 --version`). CI chỉ kiểm bản Python 3 mới nhất trên Linux; Python 3.9 và các bản cũ hơn chưa được kiểm.
- Repo đích là một git repo **đã có ít nhất một commit** trên nhánh đích, và git biết tên, email của bạn: engine commit từng bước dưới tên đó. Thiếu một trong hai thì
  `init` không commit được file của nó, và việc không mở được. Kiểm và sửa ở thư mục gốc của repo:

  ```text
  git log --oneline -1                         # phải in ra một commit
  git config user.name; git config user.email  # phải in ra tên và email
  git config --global user.name "Tên bạn"      # chưa có thì đặt
  git config --global user.email "email của bạn"
  git commit --allow-empty -m "khởi tạo"       # repo mới tinh thì tạo commit đầu
  ```

- Để merge bằng PR, repo cần một remote `origin`. Với repo ở GitHub và máy có `gh` đã đăng nhập, engine tự đẩy nhánh và mở PR khi bạn
  duyệt gói `deploy` ([cách khai, cách tắt](sau-khi-merge.md#để-engine-đẩy-nhánh-và-mở-pull-request)), và merge khi bạn gõ mã của gói merge
  ([cách khai, cách tắt](sau-khi-merge.md#để-engine-merge-khi-bạn-gõ-mã)). Một việc có đổi mã thì cần một lệnh test chạy được.
- **Remote qua SSH mà khoá có mật khẩu:** engine và agent gọi git không có ai ngồi gõ mật khẩu, nên lần đẩy hay lấy về nào cũng
  hỏng với `Permission denied (publickey)`. Nạp khoá vào `ssh-agent` **trước**, rồi mở phiên Claude Code từ chính terminal đó:

  ```text
  git remote get-url origin                    # git@… hay ssh://… là SSH; https://… thì bỏ qua mục này
  git ls-remote origin                         # git có thể hỏi mật khẩu khoá ở lần này
  ssh-add ~/.ssh/<khoá của bạn>                # gõ mật khẩu một lần
  GIT_SSH_COMMAND="ssh -o BatchMode=yes" git ls-remote origin   # phải in ra danh sách nhánh mà không hỏi gì
  ```

  Phiên mở từ biểu tượng ứng dụng có thể không thấy `ssh-agent` của terminal. Không muốn nạp khoá mỗi lần khởi động máy thì đổi remote sang
  HTTPS và để git nhớ đăng nhập (với GitHub: `gh auth login`, rồi `gh auth setup-git`).
- Hiện chỉ Linux được kiểm trong CI. macOS chưa được kiểm; Windows chưa được hỗ trợ.

## Cài đặt

Làm một lần cho mỗi repo. Hai bước đầu là lệnh terminal; từ bước 3 bạn chỉ gõ lệnh gạch chéo trong phiên Claude Code.

1. Ở thư mục gốc của repo đích, tải `aw.pyz` và `aw.pyz.sha256` của thẻ `v2.0.0.dev14`:

   ```text
   curl -fLO https://github.com/dangminhphuc/agent-workflow/releases/download/v2.0.0.dev14/aw.pyz
   curl -fLO https://github.com/dangminhphuc/agent-workflow/releases/download/v2.0.0.dev14/aw.pyz.sha256
   ```

   Kiểm file vừa tải; kết quả phải là `aw.pyz: OK`:

   ```bash
   sha256sum -c aw.pyz.sha256
   ```

2. Chạy `python3 aw.pyz init`. Lệnh tạo nhánh `aw/setup`, commit `aw/aw.py` và `.gitattributes` lên đó, viết nháp lời khai `aw/repo.md`
   (dòng `- Engine:` đã điền sẵn bằng đúng bản `aw.pyz` này; chỗ máy không tự dò được thì để `TODO`), và ghi các lệnh gạch chéo cho checkout này.
3. Mở **phiên Claude Code mới** ở checkout đó, gõ `/aw-setup`. Agent điền các chỗ `TODO`, chạy thử từng lệnh, và hỏi bạn những chỗ phải chọn: phần mã nhạy cảm,
   dùng công cụ quét nào hay tắt nhóm quét nào và vì sao.
4. Gõ `/aw`: bạn thấy cả lời khai và một mã bốn ký tự. Đúng ý thì gõ `/aw-approve <mã>`; engine ghi dấu và commit. Chưa đúng thì gõ `/aw <điều muốn đổi>`.
5. Agent đẩy nhánh `aw/setup` và mở PR. Bạn merge PR đó vào nhánh đích, rồi cập nhật checkout của mình (`git checkout main`, `git pull`).
6. Kiểm cài đặt:

   ```bash
   python3 aw/aw.py --version
   ```

   Lệnh in số phiên bản và thoát với mã 0. Khi đã có `aw/aw.py`, `aw.pyz` ở thư mục gốc không còn cần; bạn có thể xoá nó. `aw/aw.py` tự tải đúng bản engine đã ghim.

Việc đầu tiên: mở phiên mới ở checkout chính rồi gõ `/aw <việc bạn muốn>`, xem [Dùng với Claude Code](claude-code.md#ví-dụ-trọn-luồng). Đồng đội vừa clone repo thì chạy `python3 aw/aw.py adapter claude` một lần để có
các lệnh `/aw…` ở checkout của họ.

**Không dùng Claude Code:** thay bước 3–5 bằng cách tự điền `TODO` trong `aw/repo.md`, xem còn thiếu gì bằng `python3 aw/aw.py declaration check --run`, chạy
`python3 aw/aw.py approve declaration` trong terminal của mình, rồi đẩy nhánh `aw/setup` và merge.

Từ đây, mọi lệnh engine trong repo là `python3 aw/aw.py <lệnh>`.

## Dự phòng: tải tay

Chỉ cần khi `aw/aw.py` không tải được bản engine (máy không tới được trang Release). Đặt file `aw.pyz` đã tải vào thư mục đệm, đổi tên thành `aw-2.0.0.dev14-<hex>.pyz`. Ở đây `<hex>` là sha256 của file. Wrapper chỉ dùng file này sau khi kiểm sha256 khớp dòng `- Engine:`. Thư mục đệm là `$AW_CACHE` nếu có; nếu không thì `$XDG_CACHE_HOME/aw` nếu có; nếu không thì `~/.cache/aw`.

Nếu file đệm không khớp sha256, wrapper xoá nó và tải lại.

## Lỗi thường gặp

Wrapper in các thông báo sau với tiền tố `aw.py: `, và thoát với mã 1 mà không chạy engine.

| Thông báo | Việc cần làm |
|---|---|
| `aw.py: aw/repo.md không có dòng` | Thêm dòng `- Engine: 2.0.0.dev14 sha256:<hex>` vào `aw/repo.md`, `<hex>` là `sha256sum aw.pyz`. |
| `ở aw/repo.md chưa khai hay sai dạng` | Dòng `- Engine:` phải có dạng `<phiên bản> sha256:<64 chữ số hex>`. Không để `TODO`. |
| `khác bản đã ghim` | File tải về không khớp sha256 trong `- Engine:`. Kiểm lại cả hai: đúng phiên bản, và `<hex>` là kết quả `sha256sum aw.pyz` của đúng file trên Release. |
| `không tải được` | Máy không tới được trang Release và chưa có bản đệm. Đặt `AW_CACHE` tới thư mục có sẵn file theo mục dự phòng, hoặc thử lại khi có mạng. |
| `không có lời khai ở điểm xuất phát` | Đây là thông báo của `aw next`, không phải của wrapper: lời khai chưa được duyệt ở nhánh đích. Ở checkout chính, đứng ở nhánh đích, gõ `/aw` rồi `/aw-approve <mã>` (hay chạy `python3 aw/aw.py approve declaration`), rồi đẩy nhánh đích lên `origin`. |

## Git không lấy về hay đẩy lên được

`aw next` in kèm lời của git; máy không hỏi mật khẩu được, vì không có ai ngồi gõ.

| Thông báo | Việc cần làm |
|---|---|
| `Permission denied (publickey)`, `Host key verification failed` | Git không vào được remote khi không có ai gõ: xem mục SSH ở [Yêu cầu](#yêu-cầu). Sửa xong thì gõ `/aw tiếp`. |
| `CHƯA đẩy được nhánh`, `CHƯA mở được PR` ở gói `deploy` | Dấu duyệt vẫn còn. Lý do và cách sửa: [bảng ở trang sau khi merge](sau-khi-merge.md#để-engine-đẩy-nhánh-và-mở-pull-request). |
| `CHƯA merge: …` | Nhánh đích không đổi, không có gì chạy sau. Lý do và cách sửa: [bảng ở trang sau khi merge](sau-khi-merge.md#để-engine-merge-khi-bạn-gõ-mã). |
| `could not read Username`, `terminal prompts disabled` | Remote HTTPS chưa có đăng nhập được nhớ: chạy `gh auth login` rồi `gh auth setup-git`, hay cài credential helper của git. |

## Việc đứng yên vì lời của bạn

| Thông báo | Việc cần làm |
|---|---|
| `lời bạn vừa nói (DIR-1) chưa được xử lý` | Gõ `/aw tiếp`: agent đọc lời đó, rồi trình lại gói. Không dùng Claude Code thì bảo agent chạy `next`. |
| `việc đang tạm dừng` | Gõ `/aw tiếp`, hay chạy `python3 aw/aw.py say "tiếp"`. |
| `việc này đã huỷ` | Không muốn huỷ nữa thì gõ `/aw tiếp` hai lần. Còn không thì gỡ worktree khi bạn muốn; nhánh và hồ sơ vẫn còn. |

Cách nói thêm giữa chừng: [trang Claude Code](claude-code.md#nói-thêm-giữa-chừng).

## Một việc tốn bao nhiêu

```text
python3 aw/aw.py stats
```

Ở worktree của một việc, lệnh in số dấu bạn đã ghi, số lượt chấm, số vòng rà, và khoảng thời gian của việc đó. Ở checkout chính, nó in bảng mọi việc. Nêu tên việc để xem đúng việc ấy; `--json` cho máy đọc.

Thời gian chờ và chi phí chấm, rà lấy từ log của máy này, nên máy khác không thấy. Tiền là con số Claude Code ước tính, không phải hoá đơn, và không gồm phiên viết mã.

Việc đang làm dở mà bị kẹt: xem [Khi `aw` kẹt hay hỏng](khi-engine-hong.md).

## Lấy log về để sửa engine

Mỗi lần chạy, engine ghi một dòng vào `.aw/log/<việc>.jsonl` ở checkout chính: lệnh nào, dừng ở bước nào, mất bao lâu, bị chặn ở đâu, lệnh chấm hỏng vì sao, engine lỗi ở dòng nào. File chỉ nằm ở máy đó: git bỏ qua cả thư mục và engine không gửi đi đâu. Nó không ghi chữ bạn gõ, mã nguồn, hay đầu ra của lệnh.

Gom lại thành một file, ở bất kỳ thư mục nào của repo:

```text
python3 aw/aw.py log export
```

- Mặc định file chỉ có mã, số đo và chỗ trong mã engine; tên việc đổi thành `w1`, `w2`.
- Thêm `--full` thì có cả lời engine đã nói. Lời đó có thể chứa đường dẫn file và tên yêu cầu: đọc lại trước khi đưa cho ai.

Ở checkout của repo engine, đọc nó bằng:

```text
python3 tools/log_report.py <file>
```

File log không được đưa vào git của repo engine: tên `aw-log-….jsonl` đã được git bỏ qua ở đó, và `log_report.py` từ chối một file log nằm trong repo mà git không bỏ qua. Muốn tắt log, đặt biến môi trường `AW_LOG=0`.
