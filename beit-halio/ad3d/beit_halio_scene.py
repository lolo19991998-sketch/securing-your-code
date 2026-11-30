"""Beit Halio 3D ad scene (Blender, headless). 9:16, deep navy + gold, washer / fridge / phone.

blender -b -P beit_halio_scene.py -- --res 720x1280 --samples 24 --frames 135 --out /path/frames
"""
import argparse
import math
import random
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
p = argparse.ArgumentParser()
p.add_argument("--res", default="720x1280")
p.add_argument("--samples", type=int, default=24)
p.add_argument("--frames", type=int, default=135)
p.add_argument("--fps", type=int, default=30)
p.add_argument("--out", default="//frames/")
p.add_argument("--still", type=int, default=0, help="render only this frame (preview)")
a = p.parse_args(argv)
W, H = (int(v) for v in a.res.lower().split("x"))

bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
S.render.fps = a.fps
S.frame_start, S.frame_end = 1, a.frames
F = a.frames

NAVY = (0.012, 0.035, 0.13)
GOLD = (1.0, 0.66, 0.12)
WHITE = (0.86, 0.89, 0.96)
BLUE = (0.12, 0.35, 1.0)
GREY = (0.45, 0.5, 0.62)


def mat(name, color, rough=0.35, metal=0.0, emit=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


M_WHITE = mat("white", (0.7, 0.74, 0.84), 0.3, coat=0.6)
M_NAVY = mat("navy", (0.02, 0.06, 0.22), 0.3, coat=0.5)
M_GOLD = mat("gold", GOLD, 0.25, metal=0.9)
M_GOLD_GLOW = mat("goldglow", GOLD, 0.3, emit=4)
M_SCREEN = mat("screen", BLUE, 0.1, emit=0.45)
M_GLASS = mat("drum", BLUE, 0.08, emit=0.6, coat=1)
M_GREY = mat("grey", GREY, 0.4, metal=0.5)
M_FLOOR = mat("floor", (0.006, 0.018, 0.07), 0.32)


def box(name, size, loc, m, bevel=0.06, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.name = name
    o.scale = size
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        bv = o.modifiers.new("bv", "BEVEL")
        bv.width, bv.segments = bevel, 4
    o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    if parent:
        o.parent = parent
    return o


def cyl(name, r, depth, loc, m, rot=(0, 0, 0), parent=None, verts=64):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, location=loc, rotation=rot, vertices=verts)
    o = bpy.context.object
    o.name = name
    o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    if parent:
        o.parent = parent
    return o


def empty(name, loc):
    bpy.ops.object.empty_add(location=loc)
    e = bpy.context.object
    e.name = name
    return e


def pop_in(obj, f0, spin=True):
    """Cartoon pop: scale 0 -> 1.15 -> 0.95 -> 1, with a quarter spin."""
    for f, s in ((1, 0.0), (f0, 0.0), (f0 + 8, 1.15), (f0 + 13, 0.95), (f0 + 18, 1.0)):
        obj.scale = (s, s, s)
        obj.keyframe_insert("scale", frame=f)
    if spin:
        rz = obj.rotation_euler.z
        obj.rotation_euler.z = rz - math.radians(90)
        obj.keyframe_insert("rotation_euler", index=2, frame=f0)
        obj.rotation_euler.z = rz
        obj.keyframe_insert("rotation_euler", index=2, frame=f0 + 18)


# ---------------- Floor + pedestals ----------------
bpy.ops.mesh.primitive_plane_add(size=300)
bpy.context.object.data.materials.append(M_FLOOR)

PED = {"washer": (-1.3, -0.2), "fridge": (0.0, 0.9), "phone": (1.3, -0.2)}
PH = 0.28
for k, (x, y) in PED.items():
    cyl(f"ped_{k}", 0.78, PH, (x, y, PH / 2), M_NAVY)
    bpy.ops.mesh.primitive_torus_add(location=(x, y, PH), major_radius=0.78, minor_radius=0.025)
    t = bpy.context.object
    t.data.materials.append(M_GOLD_GLOW)

# ---------------- Washing machine ----------------
wx, wy = PED["washer"]
washer = empty("washer", (wx, wy, PH))
washer.rotation_euler.z = math.radians(18)
box("w_body", (1.0, 0.9, 1.1), (0, 0, 0.55), M_WHITE, 0.08, washer)
box("w_trim", (1.06, 0.92, 1.16), (0, 0.02, 0.55), M_GOLD, 0.08, washer)  # gold outline like the poster
door = empty("w_door", (0, -0.46, 0.48))
door.parent = washer
bpy.ops.mesh.primitive_torus_add(location=(0, 0, 0), rotation=(math.radians(90), 0, 0),
                                 major_radius=0.3, minor_radius=0.07)
ring = bpy.context.object
ring.data.materials.append(M_NAVY)
ring.parent = door
drum = cyl("w_drum", 0.26, 0.04, (0, 0.01, 0), M_GLASS, rot=(math.radians(90), 0, 0), parent=door)
# a "sock" blob inside the drum to make the spin readable
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.07, location=(0.12, -0.03, 0.05))
sock = bpy.context.object
sock.data.materials.append(M_WHITE)
sock.parent = door
for i, x in enumerate((-0.36, -0.24)):
    cyl(f"w_knob{i}", 0.04, 0.04, (x, -0.46, 0.96), M_GREY, rot=(math.radians(90), 0, 0), parent=washer)
