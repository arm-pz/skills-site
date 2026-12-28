# Changelog

## 0.1.0 (2026-12-28)

First version.

- `SKILL.md`: gait study, numeric gait parameters, joint limits, IK stance and FK swing, counter-rotation and head stabilization, arm timing offsets, export checks, and the loop-hitch and front-view traps.
- `references/biomechanics-defaults.md`: starting gait numbers, joint-limit ranges and the clip JSON format.
- `scripts/check_locomotion.py`: stdlib checker for joint limits, foot sliding, joint snapping, loop continuity and duplicate end frames. In an in-place clip, a planted foot is measured against the steady backward speed the planted feet share, or against `root_speed` when the clip gives it. The loop seam allows joints and feet an ordinary frame of movement.
- `examples/`: a clean walk clip and one with a sliding foot and a duplicate end frame.
- `tests/`: 30 script tests. `evals/`: 14 trigger cases routed by hand.
