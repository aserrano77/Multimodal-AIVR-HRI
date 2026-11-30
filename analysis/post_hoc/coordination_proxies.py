"""Post hoc analysis: proxies of concurrent work and waiting (Section 5.6, Table 4, Figure 6).

The event logs do not record when the participant grabs or releases a box, so
Hoffman's human idle time and concurrent activity cannot be computed. This
script computes the proxies the logs allow, per valid round of C10 and C11:

  robot_busy_share   share of the round during which the robot had a task
                     (from bt_pick_place_started to task_completed/task_failed)
  robot_idle_s       round duration minus robot busy time
  human_last_dep_s   time from round start to the participant's last deposit
  final_wait_s       time from the participant's last deposit to the end of the
                     round (0 if the participant made the last deposit); the
                     participant had nothing left to deposit and the round was
                     waiting for the robot
  robot_last         1 if the robot made the last deposit of the round

Exploratory (post hoc) analysis, not planned before data collection.
Usage: python coordination_proxies.py --analysis <analysis folder> --raw-root <dumps folder> --out <folder>
"""
import argparse, json, os, sys
import numpy as np, pandas as pd
from scipy.stats import wilcoxon

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from voice_activity import session_files  # same session/dump selection as voice_activity.py


KEEP = ('"experiment_trial_started"', '"experiment_trial_completed"', '"bt_pick_place_started"', '"task_completed"',
        '"task_failed"', '"robotic_deposit_round_registration"', '"round_correct_deposit_registered"')


def round_metrics(events, tid):
    # A trial id can have aborted attempts (e.g. after a restart). Use the last attempt whose
    # experiment_trial_started is followed by an experiment_trial_completed of the same trial.
    marks = [(i, e["event_type"]) for i, e in enumerate(events)
             if e["event_type"] in ("experiment_trial_started", "experiment_trial_completed")
             and isinstance(e.get("payload"), dict) and e["payload"].get("trial_id") == tid]
    pairs = [(marks[k][0], marks[k + 1][0]) for k in range(len(marks) - 1)
             if marks[k][1] == "experiment_trial_started" and marks[k + 1][1] == "experiment_trial_completed"]
    i0, i1 = pairs[-1]
    start, end = float(events[i0]["timestamp_unity"]), float(events[i1]["timestamp_unity"])
    # events logged at the same timestamp right after the completion line (last deposit) are included
    i2 = next((i for i in range(i1 + 1, len(events)) if events[i]["event_type"] == "experiment_trial_started"), len(events))
    ev = [e for e in events[i0:i2] if isinstance(e.get("payload"), dict) and e["payload"].get("trial_id") == tid
          and float(e["timestamp_unity"]) <= end]
    busy, t0 = 0.0, None
    robot_dep_ts, deps = set(), []
    for e in ev:
        t, ts = e["event_type"], float(e["timestamp_unity"])
        if ts < start or ts > end:
            continue
        if t == "bt_pick_place_started" and t0 is None:
            t0 = ts
        elif t in ("task_completed", "task_failed") and t0 is not None:
            busy += ts - t0
            t0 = None
        elif t == "robotic_deposit_round_registration" and e["payload"].get("registered"):
            robot_dep_ts.add((e["payload"].get("box_id"), ts))
        elif t == "round_correct_deposit_registered":
            deps.append((e["payload"].get("box_id"), ts))
    if t0 is not None:
        busy += end - t0
    dur = end - start
    human = [ts for b, ts in deps if (b, ts) not in robot_dep_ts]
    last = max(deps, key=lambda x: x[1]) if deps else None
    robot_last = int(last is not None and last in robot_dep_ts)
    hl = (max(human) - start) if human else 0.0
    return dict(duration_s=dur, robot_busy_share=busy / dur, robot_idle_s=dur - busy,
                human_deposits=len(human), human_last_dep_s=hl,
                final_wait_s=(end - (start + hl)) if robot_last else 0.0, robot_last=robot_last)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--analysis", required=True)
    ap.add_argument("--raw-root", required=True)
    ap.add_argument("--out", default=".")
    a = ap.parse_args()
    F = os.path.join(a.analysis, "Final58_20261010_012536")
    T2 = pd.read_csv(os.path.join(F, "T2_participant_condition.csv"), encoding="utf-8-sig")
    T2 = T2[(T2.n_valid_trials == 2) & T2.condition.isin(["C10", "C11"])]
    both = T2.groupby("questionnaire_code").condition.nunique()
    T2 = T2[T2.questionnaire_code.isin(both[both == 2].index)]
    files = session_files(a.analysis, a.raw_root)
    rows = []
    for q, g in T2.groupby("questionnaire_code"):
        events = []
        for f in sorted(files[q]):
            events += [json.loads(l.lstrip("﻿")) for l in open(f, encoding="utf-8", errors="replace") if l.strip()]
        for _, r in g.iterrows():
            for tid in r.used_trial_ids.split(";"):
                m = round_metrics(events, tid.split("_dup")[0])
                rows.append(dict(questionnaire_code=q, condition=r.condition, trial_id=tid, **m))
    R = pd.DataFrame(rows)
    R.to_csv(os.path.join(a.out, "coordination_rounds.csv"), index=False, encoding="utf-8")
    P = R.groupby(["questionnaire_code", "condition"]).mean(numeric_only=True).unstack()
    L = [f"Participants with two valid rounds in C10 and C11: {P.shape[0]}; rounds: {len(R)}"]
    chk = T2.set_index(["questionnaire_code", "condition"]).trial_duration_s
    mine = R.groupby(["questionnaire_code", "condition"]).duration_s.mean()
    L.append(f"Check against consolidated round duration: max abs difference = {float((mine - chk).abs().max()):.4f} s")
    T1 = pd.read_csv(os.path.join(F, "T1_trials.csv"), encoding="utf-8-sig").set_index(["questionnaire_code", "trial_id"])
    hz = R.set_index(["questionnaire_code", "trial_id"]).human_deposits
    L.append(f"Check: participant deposits equal consolidated zone-route boxes in {int((hz == T1.loc[hz.index].zone_route_boxes).sum())} of {len(hz)} rounds")
    for m in ["robot_busy_share", "robot_idle_s", "human_deposits", "human_last_dep_s", "final_wait_s", "robot_last"]:
        c10, c11 = P[(m, "C10")], P[(m, "C11")]
        d = (c11 - c10).dropna()
        w = wilcoxon(c11.loc[d.index], c10.loc[d.index]) if (d != 0).any() else None
        L.append(f"{m}: C10 median {c10.median():.3f} | C11 median {c11.median():.3f} | median diff {d.median():+.3f}"
                 + (f" | Wilcoxon W = {w.statistic:.1f}, p = {w.pvalue:.3g}, N = {len(d)}" if w else ""))
    open(os.path.join(a.out, "coordination_results.txt"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
