#!/usr/bin/env bash
# Nén mã nguồn dự án thành zip, bỏ dữ liệu, CLAUDE.md và tài liệu tham khảo (docs/references/).
# Cách dùng:  bash scripts/export_source.sh <đường-dẫn-zip-đầu-ra>
set -euo pipefail

[ $# -eq 1 ] || { echo "Usage: $0 <output.zip>" >&2; exit 1; }
out="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"  # tuyệt đối, trước khi cd
cd "$(dirname "$0")/.."

# Tệp git theo dõi và tệp mới chưa bị .gitignore loại (đã bỏ .venv, data-raw/, lakehouse/, models/releases/, .latex-build/...).
git -c core.quotepath=off ls-files -co --exclude-standard \
  | grep -vE '^(data-raw|data-cleaned|lakehouse|models/releases|docs/references|\.claude)/|(^|/)CLAUDE\.md$|\.parquet$' \
  | python -c '
import sys, zipfile
out = sys.argv[1]
with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
    n = 0
    for p in sys.stdin.read().splitlines():
        try:
            z.write(p); n += 1
        except FileNotFoundError:  # tệp đã xóa nhưng chưa commit
            pass
print(f"{n} files -> {out}")
' "$out"
