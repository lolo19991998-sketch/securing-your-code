"""Reusable Blender template for a short 3D product/logo ad.

Usage (headless):
  blender -b -P ad_template.py -- --title "MY BRAND" --subtitle "Fresh every day" \
      --model path/to/model.stl --color 1,0.45,0.05 --seconds 6 --res 1920x1080 \
      --samples 32 --out /path/to/frames/

Then encode:
  ffmpeg -y -framerate 30 -i /path/to/frames/f_%04d.png -c:v libx264 -pix_fmt yuv420p -crf 18 ad.mp4

Without --model a placeholder object (rounded cube) is used.
"""
import argparse
import math
import sys

import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
p = argparse.ArgumentParser()
p.add_argument("--title", default="YOUR BRAND")
p.add_argument("--subtitle", default="")
p.add_argument("--model", default="")
p.add_argument("--color", default="1,0.45,0.05")
p.add_argument("--bg", default="0.02,0.02,0.05")
p.add_argument("--seconds", type=float, default=6)
p.add_argument("--fps", type=int, default=30)
p.add_argument("--res", default="1920x1080")
p.add_argument("--samples", type=int, default=32)
p.add_argument("--out", default="//frames/")
a = p.parse_args(argv)

rgb = tuple(float(c) for c in a.color.split(","))
bg = tuple(float(c) for c in a.bg.split(","))
w, h = (int(v) for v in a.res.lower().split("x"))

bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.fps = a.fps
s.frame_start, s.frame_end = 1, max(2, int(a.seconds * a.fps))
F = s.frame_end

# ---- Hero object -------------------------------------------------------
if a.model:
    ext = a.model.lower().rsplit(".", 1)[-1]
    if ext == "stl":
        bpy.ops.wm.stl_import(filepath=a.model)
    elif ext == "obj":
        bpy.ops.wm.obj_import(filepath=a.model)
    elif ext in ("glb", "gltf"):
        bpy.ops.import_scene.gltf(filepath=a.model)
    elif ext == "fbx":
        bpy.ops.import_scene.fbx(filepath=a.model)
    hero = bpy.context.selected_objects[0]
    bpy.context.view_layer.objects.active = hero
    bpy.ops.object.origin_set(type="ORIGIN_GEOMETRY", center="BOUNDS")
    hero.location = (0, 0, 0)
    scale = 2.0 / max(hero.dimensions)  # normalise to ~2 units
    hero.scale = (scale,) * 3  # (don't transform_apply: imported meshes can be multi-user)
else:
    bpy.ops.mesh.primitive_cube_add(size=1.6)
    hero = bpy.context.object
    bev = hero.modifiers.new("bevel", "BEVEL")
    bev.width, bev.segments = 0.15, 6
bpy.ops.object.shade_smooth()

mat = bpy.data.materials.new("hero")
mat.use_nodes = True
bsdf = mat.node_tree.nodes["Principled BSDF"]
bsdf.inputs["Base Color"].default_value = (*rgb, 1)
bsdf.inputs["Roughness"].default_value = 0.3
bsdf.inputs["Metallic"].default_value = 0.2
hero.data.materials.clear()
hero.data.materials.append(mat)

# Spin + gentle float
hero.rotation_euler = (0, 0, 0)
hero.keyframe_insert("rotation_euler", frame=1)
hero.rotation_euler = (0, 0, math.radians(360))
hero.keyframe_insert("rotation_euler", frame=F)
for f, z in ((1, 0.0), (F // 2, 0.15), (F, 0.0)):
    hero.location.z = z
    hero.keyframe_insert("location", index=2, frame=f)

# ---- Floor (reflective) ------------------------------------------------
bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, -1.1))
floor = bpy.context.object
fm = bpy.data.materials.new("floor")
fm.use_nodes = True
fb = fm.node_tree.nodes["Principled BSDF"]
fb.inputs["Base Color"].default_value = (*bg, 1)
fb.inputs["Roughness"].default_value = 0.15
floor.data.materials.append(fm)

# ---- Text --------------------------------------------------------------
def add_text(body, size, z, frame_in):
    bpy.ops.object.text_add(location=(0, -1.5, z), rotation=(math.radians(90), 0, 0))
    t = bpy.context.object
    t.data.body = body
    t.data.align_x = "CENTER"
    t.data.size = size
    t.data.extrude = 0.03
    tm = bpy.data.materials.new("txt")
    tm.use_nodes = True
    em = tm.node_tree.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 3
    tm.node_tree.links.new(em.outputs[0], tm.node_tree.nodes["Material Output"].inputs[0])
    t.data.materials.append(tm)
    # pop-in scale animation
    t.scale = (0, 0, 0)
    t.keyframe_insert("scale", frame=1)
    t.keyframe_insert("scale", frame=frame_in)
    t.scale = (1, 1, 1)
    t.keyframe_insert("scale", frame=frame_in + 12)
    return t

if a.title:
    add_text(a.title, 0.45, -0.95, int(F * 0.35))
if a.subtitle:
    add_text(a.subtitle, 0.2, -1.05 - 0.0, int(F * 0.5)).location.z = -1.35

# ---- Lights ------------------------------------------------------------
for loc, energy, size in (((4, -4, 5), 800, 3), ((-5, -2, 3), 300, 5), ((0, 5, 4), 600, 2)):
    bpy.ops.object.light_add(type="AREA", location=loc)
    L = bpy.context.object
    L.data.energy, L.data.size = energy, size
    L.rotation_euler = (0, 0, 0)
    c = L.constraints.new("TRACK_TO")
    c.target = hero

world = bpy.data.worlds.new("w")
s.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (*bg, 1)

# ---- Camera (slow push-in) --------------------------------------------
bpy.ops.object.camera_add()
cam = bpy.context.object
s.camera = cam
tc = cam.constraints.new("TRACK_TO")
tc.target = hero
cam.location = (0, -9, 1.6)
cam.keyframe_insert("location", frame=1)
cam.location = (0, -6.5, 1.0)
cam.keyframe_insert("location", frame=F)

# ---- Render settings (CPU-safe for headless containers) ----------------
s.render.engine = "CYCLES"
s.cycles.device = "CPU"
s.cycles.samples = a.samples
s.cycles.use_denoising = False  # distro Blender is built without OpenImageDenoise
s.render.resolution_x, s.render.resolution_y = w, h
s.render.image_settings.file_format = "PNG"
s.render.filepath = a.out.rstrip("/") + "/f_"
s.view_settings.look = "AgX - Medium High Contrast"

bpy.ops.render.render(animation=True)
