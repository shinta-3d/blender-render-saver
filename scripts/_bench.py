"""Runs inside Blender: time each setting alone, then the combination, and compare the pictures."""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
import numpy as np
from _common import apply_settings, load_png, save_png, script_args, setup_scene, tile_diff

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--frames", default="")
ap.add_argument("--setup")
ap.add_argument("--percent", type=int)
ap.add_argument("--device", default="GPU")
ap.add_argument("--ref-samples", type=int, default=256)
ap.add_argument("--tolerance", type=float, default=4.0)
ap.add_argument("--total", type=int, default=0)
a = ap.parse_args(script_args())

scene, used = setup_scene(a.setup, a.device)
c, r = scene.cycles, scene.render
r.use_persistent_data = False
if a.percent:
    r.resolution_percentage = a.percent
frames = [int(x) for x in a.frames.split(",") if x] or [scene.frame_current]
total = a.total or scene.frame_end - scene.frame_start + 1
os.makedirs(a.out, exist_ok=True)


def shoot(name, settings):
    """Render every test frame with `settings`, put the scene back, return (mean seconds, pictures)."""
    old = {}
    for key in settings:
        owner, prop = (r, key[7:]) if key.startswith("render.") else (c, key)
        if hasattr(owner, prop):
            old[key] = getattr(owner, prop)
    apply_settings(scene, settings)
    sec, pics = [], []
    for n in frames:
        path = os.path.join(a.out, "%s_%04d.png" % (name, n))
        t = time.time()
        scene.frame_set(n)
        r.filepath = path
        for attempt in range(4):
            try:
                bpy.ops.render.render(write_still=True)
                break
            except RuntimeError as e:
                if "emory" not in str(e):
                    raise
                if attempt == 3:
                    print("ERROR the GPU ran out of memory on '%s'. Close other apps, or lower --percent / --ref-samples." % name, flush=True)
                    sys.exit(3)
                print("INFO GPU out of memory on '%s'; trying again in 15s" % name, flush=True)
                time.sleep(15)
                t = time.time()
        sec.append(time.time() - t)
        pics.append(load_png(path))
    apply_settings(scene, old)
    return float(np.mean(sec)), pics


def error(pics, others):
    """Difference in the worst 1% of blocks: an average would hide one broken corner."""
    return max(float(np.percentile(tile_diff(p, q), 99)) for p, q in zip(pics, others))


rows = []


def trial(name, settings, note=""):
    sec, pics = shoot(name, settings)
    row = dict(name=name, settings=settings, seconds=round(sec, 2), error=round(error(pics, ref), 2), note=note)
    rows.append(row)
    print("TRIAL %-16s %7.2fs  x%.2f  difference %.2f %s" % (name, sec, rows[0]["seconds"] / max(sec, .01), row["error"], note), flush=True)
    return row, pics


has_volume = any(n.type in {"PRINCIPLED_VOLUME", "VOLUME_SCATTER", "VOLUME_ABSORPTION", "VOLUME_COEFFICIENTS"}
                 for tree in [m.node_tree for m in bpy.data.materials if m.node_tree] + [w.node_tree for w in bpy.data.worlds if w.node_tree]
                 for n in tree.nodes)
print("INFO device %s, %dx%d at %d%%, samples %d, frames %s" % (used, r.resolution_x, r.resolution_y, r.resolution_percentage, c.samples, frames), flush=True)
shoot("warmup", {"samples": 1})  # compiles GPU kernels so the first trial is not blamed for it
ref_sec, ref = shoot("reference", {"samples": a.ref_samples, "use_adaptive_sampling": False, "use_denoising": True})
print("INFO reference (%d samples) took %.1fs" % (a.ref_samples, ref_sec), flush=True)

base, base_pics = trial("current", {})
limit = max(a.tolerance, base["error"] * 1.25)
if base["error"] > a.tolerance:
    print("WARN the current settings already differ from the reference by %.1f. Judge compare.png by eye." % base["error"], flush=True)
best = {}
if not c.use_denoising:
    best["use_denoising"] = True
