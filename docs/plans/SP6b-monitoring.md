# SP6b Monitoring Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Hai mẫu lệnh `signals` (health check HTTP, Prometheus) kèm quy ước và tài liệu, một e2e chứng minh cảnh báo đi tới mục `OPS-n`, và dọn bốn điều nhỏ của `operate`.

**Architecture:** Mẫu lệnh là script độc lập ở `tools/signals/` (chỉ stdlib), in `aw-signals/1` ra file `Report`; engine không đổi hợp đồng. Dọn `operate` sửa `aw.release` (dedup báo cáo), chữ interface, chữ bước trong `loop.py`, và thêm fixture test.

**Tech Stack:** Python ≥ 3.9 chỉ thư viện chuẩn (`urllib`, `http.server` trong test), `mypy --strict`, pytest.

**Spec:** `docs/specs/SP6b-monitoring.md` (duyệt: D-179).

## Global Constraints

- Code, tên, docstring tiếng Anh; thông báo CLI và tài liệu tiếng Việt.
- Mẫu lệnh chỉ stdlib, chạy được trên Windows; `mypy` phủ `tools/` (`files = ["src","tests","tools"]`).
- Script lỗi (mạng, HTTP lỗi, JSON sai) thoát mã khác 0, **không ghi báo cáo**; không bao giờ ghi "không có tín hiệu" khi không lấy được.
- Token chỉ qua biến môi trường (`--token-env NAME`), không in, không vào `text`/`name`; mọi chữ vào tín hiệu qua `clean` (in được, ≤ 300 ký tự, giống secret thì ẩn).
- Hợp đồng `aw-signals/1` không đổi (`src/aw/signals.py`: `id` khớp `[A-Za-z0-9_-]{1,80}`, `at` dạng `%Y-%m-%dT%H:%M:%SZ`).
- Test không dùng mạng ngoài: chỉ server `127.0.0.1` cổng tự chọn; không `sleep`.
- Sau mỗi task: `pytest --ignore=tests/engine/test_e2e.py -n auto` và `mypy` xanh, rồi commit và push `v2` (chỉ `git add` đường dẫn của task; có session khác cùng ghi repo).

## Điều plan quyết thêm (người xem lại)

1. Engine không truyền đối số nào cho lệnh `signals` (chỉ `release` nhận sha: `release.look` dùng `extra=[merge]`, `operate.observe` thì không). Vậy lookback cố định trong dòng lệnh (`--lookback 24h`); đóng điều "còn mở" ở spec §6.
2. `operate.observe` coi tín hiệu là mới nếu **cả bản ghi** `asdict(signal)` chưa thấy. Vì thế tín hiệu `metric` phải có nội dung ổn định, nếu không mỗi `aw next` thành một lượt mới bắt agent đọc lại: `at` cắt về 00:00 UTC của ngày, `id` chứa ngày (`health-20261217`), giá trị làm tròn 3 chữ số có nghĩa.
3. "Template riêng cho `Operate`" trong PROGRESS.md là **fixture test** kiểu `deploy_template` (D-160), không phải khung artifact. `at_operate` hiện copy `deploy_template` rồi phải đi tiếp tới `operate`. Task 5 đo trước; chỉ thêm `operate_template` nếu nhanh hơn rõ (≥ 30% thời gian của `test_loop_operate.py`), nếu không ghi kết quả đo vào D-180 và bỏ.

## Review Focus

1. Prometheus trả `status: "error"`, JSON sai hay HTML của proxy → thoát 1, không báo cáo (Task 2).
2. Cảnh báo bật rồi tắt giữa hai lần chạy vẫn có trong báo cáo lần sau (Task 2).
3. Hai lần chạy liên tiếp với cùng trạng thái → cùng `id` và cùng nội dung, nên engine không thêm lượt (Task 1, 2, 3).
4. Nhãn cảnh báo chứa token/secret hay xuống dòng → `text` đã ẩn/làm sạch, báo cáo vẫn được engine đọc (Task 1, 2).
5. Server chậm quá hạn `--timeout` → thoát 1, không treo (Task 1).

---

### Task 1: `tools/signals/common.py` và `health.py`

**Files:**
- Create: `tools/signals/common.py`, `tools/signals/health.py`, `tests/engine/signals_server.py`, `tests/engine/test_signals_tools.py`

