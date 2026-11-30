"""Post hoc analysis: voice use, work split and time cost (Section 5.6).

Relates each participant's voice activity in C11 (all inputs, accepted and
rejected commands, executed box commands, box reallocations, accepted
stop/resume commands) to the change from C10 to C11 in the robot's share of
deposited boxes and in execution time.

Exploratory (post hoc) analysis, not planned before data collection.

Inputs
  --analysis  the project's analysis folder (needs Final58_20261010_012536 and
              FinalInferentialAnalysis_20260908_151533)
  --raw-root  folder containing the raw headset dumps P47E_RAW_<headset>_<date>
  --held      held_box_requests.csv (from held_box_requests.py), to separate
              commands for the box the robot was already carrying
Outputs (in --out)
  voice_routes_C11.csv        one row per processed voice input in valid C11 rounds (private)
  voice_activity_participants.csv       one row per participant (private)
  voice_activity_results.txt                 aggregated results
"""
import argparse, collections, csv, glob, json, os
import numpy as np, pandas as pd
from scipy.stats import spearmanr, wilcoxon

ACCEPTED = {"submitted_pick_and_place", "active_task_cancelled_by_voice_stop", "safe_stop_with_held_object",
            "pre_pick_task_restored", "holding_place_task_continued", "already_stopped_idempotent_noop",
            "no_active_task_to_cancel", "stop_latch_released_without_stopped_task"}


