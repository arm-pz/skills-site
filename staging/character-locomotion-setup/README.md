# character-locomotion-setup

An agent skill for making a rigged 3D character walk, jog, sprint, sneak or turn without looking like a puppet.

Ask a video or 3D model to "make it walk naturally" and you often get stiff steps, twisted wrists, broken hands and feet that slide. This skill gives the agent the gait numbers, joint limits and rig setup that a walk needs, then checks the exported clip with a script.

## Example

```
$ python scripts/check_locomotion.py examples/walk-hitch-and-slide.json
FAIL  walk-duplicate-end  [clip]
  PASS    joint_limits
  FAIL    foot_sliding  (in-place speed 1.31 units/s, from the planted feet)
          - left foot slides 0.0991 against the treadmill speed while planted from frame 0 to 19 (tolerance 0.01)
  PASS    joint_snapping
  FAIL    duplicate_end_frame
          - last frame 32 repeats first frame 0 (gap 0.000 deg); the loop holds that pose for two frames. End the playback one frame earlier or strip the closing keyframe
  SKIPPED loop_continuity  (see duplicate_end_frame)
```

`examples/walk-clean.json` passes every check.

## What it does

1. Studies reference of the gait before any keyframe or prompt.
2. Sets cadence, stride length and torso lean for each movement.
3. Sets anatomical joint limits, including wrist deviation and elbow flexion.
4. Plants the stance foot with IK and drives the swing leg from the hip (FK).
5. Adds pelvis and torso counter-rotation and keeps the head steady.
6. Offsets shoulder, elbow and wrist timing for arm follow-through.
7. Checks the export for foot sliding, joint snapping and loop problems, previews from the front at 0.25x speed as well as the side, and fixes a loop whose last frame repeats its first.

Starting numbers and the clip JSON format are in [references/biomechanics-defaults.md](references/biomechanics-defaults.md).

## Install

    npx skills add skill-smith/character-locomotion-setup

The checker needs Python 3.8 or later and nothing else. Add `--json` for a machine-readable report. Exit codes: 0 pass, 1 a check failed, 2 bad input.

## Credits

Method adapted from Max ([@maxt3chno, "weak prompts make puppet-like walks"](https://x.com/maxt3chno/status/2137178032917930148)), with the loop-hitch and front-view clipping traps from [@Che0dan's breakdown](https://x.com/Che0dan/status/2137478770647027996). Restated in our own words.

## Status

0.1.0. The checker's 28 tests pass. The trigger cases in `evals/trigger_cases.json` were routed by hand, not run live. Not yet tried on a clip exported from a real animation tool.

## License

MIT-0
