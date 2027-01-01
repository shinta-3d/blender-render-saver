# Blender Render Saver

[日本語](README.ja.md)

A Claude Code skill that makes long Blender Cycles renders **faster and harder to ruin**. The scripts also work on their own, without Claude.

![Reference, original settings, recommended settings](docs/compare.jpg)

*Left: reference (256 samples). Middle: original settings, 8.1 s. Right: recommended, 1.8 s. Bottom row: the most different spot, magnified.*

## Why I made it
Rendering a 45-second vertical video (1,374 frames) on a MacBook, I hit two problems:

1. The first settings needed an estimated **12–14 hours**
2. After I tuned them and rendered overnight, **241 frames had walls and road lines turned solid black**, without a single error message

![Corrupted frames, correct re-renders, detected areas](docs/corruption.jpg)

*Top: frames that really went bad. Middle: the same frames rendered again. Bottom: what the check flagged, in red. Even damage covering 2% of the picture is caught.*

I fixed both by hand, then turned the fixes into tools so I would not have to do it again.

## Tools
| Script | What it does |
|---|---|
| `bench.py` | Changes settings one at a time and measures time and picture difference. Picks the fastest combination that keeps the quality and estimates the total time |
| `render.py` | Resumes where it stopped, restarts Blender every 24 frames, and finds and redoes corrupted frames |
| `check.py` | Looks for missing, unreadable and suddenly black frames |

## Results (Apple M4, 16 GB, Blender 5.3)
| Test | Result |
|---|---|
| Bundled demo, 128 samples, 540×960 | 8.1 s → 1.8 s per frame (4.4×) |
| One frame of the real video, 1080×1920, 24 → 12 samples | 32.5 s → 18.8 s (1.7×) |
| 241 really corrupted frames compared with their correct re-renders | all 241 flagged |

The gain depends heavily on the scene and your starting settings. If they are already light, expect little.

## How to use
Needs only Blender and Python 3.8+.

```bash
git clone https://github.com/shinta-3d/blender-render-saver.git ~/.claude/skills/blender-render-saver
cd ~/.claude/skills/blender-render-saver

# 1. Measure (tests frames 40 and 180)
python3 scripts/bench.py scene.blend --frames 40,180 --out bench

# 2. Look at bench/compare.png

# 3. Render (if it stops, run the same command to continue)
python3 scripts/render.py scene.blend --frames 1-240 --settings bench/settings.json --out out

# 4. Check
python3 scripts/check.py out 1-240
```

In Claude Code, ask "make my render faster" and it follows these steps.

To make the demo scene:
```bash
blender -b --factory-startup -P examples/make_demo.py -- demo.blend
```

## How it works
**Catching corruption.** The black frames were valid files and raised no error. I first searched for areas that suddenly went black, but that found only 2 of the 4 broken scenes, because videos also have dark scenes and hard cuts.

So after every restart, the fresh Blender **renders the previous chunk's last frame again and compares the two**. The same settings should give the same picture. If they don't, the old process had gone bad. That chunk is set aside, never deleted, and rendered again with restarts twice as often. The cost is one extra frame in 24.

**Measuring quality.** An average over the whole picture hides damage in one corner. The picture is split into 8×8 tiles and judged on the worst 1%.

**Combining settings.** Gains measured one at a time do not add up. Each setting is tried on top of the best combination so far and measured again.

## Limits
- Cycles only, not EEVEE
- Tested only on an Apple M4 Mac. NVIDIA, AMD and Intel GPUs, Windows and Linux are untested
- Corruption that appears and heals within one chunk is missed
- Flicker is only estimated. Render about ten frames in a row and look
- The root cause of the black frames is unknown. I only confirmed that restarting Blender fixed them

## Tests
```bash
bash tests/run.sh
```
Runs 10 checks with a real Blender, including interrupt and resume, double start, and redoing corrupted frames (about 35 s on an M4).

## How it was built
Designed and written together with Claude Code. The failures and measurements come from a real video production.

## License
Code and the demo scene: MIT License. The cars in `docs/corruption.jpg` are modified from these models and are not covered by it:

- ["1999 Honda S2000 AP1"](https://sketchfab.com/3d-models/1999-honda-s2000-ap1-737fd0a261fd4f32b431c838dcc57c0f) by mc010699 (Sketchfab) / [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (changed colour, wheels, wing, ride height and more)
- "Toyota AE86 Sprinter Trueno Zenki" by Martin Trafas (Sketchfab) / [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) (changed logos and plate; added motion to lights and suspension)
