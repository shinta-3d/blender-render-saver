#!/usr/bin/env python3
"""Render a long Cycles animation safely.

- resumes: finished frames are skipped
- restarts Blender every --chunk frames
- after each restart, re-renders the previous chunk's last frame in the fresh Blender and compares.
  If they differ, the long-running process had gone bad: that chunk is set aside and rendered again.

python3 render.py scene.blend --frames 1-240 --out out/final --settings bench/settings.json
"""
import argparse
import os
import signal
import statistics
import sys
import time

import _blender


def parse_frames(text):
    out = set()
    for part in text.replace(" ", ",").split(","):
        if not part:
            continue
        a, _, b = part.partition("-")
        out.update(range(int(a), int(b or a) + 1))
    return sorted(out)


def clock(sec):
    return "%dh%02dm" % (sec // 3600, sec % 3600 // 60) if sec >= 3600 else "%dm%02ds" % (sec // 60, sec % 60)


def running(lock):
    """Is the process named in the lock file alive? Windows has no harmless way to ask, so assume yes."""
    if os.name == "nt":
        return True
    try:
        with open(lock) as f:
            os.kill(int(f.read()), 0)
    except (ValueError, ProcessLookupError):
        return False
    except PermissionError:
        pass
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("blend")
    ap.add_argument("--frames", required=True, help="1-240 or 1,5,9-12")
    ap.add_argument("--out", required=True)
    ap.add_argument("--settings", help="JSON of Cycles settings (bench.py writes one)")
    ap.add_argument("--setup", help="Python file run inside Blender before rendering")
    ap.add_argument("--chunk", type=int, default=24, help="frames per Blender start (default 24)")
    ap.add_argument("--percent", type=int, help="resolution percentage")
    ap.add_argument("--no-canary", action="store_true", help="skip the corruption check")
    ap.add_argument("--canary-limit", type=float, default=6.0, help="allowed difference, 0-255 (default 6)")
    ap.add_argument("--device", choices=("GPU", "CPU"), default="GPU")
    ap.add_argument("--autoexec", action="store_true", help="allow scripts stored in the .blend (trusted files only)")
    ap.add_argument("--blender")
    a = ap.parse_args()
    blender, out = _blender.find(a.blender), os.path.abspath(a.out)
    frames = parse_frames(a.frames)
    if a.chunk < 1 or not frames:
        sys.exit("--chunk must be 1 or more, and --frames must not be empty")
    if not os.path.isfile(a.blend):
        sys.exit("No such file: " + a.blend)
    os.makedirs(out, exist_ok=True)
    lock = os.path.join(out, "_lock")
    if os.path.exists(lock) and not running(lock):
        os.remove(lock)
    try:
        with open(lock, "x") as f:
            f.write(str(os.getpid()))
    except FileExistsError:
        sys.exit("Another render is using this folder. If that is wrong, delete " + lock)
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    signal.signal(signal.SIGINT, signal.default_int_handler)
    try:
        run(a, blender, out, frames)
    except KeyboardInterrupt:
        sys.exit("\nStopped. Run the same command to continue.")
    finally:
        os.remove(lock)


def run(a, blender, out, frames):
    have = lambda n: os.path.exists(os.path.join(out, "%04d.png" % n))
    base = ["--out", out, "--device", a.device, "--canary-limit", a.canary_limit]
    for flag in ("settings", "setup"):
        if getattr(a, flag):
            base += ["--" + flag, os.path.abspath(getattr(a, flag))]
    if a.percent:
        base += ["--percent", a.percent]
    done0 = sum(map(have, frames))
    print("%d frames, %d already done" % (len(frames), done0), flush=True)
    # Frames not yet checked are remembered on disk, so stopping and resuming cannot skip the check.
    note = os.path.join(out, "_unchecked")

    def remember(numbers):
        with open(note, "w") as f:
            f.write(",".join(map(str, numbers)))

    previous = []
    if os.path.exists(note) and not a.no_canary:
        with open(note) as f:
            previous = [int(n) for n in f.read().split(",") if n and have(int(n))]
    size, redone, stuck, times, t0 = a.chunk, {}, 0, [], time.time()
    while True:
        todo = [n for n in frames if not have(n)]
        canary = previous[-1] if previous and not a.no_canary else None
        if not todo and canary is None:
            break
        chunk, args = todo[:size], list(base)
        if canary is not None:
            args += ["--canary", canary]
        if chunk:
            args += ["--frames", ",".join(map(str, chunk))]
        made, bad, checked, code, memory = [], False, canary is None, 0, False
        for line in _blender.stream(_blender.command(blender, "_frames.py", args, a.blend, a.autoexec),
                                    ("FRAME ", "CANARY ", "WARN", "ERROR", "EXIT ")):
            w = line.split()
            if w[0] == "FRAME":
                made.append(int(w[1]))
                remember(made)
                times.append(float(w[2]))
                left = sum(not have(n) for n in frames)
                pace = (time.time() - t0) / len(times)
                print("frame %s  %ss  left %d  about %s" % (w[1], w[2], left, clock(left * pace)), flush=True)
            elif w[0] == "CANARY":
                checked, bad = True, w[2] == "BAD"
                print("check frame %s: %s (difference %s)" % (w[1], w[2], w[3]), flush=True)
            elif w[0] == "EXIT":
                code, memory = int(w[1]), "memory" in w
            else:
                print(line, flush=True)
        if bad:
            key = previous[0]
            redone[key] = redone.get(key, 0) + 1
            if redone[key] > 2:
                sys.exit("Frames from %d still differ after two redos. The scene itself may be random "
                         "(unbaked simulation?). Bake it, or use --no-canary." % key)
            aside = os.path.join(out, "_suspect", "%04d_try%d" % (key, redone[key]))
            os.makedirs(aside, exist_ok=True)
            for n in previous:
                os.replace(os.path.join(out, "%04d.png" % n), os.path.join(aside, "%04d.png" % n))
            size = max(1, size // 2)
            print("Set %d frames aside in %s; redoing with %d frames per start" % (len(previous), aside, size), flush=True)
            previous = []
            remember(previous)
            continue
        if code or (chunk and not made):
            stuck = 0 if made else stuck + 1
            if stuck >= (6 if memory else 2):
                sys.exit("The GPU keeps running out of memory. Close other apps or lower --percent, then run the same command."
                         if memory else "Blender stopped twice without finishing a frame. See the message above.")
            wait = min(60, 10 * max(1, stuck)) if memory else 0
            print("GPU out of memory; trying again in %ds" % wait if memory else "Blender stopped early; starting it again", flush=True)
            time.sleep(wait)
        else:
            stuck = 0
        # If Blender died before the check finished, keep the old chunk waiting for its check.
        previous = made if checked else previous
        remember(previous)
    if times:
        print("Done: %d frames in %s, median %.1fs per frame" % (len(times), clock(time.time() - t0), statistics.median(times)))
    else:
        print("Nothing to do")
    if redone:
        print("Corrupted chunks were found and redone. The old frames are in", os.path.join(out, "_suspect"))


if __name__ == "__main__":
    main()
