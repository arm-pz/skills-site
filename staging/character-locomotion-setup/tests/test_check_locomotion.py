"""Tests for scripts/check_locomotion.py. Standard library only.

    python -m unittest discover -s tests -v
"""
import copy
import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "check_locomotion.py"
N = 12
FPS = 30


def walk_clip(n=N):
    """A synthetic in-place walk: smooth joints, planted feet that stay put, last frame one step before the first."""
    frames = []
    for i in range(n):
        p = 2 * math.pi * i / n
        joints = {
            "left_hip": {"flexion_deg": round(20 * math.sin(p), 4)},
            "right_hip": {"flexion_deg": round(-20 * math.sin(p), 4)},
            "left_knee": {"flexion_deg": round(30 + 25 * math.sin(p - 1.0), 4)},
            "right_knee": {"flexion_deg": round(30 - 25 * math.sin(p - 1.0), 4)},
            "left_elbow": {"flexion_deg": round(25 + 10 * math.sin(p), 4)},
            "right_elbow": {"flexion_deg": round(25 - 10 * math.sin(p), 4)},
            "left_wrist": {"deviation_deg": round(5 * math.sin(p), 4), "flexion_deg": round(8 * math.cos(p), 4)},
            "right_wrist": {"deviation_deg": round(-5 * math.sin(p), 4)},
            "spine": {"rotation_deg": round(6 * math.sin(p), 4)},
        }
        # In place: each foot is planted and still for half the cycle, then swings back and lands on its plant spot.
        feet = {}
        half = n // 2
        for name, phase, z in (("left", i, 0.1), ("right", (i + half) % n, -0.1)):
            if phase < half:
                feet[name] = {"position": [0.15, 0.0, z], "planted": True}
            else:
                j = phase - half  # 0 .. half-1 across the swing
                back = 0.30 * math.sin(math.pi * j / (half - 1))  # leaves the plant spot and returns toward it
                feet[name] = {"position": [round(0.15 - back, 4),
                                           round(0.10 * math.sin(math.pi * (j + 0.5) / half), 4), z],
                              "planted": False}
        frames.append({"frame": i, "joints": joints, "feet": feet})
    return {"name": "walk", "fps": FPS, "loop": True, "in_place": True, "up_axis": "y",
            "ground_height": 0.0, "frames": frames}


def run(clip, *args):
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "clip.json"
        path.write_text(json.dumps(clip), encoding="utf-8")
        p = subprocess.run([sys.executable, str(SCRIPT), str(path), "--json", *args],
                           capture_output=True, text=True)
    try:
        report = json.loads(p.stdout)
    except ValueError:
        report = {"stdout": p.stdout, "stderr": p.stderr}
    return p.returncode, report, p


def status(report, check):
    return report["checks"][check]["status"]


