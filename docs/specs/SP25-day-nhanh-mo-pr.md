# SP25 — Duyệt gói `deploy` xong thì engine đẩy nhánh và mở PR

Trạng thái: **đã duyệt** (D-246, 2026-12-30; hướng: D-245); mã xong (D-249), đã merge vào `v2` (PR #135), phát hành cùng `v2.0.0.dev15` (D-261). Plan: `docs/plans/SP25-day-nhanh-mo-pr.md`. Gỡ vướng 5 của `docs/trial/demo/2026-12-29-SP10a-nguoi-go-that.md` §3 và nửa “push, PR” của điểm 6 ở D-225. Không đụng `interface/`. Mã chỉ vào `v2` sau khi `v2.0.0.dev14` đã gắn thẻ.

## 1. Mục tiêu và vì sao

Ở buổi người gõ thật, sau khi duyệt gói `deploy` người còn phải tự gõ `! git push …`, `! gh pr create …`. Đó là hai lệnh duy nhất của cả việc không phải `/aw…`, và người phải tự nghĩ tên nhánh, nhánh đích, lời PR. Mục tiêu: người duyệt gói `deploy` là nhánh đã lên `origin`, PR đã mở, màn hình có link.

**Không làm ở lát này:** merge bằng mã (SP10d, D-213); PR nháp mở sớm để đồng đội góp ý; tự đọc góp ý PR; PR từ fork sang repo gốc; điền mẫu PR của repo; lệnh dựng sẵn cho GitLab hay nơi khác.

**Phản mục tiêu:** agent tự đẩy hay tự mở PR được; nhánh lên `origin` mà người không được báo trước; ghi đè commit của người khác; báo “đã đẩy” khi còn thiếu file.

## 2. Phương án

| | Cách làm | Kết |
|---|---|---|
| **A** | Engine đẩy và mở PR, ngay trong lệnh duyệt gói `deploy` của người | **người chọn** |
| B | A, cộng engine merge khi người gõ mã | để SP10d: phải sửa `CAP-deploy-02`, chờ CI, xử lý nhánh có bảo vệ. A là nửa đầu của B |
| C | Cho agent chạy `git push`, `gh` | nới guard; lời PR do agent viết, không ai duyệt |

## 3. Người thấy gì

Gói `deploy` có thêm một dòng, nằm trong phần mà mã duyệt gắn vào:

```text
CHỜ BẠN DUYỆT · một mã duyệt cả gói
  phát hành     không phát hành: chưa cần
  đường lui     bỏ merge bằng git revert
  đẩy, mở PR    duyệt gói này là đẩy nhánh aw/2026-11-30-khoa-tai-khoan lên github.com/acme/shop
                và mở PR vào main; bạn vẫn là người merge
```

Gõ mã xong:

```text
> /aw-approve 8BB7
aw · đã duyệt gói 8BB7. Đã đẩy nhánh, đã mở PR: https://github.com/acme/shop/pull/12

CẦN BẠN LÀM
  PR đã mở: https://github.com/acme/shop/pull/12 (mã đúng bản đã rà ở 3f2a91c)
  Merge trên GitHub xong thì gõ: /aw tiếp
```

Hỏng thì dấu duyệt vẫn còn:

```text
aw · đã duyệt gói 8BB7. CHƯA đẩy được nhánh: git@github.com: Permission denied (publickey)

CẦN BẠN LÀM
  Sửa xong thì gõ /aw tiếp để engine thử lại, hay tự đẩy:
  ! git push origin aw/2026-11-30-khoa-tai-khoan
```

## 4. Khai trong `aw/repo.md`

Một mục mới, **không bắt buộc**:

```
## Pull request
- Open: `python3 aw/aw.py forge github`
```

- Thiếu mục, hay `none`: y như hôm nay. Engine không đẩy nhánh của việc, gói không có dòng “đẩy, mở PR”.
- `aw init` tự viết dòng trên khi máy có `gh` và `origin` ở `github.com`; không thì viết `none`. Repo đã cài thì lên bản engine có lát này trước (bản cũ coi mục lạ là lỗi), rồi người thêm mục và duyệt lại lời khai một lần. Việc đang dở dùng lời khai ở điểm xuất phát của nó, nên giữ cách cũ cho tới khi `aw sync`.
- **Vì sao không phải một dòng ở `## Commands`:** `interface/overview.md` định nghĩa danh sách đó là “lệnh agent được chạy”. Lệnh này không phải của agent. `## Agent commands` và `## Worktree setup` cũng là mục riêng như vậy, nên `interface/` không đổi.

## 5. Thiết kế

### 5.1 Khi nào chạy

Một hàm (`src/aw/publish.py`), chỉ gọi từ lệnh **của người**:

| Lệnh của người | Lúc |
|---|---|
| `/aw-approve <mã>` của gói `deploy` | ngay sau khi dấu duyệt đã lưu |
| `/aw tiếp` khi việc đang chờ merge | khi lần trước chưa xong, hay chưa chạy lần nào |
| `aw publish` ở terminal (mới, chỉ người, phải gõ `yes`) | người không dùng Claude Code, hay hook hỏng |

`aw next`, `aw show` không bao giờ đẩy; chúng chỉ in link hay lý do hỏng đã ghi. Guard từ chối agent gọi `aw publish` và `aw forge`, như đang từ chối `aw person`. Mức chống giả vẫn như D-149: một agent cố tình, ngoài guard, vẫn giả được.

### 5.2 Các bước, theo thứ tự

1. Fetch nhánh đích. Đã thấy merge thì không đẩy, không mở gì: nhánh có thể đã bị GitHub xoá sau khi merge.
2. Tính lại bước của việc. Chỉ đi tiếp khi mọi điều kiện của `deploy` đã đạt và chỉ còn chờ merge, tức bản sắp đẩy đúng là bản đã rà.
3. Quét secret các commit sắp lên `origin` (§5.4).
4. Đẩy đúng commit vừa kiểm (đầu nhánh của việc) vào `refs/heads/aw/<việc>`. So với commit đã rà, nó chỉ hơn các commit hồ sơ `docs/aw/`. **Không bao giờ force.** `origin` đã có đúng commit đó thì coi như xong.
5. Chạy lệnh ở `Open` (§5.3), ghi link.

Kết quả ghi ở `.aw/publish/<việc>.json` (git bỏ qua): commit, link, lý do hỏng. Không ghi vào hồ sơ của việc, vì mỗi lần ghi là thêm một commit chưa đẩy. Mất file này thì `/aw tiếp` tìm lại được PR đang mở.

Đã mở PR cho đúng commit này thì `/aw tiếp` không mở lần nữa, kể cả khi PR đã bị đóng: người đóng thì engine không mở lại. Sau một vòng sửa rồi rà lại, gói `deploy` mới được duyệt thì nhánh được đẩy tiếp và PR cũ được cập nhật.

Hạn chờ: fetch 120 giây, đẩy 120 giây, mở PR 60 giây; hook của lệnh người có 600 giây.

### 5.3 Lệnh mở PR: hợp đồng `aw-pr/1`

Engine không biết GitHub. Nó gọi lệnh đã khai, không qua shell, đưa JSON ở stdin và đọc JSON ở stdout, cùng kiểu với `## Agent commands`:

```json
{"format": "aw-pr/1", "base": "main", "head": "aw/2026-11-30-khoa-tai-khoan", "commit": "<sha>", "title": "…", "body": "…"}
{"format": "aw-pr/1", "url": "https://github.com/acme/shop/pull/12"}
```

Lệnh phải chạy lại được: đã có PR đang mở cho `head` và `base` thì trả link của PR đó. Mã thoát khác 0, sai khuôn, link không phải `http(s)` hay có tên đăng nhập trong link: coi là hỏng, không ghi link.

**`aw forge github`** là lệnh dựng sẵn, gọi `gh api` (REST):

- Đọc chủ và tên repo từ `origin`. Tìm PR đang mở theo nhánh; không có thì tạo.
- Có rồi thì chỉ thay phần giữa hai dấu `<!-- aw:begin -->`, `<!-- aw:end -->`. Dấu đã bị xoá thì để yên: người đã viết lại lời PR.
- `@tên` và `#12` trong lời được tách bằng `<!-- -->`, để chữ trong hồ sơ không gọi tên ai, không đóng issue nào.
- Dùng đăng nhập sẵn có của `gh`. Engine không đọc, không giữ mã truy cập.

### 5.4 Secret trong commit cũ

`CAP-implement-05` quét cây mã ở điểm xuất phát và ở bản hiện tại, không quét từng commit ở giữa. Task 1 lỡ commit một khoá, task 2 xoá đi: bản đã rà sạch, nhưng đẩy nhánh là đẩy cả commit cũ. Nay engine tự đẩy nên phải tự xem:

- Quét phần thêm vào của mỗi commit chưa có trên `origin`, trừ commit kéo từ nhánh đích.
- Secret còn trong bản đã rà thì `CAP-implement-05` và người đã xét; bỏ qua. Secret **chỉ có ở commit cũ** thì engine không đẩy: nêu commit và file, không in giá trị, và bảo người thu hồi khoá đó trước. Báo nhầm thì người tự đẩy bằng lệnh engine in ra.

### 5.5 Hook `pre-push` và Git LFS

Engine không chạy hook nào của repo, vì agent sửa được hook (SP4a §5.1). Đã thử (git-lfs 3.8.1): đẩy khi tắt hook thì git báo thành công, nhưng **file LFS không lên remote**. Vì vậy, khi repo có hook `pre-push` hay thay đổi có file LFS:

- engine **không đẩy**, và gói `deploy` nói trước điều đó cùng lệnh `! git push …` để dán;
- người đẩy xong gõ `/aw tiếp`: engine thấy commit đã có trên `origin` thì chỉ mở PR.

### 5.6 Lời PR

Engine ghép từ hồ sơ đã duyệt, agent không viết phần nào riêng cho PR:

- **Tiêu đề:** tiêu đề của `REQ-1`; có nhiều yêu cầu thì thêm “(+n yêu cầu)”.
- **Lời:** các yêu cầu kèm phán quyết của báo cáo rà; máy đã chạy gì, đạt hay không; cách tự kiểm; có phát hành không và đường lui; đường dẫn tới báo cáo rà.

Những chữ này đều đã nằm trong `docs/aw/<việc>/` của chính nhánh sắp đẩy, nên PR không lộ thêm gì. Vẫn quét secret cả tiêu đề và lời trước khi gửi (INV-015). Dài quá 20.000 ký tự thì cắt ở cuối một mục và trỏ tới file.

### 5.7 Khi hỏng

| Chuyện gì | Engine làm |
|---|---|
| Không có `origin`, mạng, quyền, khoá SSH có mật khẩu | nói lý do của git (bỏ dòng giống secret), in lệnh đẩy để dán |
| Nhánh trên `origin` có commit máy này chưa có (ai đó đẩy, hay bấm “Update branch”) | không ghi đè; nói rõ, người quyết |
| Đẩy được, mở PR hỏng (không có `gh`, chưa đăng nhập, thiếu quyền) | nói “đã đẩy, chưa mở PR” và lý do; người mở tay trên web, hay `/aw tiếp` để thử lại |
| Lệnh bị ngắt giữa chừng | dấu duyệt đã lưu từ trước; `/aw tiếp` làm lại từ bước 1 |

Mọi trường hợp: dấu duyệt giữ nguyên, việc không lùi stage, người luôn có thể tự merge theo cách cũ. Log chẩn đoán chỉ ghi mã kết quả và thời gian, không ghi link, tên nhánh hay tên repo.

## 6. Kiểm

- **Unit:** thiếu mục thì không có gì đổi; chỉ chạy từ lệnh của người; không đẩy khi đã merge, khi chưa đủ điều kiện, khi bản khác bản đã rà; không force khi `origin` đi trước; secret chỉ có ở commit cũ; hook `pre-push` và file LFS; `aw-pr/1` sai khuôn; lời PR tách `@`, `#`, cắt dài, quét secret; `origin` có mã truy cập trong URL thì không in ra; guard từ chối `aw publish`, `aw forge`.
- **`aw forge github`** với một `gh` giả trong `PATH`: tạo, tìm thấy PR cũ, giữ lời người đã sửa, chưa đăng nhập.
- **E2e trên `.pyz`:** một việc đi hết `deploy` với `origin` là repo bare và một lệnh mở PR giả; đẩy hỏng rồi `/aw tiếp` đạt; vòng rà thứ hai cập nhật PR cũ.
- **Test không chứng minh được:** `gh` thật với tài khoản thật. Người thử một lần ở việc thật kế tiếp, sau bản phát hành có lát này.
- **Tài liệu sửa cùng:** `docs/guide/sau-khi-merge.md` §1, `docs/guide/claude-code.md`, `docs/guide/cai-dat-va-loi.md`, bảng mục lời khai ở SP3c §5.2.

## 7. Điều agent tự chọn, người xem khi duyệt

1. Mục riêng `## Pull request`, không phải một dòng ở `## Commands` (§4).
2. Có hook `pre-push` thì người đẩy, engine chỉ mở PR (§5.5). Cách khác là để engine chạy hook đó: tiện hơn, nhưng bỏ luật “engine không chạy hook”.
3. Quét secret trong commit cũ trước khi đẩy (§5.4). Có thể báo nhầm; khi đó người dán một lệnh.
4. Lệnh terminal mới `aw publish`, chỉ người.
5. Link PR chỉ ghi ở máy, không vào hồ sơ của việc (§5.2).
6. PR đã bị đóng thì engine không tự mở lại cho cùng một bản (§5.2).
7. Tiêu đề PR lấy từ `REQ-1` (§5.6).

## 8. Sau lát này

SP10d thêm merge bằng mã trên cùng chỗ đó, và sửa `CAP-deploy-02` khi người duyệt câu chữ. Vướng 6 (phiên mới cho mỗi việc) không thuộc spec này.