def session_files(analysis, raw_root):
    g1 = csv.DictReader(open(os.path.join(analysis, "FinalInferentialAnalysis_20260908_151533", "disponibilidad_participantes.csv"), encoding="utf-8-sig"))
    g2 = csv.DictReader(open(os.path.join(analysis, "Final58_20261010_012536", "selected_G2_sessions.csv"), encoding="utf-8-sig"))
    sess = {r["session_id"]: (r["questionnaire_code"], None) for r in g1}
    for r in g2:
        sess[r["session_id"]] = (r["questionnaire_code"], r["data_root"].split("\\")[-1])
    found = collections.defaultdict(list)
    for f in glob.glob(os.path.join(raw_root, "P47E_RAW_*", "ExperimentData", "U*", "S*", "*events.jsonl")):
        parts = f.replace("\\", "/").split("/")
        sid, dump = parts[-2], parts[-5]
        if sid in sess:
            found[sid].append((dump, f))
    chosen = {}
    for sid, lst in found.items():
        q, root = sess[sid]
        if root:  # second collection group: dump recorded in the consolidation
            chosen[q] = [f for d, f in lst if d == root]
        else:  # first collection group: September dumps, as in the consolidation
            dumps = sorted({d for d, _ in lst if d.split("_")[-2].startswith("202609")}) or sorted({d for d, _ in lst})
            chosen[q] = [f for d, f in lst if d == dumps[0]]
    return chosen


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--analysis", required=True)
    ap.add_argument("--raw-root", required=True)
    ap.add_argument("--held", required=True)
    ap.add_argument("--out", default=".")
    a = ap.parse_args()
    F = os.path.join(a.analysis, "Final58_20261010_012536")
    t1 = pd.read_csv(os.path.join(F, "T1_trials.csv"), encoding="utf-8-sig")
    files = session_files(a.analysis, a.raw_root)

    rows = []
    for _, r in t1[t1.condition == "C11"].iterrows():
        tid = r.trial_id.split("_dup")[0]
        for f in files[r.questionnaire_code]:
            for line in open(f, encoding="utf-8", errors="replace"):
                if '"voice_route_result"' not in line:
                    continue
                e = json.loads(line.lstrip("﻿"))
                p = e["payload"]
                if p.get("trial_id") != tid:
                    continue
                rows.append(dict(questionnaire_code=r.questionnaire_code, trial_id=r.trial_id,
                                 timestamp_unity=e["timestamp_unity"], intent_kind=p.get("intent_kind"),
                                 submitted=p.get("submitted"), reason=p.get("reason"),
                                 target_id=p.get("target_id") or "", normalized_text=p.get("normalized_text", "")))
    v = pd.DataFrame(rows)

    held = pd.read_csv(a.held)
    # A command counts as "for the box already carried" only if it coincides (same Unity timestamp,
    # tolerance 0.5 s) with one of the held-box events of held_box_requests.py, not merely if it names the same box.
    hk = {}
    for q, t, b, ts in zip(held.questionnaire_code, held.trial_id, held.box_id, held.timestamp_unity):
        hk.setdefault((q, t, b), []).append(ts)
    v["accepted"] = v.reason.isin(ACCEPTED)
    v["box_exec"] = v.reason.eq("submitted_pick_and_place")
    v["box_exec_held"] = v.box_exec & pd.Series([any(abs(ts - x) <= 0.5 for x in hk.get((q, t, b), []))
                                                  for q, t, b, ts in zip(v.questionnaire_code, v.trial_id, v.target_id, v.timestamp_unity)], index=v.index)
    v["box_realloc"] = v.box_exec & ~v.box_exec_held
    v["stop_resume_acc"] = v.accepted & ~v.box_exec

    T2 = pd.read_csv(os.path.join(F, "T2_participant_condition.csv"), encoding="utf-8-sig")
    T2 = T2[T2.n_valid_trials == 2]
    tm = T2.pivot(index="questionnaire_code", columns="condition", values="trial_duration_s")
    sh = T2.pivot(index="questionnaire_code", columns="condition", values="robot_route_share")
    P = pd.DataFrame({"d_share": sh.C11 - sh.C10, "d_time": tm.C11 - tm.C10}).dropna(how="all")
    used = T2[T2.condition == "C11"].set_index("questionnaire_code").used_trial_ids.str.split(";")
    valid = {(q, t) for q, ts in used.items() for t in ts}
    vv = v[[(q, t) in valid for q, t in zip(v.questionnaire_code, v.trial_id)]]
    vv.to_csv(os.path.join(a.out, "voice_routes_C11.csv"), index=False, encoding="utf-8")
    agg = vv.groupby("questionnaire_code").agg(inputs=("reason", "size"), accepted=("accepted", "sum"),
                                                box_exec=("box_exec", "sum"), box_realloc=("box_realloc", "sum"),
                                                stop_resume_acc=("stop_resume_acc", "sum"))
    agg["rejected"] = agg.inputs - agg.accepted
    D = P.join(agg).fillna({c: 0 for c in agg.columns})
    D = D[D.index.isin(used.index)]
    D.to_csv(os.path.join(a.out, "voice_activity_participants.csv"), encoding="utf-8")

    n50 = tm.dropna().index
    L = []
    L.append(f"All C11 voice inputs: {len(v)}; accepted: {int(v.accepted.sum())}; executed box commands: {int(v.box_exec.sum())} "
             f"(for the box already carried: {int(v.box_exec_held.sum())}; reallocations: {int(v.box_realloc.sum())}); "
             f"accepted stop/resume: {int(v.stop_resume_acc.sum())}")
    L.append("Reasons: " + json.dumps(v.reason.value_counts().to_dict()))
    L.append(f"Participants with two valid C10 and C11 rounds: {len(D)}; with no voice input in valid C11 rounds: {int((D.inputs == 0).sum())}")
    xs = ["inputs", "accepted", "rejected", "box_exec", "box_realloc", "stop_resume_acc"]
    for y, sub, lab in (("d_share", D, "N with work split"), ("d_time", D.loc[D.index.intersection(n50)], "N = 50 set of the article")):
        for x in xs:
            s = sub[[x, y]].dropna()
            r = spearmanr(s[x], s[y])
            L.append(f"{y} ~ {x} ({lab}): rho = {r.statistic:.2f}, p = {r.pvalue:.3f}, N = {len(s)}")
    for name, m in (("no voice input", D.inputs == 0), ("inputs but no executed box command", (D.inputs > 0) & (D.box_exec == 0)),
                    ("at least one executed box command", D.box_exec >= 1), ("at least one reallocation", D.box_realloc >= 1),
                    ("no reallocation", D.box_realloc == 0)):
        s = D[m]
        line = (f"{name}: n = {len(s)}; d_share median = {s.d_share.median():+.2f} (n = {s.d_share.notna().sum()}); "
                f"d_time median = {s.d_time.median():+.1f} s (n = {s.d_time.notna().sum()})")
        for y in ("d_share", "d_time"):
            z = s[y].dropna()
            if len(z) > 5 and (z != 0).any():
                w = wilcoxon(z)
                line += f"; Wilcoxon {y} vs 0: W = {w.statistic:.1f}, p = {w.pvalue:.3f}"
        L.append(line)
    open(os.path.join(a.out, "voice_activity_results.txt"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