class CleanClip(unittest.TestCase):
    def test_clean_walk_passes_every_check(self):
        code, rep, _ = run(walk_clip())
        self.assertEqual(code, 0, rep)
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["verdict"], "PASS")
        for c in ("joint_limits", "foot_sliding", "joint_snapping", "loop_continuity", "duplicate_end_frame"):
            self.assertEqual(status(rep, c), "pass", c)

    def test_text_report(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "clip.json"
            path.write_text(json.dumps(walk_clip()), encoding="utf-8")
            p = subprocess.run([sys.executable, str(SCRIPT), str(path)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0)
        self.assertTrue(p.stdout.startswith("PASS"))
        self.assertIn("foot_sliding", p.stdout)

    def test_inferred_stance_without_planted_flag(self):
        clip = walk_clip()
        for fr in clip["frames"]:
            for f in fr["feet"].values():
                del f["planted"]
        code, rep, _ = run(clip)
        self.assertEqual(code, 0, rep)
        self.assertEqual(status(rep, "foot_sliding"), "pass")


class JointLimits(unittest.TestCase):
    def test_wrist_deviation_violation(self):
        clip = walk_clip()
        clip["frames"][4]["joints"]["left_wrist"]["deviation_deg"] = 55.0
        code, rep, _ = run(clip)
        self.assertEqual(code, 1)
        self.assertEqual(status(rep, "joint_limits"), "fail")
        f = rep["checks"]["joint_limits"]["findings"]
        self.assertTrue(any(x["channel"] == "left_wrist.deviation_deg" and x["frame"] == 4 for x in f))

    def test_elbow_hyperextension_and_overflexion(self):
        clip = walk_clip()
        clip["frames"][2]["joints"]["left_elbow"]["flexion_deg"] = -15.0
        clip["frames"][7]["joints"]["right_elbow"]["flexion_deg"] = 170.0
        code, rep, _ = run(clip)
        self.assertEqual(code, 1)
        frames = {x["frame"] for x in rep["checks"]["joint_limits"]["findings"]}
        self.assertEqual(frames, {2, 7})

    def test_plain_number_joint_and_limit_override(self):
        clip = walk_clip()
        for fr in clip["frames"]:
            fr["joints"]["left_knee"] = fr["joints"]["left_knee"]["flexion_deg"]
        code, rep, _ = run(clip)
        self.assertEqual(code, 0, rep)  # smooth knees stay inside the default range
        with tempfile.TemporaryDirectory() as d:
            lim = Path(d) / "limits.json"
            lim.write_text(json.dumps({"knee_flexion": [0, 40]}), encoding="utf-8")
            code, rep, _ = run(clip, "--limits", str(lim))
        self.assertEqual(code, 1)
        self.assertEqual(status(rep, "joint_limits"), "fail")
        self.assertTrue(all(x["channel"].split(".")[0] in ("left_knee", "right_knee")
                            for x in rep["checks"]["joint_limits"]["findings"]))

    def test_rig_spec_limits(self):
        good = {"name": "rig", "joint_limits": {"left_elbow.flexion_deg": [0, 145], "wrist_deviation": [-15, 25]}}
        code, rep, _ = run(good)
        self.assertEqual(code, 0, rep)
        self.assertEqual(rep["kind"], "rig_spec")
        bad = {"name": "rig", "joint_limits": {"right_wrist.deviation_deg": [-40, 60]}}
        code, rep, _ = run(bad)
        self.assertEqual(code, 1)
        self.assertEqual(status(rep, "joint_limits"), "fail")
        self.assertEqual(status(rep, "foot_sliding"), "skipped")


class FootSliding(unittest.TestCase):
    def test_planted_foot_drifts(self):
        clip = walk_clip()
        for i in range(N // 2):
            clip["frames"][i]["feet"]["left"]["position"][0] = round(-0.03 * i, 4)
        code, rep, _ = run(clip)
        self.assertEqual(code, 1)
        self.assertEqual(status(rep, "foot_sliding"), "fail")
        self.assertEqual(rep["checks"]["foot_sliding"]["findings"][0]["foot"], "left")

    def test_small_drift_within_tolerance_passes(self):
        clip = walk_clip()
        clip["frames"][2]["feet"]["left"]["position"][2] = 0.105
        code, rep, _ = run(clip)
        self.assertEqual(code, 0, rep)

    def test_swing_foot_motion_is_not_sliding(self):
        clip = walk_clip()
        code, rep, _ = run(clip)
        self.assertEqual(status(rep, "foot_sliding"), "pass")

    def test_z_up_axis(self):
        clip = walk_clip()
        clip["up_axis"] = "z"
        for fr in clip["frames"]:
            for f in fr["feet"].values():
                x, y, z = f["position"]
                f["position"] = [x, z, y]
        for i in range(N // 2, N):
            clip["frames"][i]["feet"]["right"]["position"][1] = round(0.02 * i, 4)
        code, rep, _ = run(clip)
        self.assertEqual(code, 1)
        self.assertEqual(rep["checks"]["foot_sliding"]["findings"][0]["foot"], "right")


class JointSnapping(unittest.TestCase):
    def test_single_frame_spike(self):
        clip = walk_clip()
        clip["frames"][5]["joints"]["left_elbow"]["flexion_deg"] = 120.0
        code, rep, _ = run(clip)
        self.assertEqual(code, 1)
        self.assertEqual(status(rep, "joint_snapping"), "fail")
        chans = {x["channel"] for x in rep["checks"]["joint_snapping"]["findings"]}
        self.assertIn("left_elbow.flexion_deg", chans)

    def test_smooth_motion_has_no_snap(self):
        code, rep, _ = run(walk_clip())
        self.assertEqual(status(rep, "joint_snapping"), "pass")

    def test_fast_but_even_motion_is_not_a_snap(self):
        # A sprint moves joints fast; speed alone should not flag it when every frame is fast.
        clip = walk_clip(24)
        for i, fr in enumerate(clip["frames"]):
            fr["joints"]["left_knee"]["flexion_deg"] = round(70 + 60 * math.sin(2 * math.pi * i / 24 * 3), 4)
        code, rep, _ = run(clip)
        self.assertEqual(status(rep, "joint_snapping"), "pass", rep)


class LoopChecks(unittest.TestCase):
    def test_duplicate_end_frame_hitch(self):
        clip = walk_clip()
        dup = copy.deepcopy(clip["frames"][0])
        dup["frame"] = N
        clip["frames"].append(dup)
        code, rep, _ = run(clip)
        self.assertEqual(code, 1)
        self.assertEqual(status(rep, "duplicate_end_frame"), "fail")
        self.assertIn("duplicate_end_frame", rep["failures"])
        self.assertEqual(status(rep, "loop_continuity"), "skipped")

    def test_duplicate_end_frame_ignored_when_not_a_loop(self):
        clip = walk_clip()
        dup = copy.deepcopy(clip["frames"][0])
        dup["frame"] = N
        clip["frames"].append(dup)
        clip["loop"] = False
        code, rep, _ = run(clip)
        self.assertEqual(code, 0, rep)
        self.assertEqual(status(rep, "duplicate_end_frame"), "skipped")
        code, rep, _ = run(clip, "--loop")
        self.assertEqual(code, 1)

    def test_broken_loop_continuity_joint_jump(self):
        clip = walk_clip()
        clip["frames"][-1]["joints"]["left_hip"]["flexion_deg"] = 45.0
        clip["frames"][-1]["joints"]["spine"]["rotation_deg"] = -30.0
        code, rep, _ = run(clip)
        self.assertEqual(code, 1)
        self.assertEqual(status(rep, "loop_continuity"), "fail")
        self.assertEqual(status(rep, "duplicate_end_frame"), "pass")

    def test_broken_loop_continuity_foot_jump(self):
        clip = walk_clip()
        clip["frames"][-1]["feet"]["left"]["position"][0] = 0.3
        code, rep, _ = run(clip)
        self.assertEqual(code, 1)
        self.assertEqual(status(rep, "loop_continuity"), "fail")

    def test_travelling_clip_skips_foot_seam(self):
        clip = walk_clip()
        clip["in_place"] = False
        for i, fr in enumerate(clip["frames"]):
            for f in fr["feet"].values():
                f["position"][0] += 0.1 * i
        # Feet travel forward, so their world positions cannot match across the seam.
        code, rep, _ = run(clip)
        self.assertNotEqual(status(rep, "loop_continuity"), "fail", rep)


class BadInput(unittest.TestCase):
    def test_invalid_json(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "bad.json"
            path.write_text("{not json", encoding="utf-8")
            p = subprocess.run([sys.executable, str(SCRIPT), str(path)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)
        self.assertIn("ERROR", p.stderr)

    def test_missing_frames(self):
        code, rep, _ = run({"name": "x", "fps": 30})
        self.assertEqual(code, 2)
        self.assertEqual(rep["verdict"], "ERROR")

    def test_bad_foot_position(self):
        clip = walk_clip()
        clip["frames"][1]["feet"]["left"]["position"] = [0, 0]
        code, rep, _ = run(clip)
        self.assertEqual(code, 2)

    def test_missing_file(self):
        p = subprocess.run([sys.executable, str(SCRIPT), "/nonexistent/clip.json"], capture_output=True, text=True)
        self.assertEqual(p.returncode, 2)


if __name__ == "__main__":
    unittest.main()
