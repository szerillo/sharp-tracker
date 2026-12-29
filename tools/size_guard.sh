#!/usr/bin/env bash
# Size guard (12/9): GitHub refuses any file over 100 MB (GH001). On 12/9 data/cfb/weather/msw.jsonl hit 100.00 MB and every prices push
# was rejected for hours. This fails loudly at 80 MB, well before GitHub does. Logs rotate at 45 MB (sharp/log_rotate.py), so a hit here
# means a writer is missing its rotation.
#
#   tools/size_guard.sh                    every tracked or staged file in the working tree (on-disk size; sparse/partial clones only
#                                          check what is checked out, nothing is downloaded)
#   tools/size_guard.sh --pushing [BASE]   only files this push changes: BASE..HEAD (default origin/main) plus staged files. Bot commit
#                                          steps call this right before `git push`, so one oversized log blocks only the job that wrote it
#   tools/size_guard.sh --remote OWNER/REPO SHA   every file in that commit's tree, via the GitHub trees API (GITHUB_TOKEN if set);
#                                          used by .github/workflows/size_guard.yml so CI needs no multi-GB checkout
# Limit: SIZE_GUARD_MAX bytes (default 80000000). Exit 0 = ok, 1 = file(s) over the limit (listed), 2 = could not check.
set -u
MAX=${SIZE_GUARD_MAX:-80000000}
cd "$(git rev-parse --show-toplevel 2>/dev/null || pwd)" || exit 2
bad=$(mktemp); trap 'rm -f "$bad"' EXIT

fsize() {   # on-disk size, else the size of the blob at HEAD
  if [ -f "$1" ]; then wc -c < "$1" | tr -d ' '; else git cat-file -s "HEAD:$1" 2>/dev/null || echo 0; fi
}

case "${1:-}" in
  --remote)
    repo=${2:?owner/repo}; sha=${3:?sha}
    auth=(); [ -n "${GITHUB_TOKEN:-}" ] && auth=(-H "Authorization: Bearer $GITHUB_TOKEN")
    json=$(curl -fsS ${auth[@]+"${auth[@]}"} -H 'Accept: application/vnd.github+json' "https://api.github.com/repos/$repo/git/trees/$sha?recursive=1") \
      || { echo "size_guard: could not read the tree of $repo@$sha" >&2; exit 2; }
    printf '%s' "$json" | MAX="$MAX" python3 -c '
import json, os, sys
d = json.load(sys.stdin); mx = int(os.environ["MAX"])
if d.get("truncated"): print("size_guard: tree listing truncated, cannot check every file", file=sys.stderr); sys.exit(2)
for t in d.get("tree", []):
    if t.get("type") == "blob" and t.get("size", 0) > mx: print(t["size"], t["path"])
' > "$bad" || exit 2
    what="files in $repo@${sha:0:8}"
    ;;
  --pushing)
    base=${2:-origin/main}
    { git diff --name-only --diff-filter=AMR "$base" HEAD 2>/dev/null; git diff --cached --name-only --diff-filter=AMR; } | sort -u |
      while IFS= read -r f; do [ -n "$f" ] || continue; s=$(fsize "$f"); [ "$s" -gt "$MAX" ] && echo "$s $f"; done > "$bad"
    what="files changed since $base or staged"
    ;;
  "")
    find . -path ./.git -prune -o -type f -size +"${MAX}"c -print 2>/dev/null | sed 's|^\./||' |
      while IFS= read -r f; do
        if [ -n "$(git ls-files -- "$f")" ]; then echo "$(fsize "$f") $f"; fi      # tracked, or staged (both are in the index)
      done > "$bad"
    what="tracked/staged files"
    ;;
  *) echo "usage: $0 [--pushing [BASE] | --remote OWNER/REPO SHA]" >&2; exit 2 ;;
esac

if [ -s "$bad" ]; then
  echo "size_guard: FAIL $(wc -l < "$bad" | tr -d ' ') file(s) over $MAX bytes ($what); GitHub refuses >100 MB. Rotate it (sharp/log_rotate.py):"
  sort -rn "$bad" | sed 's/^/  /'
  exit 1
fi
echo "size_guard: ok, no $what over $MAX bytes"
