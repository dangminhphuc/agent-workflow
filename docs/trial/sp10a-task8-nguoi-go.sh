#!/usr/bin/env bash
# SP10a Task 8: chuẩn bị một việc mới để NGƯỜI tự gõ trong phiên Claude Code.
# Script không gõ /aw, không gõ yes, không duyệt hộ, không merge hộ.
#
# Chạy trong terminal của bạn (phải là TTY):
#   bash docs/trial/sp10a-task8-nguoi-go.sh
#   bash docs/trial/sp10a-task8-nguoi-go.sh --check
#   bash docs/trial/sp10a-task8-nguoi-go.sh --name 2026-12-27-nguoi-go --viec "Hiện tên nhà mạng khi gõ số di động."
#
set -euo pipefail

REPO="${AW_TRIAL_REPO:-$HOME/github/kiem_tra_sdt_sp10a}"
TARGET="main"
NAME=""
VIEC=""
CHECK_ONLY=0
P3=0
NO_CLAUDE=0
PIN="873a369af0bf95e4da55461645bb134c709f41dffe387e2764e0d1648675968d"

usage() {
  cat <<'EOF'
Cách chạy (terminal của bạn, không phải phiên agent):

  bash docs/trial/sp10a-task8-nguoi-go.sh
  bash docs/trial/sp10a-task8-nguoi-go.sh --check
  bash docs/trial/sp10a-task8-nguoi-go.sh --p3
  bash docs/trial/sp10a-task8-nguoi-go.sh --no-claude
  bash docs/trial/sp10a-task8-nguoi-go.sh --repo /đường/tới/kiem_tra_sdt_sp10a
  bash docs/trial/sp10a-task8-nguoi-go.sh --name 2026-12-27-nguoi-go
  bash docs/trial/sp10a-task8-nguoi-go.sh --viec "một câu việc bạn muốn làm"

  --check      chỉ kiểm máy, không tạo việc, không mở Claude
  --p3         trước phiên worktree: mở Claude ở checkout chính để bạn thử /aw
  --no-claude  tạo việc xong thì in lệnh, không tự mở Claude
EOF
}

die() { printf 'Dừng: %s\n' "$*" >&2; exit 1; }
say() { printf '%s\n' "$*"; }

claude_in() {
  local dir="$1" pid cwd
  for pid in $(pgrep -x claude || true); do
    cwd="$(readlink "/proc/$pid/cwd" 2>/dev/null || true)"
    if [ "$cwd" = "$dir" ]; then
      return 0
    fi
  done
  return 1
}

while [ $# -gt 0 ]; do
  case "$1" in
    --check) CHECK_ONLY=1 ;;
    --p3) P3=1 ;;
    --no-claude) NO_CLAUDE=1 ;;
    --repo) REPO="${2:-}"; shift ;;
    --name) NAME="${2:-}"; shift ;;
    --viec) VIEC="${2:-}"; shift ;;
    --target) TARGET="${2:-}"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) die "không hiểu đối số $1 (xem --help)" ;;
  esac
  shift
done

need() { command -v "$1" >/dev/null 2>&1 || die "không thấy lệnh $1"; }

need python3
need git
need claude
need node

[ -d "$REPO" ] || die "không thấy repo thử: $REPO"
[ -f "$REPO/aw/aw.py" ] || die "repo thử chưa có aw/aw.py"
[ -f "$REPO/aw/repo.md" ] || die "repo thử chưa có aw/repo.md"

if [ "$CHECK_ONLY" -eq 0 ]; then
  if [ ! -t 0 ] || [ ! -t 1 ]; then
    die "chạy script này trong terminal tương tác của bạn. Agent không chạy hộ Task 8."
  fi
fi

today="$(date -u +%Y-%m-%d)"
if [ -z "$NAME" ]; then
  NAME="${today}-nguoi-go"
fi

say "Repo thử : $REPO"
say "Việc     : $NAME"
say "Đích     : $TARGET"
say "Engine   : $(python3 "$REPO/aw/aw.py" --version)"

pin_line="$(grep -E '^- Engine:' "$REPO/aw/repo.md" || true)"
say "Lời khai : $pin_line"
case "$pin_line" in
  *"$PIN"*) ;;
  *) die "lời khai không ghim sha256 $PIN. Đừng start việc mới khi pin lệch." ;;
esac

cache="$HOME/.cache/aw/aw-2.0.0.dev11-${PIN}.pyz"
[ -f "$cache" ] || die "không thấy $cache. Chép dist/aw.pyz của nhánh SP10 vào cache rồi chạy lại."
got="$(sha256sum "$cache" | awk '{print $1}')"
[ "$got" = "$PIN" ] || die "cache .pyz lệch sha256: $got"

git -C "$REPO" rev-parse --is-inside-work-tree >/dev/null
branch="$(git -C "$REPO" branch --show-current)"
[ "$branch" = "$TARGET" ] || die "checkout chính đang ở nhánh '$branch', cần '$TARGET'"
if [ -n "$(git -C "$REPO" status --porcelain)" ]; then
  die "checkout chính chưa sạch. Commit hoặc cất thay đổi rồi chạy lại."
fi
git -C "$REPO" remote get-url origin >/dev/null 2>&1 || die "repo thử chưa có remote origin (cần để ghi aw-records)."

say ""
say "Kiểm lời khai..."
( cd "$REPO" && python3 aw/aw.py declaration check )

WORKTREE="$REPO.aw/$NAME"
RESUME=0
if git -C "$REPO" show-ref --verify --quiet "refs/heads/aw/$NAME" || [ -e "$WORKTREE" ]; then
  RESUME=1
fi

say ""
say "Việc trên repo:"
( cd "$REPO" && python3 aw/aw.py status ) || true

