#!/usr/bin/env python3
"""Find the fastest Cycles settings that keep the picture.

python3 bench.py scene.blend --frames 40,180 --out bench
Writes settings.json (for render.py), report.json and compare.png. The .blend is never changed.
"""
import argparse
import os
import sys

import _blender

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("blend")
ap.add_argument("--out", required=True)
ap.add_argument("--frames", default="", help="heaviest and most typical frames, e.g. 40,180")
ap.add_argument("--total", type=int, help="frames in the whole job, for the time estimate")
ap.add_argument("--percent", type=int, help="resolution percentage (use the final one for real estimates)")
ap.add_argument("--setup", help="Python file run inside Blender before testing")
ap.add_argument("--ref-samples", type=int, default=256)
ap.add_argument("--tolerance", type=float, default=4.0, help="allowed difference, 0-255 (default 4)")
ap.add_argument("--device", choices=("GPU", "CPU"), default="GPU")
ap.add_argument("--autoexec", action="store_true", help="allow scripts stored in the .blend (trusted files only)")
ap.add_argument("--blender")
a = ap.parse_args()
if not os.path.isfile(a.blend):
    sys.exit("No such file: " + a.blend)
args = ["--out", os.path.abspath(a.out), "--frames", a.frames, "--device", a.device,
        "--ref-samples", a.ref_samples, "--tolerance", a.tolerance]
for name in ("total", "percent"):
    if getattr(a, name):
        args += ["--" + name, getattr(a, name)]
if a.setup:
    args += ["--setup", os.path.abspath(a.setup)]
code = 1
for line in _blender.stream(_blender.command(_blender.find(a.blender), "_bench.py", args, a.blend, a.autoexec),
                            ("INFO", "TRIAL", "RESULT", "WARN", "ERROR", "EXIT ")):
    if line.startswith("EXIT "):
        code = int(line.split()[1])
    else:
        print(line, flush=True)
sys.exit(code)
