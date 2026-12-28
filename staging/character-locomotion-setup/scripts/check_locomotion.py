#!/usr/bin/env python3
"""Check a locomotion clip (or a rig spec) exported as JSON for the faults that make walk cycles look wrong.

    python check_locomotion.py CLIP.json [--json] [--limits LIMITS.json] [threshold overrides]

Checks:
  joint_limits        joint angles outside anatomical ranges (wrist deviation, elbow flexion, ...)
  foot_sliding        a planted foot drifting horizontally while it is in stance
  joint_snapping      a joint whose angular speed jumps far above its own usual speed
  loop_continuity     a looping clip whose last frame does not flow back into its first frame
  duplicate_end_frame a looping clip whose last frame repeats its first frame (a hitch every loop)

Exit codes: 0 pass, 1 one or more checks failed, 2 bad input or usage.
Standard library only. No network, no model.
"""
import argparse
import json
import math
import statistics
import sys

# Anatomical ranges in degrees, as [min, max]. Starting points for an adult human rig;
# override any of them with --limits. Signs follow the export, so ranges are symmetric
# where the sign convention differs between tools.
DEFAULT_LIMITS = {
    "wrist_deviation": [-20.0, 30.0],
    "wrist_flexion": [-70.0, 80.0],
    "wrist_rotation": [-90.0, 90.0],
    "elbow_flexion": [0.0, 150.0],
    "shoulder_flexion": [-60.0, 180.0],
    "hip_flexion": [-30.0, 125.0],
    "hip_rotation": [-45.0, 45.0],
    "knee_flexion": [0.0, 150.0],
    "ankle_flexion": [-50.0, 20.0],
    "spine_rotation": [-45.0, 45.0],
    "neck_rotation": [-80.0, 80.0],
}
SIDES = ("left_", "right_", "l_", "r_")
AXES = {"x": 0, "y": 1, "z": 2}


class BadInput(Exception):
    pass


def base_joint(name):
    n = name.lower()
    for s in SIDES:
        if n.startswith(s):
            return n[len(s):]
    return n


