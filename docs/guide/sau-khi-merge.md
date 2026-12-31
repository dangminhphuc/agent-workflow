# Sau khi báo cáo rà được duyệt: `deploy`, `operate`, `aw sync`

Trang này dành cho người dùng `aw` trong repo của mình, nối trang [Cài đặt](cai-dat-va-loi.md) và trang
[Dùng với Claude Code](claude-code.md). Sau `verify` một việc còn hai stage: `deploy` (người quyết có phát hành hay
không, rồi merge) và `operate` (theo dõi bản phát hành). Engine không tự merge và không phát hành hộ: nó kiểm điều kiện, ghi
kết quả, và in bước kế. Repo khai thế thì nó đẩy nhánh, mở pull request, và merge ngay trong lệnh duyệt bạn vừa gõ.

Mọi lệnh dưới đây chạy trong worktree của việc, dưới dạng `python3 aw/aw.py <lệnh>`. `python3 aw/aw.py next` luôn in
đúng những gì còn chờ; trang này giải nghĩa phần in ra. Khi chữ trong trang và chữ engine in khác nhau, tin engine.

Trước đó, ở cổng `verify`, `aw next` liệt kê các lệnh chờ bạn (`aw set FIND-<n> Choice fix` hay `skip` cho mỗi phát hiện,
`aw accept`, `aw approve review-report`). Với Claude Code, gõ `/aw`: gói đang chờ và lệnh phải gõ.

## 1. `deploy`: quyết phát hành rồi merge

1. Agent soạn `delivery.md`: `- Release: none` (để trống cho bạn), `- Environment` (nơi phát hành, nếu có), và
   `## Rollback` (cách hoàn tác bản phát hành), rồi lưu.
2. Bạn quyết có phát hành không. Chưa quyết thì `aw next` in: người quyết có phát hành không: chưa đặt `Release`,
   kèm lệnh `aw set head Release yes|"no: <lý do>"`.

   | Bạn muốn | Gõ |
   |---|---|
   | Phát hành | `python3 aw/aw.py set head Release yes` |
   | Không phát hành | `python3 aw/aw.py set head Release "no: <lý do>"` |

   Với `yes`, lời khai ở nhánh đích phải có lệnh `release` ở stage `deploy` và `signals` ở stage `operate`; thiếu lệnh
   nào thì engine nói và cổng không mở.
3. Bạn đọc đường lui rồi xác nhận: `python3 aw/aw.py confirm rollback`. Lệnh chốt `Release` và `## Rollback` như chúng
   đang viết; đổi một trong hai sau đó thì phải xác nhận lại. Chưa xác nhận thì `aw next` in: người xác nhận đường lui
   của bản phát hành trước khi merge (với `Release: no`: người xác nhận “không phát hành” và `## Rollback` trước khi
   merge).
4. Máy kiểm trước khi merge: phiên bản thay đổi trùng bản đã rà, báo cáo được duyệt và phán `merge`, nhánh đích chưa đi
   tiếp, góp ý PR (nếu có) đã được quyết. Mọi điều kiện đạt thì `aw next` in:

   ```text
   mọi điều kiện đã đạt: người merge bằng cách của bạn (git hay GitHub), đẩy lên `main`, rồi nhắn “tiếp”.
   ```

   (`main` là nhánh đích của bạn.) Sau câu này engine còn in “lần fetch cuối …” và “file chưa khớp bản đã rà …”: đó chỉ
   là so sánh với nhánh đích chưa merge, tự hết sau khi merge. Điều kiện nào chưa đạt thì `aw next` nói điều kiện đó
   thay cho câu trên.
