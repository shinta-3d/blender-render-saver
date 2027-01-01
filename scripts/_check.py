"""Runs inside Blender: look for missing, unreadable, odd-sized and suddenly blackened frames."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from _common import load_png, script_args, tiles

folder, first, last, limit = script_args()
first, last, limit = int(first), int(last), float(limit)
missing, broken, sizes, prev, dark = [], [], {}, None, []
for n in range(first, last + 1):
    path = os.path.join(folder, "%04d.png" % n)
    if not os.path.exists(path):
        missing.append(n)
        prev = None
        continue
    try:
        pic = load_png(path)
    except Exception as e:
        broken.append(n)
        prev = None
        continue
    sizes.setdefault(pic.shape[:2], []).append(n)
    small = tiles(pic, max(1, pic.shape[1] // 54)).max(-1)
    if prev is not None and prev.shape == small.shape:
        # Share of the picture that was visible one frame ago and is pure black now (and the reverse).
        gone = float(((prev > 12) & (small < 3)).mean() * 100)
        back = float(((small > 12) & (prev < 3)).mean() * 100)
        if max(gone, back) >= limit:
            dark.append((n, gone, back))
    prev = small
print("CHECK missing", len(missing), missing[:20])
print("CHECK unreadable", len(broken), broken[:20])
odd = sorted(sizes.items(), key=lambda kv: -len(kv[1]))[1:]
print("CHECK different size", sum(len(v) for _, v in odd), [(k, v[:5]) for k, v in odd])
print("CHECK sudden black", len(dark))
for n, gone, back in dark:
    print("CHECK   frame %d: %.1f%% went black, %.1f%% came back (a scene cut also does this)" % (n, gone, back))
sys.exit(1 if missing or broken or odd else 0)