if [ "$RESUME" -eq 1 ]; then
  [ -d "$WORKTREE" ] || die "nhánh aw/$NAME đã có nhưng thiếu worktree $WORKTREE. Đưa --name khác, hoặc khôi phục worktree."
  [ -f "$WORKTREE/.claude/commands/aw.md" ] || die "worktree $WORKTREE chưa có lệnh /aw"
  step_line="$( cd "$WORKTREE" && python3 aw/aw.py status | awk -v w="$NAME" '
    $1=="step:" {step=$2}
    $1=="work:" && $2==w {print step; exit}
  ' )"
  if [ "$step_line" = "done" ]; then
    die "việc $NAME đã xong. Đưa --name khác để mở việc mới."
  fi
  say ""
  say "Việc $NAME đã có (tạo lúc chạy script lần trước). Không tạo lại."
  say "Worktree: $WORKTREE"
  if claude_in "$WORKTREE"; then
    say "Đã có phiên Claude trong worktree này. Quay lại cửa sổ đó mà gõ; đừng mở thêm một phiên nữa."
  fi
fi

if [ "$CHECK_ONLY" -eq 1 ]; then
  say ""
  if [ "$RESUME" -eq 1 ]; then
    say "Máy sẵn sàng. Việc đang mở: vào worktree rồi gõ /aw trong phiên Claude đã mở."
    say "  cd $WORKTREE"
    say "  claude"
  else
    say "Máy sẵn sàng. Chạy lại không kèm --check để tạo việc và mở phiên."
  fi
  exit 0
fi

if [ "$RESUME" -eq 0 ]; then
  say ""
  say "Sắp tạo việc mới. Bạn tự gõ mọi lệnh người trong phiên Claude."
  say "Agent không được gõ /aw, /aw-approve, /aw-reject, hay yes hộ bạn."
  printf 'Enter để tạo việc, Ctrl-C để thôi. '
  read -r _

  start_out="$(mktemp)"
  trap 'rm -f "$start_out"' EXIT
  ( cd "$REPO" && python3 aw/aw.py start "$NAME" --target "$TARGET" ) | tee "$start_out"
  [ -d "$WORKTREE" ] || die "aw start không tạo được worktree $WORKTREE"
  [ -f "$WORKTREE/.claude/commands/aw.md" ] || die "worktree chưa có lệnh /aw"
fi

if [ -z "$VIEC" ]; then
  say ""
  say "Gõ một câu việc nhỏ, có thật, trên trang kiểm tra số. Ví dụ:"
  say "  Hiện tên nhà mạng khi người dùng gõ số điện thoại di động."
  printf 'Việc: '
  read -r VIEC
fi
[ -n "$VIEC" ] || die "cần một câu việc"

say ""
say "======== Task 8: bạn gõ, không nhờ agent ========"
say "Worktree: $WORKTREE"
say ""
say "P3 (chỉ để biết, SP10d): ở checkout chính, Claude chỉ có /aw-start."
say "  Gõ /aw ở đó sẽ báo lệnh không có. Đúng thiết kế hiện tại: mở phiên ở worktree."
say ""
say "Trong phiên ở worktree, bạn tự gõ:"
say "  1. /aw"
say "     Kỳ vọng P1: hook chặn, hiện lý do việc chưa có nguồn."
say "  2. /aw-approve ZZZZ"
say "     Kỳ vọng P1: hook chặn vì mã sai; agent không chạy tiếp vì lệnh đó."
say "  3. /aw $VIEC"
say "     Kỳ vọng P1: hiện 'đã ghi lời bạn thành nguồn 1'; agent tự chạy tiếp."
say "  4. Khi agent đang làm, gõ /aw"
say "     Kỳ vọng P4: Claude xếp hàng (Queued). Hook chạy sau hết lượt, không chạy ngay."
say "     Dừng gấp: Esc trước, rồi gõ lại."
say "  5. Khi agent dừng và in gói: đọc gói (P2). Duyệt thì /aw-approve <mã trên gói>."
say "     Hỏi thì /aw Q-1 giữ   hoặc   /aw Q-1 <câu trả lời của bạn>."
say "     Từ chối thì /aw-reject <lý do>."
say ""
say "Nếu Claude báo 'Removed 1 invisible character': bấm Enter thêm một lần."
say "Khi engine bảo merge: bạn tự git merge ở checkout chính, đẩy origin, rồi /aw tiếp."
say "Không phát hành: khi gói deploy hiện, đọc rồi /aw-approve <mã>."
say "Xong khi engine nói mọi stage đã xong."
say ""
say "Đừng để phiên Cursor hay agent khác gõ hộ. Dấu via: claude chỉ chứng minh lệnh đi qua hook."
say "================================================"
say ""

if [ "$P3" -eq 1 ]; then
  say "Mở Claude ở checkout chính để bạn thử P3. Gõ /aw, xem kết quả, rồi /exit."
  printf 'Enter để mở Claude ở %s ' "$REPO"
  read -r _
  ( cd "$REPO" && claude ) || true
  say "Xong phiên checkout chính. Tiếp theo là phiên ở worktree."
fi

if [ "$NO_CLAUDE" -eq 1 ]; then
  say "Mở phiên bằng:"
  say "  cd $WORKTREE"
  say "  claude"
  exit 0
fi

if claude_in "$WORKTREE"; then
  say "Phiên Claude của việc này đang mở. Quay lại cửa sổ đó, đừng chạy claude lần nữa."
  say "Nếu cửa sổ đã mất: cd $WORKTREE && claude"
  exit 0
fi

printf 'Enter để mở Claude ở worktree. '
read -r _
cd "$WORKTREE"
exec claude