5. Bạn merge và đẩy lên nhánh đích, bằng cách của bạn; muốn engine đẩy nhánh và mở pull request sẵn, hay merge
   ngay khi bạn gõ mã, thì xem [mục dưới](#để-engine-đẩy-nhánh-và-mở-pull-request) và [mục sau nó](#để-engine-merge-khi-bạn-gõ-mã). Không sửa gì giữa lúc báo cáo được duyệt và lúc merge: sửa thì
   bản sắp merge không còn là bản đã rà, engine báo và việc phải rà lại.
6. `aw next`: máy nhận ra merge (merge ff, merge commit, hay khớp nội dung) và ghi `delivery-result.md` lên nhánh
   `aw-records` (`Merge commit`, `Merged by`, `Detected`, …). Nếu bản đã merge khác bản đã rà, engine không quay lại
   sửa: nó dừng và bảo mở việc mới, trỏ về việc này.

Với `Release: no`, việc xong ngay sau bước 6: `aw next` in “mọi stage đã xong”, kèm phần còn lại cho bạn. Cả hai đều làm ở checkout chính, lúc nào
cũng được:

- `git pull` ở nhánh đích, khi checkout của bạn chưa có thay đổi vừa merge;
- `git worktree remove <worktree của việc>`, sau khi đóng phiên đang mở ở đó. Nhánh `aw/<tên>` và hồ sơ của việc vẫn còn. Git từ chối khi
  trong worktree còn file chưa commit; xem các file đó trước khi quyết.

### Để engine đẩy nhánh và mở pull request

Mặc định bước 5 là việc tay của bạn. Khai thêm một mục ở `aw/repo.md` thì duyệt gói `deploy` xong, engine đẩy nhánh
của việc lên `origin` và mở pull request; bạn chỉ còn việc merge:

```text
## Pull request
- Open: `python3 aw/aw.py forge github`
```

- **Ở đâu:** ngay sau mục `## Agent commands`, ở nhánh đích, rồi duyệt lại lời khai. `aw init` tự viết mục này khi máy có `gh` và
  `origin` ở github.com. Repo đã cài từ trước thì lên bản engine có tính năng này **trước**: bản cũ báo mục lạ là lỗi.
- **Cần gì:** `gh auth login` một lần (engine dùng đăng nhập của `gh`, không đọc mã truy cập), và git đẩy được lên `origin` mà
  không hỏi mật khẩu ([mục SSH](cai-dat-va-loi.md#yêu-cầu)).
- **Tắt:** để `none`, hay bỏ cả mục. Việc đang làm dở dùng lời khai ở điểm xuất phát của nó, nên nó giữ cách cũ cho tới khi `aw sync`.

Gói `deploy` khi đó có thêm dòng `đẩy, mở PR`, nói nhánh nào, lên đâu, vào nhánh nào. Gõ mã duyệt là cho phép đúng việc đó:

```text
> /aw-approve 8BB7
aw · đã duyệt gói 8BB7. Đã đẩy nhánh, đã mở PR: https://github.com/acme/shop/pull/12
```

Bạn merge PR đó, rồi gõ `/aw tiếp`. Không dùng Claude Code thì `python3 aw/aw.py publish` trong terminal của bạn làm phần đẩy và mở PR.
Agent không gọi được lệnh nào trong hai cách đó.

- **Lời PR** do engine ghép từ hồ sơ đã duyệt: yêu cầu kèm phán quyết, máy đã chạy gì, cách tự kiểm, đường lui. Bạn sửa được trên
  web; muốn engine đừng đụng tới nữa thì xoá hai dấu `aw:begin`, `aw:end` trong lời. `@tên`, `#12` của hồ sơ hiện như thường nhưng không gọi ai, không
  đóng issue nào, kể cả khi squash merge lấy tiêu đề PR làm lời commit.
- **Sửa rồi rà lại** (góp ý PR quyết `sửa`): vẫn là PR đó. Phần mới được đẩy khi bạn duyệt gói `deploy` mới; đường lui không đổi thì không có
  gói mới, engine nói PR chưa có phần mới sửa, và bạn gõ `/aw tiếp`.
- **Không bao giờ ghi đè** (`force`) nhánh trên `origin`. PR bạn đã đóng thì engine không mở lại cho cùng một bản, trừ khi bạn chạy
  `aw publish`.

Đẩy hay mở PR hỏng thì dấu duyệt vẫn còn. `/aw` và `aw next` nói lý do; sửa xong thì gõ `/aw tiếp` để thử lại:

| Engine in | Việc cần làm |
|---|---|
| `CHƯA đẩy được nhánh: … Permission denied (publickey)` | khoá SSH cần mật khẩu mà không có ai gõ: nạp khoá vào `ssh-agent` ([mục SSH](cai-dat-va-loi.md#yêu-cầu)) |
| nhánh trên `origin` có commit máy này chưa có | ai đó đã đẩy vào nhánh, hay bấm “Commit suggestion”, “Update branch” trên web. Commit đó chưa được rà nên engine không đẩy đè, và PR đang mở thì đừng merge vội. Engine chỉ hỏi `origin` khi bạn gõ `/aw tiếp`: gõ một lần trước khi merge nếu người khác cũng đẩy được vào nhánh này. Xem nó: `! git fetch origin`, rồi `! git log aw/<việc>..origin/aw/<việc>`. Cần nội dung đó thì nhờ agent làm lại trong việc (`aw comment`). Rồi chính bạn đẩy đè: `! git push --force-with-lease origin aw/<việc>`, và gõ `/aw tiếp` |
| commit cũ có chữ giống secret mà bản hiện tại đã bỏ | một commit giữa chừng đã lưu một khoá rồi xoá. Đẩy nhánh là đẩy cả commit đó: **thu hồi khoá trước**. Engine nêu commit và file, không in giá trị. Báo nhầm thì tự đẩy bằng dòng `! git push …` nó in |
| `CHƯA đẩy nhánh: nhánh đích vừa có commit mới …` | nhánh đích đi tiếp sau lần fetch trước. Agent chạy `aw sync` (`aw next` bảo nó); lúc việc lại chỉ còn chờ merge thì gõ `/aw tiếp` |
| `origin` đẩy tới một repo khác … | `pushurl` của bạn trỏ vào một fork. Engine chỉ mở PR trong cùng một repo: bạn tự đẩy và tự mở PR; merge xong engine vẫn nhận ra |
| repo có hook `pre-push`, mà engine không chạy hook của repo | dán dòng `! git push …` nó in (hook của bạn chạy như thường), rồi gõ `/aw tiếp` để engine mở PR. File Git LFS, và `origin` có nhiều địa chỉ đẩy, cũng vậy |
| `CHƯA mở được PR: … chưa đăng nhập` | nhánh đã lên. Chạy `gh auth login`, rồi `/aw tiếp`; hay tự mở PR trên web |
| không thấy chương trình `gh` | cài GitHub CLI, rồi `/aw tiếp`; hay tự mở PR trên web |

#### Nơi không phải GitHub

Engine không biết trang nào: nó chạy lệnh ở `Open` (không qua shell, ở worktree của việc, chờ 60 giây), đưa một JSON ở stdin và đọc
một JSON ở stdout:

```json
{"format": "aw-pr/1", "base": "main", "head": "aw/2026-11-30-khoa-tai-khoan", "commit": "<sha>", "title": "…", "body": "…"}
{"format": "aw-pr/1", "url": "https://gitlab.com/acme/shop/-/merge_requests/12"}
```

Lệnh của bạn phải: tìm PR đang mở của đúng `head` và `base` trước khi tạo cái mới, vì nó được gọi lại; thoát khác 0 khi hỏng, dòng cuối
của stderr là lý do bạn sẽ đọc; không in mã truy cập. `@tên` và `#12` trong lời là chữ của hồ sơ: trang của bạn có gọi tên hay đóng issue
theo các chữ đó thì lệnh tự tách chúng ra. Ví dụ cho GitLab, đặt ở `tools/open_mr.py` (đã chạy với máy chủ giả, chưa thử với GitLab thật):

```python
import json, os, sys, urllib.parse, urllib.request

SITE = os.environ.get("GITLAB_URL", "https://gitlab.com")
PROJECT = "acme/shop"


def call(query="", data=None):
    url = "%s/api/v4/projects/%s/merge_requests%s" % (SITE, urllib.parse.quote(PROJECT, safe=""), query)
    headers = {"PRIVATE-TOKEN": os.environ["GITLAB_TOKEN"], "Content-Type": "application/json"}
    sent = None if data is None else json.dumps(data).encode("utf-8")
    with urllib.request.urlopen(urllib.request.Request(url, sent, headers), timeout=20) as reply:
        return json.load(reply)


asked = json.load(sys.stdin)
where = {"source_branch": asked["head"], "target_branch": asked["base"]}
found = call("?" + urllib.parse.urlencode({"state": "opened", **where}))
if not found:
    found = [call(data={"title": asked["title"], "description": asked["body"], **where})]
print(json.dumps({"format": "aw-pr/1", "url": found[0]["web_url"]}))
```

Khai ``- Open: `python3 tools/open_mr.py` ``, và ghi file đó vào `## Fence files` của lời khai: nó chạy với quyền của bạn, nên thay đổi nào
đụng tới nó phải được bạn xem.

### Để engine merge khi bạn gõ mã

Thêm một dòng `Merge` thì mọi điều kiện đạt là bạn thấy một gói riêng cho việc merge. Gõ mã của gói thì engine merge ngay trong
lệnh đó, dưới tên bạn, rồi agent ghi kết quả:

```text
## Pull request
- Open: `python3 aw/aw.py forge github`
- Merge: `python3 aw/aw.py forge github-merge`
```

```text
CHỜ BẠN DUYỆT · duyệt là merge ngay, dưới tên bạn
  bản đã rà     báo cáo lượt 2, mã 5bee71d7; 6 file đổi
  merge vào     main ở github.com/acme/shop, đầu nhánh 478652b; chưa có gì mới từ lúc rà
  phát hành     không: chỉ sửa tài liệu
  đường lui     Không phát hành: thay đổi chỉ nằm trong nhánh đích.
  PR            https://github.com/acme/shop/pull/12
                engine không đọc CI của PR; xem ở link trước khi gõ

> /aw-approve 3F2A
aw · Đã merge vào `main`. Agent ghi kết quả.
```

- **`Merge` nhận ba giá trị:** `` `python3 aw/aw.py forge github-merge` `` merge PR qua `gh` của bạn (thêm `--method squash` hay `--method rebase` khi repo chỉ
  cho cách đó); `git` tự tạo commit merge rồi đẩy thẳng lên nhánh đích, hợp với repo không dùng PR; `none`, hay không có dòng này, là bạn tự merge
  như trước. `aw init` tự viết dòng này cùng lúc với `Open`.
- **Luôn phải gõ mã.** `/aw-approve` trống không merge. Bản đã rà, quyết định phát hành hay đường lui đổi thì mã cũng đổi: mã cũ không
  merge được nữa, engine hiện lại gói. Nhánh đích vừa có commit mới thì chưa merge gì: agent gộp nhánh đích và rà lại trước, rồi có gói mới.
- **Chỉ trong lệnh bạn vừa gõ.** Engine không giữ lời duyệt để merge sau: CI chưa xong thì GitHub từ chối, và khi CI xanh bạn gõ lại. Agent, luật ở
  `/aw-rule`, `/aw tiếp` không merge được.
- **Người merge là người đã xác nhận đường lui.** Người khác muốn merge thì chạy `aw confirm rollback` trước.
- **Nhánh được bảo vệ vẫn được bảo vệ:** engine không ép đẩy, không vượt quy tắc của repo. Cần người khác duyệt PR thì phải có người đó.
- Khai `git` mà không khai `Open` thì quyết phát hành, đường lui và merge nằm chung một gói, một mã.
- Bạn vẫn tự merge được bất cứ lúc nào, rồi gõ `/aw tiếp`. Không dùng Claude Code thì `python3 aw/aw.py merge` trong terminal, gõ `yes`.

Merge không được thì nhánh đích không đổi, engine nói lý do và hiện lại gói:

| Engine in | Việc cần làm |
|---|---|
| `CHƯA merge: GitHub: Required status check …` | CI đang chạy hay đỏ. Chờ xanh rồi gõ lại mã; đỏ thì đưa lỗi cho agent bằng `/aw-reject review-report: <lý do>` |
| `CHƯA merge: GitHub: Merge commits are not allowed …` | repo chỉ cho squash hay rebase: thêm `--method squash` vào dòng `Merge` rồi duyệt lại lời khai; việc này thì bạn tự merge |
| … vừa có commit mới, agent phải `aw sync` trước | nhánh đích đi tiếp sau lượt rà. Agent sync rồi rà lại phần đổi, gói mới có mã mới |
| pull request không còn là của nhánh … vào … | ai đó đổi nhánh đích của PR trên web. Đổi lại, rồi gõ lại mã |
| … không phải người đã xác nhận đường lui … | git ở máy này là người khác: người đã xác nhận merge, hay bạn xác nhận lại |
| lệnh merge nói đã merge, nhưng chưa thấy ở … | trang của bạn trả lời trước khi ghi xong. Gõ `/aw tiếp` để engine xem lại |

Nơi không phải GitHub: engine chạy lệnh ở `Merge` như lệnh ở `Open`, với hai JSON này. Lệnh phải từ chối khi đầu nhánh không còn là `commit`,
và trả `merged: false` kèm `reason` khi trang chưa cho merge:

```json
{"format": "aw-merge/1", "url": "<link của PR, hay trống>", "head": "aw/2026-11-30-khoa-tai-khoan", "base": "main", "commit": "<sha>", "title": "…"}
{"format": "aw-merge/1", "merged": false, "reason": "pipeline chưa xong"}
```

Engine không tin câu trả lời: nó fetch nhánh đích và chỉ nói đã merge khi thấy đúng bản đã rà ở đó.

## 2. Có phát hành (`Release: yes`)

Sau merge, mỗi lần `aw next` máy hỏi lệnh `release` của lời khai:

| Tình trạng | `aw next` in | Bạn làm |
|---|---|---|
| Chưa có kết quả | đã merge, chưa có kết quả phát hành: người phát hành (hay chờ hệ thống triển khai) rồi nhắn “tiếp” | phát hành bằng hệ thống của bạn, rồi bảo agent “tiếp” |
| Bản phát hành không đạt | bản phát hành `<phiên bản>` không đạt: người hoàn tác hoặc phát hành lại ở hệ thống triển khai, rồi nhắn “tiếp” | hoàn tác theo đường lui đã ghi, hoặc phát hành lại |
| Lệnh `release` không hỏi được | không lấy được kết quả phát hành; làm theo lời trên rồi nhắn “tiếp” | đọc nguyên nhân in phía trên, sửa rồi “tiếp” |
| Đạt, hoặc đã hoàn tác | máy ghi `Released version`, `Released commit`, `Released at` (hoặc `Rolled back`) vào `delivery-result.md` và sang `operate` | — |

`aw` không biết phát hành là gì. Lệnh `release` của repo trả báo cáo `aw-release/1` (hợp đồng ở
`docs/specs/SP6a-release.md` §4.3), và bản được phát hành phải chứa commit đã merge. Máy không bao giờ tự phát hành
hay tự hoàn tác. Khi bạn hoàn tác ở hệ thống của mình, lệnh `release` phải báo `rolled-back` (ví dụ: bản phát hành
bị đánh dấu pre-release, hay bị gỡ).

## 3. `operate`: theo dõi bản phát hành

1. Agent lưu `operational-feedback.md` (ban đầu chỉ có `- Window: none`); chưa có thì `aw next` nói: chưa có
   `operational-feedback`.
2. Bạn đặt độ dài khoảng theo dõi, tính từ lúc phát hành. Chưa đặt thì `aw next` in:
   người đặt độ dài khoảng theo dõi (`7d`, `12h`) rồi nhắn “tiếp”, kèm lệnh `aw set head Window <n>d`.

   | Gõ | Ý nghĩa |
   |---|---|
   | `python3 aw/aw.py set head Window 7d` | 7 ngày |
   | `python3 aw/aw.py set head Window 12h` | 12 giờ |

3. Trong khoảng, mỗi lần `aw next` máy chạy lệnh `signals` của lời khai và giữ lại tín hiệu chưa thấy. Có tín hiệu
   mới thì `aw next` giao agent đọc (engine nói: `operational-feedback` không dựng từ phiên bản hiện tại của
   `signals`; xét lại theo bản mới rồi lưu): agent đối chiếu với tiêu chí của các yêu cầu, ghi một mục `OPS-<n>` cho
   mọi điều bất thường, và một phiên chấm độc lập kiểm xem có bỏ sót điều nào không.
4. Bạn quyết từng mục, ngay khi mục xuất hiện, không đợi hết khoảng:

   | Quyết định | Gõ |
   |---|---|
   | Thành việc mới | `python3 aw/aw.py set OPS-1 Decision new-work` |
   | Không cần, kèm lý do | `python3 aw/aw.py set OPS-1 Decision "dismiss: <lý do>"` |

   Còn mục chờ thì `aw next` in “chờ người duyệt: aw set OPS-1 Decision new-work|"dismiss: <lý do>"”. Mục là sự cố
   đang chạy thì bạn còn quyết hoàn tác
   (`python3 aw/aw.py set OPS-1 Rollback yes`, hay `no`): quyết `yes` thì khoảng kết thúc ngay và mục thành việc mới.
5. Còn trong khoảng, `aw next` in “còn theo dõi tới `<giờ>`; gọi `aw next` sau để lấy tín hiệu mới”. Engine không có
   tiến trình nền: gọi `aw next` định kỳ (cron, hay `/loop` của Claude Code) thì mới có tín hiệu mới.
6. Hết khoảng, `aw next` nhìn lần cuối rồi chốt. Mọi mục đã có quyết định thì `aw next` in “mọi stage đã xong”.
   Ngoại lệ: hệ thống giám sát chưa báo tín hiệu nào trong suốt khoảng thì việc **chưa** xong — engine không tự kết
   luận “không có sự cố” khi chưa thấy tín hiệu nào. Nó in: hết khoảng theo dõi mà hệ thống giám sát chưa báo tín hiệu
   nào; người xem lệnh `signals` của lời khai rồi nhắn “tiếp”. Bạn chạy thử lệnh `signals` của lời khai: lỗi thì sửa
   lệnh (đổi lời khai, duyệt lại ở nhánh đích); chạy đúng mà chưa có gì mới thì đặt lại `Window` dài hơn để máy tiếp tục
   lấy tín hiệu, rồi gọi `aw next`.

Mục quyết `new-work` là nguồn của việc mới: `python3 aw/aw.py start <tên> --target main --ops <việc-cũ>:OPS-1`.
Lệnh `signals` (hai mẫu có sẵn, và quy ước viết một lệnh) ở trang [Lệnh `signals`](signals.md).

## 4. Khi nhánh đích đi tiếp

**Việc chưa merge.** Nhánh đích nhận commit khác trong khi việc còn mở thì `aw next` dừng và bảo chạy `aw sync`
(ở `verify`: “nhánh đích `main` đã đi tiếp: chạy `aw sync` rồi `aw next`, chưa mở lượt rà”; ở `deploy`:
“nhánh đích `main` đã đi tiếp: chạy `aw sync`”). Sau `aw sync`, điểm xuất phát của việc là đầu nhánh đích mới.
Có hai đường, và lời in ra của `aw sync` nói việc đi đường nào:

- **Commit mới không đụng gì mà việc dựa vào:** máy tự dời điểm xuất phát và giữ dấu duyệt của work item. Phán chấm đạt
  được giữ khi đoạn nó trỏ tới không đổi. Vẫn làm lại: test ở điểm xuất phát mới và trên bản đã ghép, lượt rà, e2e, lưu
  lại `delivery.md`, và bạn duyệt báo cáo rà. Gói duyệt báo cáo ghi máy đã dời từ đâu tới đâu, giữ phán nào.
- **Có xung đột, hay commit mới đụng** lời khai của repo (kể cả dòng `Engine`), file hàng rào, tài liệu lời khai giao cho
  stage, tài liệu tri thức về mã của việc, file của thay đổi, phần mã của một task, hay mã hiện có mà thiết kế nêu: agent
  đặt lại `Base`, rồi các stage chấm lại từ `plan` (duyệt lại, lưu lại artifact, lượt rà mới, chạy e2e). Dòng
  “máy không tự dời được điểm xuất phát vì” nói lý do. Tránh bằng cách gộp các việc đang mở trước, rồi mới đẩy thứ khác
  lên nhánh đích.

Việc **chưa tới `implement`** cũng sync được, từ `v2.0.0.dev16`: file nhánh đích mang vào không bị tính là thay đổi của việc. Ở `v2.0.0.dev14`, `v2.0.0.dev15` thì đừng, kể cả khi lời từ chối sửa `aw/repo.md`
nhắc tới lệnh đó: việc sẽ kẹt ở lỗi `INV-017` “nhánh việc có commit đổi file ngoài thư mục việc”. Lỡ kẹt thì bỏ việc rồi mở lại, hay lên bản đã sửa. Còn một ca: việc mở bằng `--from` mà nhánh nguồn và nhánh đích
cùng đổi một file thì vẫn dừng ở lỗi đó, và lời báo nói cách mở lại.

**Việc đã merge.** Thay đổi của lượt rà đã duyệt đã nằm trên nhánh đích thì `deploy` và `operate` chạy tiếp, kể cả khi
nhánh đích vừa đổi dòng `Engine` (ghim bản engine mới). `aw next` không đòi `aw sync`; nó in một dòng dưới
“Báo sớm (chưa chặn)”, ví dụ:

```text
cổng lời khai đóng vì `aw/repo.md` ở điểm xuất phát khai engine 2.0.0.dev8, khác bản đang chạy 2.0.0.dev9; thay đổi của việc đã nằm trên nhánh đích (merge 54847354bd77, nhận ra bằng `fast-forward`), nên máy chỉ chạy `deploy` và `operate` bằng lời khai đã duyệt ở điểm xuất phát, không chạy lại stage nào trước đó
```

(engine in hai phiên bản và mã commit merge của việc bạn). Điều kiện: mọi phần của lời khai ở điểm xuất phát đã được duyệt.
Lời khai ở điểm xuất phát còn phần chưa duyệt, hoặc việc chưa merge mà engine khác phiên bản với lời khai, thì cổng vẫn
đứng: `aw next` in “khai engine phiên bản khác phiên bản đang chạy”, “chạy đúng bản đã khai hoặc sửa mục `Engine`”, và
“Người duyệt chạy `aw approve declaration` (trên nhánh đích) rồi merge”.

## 5. Engine nào đang chạy

- `python3 aw/aw.py`: luôn là đúng bản ghi ở dòng `Engine` trong `aw/repo.md` của repo nơi bạn chạy lệnh. Trong
  worktree của một việc, đó là dòng `Engine` của nhánh việc; nhánh đích ghim bản mới thì chỉ việc bắt đầu từ điểm xuất
  phát mới mới dùng bản mới.
- `python -m aw` từ một bản cài mã nguồn (`pip install -e`): engine là mã của checkout đó, dù bạn đứng ở worktree nào.
  Checkout đó đi tới bản mới hơn dòng `Engine` ở điểm xuất phát của việc thì: việc đã merge đi tiếp (mục 4), việc chưa
  merge dừng ở cổng lời khai của `plan`.

## Lỗi thường gặp

Mỗi dòng ở cột trái là chữ engine in ở `aw next`; cột phải là việc cần làm.

| Engine in | Việc cần làm |
|---|---|
| người quyết có phát hành không: chưa đặt `Release` | `aw set head Release …` (mục 1) |
| người xác nhận đường lui của bản phát hành trước khi merge | `aw confirm rollback`, sau khi đọc `delivery.md` (mục 1) |
| `CHƯA đẩy được nhánh: …`, `CHƯA mở được PR: …` | bảng ở mục 1, [để engine đẩy nhánh và mở pull request](#để-engine-đẩy-nhánh-và-mở-pull-request) |
| nhánh đích `main` đã đi tiếp: chạy `aw sync` | mục 4 |
| đã thấy merge nhưng chưa ghi được lên `aw-records`; xem lời trên rồi nhắn “tiếp” | máy không đẩy được nhánh `aw-records`: mạng, hay quyền đẩy |
| không lấy được kết quả phát hành; làm theo lời trên rồi nhắn “tiếp” | lệnh `release` không hỏi được (mục 2) |
| người đặt độ dài khoảng theo dõi (`7d`, `12h`) rồi nhắn “tiếp” | `aw set head Window …` (mục 3) |
| không lấy được tín hiệu; làm theo lời trên rồi nhắn “tiếp” | lệnh `signals` lỗi: sửa kết nối hay đăng nhập, rồi “tiếp” |
| hết khoảng theo dõi mà hệ thống giám sát chưa báo tín hiệu nào; người xem lệnh `signals` của lời khai rồi nhắn “tiếp” | chưa có tín hiệu nào nên việc chưa xong: xem mục 3, bước 6 |
| aw/repo.md khai engine phiên bản khác phiên bản đang chạy | chạy đúng bản đã ghi ở dòng `Engine`, hoặc sửa mục `Engine` rồi duyệt ở nhánh đích (mục 4, 5) |
