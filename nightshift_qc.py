#!/usr/bin/env python3
"""Night Shift QC — 夜班质检组 agent prototype.

Two cooperating agents run unattended overnight:
  Inspector: reads quality issues (SonarQube-shaped JSON), picks safe ones.
  Fixer:     applies the fix, then a quality gate must pass or it rolls back.
Every step is checkpointed to state.json and logged with timestamps, so a
crash / power loss resumes from the breakpoint instead of redoing work.
At the end it writes a one-page morning report.

Stdlib only. Real Tirion/Omega/SonarQube wiring replaces the marked stubs.
"""
import argparse, json, os, py_compile, shutil, sys, time
from datetime import datetime

ROOT = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(ROOT, "state.json")
LOG = os.path.join(ROOT, "run.log")
ISSUES = os.path.join(ROOT, "issues.json")
REPO = os.path.join(ROOT, "sandbox_repo")
REPORT = os.path.join(ROOT, "morning_report.md")


def now():
    from zoneinfo import ZoneInfo
    return datetime.now(ZoneInfo("Asia/Shanghai")).isoformat(timespec="seconds")


def log(msg):
    line = f"[{now()}] {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_state():
    if os.path.exists(STATE):
        with open(STATE, encoding="utf-8") as f:
            return json.load(f)
    return {"done": {}, "started_at": now(), "cycles": 0}


def save_state(state):
    tmp = STATE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=2)
    os.replace(tmp, STATE)  # atomic: a crash mid-write cannot corrupt state


def inspector_pick(issues, state):
    """Pick safe issues: low severity, auto-fixable, not already done."""
    picked, skipped = [], []
    for it in issues:
        if it["id"] in state["done"]:
            continue
        if it.get("severity") in ("MINOR", "INFO") and it.get("auto_fixable"):
            picked.append(it)
        else:
            skipped.append(it)
    return picked, skipped


def quality_gate(path):
    """Stub for SonarQube quality gate: file must compile cleanly."""
    try:
        py_compile.compile(path, doraise=True)
        return True, "compile ok"
    except py_compile.PyCompileError as e:
        # Scrub the absolute local path before it lands in logs/reports.
        return False, str(e).replace(ROOT + os.sep, "")


def fixer_apply(issue):
    """Stub for Tirion fix: exact string replacement from the issue payload."""
    path = os.path.join(REPO, issue["file"])
    with open(path, encoding="utf-8") as f:
        src = f.read()
    if issue["find"] not in src:
        return False, "pattern not found (already fixed?)"
    backup = path + ".bak"
    shutil.copy(path, backup)
    with open(path, "w", encoding="utf-8") as f:
        f.write(src.replace(issue["find"], issue["replace"], 1))
    ok, why = quality_gate(path)
    if not ok:
        shutil.move(backup, path)  # rollback: gate failed, change does not count
        return False, f"quality gate failed, rolled back: {why}"
    os.remove(backup)
    return True, f"fixed, gate passed ({why})"


def morning_report(state, skipped):
    lines = [f"# Morning Report — Night Shift QC", f"",
             f"Run started: {state['started_at']}  |  Report: {now()}  |  Cycles: {state['cycles']}",
             "", "## Fixed (quality gate passed)"]
    fixed = [v for v in state["done"].values() if v["result"] == "fixed"]
    lines += [f"- {v['id']} {v['title']} — {v['detail']} @ {v['at']}" for v in fixed] or ["- none"]
    lines += ["", "## Needs a human"]
    failed = [v for v in state["done"].values() if v["result"] != "fixed"]
    lines += [f"- {v['id']} {v['title']} — {v['detail']}" for v in failed]
    lines += [f"- {i['id']} {i['title']} — skipped: severity {i['severity']}, not auto-fixable"
              for i in skipped]
    if not failed and not skipped:
        lines.append("- none")
    with open(REPORT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return REPORT


def run(duration_s, interval_s):
    state = load_state()
    resumed = len(state["done"]) > 0
    log(f"Night Shift QC starting{' (RESUMED from checkpoint, ' + str(len(state['done'])) + ' issues already done)' if resumed else ''}")
    deadline = time.time() + duration_s
    while True:
        state["cycles"] += 1
        with open(ISSUES, encoding="utf-8") as f:
            issues = json.load(f)["issues"]
        picked, skipped = inspector_pick(issues, state)
        log(f"cycle {state['cycles']}: inspector picked {len(picked)} safe issue(s), {len(skipped)} need a human")
        for issue in picked:
            ok, detail = fixer_apply(issue)
            state["done"][issue["id"]] = {
                "id": issue["id"], "title": issue["title"],
                "result": "fixed" if ok else "failed",
                "detail": detail, "at": now()}
            save_state(state)  # checkpoint after EVERY issue = breakpoint resume
            log(f"  {issue['id']} {issue['title']}: {'FIXED' if ok else 'FAILED'} — {detail}")
        save_state(state)
        if time.time() >= deadline:
            break
        time.sleep(min(interval_s, max(0, deadline - time.time())))
    path = morning_report(state, skipped)
    log(f"shift over. morning report: {os.path.basename(path)}")
    return 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--duration", type=float, default=6 * 3600,
                    help="seconds to run unattended (default 6h, the contest minimum)")
    ap.add_argument("--interval", type=float, default=600, help="seconds between patrol cycles")
    a = ap.parse_args()
    sys.exit(run(a.duration, a.interval))
