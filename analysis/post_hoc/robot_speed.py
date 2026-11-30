"""Robot and participant speeds in the platform (Section 3.2).

Reports the configured speeds of the robot and of the participant's continuous
locomotion in the frozen Unity project, and the robot's observed linear speed
while following a path (samples.csv, locomotion_mode == TrackPath) in the 58
sessions. It also checks that simulation time advanced at the pace of the wall
clock on the headsets (ratio of Unity time to wall-clock time between
consecutive samples), so that the reported durations and speeds are real time.

Exploratory (post hoc) analysis, not planned before data collection.
Usage: python robot_speed.py --analysis <analysis folder> --raw-root <dumps folder> --project <Unity project> --out <folder>
"""
import argparse, csv, datetime, os, re, sys
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from voice_activity import session_files


def main():
    ap = argparse.ArgumentParser()
    for k in ("--analysis", "--raw-root", "--project"):
        ap.add_argument(k, required=True)
    ap.add_argument("--out", default=".")
    a = ap.parse_args()
    L = []
    scene = open(os.path.join(a.project, "Assets", "Scenes", "final_scene.unity"), encoding="utf-8", errors="replace").read()
    for key in ("_maxLinearSpeed", "_maxAngularSpeed"):
        m = re.search(rf"{key}: ([0-9.]+)", scene)
        L.append(f"Scene final_scene.unity, AutonomousRobotAdapter.{key}: {m.group(1) if m else 'not found'}")
    m = re.search(r"propertyPath: m_MoveSpeed\s+value: ([0-9.]+)", scene)
    L.append(f"Scene final_scene.unity, continuous move provider m_MoveSpeed (participant joystick locomotion): {m.group(1) if m else 'not found'} m/s")
    v, ratios = [], []
    files = session_files(a.analysis, a.raw_root)
    for q, fl in files.items():
        for f in fl:
            sf = f.replace("__events.jsonl", "__samples.csv")
            if not os.path.exists(sf):
                continue
            prev = None
            for r in csv.DictReader(open(sf, encoding="utf-8-sig")):
                try:
                    tu = float(r["timestamp_unity"])
                    tw = datetime.datetime.fromisoformat(r["timestamp_wall"][:26]).timestamp()
                    if prev is not None and tw > prev[1] and tu > prev[0]:
                        ratios.append((tu - prev[0]) / (tw - prev[1]))  # unity-time increments of 0 (pauses) are skipped
                    prev = (tu, tw)
                except (KeyError, ValueError):
                    pass
                if r.get("locomotion_mode") == "TrackPath" and r.get("observed_v"):
                    try:
                        v.append(abs(float(r["observed_v"])))
                    except ValueError:
                        pass
    v = np.array(v)
    v = v[v < 2.0]  # drop physics glitches (single samples above 2 m/s)
    L.append(f"Observed robot linear speed while following a path (58 sessions, {len(v)} samples at ~4 Hz): "
             f"median {np.median(v):.2f} m/s, 90th percentile {np.percentile(v, 90):.2f} m/s, 99th percentile {np.percentile(v, 99):.2f} m/s")
    ratios = np.array(ratios)
    L.append(f"Unity time / wall-clock time between consecutive samples ({len(ratios)} intervals, pauses with Time.timeScale = 0 excluded): "
             f"median {np.median(ratios):.3f}, 1st percentile {np.percentile(ratios, 1):.3f}, share of intervals below 0.9: {np.mean(ratios < 0.9):.4f}")
    open(os.path.join(a.out, "robot_speed_results.txt"), "w", encoding="utf-8").write("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
