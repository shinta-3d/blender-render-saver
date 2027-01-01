"""Test helper (--setup): after 5 renders in one Blender process, the wall turns black, like the real failure."""
import bpy

count = [0]


def spoil(scene, *_):
    count[0] += 1
    if count[0] > 5:
        for m in (bpy.data.materials["wall"], bpy.data.materials["line"]):
            m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0, 0, 0, 1)
            m.node_tree.nodes["Principled BSDF"].inputs["Specular IOR Level"].default_value = 0


bpy.app.handlers.render_pre.append(spoil)
