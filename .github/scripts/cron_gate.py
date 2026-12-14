#!/usr/bin/env python3
"""Decide whether a *scheduled* produce run should actually produce a batch.

GitHub fires our crons very late or not at all (14-dic-2026: the 13:17 UTC slot fired at
22:47 UTC, 9.5 h late, after the batch had already been launched by workflow_dispatch).
A late cron would render a duplicate batch at night and hog the 20 free runners.

Rules (only for event "schedule"; push/dispatch always go):
  * slot = the cron time it belongs to (today or yesterday, UTC)
  * skip if the run is more than MAX_LATE hours after its slot
  * skip if another produce run (dispatch or schedule, not cancelled) was created between
    slot - 90 min and this run -> that batch already covers this slot
Prints go=true/false for $GITHUB_OUTPUT and the reason to stderr.
Usage: cron_gate.py <event> "<cron>" <run_id> <repo>   (uses `gh api`, GH_TOKEN)
"""
import datetime as dt, json, subprocess, sys

MAX_LATE = dt.timedelta(hours=3)


def slot_of(cron, now):
    m, h = (int(x) for x in cron.split()[:2])
    s = now.replace(hour=h, minute=m, second=0, microsecond=0)
    return s - dt.timedelta(days=1) if s > now else s


def decide(event, cron, run_id, runs, now):
    if event != "schedule" or not cron:
        return True, f"event {event}: always go"
    slot = slot_of(cron, now)
    late = now - slot
    if late > MAX_LATE:
        return False, f"cron {cron!r} fired {late} after its slot {slot:%Y-%m-%d %H:%M}Z (> {MAX_LATE})"
    lo = slot - dt.timedelta(minutes=90)
    for r in runs:
        if str(r["id"]) == str(run_id) or r["event"] not in ("schedule", "workflow_dispatch"):
            continue
        t = dt.datetime.fromisoformat(r["created_at"].replace("Z", "+00:00"))
        if lo <= t <= now and r.get("conclusion") != "cancelled":
            return False, f"run {r['id']} ({r['event']}, {r['created_at']}) already covers slot {slot:%H:%M}Z"
    return True, f"slot {slot:%Y-%m-%d %H:%M}Z, {late} late, no other batch"


def main():
    event, cron, run_id, repo = sys.argv[1:5]
    runs = []
    if event == "schedule":
        try:
            out = subprocess.run(["gh", "api", f"repos/{repo}/actions/workflows/produce.yml/runs?per_page=30"],
                                 capture_output=True, text=True, timeout=60, check=True).stdout
            runs = json.loads(out)["workflow_runs"]
        except Exception as e:  # if the API fails, still apply the lateness rule
            print(f"runs API failed: {e}", file=sys.stderr)
    go, why = decide(event, cron, run_id, runs, dt.datetime.now(dt.timezone.utc))
    print(f"gate: {'GO' if go else 'SKIP'} - {why}", file=sys.stderr)
    print(f"go={'true' if go else 'false'}")


if __name__ == "__main__":
    main()