**Interfaces — Produces** (`tools/signals/common.py`):
- `class Unknown(Exception)`: không lấy được dữ liệu.
- `clean(text: str, limit: int = 300) -> str`: một dòng in được, cắt `limit`, giống secret (`aw.secrets.scan_secrets`) thì `"(giống secret, đã ẩn)"`, rỗng thì `"(trống)"`.
- `day_start(now: datetime) -> str`: `%Y-%m-%dT00:00:00Z` (UTC).
- `stable_id(*parts: str) -> str`: `"-".join` của phần đầu đã làm sạch `[A-Za-z0-9_]` và 8 ký tự đầu sha256 của toàn bộ `parts`; ≤ 80 ký tự.
- `get_json(url: str, token_env: Optional[str], timeout: float, opener: Opener = urlopen) -> Any`: GET, header `Authorization: Bearer <env>` nếu có; lỗi mạng/HTTP/JSON → `Unknown` với lời không chứa URL có query hay token.
- `write_report(out: Path, found: List[Dict[str, Any]]) -> None`: ghi `{"format": "aw-signals/1", "signals": found}`, tạo thư mục cha.

**Interfaces — Produces** (`tools/signals/health.py`): `main(argv: Optional[List[str]] = None, now: Callable[[], datetime] = utcnow, opener: Opener = urlopen) -> int`; dùng: `health.py <out.json> --url U [--max-ms N] [--timeout S=10] [--token-env NAME]`.

**Interfaces — Produces** (`tests/engine/signals_server.py`): `class FakeServer` (context manager) với `.url`, `.routes: Dict[str, Tuple[int, bytes]]` (đường dẫn → mã, thân), `.delay: float`, `.hits: List[str]`; chạy `http.server.ThreadingHTTPServer` trên `127.0.0.1:0` ở thread nền, `close()` dừng hẳn.

- [ ] **Step 1: Viết test (`test_signals_tools.py`), mỗi test dùng `FakeServer`:**
  - `test_health_ok_one_stable_metric`: 200 → mã 0, đúng một tín hiệu `kind: metric`, `id` bắt đầu `health-`, `at` = `day_start`; chạy hai lần với đồng hồ giả trong cùng ngày → hai file giống hệt nhau.
  - `test_health_non_2xx_is_alert`: 503 → mã 0, một tín hiệu `alert`, `text` chứa `503`.
  - `test_health_slow_is_alert`: `delay` > `--max-ms` → tín hiệu `alert` nói chậm.
  - `test_health_unreachable_exit_1_no_report`: cổng đóng → mã 1, `out` không tồn tại, stderr không chứa token.
  - `test_health_timeout_exit_1`: `delay` > `--timeout` → mã 1.
  - `test_report_is_read_by_engine`: mọi báo cáo ở trên qua `aw.signals.read` không lỗi.
  - `test_clean_hides_secret_and_newlines`: `clean("a\nb ghp_" + "A"*36)` không còn xuống dòng, không còn chuỗi secret.
- [ ] **Step 2: Chạy, mong FAIL** (`pytest tests/engine/test_signals_tools.py -q`; thiếu module).
- [ ] **Step 3: Viết `common.py`, `health.py`, `signals_server.py` theo Interfaces.** Nạp module trong test bằng `importlib.util.spec_from_file_location` như `test_release_scripts.py:load`. `health.py` import `common` bằng `sys.path.insert(0, Path(__file__).parent)` (chạy như script).
- [ ] **Step 4: Chạy test và `mypy`, mong PASS.**
- [ ] **Step 5: Commit** (`tools/signals/`, `tests/engine/signals_server.py`, `tests/engine/test_signals_tools.py`).

### Task 2: `tools/signals/prometheus.py`

**Files:**
- Create: `tools/signals/prometheus.py`
- Modify: `tests/engine/test_signals_tools.py`

**Interfaces — Consumes:** `common.get_json`, `clean`, `stable_id`, `day_start`, `write_report`, `Unknown`; `FakeServer`.
**Interfaces — Produces:** `main(argv=None, now=utcnow, opener=urlopen) -> int`; dùng: `prometheus.py <out.json> --url U [--lookback 24h] [--query Q]… [--timeout S=10] [--token-env NAME]`; `parse_lookback(text: str) -> timedelta` (`<n>h` hay `<n>d`, ngoài đó `ValueError`).

Hành vi (API chính thức `GET /api/v1/query_range`, thân `{"status":"success","data":{"resultType":"matrix","result":[{"metric":{…},"values":[[ts,"1"],…]}]}}`):
- Cảnh báo: `query_range?query=ALERTS{alertstate="firing"}&start&end&step=60`. Mỗi chuỗi → một tín hiệu `alert`: `name` = `alertname`; `at` = mốc đầu tiên có trong khoảng; `id = stable_id(alertname, nhãn đã sắp xếp, at)`; `text` = nhãn (`k=v`) qua `clean`, thêm `đã tắt` nếu mốc cuối cách `end` hơn 2 bước.
- `--query Q`: `GET /api/v1/query?query=Q`, mỗi phần tử → `metric`, `id = stable_id("q", Q, ngày)`, `at = day_start`, `value` làm tròn 3 chữ số có nghĩa.
- `status != "success"`, không phải JSON, thiếu `data` → `Unknown`.