fallback = None
for n in (128, 64, 32, 24, 16, 12, 8):
    if n >= c.samples:
        continue
    row, _ = trial("samples_%d" % n, {**best, "samples": n})
    if row["error"] > limit:
        break
    if row["seconds"] < base["seconds"] * .97:
        fallback = {**best, "samples": n}
best = fallback or {}

options = []
if used != "CPU" and hasattr(c, "denoising_use_gpu") and not c.denoising_use_gpu:
    options.append(("gpu_denoise", {"use_denoising": True, "denoising_use_gpu": True}))
if c.max_bounces > 4:
    options.append(("bounces_4", {"max_bounces": 4}))
if has_volume and hasattr(c, "volume_biased") and not c.volume_biased:
    options.append(("volume_biased", {"volume_biased": True}))
# Each option is tried on top of the best so far: gains measured alone do not simply add up.
now = min([x for x in rows if x["settings"] == best], key=lambda x: x["seconds"])["seconds"]
for name, extra in options:
    row, _ = trial(name, {**best, **extra})
    if row["error"] <= limit and row["seconds"] < now * .97:
        best, now = {**best, **extra}, row["seconds"]

# What costs time even though removing it changes the look: for the artist to decide.
if r.use_motion_blur:
    trial("no_motion_blur", {**best, "render.use_motion_blur": False}, "(changes the look; information only)")

again, _ = trial("current_again", {}, "(checks that timing stayed steady)")
drift = again["seconds"] / max(base["seconds"], .01)
final, pics = trial("recommended", best)
_, other = shoot("recommended_seed2", {**best, "seed": c.seed + 1})
flicker = round(error(pics, other), 2)
before = (base["seconds"] + again["seconds"]) / 2
if final["seconds"] >= before * .97:
    best = {}
    print("INFO nothing was clearly faster at this quality; keep the current settings", flush=True)

with open(os.path.join(a.out, "settings.json"), "w", encoding="utf-8") as f:
    json.dump(best, f, indent=2)
with open(os.path.join(a.out, "report.json"), "w", encoding="utf-8") as f:
    json.dump(dict(blender=bpy.app.version_string, device=used, frames=frames, percent=r.resolution_percentage,
                   limit=round(limit, 2), drift=round(drift, 2), flicker=flicker, settings=best, trials=rows), f, indent=2)

# Whole picture on top, the most different spot magnified below: reference | current | recommended
k = max(range(len(frames)), key=lambda i: np.percentile(tile_diff(pics[i], ref[i]), 99))
d = tile_diff(pics[k], ref[k], 16)
y, x = np.unravel_index(d.argmax(), d.shape)
h, w = ref[k].shape[:2]
s = max(16, w // 4)
y0, x0 = min(max(0, y * 16 + 8 - s // 2), max(0, h - s)), min(max(0, x * 16 + 8 - s // 2), max(0, w - s))
cols = []
for p in (ref[k], base_pics[k], pics[k]):
    crop = p[y0:y0 + s, x0:x0 + s]
    zoom = crop[(np.arange(w) * crop.shape[0] // w)][:, (np.arange(w) * crop.shape[1] // w)]
    cols.append(np.concatenate([p, np.full((8, w, 3), 255.), zoom]))
gap = np.full((cols[0].shape[0], 8, 3), 255.)
save_png(os.path.join(a.out, "compare.png"), np.concatenate([cols[0], gap, cols[1], gap, cols[2]], 1))

print("RESULT %.2fs -> %.2fs per frame (x%.2f), difference %.2f (limit %.2f), flicker %.2f" % (before, final["seconds"], before / final["seconds"], final["error"], limit, flicker), flush=True)
print("RESULT %d frames: about %.1fh -> %.1fh" % (total, before * total / 3600, final["seconds"] * total / 3600), flush=True)
if not .85 < drift < 1.15:
    print("WARN timing drifted x%.2f during the test (heat, or another GPU job?). Close other apps and run again." % drift, flush=True)
if flicker > limit:
    print("WARN result depends on the noise pattern (%.2f). Render 10 frames in a row and look for flicker." % flicker, flush=True)
print("RESULT look at", os.path.join(a.out, "compare.png"), "(reference | current | recommended)", flush=True)
