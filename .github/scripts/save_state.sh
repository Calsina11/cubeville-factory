#!/usr/bin/env bash
# Copy ./state into branch main and push (works from any branch, retries on races).
# usage: save_state.sh "commit message" [path ...]   (paths relative to repo root, default: state)
set +e
MSG="${1:-state}"; shift
PATHS=("$@"); [ ${#PATHS[@]} -eq 0 ] && PATHS=(state)
ROOT="$(pwd)"
URL="https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"
SRC="$(pwd)/state"
[ -d "$SRC" ] || exit 0
for t in 1 2 3 4 5 6 7 8; do
  D=$(mktemp -d)
  git clone -q --depth 1 -b main "$URL" "$D/rep" || { sleep 3; continue; }
  for p in "${PATHS[@]}"; do
    [ -e "$ROOT/$p" ] || continue
    mkdir -p "$D/rep/$(dirname "$p")"
    if [ -d "$ROOT/$p" ]; then mkdir -p "$D/rep/$p"; cp -r "$ROOT/$p/." "$D/rep/$p/"; else cp "$ROOT/$p" "$D/rep/$p"; fi
  done
  cd "$D/rep"
  git config user.name "github-actions[bot]"; git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
  git add "${PATHS[@]}" 2>/dev/null; git add state 2>/dev/null
  if git diff --cached --quiet; then echo "state unchanged"; exit 0; fi
  git commit -qm "$MSG"
  if git push -q origin main; then echo "state saved"; exit 0; fi
  cd - >/dev/null; sleep $((RANDOM % 8 + 2))
done
echo "state save FAILED"; exit 1