def is_number(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def load_json(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except OSError as err:
        raise BadInput(f"cannot read {path}: {err.strerror}")
    except ValueError as err:
        raise BadInput(f"{path} is not valid JSON: {err}")


def angle_delta(a, b):
    """Shortest signed difference b - a in degrees."""
    d = (b - a + 180.0) % 360.0 - 180.0
    return d


def parse_frames(data):
    frames = data.get("frames")
    if not isinstance(frames, list) or len(frames) < 2:
        raise BadInput("'frames' must be a list of at least 2 frames")
    out = []
    for i, fr in enumerate(frames):
        if not isinstance(fr, dict):
            raise BadInput(f"frame {i} must be an object")
        joints = fr.get("joints", {})
        if not isinstance(joints, dict):
            raise BadInput(f"frame {i}: 'joints' must be an object")
        angles = {}
        for jname, vals in joints.items():
            if is_number(vals):
                angles[jname] = float(vals)
            elif isinstance(vals, dict):
                for ch, v in vals.items():
                    if not is_number(v):
                        raise BadInput(f"frame {i}: joint {jname}.{ch} is not a finite number")
                    angles[f"{jname}.{ch}"] = float(v)
            else:
                raise BadInput(f"frame {i}: joint {jname} must be a number or an object of channels")
        feet = fr.get("feet", {})
        if not isinstance(feet, dict):
            raise BadInput(f"frame {i}: 'feet' must be an object")
        parsed_feet = {}
        for fname, fv in feet.items():
            if not isinstance(fv, dict):
                raise BadInput(f"frame {i}: foot {fname} must be an object")
            pos = fv.get("position")
            if not (isinstance(pos, list) and len(pos) == 3 and all(is_number(p) for p in pos)):
                raise BadInput(f"frame {i}: foot {fname} needs 'position' as [x, y, z]")
            planted = fv.get("planted")
            if planted is not None and not isinstance(planted, bool):
                raise BadInput(f"frame {i}: foot {fname}.planted must be true or false")
            parsed_feet[fname] = {"position": [float(p) for p in pos], "planted": planted}
        num = fr.get("frame", i)
        out.append({"index": i, "frame": num, "angles": angles, "feet": parsed_feet})
    return out


def channel_kind(channel):
    """'left_wrist.deviation_deg' -> 'wrist_deviation'."""
    joint, _, ch = channel.partition(".")
    ch = ch.lower().replace("_deg", "").replace("deg", "").strip("_")
    j = base_joint(joint)
    if not ch:
        # A bare joint value is read as its flexion angle.
        return j if j in DEFAULT_LIMITS else f"{j}_flexion"
    return f"{j}_{ch}"


def check_limits(frames, limits):
    findings = []
    checked = 0
    for fr in frames:
        for ch, v in fr["angles"].items():
            kind = channel_kind(ch)
            rng = limits.get(kind)
            if rng is None:
                continue
            checked += 1
            lo, hi = rng
            if v < lo or v > hi:
                findings.append({
                    "frame": fr["frame"], "channel": ch, "value": round(v, 3),
                    "limit": [lo, hi],
                    "message": f"{ch} is {v:.1f} deg at frame {fr['frame']}, outside [{lo:g}, {hi:g}]",
                })
    return findings, checked


def check_rig_limits(spec, limits):
    declared = spec.get("joint_limits", spec.get("limits"))
    if not isinstance(declared, dict) or not declared:
        raise BadInput("a rig spec needs a non-empty 'joint_limits' object")
    findings = []
    for name, rng in declared.items():
        if not (isinstance(rng, list) and len(rng) == 2 and all(is_number(x) for x in rng)):
            raise BadInput(f"joint_limits.{name} must be [min, max] in degrees")
        kind = channel_kind(name if "." in name else name)
        ref = limits.get(kind) or limits.get(base_joint(name))
        if ref is None:
            continue
        lo, hi = rng
        if lo < ref[0] or hi > ref[1]:
            findings.append({
                "channel": name, "value": [lo, hi], "limit": ref,
                "message": f"rig allows {name} in [{lo:g}, {hi:g}], wider than the anatomical [{ref[0]:g}, {ref[1]:g}]",
            })
    return findings, len(declared)


def horiz(pos, up):
    return [pos[i] for i in range(3) if i != up]


def dist(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def check_foot_sliding(frames, up, ground, contact, slide_tol):
    findings = []
    names = sorted({f for fr in frames for f in fr["feet"]})
    stance_frames = 0
    for name in names:
        run = []  # consecutive stance samples: (frame, horizontal pos)

        def flush(run):
            if len(run) < 2:
                return
            anchor = run[0][1]
            worst = max(dist(p, anchor) for _, p in run)
            if worst > slide_tol:
                findings.append({
                    "foot": name, "frames": [run[0][0], run[-1][0]],
                    "drift": round(worst, 5), "tolerance": slide_tol,
                    "message": (f"{name} foot slides {worst:.4f} while planted "
                                f"from frame {run[0][0]} to {run[-1][0]} (tolerance {slide_tol:g})"),
                })

        for fr in frames:
            foot = fr["feet"].get(name)
            in_stance = False
            if foot is not None:
                if foot["planted"] is True:
                    in_stance = True
                elif foot["planted"] is None and foot["position"][up] <= ground + contact:
                    in_stance = True
            if in_stance:
                stance_frames += 1
                run.append((fr["frame"], horiz(foot["position"], up)))
            else:
                flush(run)
                run = []
        flush(run)
    return findings, stance_frames


def speeds(frames, fps):
    """Per channel, list of (frame_to, deg_per_second)."""
    out = {}
    for a, b in zip(frames, frames[1:]):
        for ch, v in a["angles"].items():
            if ch in b["angles"]:
                out.setdefault(ch, []).append((b["frame"], abs(angle_delta(v, b["angles"][ch])) * fps))
    return out


def check_snapping(frames, fps, snap_speed, snap_ratio):
    findings = []
    for ch, series in speeds(frames, fps).items():
        vals = [s for _, s in series]
        if len(vals) < 3:
            continue
        med = statistics.median(vals)
        for frame, s in series:
            if s > snap_speed and s > snap_ratio * max(med, 1e-9):
                findings.append({
                    "frame": frame, "channel": ch, "speed_deg_s": round(s, 1),
                    "median_deg_s": round(med, 1),
                    "message": (f"{ch} jumps at {s:.0f} deg/s into frame {frame}, "
                                f"against a median {med:.0f} deg/s for that channel"),
                })
    return findings


def pose_gap(a, b, up, include_feet):
    """Largest angle gap (deg) and, optionally, largest foot gap (units) between two frames."""
    ang = 0.0
    worst_ch = None
    for ch, v in a["angles"].items():
        if ch in b["angles"]:
            d = abs(angle_delta(v, b["angles"][ch]))
            if d > ang:
                ang, worst_ch = d, ch
    foot = 0.0
    if include_feet:
        for name, fv in a["feet"].items():
            if name in b["feet"]:
                foot = max(foot, dist(fv["position"], b["feet"][name]["position"]))
    return ang, foot, worst_ch


def check_loop(frames, loop, up, include_feet, dup_angle, dup_pos, loop_angle, loop_ratio, loop_pos):
    dup, cont = [], []
    if not loop:
        return dup, cont, "skipped (clip is not marked as a loop)"
    first, last = frames[0], frames[-1]
    ang, foot, _ = pose_gap(last, first, up, include_feet)
    if ang <= dup_angle and (not include_feet or foot <= dup_pos):
        dup.append({
            "frames": [last["frame"], first["frame"]],
            "angle_gap_deg": round(ang, 4), "foot_gap": round(foot, 5),
            "message": (f"last frame {last['frame']} repeats first frame {first['frame']} "
                        f"(gap {ang:.3f} deg); the loop holds that pose for two frames. "
                        "End the playback one frame earlier or strip the closing keyframe"),
        })
        return dup, cont, "duplicate end frame"
    steps = []
    for a, b in zip(frames, frames[1:]):
        sa, _, _ = pose_gap(a, b, up, False)
        steps.append(sa)
    typical = statistics.median(steps) if steps else 0.0
    allowed = max(loop_angle, loop_ratio * typical)
    problems = []
    if ang > allowed:
        problems.append(f"joint pose differs by {ang:.2f} deg (allowed {allowed:.2f})")
    if include_feet and foot > loop_pos:
        problems.append(f"a foot differs by {foot:.4f} (allowed {loop_pos:g})")
    if problems:
        cont.append({
            "frames": [last["frame"], first["frame"]],
            "angle_gap_deg": round(ang, 4), "foot_gap": round(foot, 5),
            "message": "loop seam from frame {} back to frame {} does not flow: {}".format(
                last["frame"], first["frame"], "; ".join(problems)),
        })
    return dup, cont, "checked"


def analyze(data, opts):
    if not isinstance(data, dict):
        raise BadInput("top level must be a JSON object")
    limits = dict(DEFAULT_LIMITS)
    limits.update(opts.limits or {})
    for k, v in limits.items():
        if not (isinstance(v, list) and len(v) == 2 and all(is_number(x) for x in v)):
            raise BadInput(f"limit {k} must be [min, max]")

    report = {"name": data.get("name"), "checks": {}, "failures": [], "notes": []}

    if "frames" not in data and ("joint_limits" in data or "limits" in data):
        findings, n = check_rig_limits(data, limits)
        report["kind"] = "rig_spec"
        report["checks"]["joint_limits"] = {"status": "fail" if findings else "pass",
                                            "checked": n, "findings": findings}
        for c in ("foot_sliding", "joint_snapping", "loop_continuity", "duplicate_end_frame"):
            report["checks"][c] = {"status": "skipped", "findings": [], "note": "rig spec has no frames"}
    else:
        report["kind"] = "clip"
        frames = parse_frames(data)
        fps = data.get("fps", 30)
        if not is_number(fps) or fps <= 0:
            raise BadInput("'fps' must be a positive number")
        up_name = str(data.get("up_axis", "y")).lower()
        if up_name not in AXES:
            raise BadInput("'up_axis' must be x, y or z")
        up = AXES[up_name]
        ground = data.get("ground_height", 0.0)
        if not is_number(ground):
            raise BadInput("'ground_height' must be a number")
        loop = data.get("loop", True)
        if opts.loop is not None:
            loop = opts.loop
        in_place = data.get("in_place", True)
        report["frames"] = len(frames)
        report["fps"] = fps

        f, n = check_limits(frames, limits)
        report["checks"]["joint_limits"] = {
            "status": "fail" if f else ("pass" if n else "skipped"), "checked": n, "findings": f}
        if not n:
            report["checks"]["joint_limits"]["note"] = "no joint channel matched a known limit"

        has_feet = any(fr["feet"] for fr in frames)
        f, stance = check_foot_sliding(frames, up, ground, opts.contact, opts.slide)
        report["checks"]["foot_sliding"] = {
            "status": ("fail" if f else "pass") if stance else "skipped",
            "stance_samples": stance, "findings": f}
        if not stance:
            report["checks"]["foot_sliding"]["note"] = (
                "no foot positions" if not has_feet else "no stance frames found")

        f = check_snapping(frames, fps, opts.snap_speed, opts.snap_ratio)
        report["checks"]["joint_snapping"] = {"status": "fail" if f else "pass", "findings": f}

        dup, cont, note = check_loop(frames, bool(loop), up, has_feet and bool(in_place),
                                     opts.dup_angle, opts.dup_pos, opts.loop_angle,
                                     opts.loop_ratio, opts.loop_pos)
        report["checks"]["duplicate_end_frame"] = {
            "status": ("fail" if dup else "pass") if loop else "skipped", "findings": dup}
        cstat = "skipped" if (not loop or dup) else ("fail" if cont else "pass")
        report["checks"]["loop_continuity"] = {"status": cstat, "findings": cont}
        if not loop:
            report["checks"]["loop_continuity"]["note"] = note
            report["checks"]["duplicate_end_frame"]["note"] = note
        elif dup:
            report["checks"]["loop_continuity"]["note"] = "see duplicate_end_frame"

    for cname, c in report["checks"].items():
        if c["status"] == "fail":
            report["failures"].append(cname)
    report["ok"] = not report["failures"]
    report["verdict"] = "PASS" if report["ok"] else "FAIL"
    return report


def render_text(report):
    lines = [f"{report['verdict']}  {report.get('name') or '(unnamed)'}  [{report['kind']}]"]
    for cname, c in report["checks"].items():
        lines.append(f"  {c['status'].upper():7} {cname}" + (f"  ({c['note']})" if c.get("note") else ""))
        for f in c["findings"]:
            lines.append(f"          - {f['message']}")
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("clip", help="JSON clip export or rig spec")
    ap.add_argument("--json", action="store_true", help="print the report as JSON")
    ap.add_argument("--limits", help="JSON file of limit overrides, {channel_kind: [min, max]}")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--loop", dest="loop", action="store_true", default=None, help="treat the clip as a loop")
    g.add_argument("--no-loop", dest="loop", action="store_false", help="skip the loop checks")
    ap.add_argument("--contact", type=float, default=0.02,
                    help="a foot within this height of the ground counts as planted when 'planted' is absent (default 0.02)")
    ap.add_argument("--slide", type=float, default=0.01,
                    help="allowed horizontal drift of a planted foot, in clip units (default 0.01)")
    ap.add_argument("--snap-speed", type=float, default=1500.0,
                    help="angular speed in deg/s a joint must exceed to count as a snap (default 1500)")
    ap.add_argument("--snap-ratio", type=float, default=4.0,
                    help="and it must exceed this multiple of the channel's median speed (default 4)")
    ap.add_argument("--dup-angle", type=float, default=0.5,
                    help="last and first frame within this many degrees count as the same pose (default 0.5)")
    ap.add_argument("--dup-pos", type=float, default=0.002,
                    help="and feet within this distance (default 0.002)")
    ap.add_argument("--loop-angle", type=float, default=5.0,
                    help="minimum allowed pose gap across the loop seam, degrees (default 5)")
    ap.add_argument("--loop-ratio", type=float, default=3.0,
                    help="allowed seam gap as a multiple of the typical frame-to-frame change (default 3)")
    ap.add_argument("--loop-pos", type=float, default=0.05,
                    help="allowed foot position gap across the seam of an in-place loop (default 0.05)")
    args = ap.parse_args(argv)
    try:
        limits_path = args.limits
        args.limits = None
        if limits_path:
            lim = load_json(limits_path)
            if not isinstance(lim, dict):
                raise BadInput("--limits file must be a JSON object")
            args.limits = lim
        report = analyze(load_json(args.clip), args)
    except BadInput as err:
        if args.json:
            print(json.dumps({"ok": False, "verdict": "ERROR", "error": str(err)}, indent=2))
        else:
            print(f"ERROR  {err}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2) if args.json else render_text(report))
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