door.keyframe_insert("rotation_euler", index=1, frame=1)
door.rotation_euler.y = math.radians(720)
door.keyframe_insert("rotation_euler", index=1, frame=F)

# ---------------- Fridge ----------------
fx, fy = PED["fridge"]
fridge = empty("fridge", (fx, fy, PH))
box("f_body", (1.0, 0.9, 2.1), (0, 0, 1.05), M_WHITE, 0.09, fridge)
box("f_trim", (1.06, 0.92, 2.16), (0, 0.02, 1.05), M_GOLD, 0.09, fridge)
box("f_split", (0.98, 0.02, 0.025), (0, -0.455, 1.4), M_GREY, 0, fridge)
box("f_h1", (0.05, 0.05, 0.4), (0.36, -0.48, 1.75), M_GREY, 0.02, fridge)
box("f_h2", (0.05, 0.05, 0.55), (0.36, -0.48, 0.95), M_GREY, 0.02, fridge)

# ---------------- Phone ----------------
px, py = PED["phone"]
phone = empty("phone", (px, py, PH))
phone.rotation_euler.z = math.radians(-18)
ph_body = empty("ph_body", (0, 0, 0.85))
ph_body.parent = phone
ph_body.rotation_euler.x = math.radians(-8)
box("p_trim", (0.78, 0.1, 1.48), (0, 0.01, 0), M_GOLD, 0.1, ph_body)
box("p_body", (0.72, 0.11, 1.42), (0, 0, 0), M_NAVY, 0.09, ph_body)
box("p_screen", (0.6, 0.01, 1.15), (0, -0.058, 0.06), M_SCREEN, 0.03, ph_body)
cyl("p_btn", 0.04, 0.01, (0, -0.058, -0.6), M_GOLD_GLOW, rot=(math.radians(90), 0, 0), parent=ph_body)
# gentle hover
for f, z in ((1, 0.85), (F // 2, 1.0), (F, 0.88)):
    ph_body.location.z = z
    ph_body.keyframe_insert("location", index=2, frame=f)

pop_in(washer, 8)
pop_in(fridge, 24)
pop_in(phone, 40)

# ---------------- Gold sparkles rising ----------------
random.seed(7)
for i in range(40):
    x, y = random.uniform(-2.4, 2.4), random.uniform(-1.5, 2.5)
    bpy.ops.mesh.primitive_ico_sphere_add(radius=random.uniform(0.02, 0.05), subdivisions=2,
                                          location=(x, y, random.uniform(-0.5, 1)))
    sp = bpy.context.object
    sp.data.materials.append(M_GOLD_GLOW)
    sp.keyframe_insert("location", index=2, frame=1)
    sp.location.z += random.uniform(2.5, 4.5)
    sp.keyframe_insert("location", index=2, frame=F)
    for fc in sp.animation_data.action.fcurves:
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"

# ---------------- Lights ----------------
def area(loc, energy, size, color):
    bpy.ops.object.light_add(type="AREA", location=loc)
    L = bpy.context.object
    L.data.energy, L.data.size, L.data.color = energy, size, color
    c = L.constraints.new("TRACK_TO")
    c.target = target
    return L

target = empty("target", (0, 0.3, 1.15))
area((3, -4, 5), 450, 4, (1.0, 0.85, 0.6))     # warm golden key
area((-4, -3, 3), 150, 5, (0.6, 0.75, 1.0))    # cool fill
area((0, 5, 4), 800, 3, (0.4, 0.55, 1.0))      # blue rim
bpy.ops.object.light_add(type="SPOT", location=(0, -1, 7))
spot = bpy.context.object
spot.data.energy, spot.data.spot_size, spot.data.color = 500, math.radians(55), (1, 0.8, 0.5)
spot.data.spot_blend = 0.8

world = bpy.data.worlds.new("w")
S.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs["Color"].default_value = (*NAVY, 1)
world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.6

# ---------------- Camera: orbit + push-in ----------------
rig = empty("rig", (0, 0.3, 0))
bpy.ops.object.camera_add(location=(0, -9.5, 2.6))
cam = bpy.context.object
cam.parent = rig
cam.data.lens = 36
cam.data.dof.use_dof = True
cam.data.dof.focus_object = target
cam.data.dof.aperture_fstop = 4.0
S.camera = cam
tc = cam.constraints.new("TRACK_TO")
tc.target = target
for f, rz, y, z in ((1, -28, -9.0, 2.6), (F, 10, -7.6, 1.9)):
    rig.rotation_euler.z = math.radians(rz)
    rig.keyframe_insert("rotation_euler", index=2, frame=f)
    cam.location.y, cam.location.z = y, z
    cam.keyframe_insert("location", frame=f)

# ---------------- Render ----------------
S.render.engine = "CYCLES"
S.cycles.device = "CPU"
S.cycles.samples = a.samples
S.cycles.use_denoising = False
S.cycles.max_bounces = 6
S.render.resolution_x, S.render.resolution_y = W, H
S.render.image_settings.file_format = "PNG"
S.view_settings.look = "AgX - Medium High Contrast"
S.render.film_transparent = False

if a.still:
    S.frame_set(a.still)
    S.render.filepath = a.out
    bpy.ops.render.render(write_still=True)
else:
    S.render.filepath = a.out.rstrip("/") + "/f_"
    bpy.ops.render.render(animation=True)
