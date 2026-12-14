#!/usr/bin/env bash
# Push files from a CI job to branch ci-results under <run_id>/<job>/ (so the builder can read results via git).
# usage: report.sh JOBNAME FILE_OR_DIR...
set +e
JOB="$1"; shift
URL="https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"
D=$(mktemp -d)
for t in 1 2 3 4 5 6 7 8; do
  rm -rf "$D/rep"
  if git clone -q --depth 1 -b ci-results "$URL" "$D/rep" 2>/dev/null; then :; else
    mkdir -p "$D/rep" && cd "$D/rep" && git init -q && git checkout -q -b ci-results && git remote add origin "$URL" && cd - >/dev/null
  fi
  mkdir -p "$D/rep/$GITHUB_RUN_ID/$JOB"
  for f in "$@"; do [ -e "$f" ] && cp -r "$f" "$D/rep/$GITHUB_RUN_ID/$JOB/"; done
  cd "$D/rep"
  git config user.name "github-actions[bot]"; git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
  echo "$GITHUB_SHA $(date -u)" > "$GITHUB_RUN_ID/RUN.txt"
  git add -A && git commit -qm "ci $GITHUB_RUN_ID $JOB" >/dev/null
  if git push -q origin ci-results 2>/dev/null; then echo "reported $JOB"; exit 0; fi
  cd - >/dev/null; sleep $((RANDOM % 8 + 2))
done
echo "report failed"