- [ ] **Step 1: Viết test** (route giả cho `/api/v1/query_range` và `/api/v1/query`):
  - `test_prom_firing_alert`: một chuỗi `ALERTS` có mốc tới cuối khoảng → một `alert`, `text` chứa nhãn.
  - `test_prom_resolved_alert_still_reported`: chuỗi kết thúc sớm → vẫn có tín hiệu, `text` chứa `đã tắt`.
  - `test_prom_two_runs_same_ids`: hai lần chạy (đồng hồ khác nhau 1 phút, cùng ngày, cùng dữ liệu) → cùng `id`/`at`; `operate.observe`-style so sánh `asdict` bằng nhau.
  - `test_prom_query_metric_rounded_daily`: `--query up` → một `metric`, `at` = đầu ngày, `value` 3 chữ số có nghĩa.
  - `test_prom_error_status_exit_1`, `test_prom_html_body_exit_1`, `test_prom_http_500_exit_1`: mã 1, không báo cáo.
  - `test_prom_label_with_secret_and_newline_is_cleaned`; `test_prom_token_sent_from_env_not_argv` (`FakeServer.hits` ghi header `Authorization`; token không có trong `sys.argv` hay báo cáo).
  - `test_parse_lookback`: `24h`, `7d` đúng; `0h`, `x`, `-1d` → `ValueError`.
- [ ] **Step 2: Chạy, mong FAIL.**
- [ ] **Step 3: Viết `prometheus.py`**; `URL` ghép `url.rstrip("/") + "/api/v1/…"` bằng `urllib.parse.urlencode`.
- [ ] **Step 4: Chạy test và `mypy`, mong PASS.**
- [ ] **Step 5: Commit.**

### Task 3: E2E trên `.pyz`

**Files:**
- Modify: `tests/engine/test_e2e.py` (thêm một test cạnh `test_e2e_deploy_7_release_yes_pending_success_operate`)

**Interfaces — Consumes:** fixture `verifying`, `merged_release`, `released_result` có sẵn trong file; `FakeServer`; `tools/signals/prometheus.py`.

- [ ] **Step 1: Viết `test_e2e_deploy_9_operate_with_prometheus_signals`:** dựng như test 7 đến khi `operate` hỏi `Window`, nhưng lệnh `signals` của repo mẫu khai là `python <tools/signals/prometheus.py> --url <FakeServer.url> --lookback 24h` với `Report` `.aw/signals.json` (xem cách test 7 khai `signals.out`/`ctl`; thay script cố định bằng lệnh này). Kịch bản: `Window: 2d` đặt xong; server giả trả không cảnh báo → `aw next` không thêm lượt (không có `OPS`), bước là `human` `["theo dõi"]` hoặc `["signals"]` theo luật hiện có; rồi server giả bật một cảnh báo → `aw next` ra `operate` `work` (agent đọc); agent lưu `OPS-1` với `Source: sig:1.<id>`; người `set OPS-1 Decision new-work`; assert bước kế là `["theo dõi"]` và `aw start --ops` mở việc như test 7.
- [ ] **Step 2: Dựng `.pyz` và chạy:** `python tools/build.py --out dist/aw.pyz && AW_PYZ=dist/aw.pyz pytest tests/engine/test_e2e.py -k deploy_9 -q`. Mong PASS (viết xong test là chạy; lỗi thì sửa test hay mẫu lệnh, không nới `signals.py`).
- [ ] **Step 3: Chạy hai lần `aw next` liên tiếp khi cảnh báo vẫn bật** và assert không có lượt thứ hai trong `evidence/signals.json` (pin Review Focus 3).
- [ ] **Step 4: Commit.**

### Task 4: `release.look` không thêm mục khi chỉ `at` đổi

**Files:**
- Modify: `src/aw/release.py` (`look`), `tests/engine/test_release.py`

**Interfaces — Produces:** `release.same_report(before: Dict[str, Any], now: Dict[str, Any]) -> bool`: so từng khoá của `now`, **bỏ `at`** khi `now["status"]` là `failed` hay `rolled-back`; các trạng thái khác so cả `at`.

- [ ] **Step 1: Viết test** trong `test_release.py`: `look` hai lần với báo cáo `failed` chỉ khác `at` → `reports(ctx)` còn 1 mục; `success` đổi `at` → 2 mục; `failed` rồi `success` → 2 mục; `rolled-back` hai lần khác `at` → 1 mục và `Rolled back` trong `delivery-result.md` không đổi.
- [ ] **Step 2: Chạy, mong FAIL** (`pytest tests/engine/test_release.py -q`).
- [ ] **Step 3: Thêm `same_report` và dùng ở `look`** thay biểu thức so sánh hiện tại (`{k: before[-1].get(k) for k in now} != now`).
- [ ] **Step 4: Chạy `tests/engine/test_release.py tests/engine/test_loop_operate.py tests/engine/test_operate.py` và `mypy`, mong PASS.**
- [ ] **Step 5: Commit.**

