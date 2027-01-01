"""Runs inside Blender: re-render one canary frame, then render a chunk of frames."""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from _common import apply_settings, load_png, load_settings, script_args, setup_scene, tile_diff

ap = argparse.ArgumentParser()
ap.add_argument("--out", required=True)
ap.add_argument("--frames", default="")
ap.add_argument("--canary", type=int)
ap.add_argument("--canary-limit", type=float, default=6.0)
ap.add_argument("--settings")
ap.add_argument("--setup")
ap.add_argument("--percent", type=int)
ap.add_argument("--device", default="GPU")
a = ap.parse_args(script_args())

scene, used = setup_scene(a.setup, a.device)
apply_settings(scene, load_settings(a.settings))
# Reusing data between frames is a suspect in long-run corruption, so it stays off.
scene.render.use_persistent_data = False
if a.percent:
    scene.render.resolution_percentage = a.percent
work = os.path.join(a.out, "_work")
os.makedirs(work, exist_ok=True)
print("DEVICE", used, flush=True)


def render(n, path):
    t = time.time()
    scene.frame_set(n)
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return time.time() - t


if a.canary is not None:
    fresh = os.path.join(work, "canary_%04d.png" % a.canary)
    render(a.canary, fresh)
    diff = tile_diff(load_png(fresh), load_png(os.path.join(a.out, "%04d.png" % a.canary)), 16)
    worst = float(diff.max())
    print("CANARY", a.canary, "ok" if worst <= a.canary_limit else "BAD", "%.2f" % worst, flush=True)
    if worst > a.canary_limit:
        sys.exit(0)

for n in [int(x) for x in a.frames.split(",") if x]:
    part = os.path.join(work, "%04d.png" % n)
    sec = render(n, part)
    # The frame appears under its real name only when complete, so a crash never leaves half a file.
    os.replace(part, os.path.join(a.out, "%04d.png" % n))
    print("FRAME", n, "%.2f" % sec, flush=True)
print("CHUNK_DONE", flush=True)
