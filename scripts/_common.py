"""Helpers that run inside Blender (bpy + numpy only, nothing to install)."""
import json
import os
import sys

import bpy
import numpy as np


def script_args():
    return sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def enable_gpu():
    """--factory-startup forgets the GPU choice, so pick it again. Returns the backend used."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
        except TypeError:
            continue
        prefs.get_devices()
        gpus = [d for d in prefs.devices if d.type == kind]
        if gpus:
            for d in prefs.devices:
                d.use = d.type == kind
            return kind
    return "CPU"


def setup_scene(setup, device):
    """Run the user's optional setup script, then choose the device."""
    if setup:
        path = os.path.abspath(setup)
        with open(path, encoding="utf-8") as f:
            exec(compile(f.read(), path, "exec"), {"__name__": "__main__", "__file__": path})
    scene = bpy.context.scene
    if scene.render.engine != "CYCLES":
        raise SystemExit("ERROR: this scene uses %s. Only Cycles is supported." % scene.render.engine)
    used = enable_gpu() if device == "GPU" else "CPU"
    scene.cycles.device = "CPU" if used == "CPU" else "GPU"
    scene.render.image_settings.file_format = "PNG"
    return scene, used


def apply_settings(scene, settings):
    """Keys are Cycles properties ('samples') or render ones ('render.use_motion_blur')."""
    for key, value in settings.items():
        owner, name = (scene.render, key[7:]) if key.startswith("render.") else (scene.cycles, key)
        if not hasattr(owner, name):
            print("WARN: this Blender has no setting named", key, flush=True)
            continue
        setattr(owner, name, value)


def load_settings(path):
    if not path:
        return {}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_png(path):
    """Pixels as they appear on screen: float32, height x width x 3, 0..255. Raises if unreadable."""
    img = bpy.data.images.load(path, check_existing=False)
    try:
        img.colorspace_settings.name = "Non-Color"
        w, h = img.size
        if not w or not h:
            raise ValueError("unreadable image")
        px = np.empty(w * h * img.channels, np.float32)
        img.pixels.foreach_get(px)
        px = px.reshape(h, w, img.channels)[::-1]
        rgb = px[..., :3] if img.channels >= 3 else np.repeat(px[..., :1], 3, 2)
        return rgb * 255.0
    finally:
        bpy.data.images.remove(img)


def save_png(path, rgb):
    h, w = rgb.shape[:2]
    img = bpy.data.images.new("sheet", w, h, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    px = np.ones((h, w, 4), np.float32)
    px[..., :3] = np.clip(rgb[::-1] / 255.0, 0, 1)
    img.pixels.foreach_set(px.ravel())
    img.filepath_raw, img.file_format = path, "PNG"
    img.save()
    bpy.data.images.remove(img)


def tiles(a, size):
    """Mean of each size x size block."""
    h, w = a.shape[0] // size * size, a.shape[1] // size * size
    if not h or not w:
        return a.mean((0, 1), keepdims=True)
    return a[:h, :w].reshape(h // size, size, w // size, size, *a.shape[2:]).mean((1, 3))


def tile_diff(a, b, size=8):
    """Map of visible difference per block (0..255). Blocks ignore grain but catch lost detail."""
    return np.abs(tiles(a, size) - tiles(b, size)).max(-1)
