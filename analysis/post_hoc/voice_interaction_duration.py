"""Post hoc analysis: duration of each voice interaction (Section 5.6).

Quantifies the time cost of each voice interaction in the valid C11 rounds:
  speech_s     duration of the participant's utterance (ASR audio_duration_ms)
  asr_s        on-device recognition latency (total_latency_ms)
  feedback_s   duration of the robot's spoken reply (audio clip length plus the
               350 ms pre-speech silence configured in the TTS sink)
  start_delay_s  for executed box commands, time from the routed command to the
               robot starting the requested task
and relates the interaction time per round to the C11 - C10 time cost.

Exploratory (post hoc) analysis, not planned before data collection.
Usage: python voice_interaction_duration.py --analysis <analysis folder> --raw-root <dumps folder>
       --project <Unity project folder> --out <folder>
"""
import argparse, glob, json, os, sys, wave
import numpy as np, pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from voice_activity import session_files

PRE_SPEECH_S = 0.35
KEEP = ('"voice_route_result"', '"p45e05_sherpa_transcription_completed"', '"tts_audio_clip_started"',
        '"robot_controller_task_start_requested"', '"experiment_trial_started"', '"experiment_trial_completed"')


def clip_durations(project):
    d = {}
    for f in glob.glob(os.path.join(project, "Assets", "Resources", "RobotVoice", "es-ES", "*.wav")):
        w = wave.open(f)
        d["RobotVoice/es-ES/" + os.path.splitext(os.path.basename(f))[0]] = w.getnframes() / w.getframerate()
    return d


def main():
    ap = argparse.ArgumentParser()
    for k in ("--analysis", "--raw-root", "--project"):
        ap.add_argument(k, required=True)
    ap.add_argument("--out", default=".")
    a = ap.parse_args()
    F = os.path.join(a.analysis, "Final58_20261010_012536")
    clips = clip_durations(a.project)
    T2 = pd.read_csv(os.path.join(F, "T2_participant_condition.csv"), encoding="utf-8-sig")
    T2 = T2[T2.n_valid_trials == 2]
    files = session_files(a.analysis, a.raw_root)
    rows = []
    for _, r in T2[T2.condition == "C11"].iterrows():
        ev = []
        for f in sorted(files[r.questionnaire_code]):
            for line in open(f, encoding="utf-8", errors="replace"):
                if any(k in line for k in KEEP):
                    ev.append(json.loads(line.lstrip("﻿")))
        for tid in r.used_trial_ids.split(";"):
            base = tid.split("_dup")[0]
            idx = [i for i, e in enumerate(ev) if isinstance(e.get("payload"), dict) and e["payload"].get("trial_id") == base]
            # last completed attempt of this trial id
            starts = [i for i in idx if ev[i]["event_type"] == "experiment_trial_started"]
            ends = [i for i in idx if ev[i]["event_type"] == "experiment_trial_completed"]
            s0 = max(s for s in starts if any(e > s for e in ends))
            e0 = min(e for e in ends if e > s0)
            # attempt window: from its start to the next experiment_trial_started of any trial
            s1 = next((i for i in range(e0 + 1, len(ev)) if ev[i]["event_type"] == "experiment_trial_started"), len(ev))
            seg = [i for i in idx if s0 <= i < s1]
            all_seg = list(range(s0, s1))
            routes = [i for i in seg if ev[i]["event_type"] == "voice_route_result"]
            for k, i in enumerate(routes):
                p = ev[i]["payload"]
                asr = next((ev[j]["payload"] for j in range(i, s0, -1) if ev[j]["event_type"] == "p45e05_sherpa_transcription_completed"), {})
                nxt = routes[k + 1] if k + 1 < len(routes) else e0
                fb = next((ev[j]["payload"] for j in range(i, nxt + 1) if ev[j]["event_type"] == "tts_audio_clip_started"), None)
                fb_s = clips.get(fb.get("clip_resource_path"), np.nan) + PRE_SPEECH_S if fb else 0.0
                delay = np.nan
                if p.get("reason") == "submitted_pick_and_place":
                    t0 = float(ev[i]["timestamp_unity"])
                    # the task start is logged in the same frame, before the route result; deferred
                    # orders start later, after the current place completes
                    prev = routes[k - 1] if k > 0 else s0
                    st = next((ev[j] for j in all_seg if j > prev and ev[j]["event_type"] == "robot_controller_task_start_requested"
                               and float(ev[j]["timestamp_unity"]) >= t0 - 1e-3
                               and ev[j]["payload"].get("requested_target_id") == p.get("target_id")), None)
                    if st is not None:
                        delay = float(st["timestamp_unity"]) - t0
                rows.append(dict(questionnaire_code=r.questionnaire_code, trial_id=tid, reason=p.get("reason"),
                                 speech_s=asr.get("audio_duration_ms", np.nan) / 1000 if asr else np.nan,
                                 asr_s=asr.get("total_latency_ms", np.nan) / 1000 if asr else np.nan,
                                 feedback_s=fb_s, start_delay_s=delay))
    V = pd.DataFrame(rows)
    V["interaction_s"] = V[["speech_s", "asr_s", "feedback_s"]].sum(axis=1, min_count=1)
    V.to_csv(os.path.join(a.out, "voice_interactions.csv"), index=False, encoding="utf-8")
    L = [f"Voice inputs in valid C11 rounds: {len(V)}; with ASR timing: {int(V.speech_s.notna().sum())}; with spoken feedback: {int((V.feedback_s > 0).sum())}"]
    for c in ("speech_s", "asr_s", "feedback_s", "interaction_s"):
        s = V[c].dropna()
        L.append(f"{c}: median {s.median():.2f} s (IQR {s.quantile(.25):.2f}-{s.quantile(.75):.2f}), mean {s.mean():.2f} s")
    acc = V.reason.eq("submitted_pick_and_place")
    s = V.loc[acc, "start_delay_s"]
    L.append(f"Executed box commands: {int(acc.sum())}; robot task started for {int(s.notna().sum())}; "
             f"delay from command to task start: median {s.median():.2f} s (IQR {s.quantile(.25):.2f}-{s.quantile(.75):.2f}), max {s.max():.1f} s")
    per_round = V.groupby(["questionnaire_code", "trial_id"]).interaction_s.sum()
    pr = per_round.groupby("questionnaire_code").mean()
    tm = T2.pivot(index="questionnaire_code", columns="condition", values="trial_duration_s")
    dt = (tm.C11 - tm.C10).dropna()
    users = pr.reindex(dt.index).fillna(0)
    L.append(f"Interaction time per C11 round (participants with two valid C10 and C11 rounds, N = {len(dt)}): "
             f"median {users.median():.1f} s, mean {users.mean():.1f} s, max {users.max():.1f} s")
    L.append(f"Median C11 - C10 time cost in the same set: {dt.median():+.1f} s")
    rho = spearmanr(users, dt)
    L.append(f"Spearman, interaction time per round vs C11 - C10 time cost: rho = {rho.statistic:.2f}, p = {rho.pvalue:.3f}, N = {len(dt)}")
    open(os.path.join(a.out, "voice_interaction_duration_results.txt"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