### Task 5: Fixture `operate_template` (có đo trước)

**Files:**
- Modify: `tests/engine/conftest.py`, `tests/engine/test_loop_operate.py`

**Interfaces — Produces:** fixture session `operate_template(deploy_template, tmp_path_factory) -> Path` cho work đã qua merge và `release` `success` (gate `operate`); xây bằng `Operate` trong `test_loop_operate.py` một lần, giống `deploy_template`.

- [ ] **Step 1: Đo:** `pytest tests/engine/test_loop_operate.py -q --durations=5` (ghi tổng thời gian và setup trung bình mỗi test).
- [ ] **Step 2: Nếu phần lớn test của file bắt đầu bằng cùng đoạn đi tới gate `operate`,** thêm `operate_template` và để `at_operate` copy nó (mẫu: `deploy_template`, `Deploy.adopt`); test không đi tới gate đó (ví dụ `Release: no`) giữ nguyên.
- [ ] **Step 3: Đo lại cùng lệnh.** Nhanh hơn ≥ 30%: giữ. Không: `git checkout -- tests/engine` và ghi số đo vào D-180.
- [ ] **Step 4: Chạy cả `pytest --ignore=tests/engine/test_e2e.py -n auto` và `mypy`, mong PASS; commit.**

### Task 6: Chữ interface và chữ bước `operate`

**Files:**
- Modify: `interface/stages/07-operate.md`, `interface/generated/overview.md` (sinh), `src/aw/loop.py`
- Test: `tests/compiler/test_real_interface.py`, `tests/engine/test_loop_operate.py`

- [ ] **Step 1: `CAP-operate-01`:** viết lại câu "Bản phát hành đã bị hoàn tác ở `deploy` thì không còn gì để theo dõi…" cho rõ: hoàn tác là điều **kết quả phát hành** (`delivery`) báo, dù `deploy` ghi lúc merge hay `operate` thấy sau trong khoảng theo dõi. **Soạn câu cụ thể, đưa người duyệt chữ này trước khi commit** (interface là của người).
- [ ] **Step 2: Chạy `python -m aw_compiler generate --root interface` rồi `python -m aw_compiler check --root interface` và `pytest tests/compiler -q`, mong PASS.**
- [ ] **Step 3: Chữ bước:** trong `loop.py` (`_operate_after`, `_watch_release`, `_operate_before`) tìm câu D-178 gọi là lặp (cùng ý "gọi `aw next` sau để lấy tín hiệu mới"/"nhắn tiếp" nói hai lần trong một bước) và gọn thành một; không đổi `Step.kind`, `items`. Test hiện có khẳng định chữ thì cập nhật cho khớp.
- [ ] **Step 4: Chạy `pytest tests/engine/test_loop_operate.py -q`, mong PASS; commit.**

### Task 7: Tài liệu, gợi ý, ghi nhận

**Files:**
- Create: `docs/guide/signals.md`
- Modify: `src/aw/init.py` (gợi ý đã nhắc `signals` ở dòng ~240: thêm đường dẫn mẫu), `PROGRESS.md`, `docs/decisions.md`
- Test: `tests/engine/test_init.py` (nếu test chữ gợi ý)

- [ ] **Step 1: Viết `docs/guide/signals.md`:** hợp đồng `aw-signals/1` trỏ về spec SP4d3 §5.2; năm điều quy ước của spec SP6b §4.2; dòng khai mẫu cho `## Commands` với `health.py` và `prometheus.py`; cách chạy định kỳ (cron, `/loop`); ghi rõ **mẫu `prometheus.py` chưa thử trên Prometheus thật** (D-179); nhắc phát hiện 4 của D-163 (hai phiên agent cùng ghi một repo) nếu đã có mục tương ứng ở `docs/guide/claude-code.md`, chưa có thì thôi.
- [ ] **Step 2: `init.py`:** gợi ý `signals` nêu `tools/signals/` và `docs/guide/signals.md`; sửa test chữ gợi ý nếu có.
- [ ] **Step 3: `docs/decisions.md`:** thêm `D-180` (SP6b xong: kết quả từng task, số đo Task 5, điều plan quyết thêm 1–3 ở đầu plan); `PROGRESS.md`: dòng SP6b trong bảng và **Bước tiếp theo**.
- [ ] **Step 4: Kiểm toàn bộ:** `pytest --ignore=tests/engine/test_e2e.py -n auto`; `mypy`; `python -m aw_compiler check --root interface`; dựng `.pyz` hai lần cùng sha256; `AW_PYZ=dist/aw.pyz pytest -n auto tests/engine/test_e2e.py`. Báo số đạt thật.
- [ ] **Step 5: Commit và push `v2`.**
