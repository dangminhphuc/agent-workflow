# SP5b — Claude Code chấm và rà qua lệnh của lời khai: plan và kết quả

**Mục tiêu:** khai ba lệnh `Judge`, `Judge isolated`, `Review` trong `aw/repo.md` thì `aw next` tự chạy lượt chấm và lượt
rà bằng Claude Code; người không còn mở phiên.

**Spec:** `docs/specs/SP5b-agent-commands.md` (D-195). Người uỷ quyền agent làm thẳng qua nhánh và CI, không qua vòng
engine (như D-193 với lệnh `signals`).

## Việc làm (một nhánh, `feat/agent-commands-claude`)

- [x] `tools/agent/claude.py`: một script ba chế độ, chỉ thư viện chuẩn; `claude -p` với cờ chỉ đọc; `--json-schema` và
      `check`; hỏi lại tối đa một lần; ngân sách 540 giây (chấm) và 3300 giây (rà); nạp hook của cây việc khi có.
- [x] `aw/repo.md`: ba dòng `## Agent commands`.
- [x] `tests/engine/test_agent_claude.py` (14 test) với một `claude` giả.
- [x] FIND-22: `tests/engine/test_loop_deploy.py` nhập `_merge_on_target` trong test dùng nó.
- [x] FIND-21: test REQ-2 ở `tests/engine/test_loop_operate.py` ghi lại cả lượt chấm qua `judge.execute`; câu ở spec
      SP4d4 §5.
- [x] Tài liệu: mục "Chấm và rà bằng Claude Code, không mở phiên" trong `docs/guide/claude-code.md`; một câu ở
      `CLAUDE.md`.

## Kiểm

- Đo trước (POC) với `claude` thật: ở spec §2.
- Local: `tests/engine/test_agent_claude.py` 14 đạt; `test_loop_deploy.py`, `test_loop_operate.py` các test liên quan
      đạt; mypy strict sạch; `aw declaration check` đúng khuôn.
- CI của nhánh đạt trước khi gộp vào `v2` (mỗi nhánh chỉ gộp khi CI của đúng commit đó đạt; D-193).

## Còn mở

- **Thiết kế lại chế độ `review` (D-199):** mô hình không tái tạo được văn bản khung trong `report` dưới `--json-schema`
  (thử thật: bốn lần hỏi trên một khung rỗng, không lần nào đúng). Đề xuất: schema của `review` nhận phần điền (phán
  merge, phát hiện mới, từng dòng bảng theo từng phần, văn xuôi), wrapper lắp vào khung rồi mới kiểm; engine không đổi.
  Việc `src/`/`tools/`, qua vòng engine. Cho tới đó mỗi lượt rà đi: lệnh thoát 1 → phiên tay.
- **Phép thử trong vòng engine:** bắt đầu 2026-12-22 (việc `2026-12-22-sua-can-bao-qua-cong-va-thong-diep-xac-nhan`, theo D-196). Lượt chấm qua lệnh: sau D-197 chạy đúng (wrapper mới trong cây việc sau `sync`); một lượt chấm (`breakdown`) phán `pass` rồi `fail` trên cùng một artifact ở hai lần chạy. Lượt rà qua lệnh: ba lần chạy không lần nào giữ được khung, phiên tay rà được nhưng engine chạy lại lệnh tới `stuck` — sửa ở D-197 và D-199; lần chạy thật kế của lệnh rà là khi việc đó tiếp tục. Kết quả đầy đủ ghi ở mục D của việc (D-198).
- **Đăng nhập không cần người:** người chạy `claude setup-token` (Claude Code cảnh báo đăng nhập nhập tay có thể hết hạn
  quanh 2026-12-23); chưa có thì lệnh có thể gãy giữa chừng và `aw next` quay lại bảo mở phiên.
- **Đã đo (máy local, 2026-12-22):** lượt chấm qua lệnh 20–60 giây một lượt (gói 50–200 dòng); lượt rà qua lệnh 1,5–5 phút một lượt (hai lần hỏi), bảy lần hỏi thật, engine chưa nhận được báo cáo nào; `Proof` của một task bị giới hạn 1800 giây một lệnh.
- Lát sau có thể: `aw adapter claude` tự ghi ba dòng vào lời khai và chép script (đổi `src/`, qua vòng engine).
