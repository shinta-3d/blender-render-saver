"""Finding and starting Blender (plain Python, no packages)."""
import glob
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def find(given=None):
    for c in (given, os.environ.get("BLENDER"), shutil.which("blender"),
              "/Applications/Blender.app/Contents/MacOS/Blender",
              *sorted(glob.glob(r"C:\Program Files\Blender Foundation\Blender *\blender.exe"), reverse=True)):
        if c and os.path.exists(c):
            return c
    sys.exit("Blender was not found. Pass --blender /path/to/blender")


def command(blender, script, args, blend=None, autoexec=False):
    cmd = [blender, "-b", "--factory-startup"]
    if autoexec:
        cmd.append("--enable-autoexec")
    if blend:
        cmd.append(os.path.abspath(blend))
    return cmd + ["--python-exit-code", "3", "-P", os.path.join(HERE, script), "--", *map(str, args)]


def stream(cmd, show=()):
    """Run Blender, yield the lines that start with one of `show`, then "EXIT <code> [memory]"."""
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         encoding="utf-8", errors="replace")
    errors, memory = [], False
    try:
        for line in p.stdout:
            line = line.rstrip()
            if "rror" in line or "Traceback" in line:
                memory = memory or "memory" in line.lower()
                if line[:300] not in errors:
                    errors.append(line[:300])
            if line.startswith(tuple(show)):
                yield line
        code = p.wait()
        if code and not memory:
            print("\n".join(errors[-8:]), file=sys.stderr)
        yield "EXIT %d%s" % (code, " memory" if memory else "")
    finally:
        if p.poll() is None:
            p.terminate()
            p.wait()
