#!/usr/bin/env bash
# Copy this job's changes under ./state (and the other paths) into branch main and push (works from any branch, retries on races).
# usage: save_state.sh "commit message" [path ...]   (paths relative to repo root, default: state)
#
# 16-dic-2026: only what THIS job changed is carried over. Before, the whole ./state folder of the job's checkout was
# copied on top of main; a job that waited in the queue (approve-now queued 40 min behind a 20-shard render) checked
# out an old commit and its save wiped newer edits made meanwhile on main (a queue entry added at 19:45 vanished at 20:20).
# Now: diff of the job's changes vs its own checkout -> applied on top of the latest main (3-way when possible);
# if a hunk cannot apply, only the files this job changed are copied (never the untouched ones).
set +e
MSG="${1:-state}"; shift
PATHS=("$@"); [ ${#PATHS[@]} -eq 0 ] && PATHS=(state)
ROOT="$(pwd)"
URL="${SAVE_STATE_URL:-https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git}"
[ -d "$ROOT/state" ] || exit 0
EX=()
for p in "${PATHS[@]}"; do [ -e "$ROOT/$p" ] && EX+=("$p"); done
[ ${#EX[@]} -eq 0 ] && { echo "state unchanged"; exit 0; }
PATCH=$(mktemp); CHANGED=$(mktemp)
git -C "$ROOT" add -N -- "${EX[@]}" 2>/dev/null           # new files show up in the diff too
git -C "$ROOT" diff --binary HEAD -- "${EX[@]}" > "$PATCH"
git -C "$ROOT" diff --name-only HEAD -- "${EX[@]}" > "$CHANGED"
[ -s "$CHANGED" ] || { echo "state unchanged"; exit 0; }
echo "changed by this job: $(tr '\n' ' ' < "$CHANGED")"
for t in 1 2 3 4 5 6 7 8; do
  D=$(mktemp -d)
  git clone -q --depth 1 -b main "$URL" "$D/rep" || { sleep 3; continue; }
  cd "$D/rep"
  git config user.name "github-actions[bot]"; git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
  if git apply --3way --whitespace=nowarn "$PATCH" 2>/tmp/save_state_apply.log || { git reset -q --hard; git apply --whitespace=nowarn "$PATCH" 2>>/tmp/save_state_apply.log; }; then
    echo "patch applied on latest main"
  else
    git reset -q --hard
    echo "patch did not apply ($(tail -1 /tmp/save_state_apply.log)): copying only the changed files"
    while IFS= read -r f; do
      [ -n "$f" ] || continue
      if [ -e "$ROOT/$f" ]; then mkdir -p "$(dirname "$f")"; cp "$ROOT/$f" "$f"; else git rm -q --ignore-unmatch -- "$f"; fi
    done < "$CHANGED"
  fi
  git add -A -- "${EX[@]}" 2>/dev/null
  if git diff --cached --quiet; then echo "state unchanged"; exit 0; fi
  git commit -qm "$MSG"
  if git push -q origin main; then echo "state saved"; exit 0; fi
  cd "$ROOT"; sleep $((RANDOM % 8 + 2))
done
echo "state save FAILED"; exit 1
