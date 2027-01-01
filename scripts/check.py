#!/usr/bin/env python3
"""Inspect rendered frames: python3 check.py out/final 1-240"""
import argparse
import os
import sys

import _blender

ap = argparse.ArgumentParser(description=__doc__)
ap.add_argument("folder")
ap.add_argument("frames", help="first-last")
ap.add_argument("--limit", type=float, default=1.5, help="report when this %% of the picture turns black (default 1.5)")
ap.add_argument("--blender")
a = ap.parse_args()
first, _, last = a.frames.partition("-")
code = 1
for line in _blender.stream(_blender.command(_blender.find(a.blender), "_check.py",
                            [os.path.abspath(a.folder), first, last or first, a.limit]), ("CHECK", "ERROR", "EXIT ")):
    if line.startswith("EXIT "):
        code = int(line.split()[1])
    else:
        print(line[6:], flush=True)
sys.exit(1 if code else 0)
