---
name: blender-render-saver
description: Makes Blender Cycles animation renders faster and harder to ruin. Measures time and picture difference for each setting, picks the fastest that keeps the quality, renders with regular Blender restarts, and finds and redoes corrupted frames automatically. Use when a Cycles render is slow, needs a time estimate, stopped halfway, or produced black or corrupted frames, and before starting any long Cycles animation render.
---

# Blender Render Saver

Needs Blender and Python 3.8+, nothing else. Cycles only (not EEVEE).
`scripts/` is in the same folder as this SKILL.md. The .blend file is never modified.

Reply in the user's language.

## Steps
1. **Pick test frames**: the heaviest frame plus one or two ordinary ones. Smoke, fog, glass and sparks are heavy.
2. **Measure** (stop other GPU work first)
   ```
   python3 scripts/bench.py scene.blend --frames 40,180 --total 1374 --out bench
   ```
   For a time estimate, measure at the final resolution. At a small size, setup time takes a larger share and the gain looks smaller than it is.
3. **Look at the picture**: always open `bench/compare.png` yourself (left to right: reference, current settings, recommended) and show it to the user. Never decide on numbers alone. Pass on any WARN as it is.
4. **Get approval**: say how many hours the whole render will take and what changes in quality. Start a long render only after a yes.
5. **Render ten frames in a row and check for flicker**: a single frame cannot show it.
6. **Final render**
   ```
   python3 scripts/render.py scene.blend --frames 1-1374 --settings bench/settings.json --out out/final
   ```
   If it stops, run the same command to continue. For long renders on a Mac, put `caffeinate -ims` in front.
7. **Check**: `python3 scripts/check.py out/final 1-1374`, then look at a few frames from each scene.

## Rules
- Run one Blender render at a time. Parallel renders fight over the GPU and get slower or run out of memory.
- Do not use `use_persistent_data` (the scripts turn it off). It was on when a long render became corrupted; it has not been confirmed as the cause.
- After changing settings or the scene, use a new `--out` so old frames do not mix in.
- The `no_motion_blur` row is for information only. It changes the look, so do not turn motion blur off without asking.
- `_suspect/` keeps the corrupted frames. Do not delete it without asking the user.
- Use `--autoexec` only for .blend files whose author you know.
- If a Python script builds the scene, pass `--setup scene.py`. That file must not render anything itself.

## Still too slow? (try in this order)
1. Render fewer seconds. Add text, diagrams and backgrounds in another tool.
2. Turn off smoke, sparks and lights that are out of view with `hide_render`.
3. Check motion in a draft with `--percent 40` and every second frame, then do the final render once.
4. Only then consider a new GPU or a render service.

## Troubleshooting
| Symptom | What to do |
|---|---|
| Only the first frame is very slow | The GPU is preparing, which can take minutes. The benchmark leaves this out |
| `GPU out of memory` | The scripts wait and retry. If it continues, close other apps |
| `BAD` keeps appearing at the same place | The physics may not be baked, so the motion differs every time. Bake it |
| Noise in fire or fog stays even with more samples | Try `volume_biased` |
