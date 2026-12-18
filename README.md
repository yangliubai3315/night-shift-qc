# Night Shift QC — 夜班质检组

Two agents work the night shift on your codebase so you wake up to a morning
report, not a pile of warnings. (WeMakeDevs Night Shift hackathon entry, WIP)

- **Inspector** reads quality issues (SonarQube-shaped) and picks the safe
  ones: low severity, auto-fixable. Anything risky is left for a human.
- **Fixer** applies each fix, then a **quality gate** must pass — if it
  fails, the change is rolled back and reported, never merged.
- Every step is checkpointed (`state.json`, atomic write) and logged with
  timestamps (`run.log`). Kill it mid-shift, restart it: it resumes from
  the breakpoint and does not redo finished work.
- End of shift: `morning_report.md` — what was fixed, what needs a human.

## Run

```bash
python3 nightshift_qc.py                  # default: 6h unattended, patrol every 10 min
python3 nightshift_qc.py --duration 60 --interval 5   # quick demo
```

Stdlib only. Reset a demo: delete `state.json` / `run.log` /
`morning_report.md` and restore `sandbox_repo/`.

## Integration points (stubs to replace)

| Stub now | Real wiring |
|---|---|
| `issues.json` feed | SonarQube Cloud API issue search |
| string-replace fix in `fixer_apply` | Tirion agent applies the fix |
| `py_compile` in `quality_gate` | SonarQube Cloud quality gate status |
| single-process loop | Omega orchestrates Inspector + Fixer agents |

## Verified 2026-12-18 (prototype)

- 2/3 safe issues fixed and gate-passed; 1 fix that broke syntax was
  rejected by the gate and rolled back; 1 BLOCKER vulnerability skipped
  to "needs a human".
- Pull-the-plug test: `kill -9` mid-run, restart resumed from checkpoint
  with 0 issues redone.
