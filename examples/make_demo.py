"""Build demo.blend from nothing (no downloaded assets): a foggy night road with moving lights.

blender -b --factory-startup -P make_demo.py -- demo.blend
"""
import math
import os
import sys

import bpy

bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.frame_start, s.frame_end = 1, 48


def mat(name, color, rough=.5, metal=0., glow=0.):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Emission Color"].default_value = (*color, 1)
    b.inputs["Emission Strength"].default_value = glow
    return m


def add(op, m, **k):
    getattr(bpy.ops.mesh, op)(**k)
    o = bpy.context.object
    o.data.materials.append(m)
    return o


asphalt = mat("asphalt", (.03, .03, .035), .35)
nt = asphalt.node_tree
noise, bump = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeBump")
noise.inputs["Scale"].default_value = 60
bump.inputs["Strength"].default_value = .3
nt.links.new(noise.outputs[0], bump.inputs["Height"])
nt.links.new(bump.outputs[0], nt.nodes["Principled BSDF"].inputs["Normal"])
add("primitive_plane_add", asphalt, size=80)
white, steel, wall = mat("line", (.7, .7, .7)), mat("steel", (.6, .6, .62), .25, 1), mat("wall", (.25, .22, .2), .8)
lamp = mat("lamp", (1, .55, .2), glow=40)
for i in range(-3, 9):
    add("primitive_cube_add", white, size=1, location=(0, i * 4, .01)).scale = (.12, 2, .01)
    add("primitive_cylinder_add", steel, radius=.06, depth=1, location=(3, i * 3, .5))
    if i % 3 == 0:
        add("primitive_uv_sphere_add", lamp, radius=.18, location=(-3.2, i * 3, 3.6))
add("primitive_cube_add", steel, size=1, location=(3, 9, .8)).scale = (.05, 36, .3)
add("primitive_cube_add", wall, size=1, location=(-4, 9, 1)).scale = (.3, 36, 2)
body = add("primitive_uv_sphere_add", mat("paint", (.02, .1, .6), .15, .6), radius=1, segments=64, ring_count=32, location=(1.2, 0, .75))
body.scale = (.85, 2, .55)
bpy.ops.object.shade_smooth()
for x in (.7, 1.7):
    t = add("primitive_uv_sphere_add", mat("tail", (1, .02, .01), glow=25), radius=.1, location=(x, -1.75, .8))
    t.parent, t.matrix_parent_inverse = body, body.matrix_world.inverted()
for f, y in ((1, 2), (48, 14)):
    body.location.y = y
    body.keyframe_insert("location", frame=f)
fog = bpy.data.materials.new("fog")
fog.use_nodes = True
fog.node_tree.nodes.clear()
v, o = fog.node_tree.nodes.new("ShaderNodeVolumePrincipled"), fog.node_tree.nodes.new("ShaderNodeOutputMaterial")
v.inputs["Density"].default_value = .025
fog.node_tree.links.new(v.outputs[0], o.inputs["Volume"])
add("primitive_cube_add", fog, size=1, location=(0, 9, 3)).scale = (30, 60, 7)
w = bpy.data.worlds.new("night")
s.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = (.01, .015, .03, 1)
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
s.collection.objects.link(cam)
s.camera, cam.data.lens = cam, 30
cam.rotation_euler = (math.radians(82), 0, math.radians(-4))
for f, y in ((1, -5), (48, 6)):
    cam.location = (.3, y, 1.7)
    cam.keyframe_insert("location", frame=f)
s.render.engine = "CYCLES"
s.cycles.samples, s.cycles.use_denoising, s.cycles.max_bounces = 128, True, 12
s.render.use_motion_blur = True
s.render.resolution_x, s.render.resolution_y = 540, 960
s.view_settings.view_transform = "AgX"
bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(sys.argv[sys.argv.index("--") + 1]))
