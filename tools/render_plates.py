"""Saxz's panel, rendered in Blender 5.x (Cycles).

    python tools/panel_paint.py
    blender -b -P tools/render_plates.py -- --all [--draft]
    blender -b -P tools/render_plates.py -- --page PLAY [--page REED ...] [--draft]

Writes tools/chassis/plate_<page>.png (draft_<page>.png with --draft), for a page with rocker switches a second picture
with all of them on (on_<page>.png, from which the skin cuts each switch), and chassis/pointer.json: where a knob's cap
sits relative to its place on the panel. The normal MPC build never runs Blender; the plates are checked in.

A satin brass case with dark print and engraving; cheeks and a name board of black wood with silver rings; black knobs with
mother-of-pearl tops in silver collars; black rocker switches with a lamp in the far end; a small dark glass beside every knob;
on PLAY two bigger panes of the same glass, for the horn and the pad (what shows in them is drawn by the skin), and nine pearl
keys between them, baked once up and once down (on_PLAY). Positions come from panel_geom.py in screen pixels; the camera is
orthographic, tilted G.TILT degrees, so the skin needs no anchors. All geometry is original. Same route as Contourz and
Strataz (handbook references/synth-panel.md).
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import panel_geom as G  # noqa: E402

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DRAFT = "--draft" in ARGS
RUN_ALL = "--all" in ARGS
PAGES_TO_RENDER = G.PAGES if RUN_ALL else [b for a, b in zip(ARGS, ARGS[1:]) if a == "--page"]
OUT = TOOLS / "chassis"
T = math.radians(G.TILT)
ST, CT = math.sin(T), math.cos(T)
Z = G.PANEL_Z
KNOB_BODY = (26, 25, 25)                  # what the material is given; the light lifts it
EXPOSURE = 0.72


def wx(px):
    return (px - G.W / 2.0) / G.PPU


def wy(py, z):
    return ((G.H / 2.0 - py) / G.PPU - z * ST) / CT


def srgb(c):
    return tuple(((v / 255.0) / 12.92) if v / 255.0 <= 0.04045 else (((v / 255.0) + 0.055) / 1.055) ** 2.4 for v in c)


def setup_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    scene.cycles.samples = 48 if DRAFT else 192
    scene.cycles.use_denoising = True
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for backend in ("OPTIX", "CUDA", "HIP", "METAL"):
        try:
            prefs.compute_device_type = backend
            prefs.refresh_devices()
            if any(dev.type == backend for dev in prefs.devices):
                for dev in prefs.devices:
                    dev.use = dev.type == backend
                scene.cycles.device = "GPU"
                break
        except (TypeError, RuntimeError):
            continue
    scene.render.resolution_x, scene.render.resolution_y = G.W, G.H
    scene.render.resolution_percentage = 100
    scene.render.image_settings.color_mode = "RGB"
    scene.world = bpy.data.worlds.new("Warm studio")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.18, 0.17, 0.19, 1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.55
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = EXPOSURE
    return scene


def material(name, color, metal=0.0, rough=0.4, coat=0.0, spec=None):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    if coat:
        p.inputs["Coat Weight"].default_value = coat
        p.inputs["Coat Roughness"].default_value = 0.10
    if spec is not None:
        p.inputs["Specular IOR Level"].default_value = spec
    return m


def grain(m, scale, strength):
    nt = m.node_tree
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = scale
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = strength
    bump.inputs["Distance"].default_value = 0.01
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], nt.nodes["Principled BSDF"].inputs["Normal"])
    return m


def projected(m, picture, x0, y0, w, h, z, top_only=None, emit=0.0):
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (G.PPU / w, G.PPU * CT / h, 1)
    mp.inputs["Location"].default_value = ((G.W / 2.0 - x0) / w, 1.0 - (G.H / 2.0 - y0) / h + z * ST * G.PPU / h, 0)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(OUT / picture))
    tex.extension = "EXTEND"
    tex.interpolation = "Cubic"
    nt.links.new(geo.outputs["Position"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
    out = tex.outputs["Color"]
    if top_only is not None:
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        top = nt.nodes.new("ShaderNodeMapRange")
        top.inputs["From Min"].default_value, top.inputs["From Max"].default_value = 0.55, 0.90
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs["A"].default_value = (*top_only, 1)
        nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
        nt.links.new(sep.outputs["Z"], top.inputs["Value"])
        nt.links.new(top.outputs["Result"], mix.inputs["Factor"])
        nt.links.new(out, mix.inputs["B"])
        out = mix.outputs["Result"]
    nt.links.new(out, bsdf.inputs["Base Color"])
    if emit:
        nt.links.new(out, bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = emit
    return m


def pearl_material(name, rough=0.3, coat=0.3):
    """mother-of-pearl: slow clouds of pale pink, green and cream"""
    m = material(name, (0.78, 0.76, 0.72), 0.0, rough, coat, 0.35)
    nt = m.node_tree
    geo, noise, ramp = nt.nodes.new("ShaderNodeNewGeometry"), nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeValToRGB")
    noise.inputs["Scale"].default_value, noise.inputs["Distortion"].default_value = 3.4, 2.2
    stops = [(.30, (206, 218, 212)), (.44, (238, 232, 218)), (.56, (234, 216, 212)), (.70, (246, 242, 232))]
    e = ramp.color_ramp.elements
    while len(e) < len(stops):
        e.new(.5)
    for k, (at, c) in enumerate(stops):
        e[k].position, e[k].color = at, (*srgb(c), 1)
    nt.links.new(geo.outputs["Position"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def wood(m, along=(0.5, 1, 1)):
    """black wood: fine long pores in the gloss"""
    nt = m.node_tree
    geo, mp, noise, ramp = (nt.nodes.new("ShaderNode" + k) for k in ("NewGeometry", "Mapping", "TexNoise", "ValToRGB"))
    mp.inputs["Scale"].default_value = along
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 3.0, 6.0
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = .38, (*srgb((22, 18, 17)), 1)
    e[1].position, e[1].color = .66, (*srgb((58, 42, 34)), 1)
    nt.links.new(geo.outputs["Position"], mp.inputs["Vector"])
    nt.links.new(mp.outputs["Vector"], noise.inputs["Vector"])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], nt.nodes["Principled BSDF"].inputs["Base Color"])
    return m


def finish(o, name, mat, bevel=0.0, segments=4):
    o.name = name
    o.data.materials.append(mat)
    if bevel:
        mod = o.modifiers.new("Rolled edge", "BEVEL")
        mod.width, mod.segments = bevel, segments
        normal = o.modifiers.new("Machined normals", "WEIGHTED_NORMAL")
        normal.keep_sharp = True
    return o


def box(name, loc, dims, mat, bevel=0.03, segments=4):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, name, mat, bevel, segments)


def slab(name, x0, y0, x1, y1, z1, h, mat, bevel=0.03, segments=4):
    ya, yb = wy(y0, z1), wy(y1, z1)
    return box(name, (wx((x0 + x1) / 2.0), (ya + yb) / 2.0, z1 - h / 2.0),
               ((x1 - x0) / G.PPU, ya - yb, h), mat, bevel, segments)


def lathe(scene, name, x, y, z0, profile, mat, flutes=0, depth=0.0, seg=200):
    bm = bmesh.new()
    loops = []
    for zf, rf, kw in profile:
        loop = []
        for i in range(seg):
            a = i * math.tau / seg
            g = (0.5 - 0.5 * math.cos(flutes * a)) ** 1.6 if flutes else 0.0
            r = rf * (1.0 - depth * kw * g)
            loop.append(bm.verts.new((r * math.cos(a), r * math.sin(a), zf)))
        loops.append(loop)
    for la, lb in zip(loops, loops[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((la[i], la[j], lb[j], lb[i]))
    bm.faces.new(loops[-1])
    bm.faces.new(list(reversed(loops[0])))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = len(f.vertices) == 4
    o = bpy.data.objects.new(name, me)
    o.location = (x, y, z0)
    scene.collection.objects.link(o)
    me.materials.append(mat)
    return o


def render_page(page_name, on=False):
    scene = setup_scene()
    PANEL = srgb(G.CREAM)
    black = material("Knob black", srgb(KNOB_BODY), 0.0, 0.44, 0.0, 0.30)          # satin, no clear coat: not plastic
    captop = pearl_material("Knob cap", 0.42)
    collar = material("Collar", (0.70, 0.71, 0.73), 1.0, 0.26)                       # silver
    bezel = material("Bezel", (0.016, 0.015, 0.016), 0.0, 0.42, 0.15)
    rim = material("Window rim", (0.007, 0.006, 0.008), 0.0, 0.28, 0.4)
    slot = material("Slot", (0.002, 0.002, 0.003), 0.0, 0.8)
    glass = material("Readout glass", (0.007, 0.006, 0.005), 0.0, 0.45, 0.0, 0.10)
    lens = material("Big glass", (0.004, 0.004, 0.004), 0.0, 0.45, 0.0, 0.05)
    steel = material("Screw", (0.60, 0.58, 0.54), 1.0, 0.34)
    base = material("Chassis", (0.010, 0.009, 0.012), 0.0, 0.6)

    R, KH = G.KNOB

    def knob(px, py):
        x, y = wx(px), wy(py, Z)
        h = KH
        lathe(scene, "Knob skirt", x, y, Z, [
            (0, 0.965 * R, 0), (0.03 * h, R, 0), (0.09 * h, R, 0),
            (0.13 * h, 0.95 * R, 0), (0.22 * h, 0.76 * R, 0), (0.24 * h, 0.70 * R, 0),
        ], black)
        lathe(scene, "Knob grip", x, y, Z, [
            (0.20 * h, 0.735 * R, 0), (0.25 * h, 0.735 * R, 1),
            (0.86 * h, 0.70 * R, 1), (0.90 * h, 0.695 * R, 0),
        ], black, flutes=40, depth=0.045, seg=360)
        lathe(scene, "Knob collar", x, y, Z, [
            (0.89 * h, 0.70 * R, 0), (0.95 * h, 0.70 * R, 0),
            (0.995 * h, 0.655 * R, 0), (1.0 * h, 0.60 * R, 0),
        ], collar)
        lathe(scene, "Knob cap", x, y, Z, [
            (0.99 * h, 0.61 * R, 0), (1.012 * h, 0.585 * R, 0),
            (1.008 * h, 0.40 * R, 0), (1.004 * h, 0.02 * R, 0),
        ], captop)
        for q in (0.50, 0.44):                                    # two turned lines near the edge of the top
            lathe(scene, "Turning", x, y, Z, [(1.004 * h, (q + .012) * R, 0), (1.016 * h, q * R, 0), (1.004 * h, (q - .012) * R, 0)], captop)

    rocker_m = material("Rocker", (0.009, 0.008, 0.008), 0.0, 0.52, 0.0, 0.18)
    lamp = material("Lamp", srgb((60, 14, 10)), 0.0, 0.3, 0.5)
    if on:
        b = lamp.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*srgb((255, 120, 70)), 1)
        b.inputs["Emission Color"].default_value = (*srgb((255, 92, 48)), 1)
        b.inputs["Emission Strength"].default_value = 2.6
    white = material("Inlay", srgb((228, 216, 190)), 0.0, 0.5)

    def rocker(px, py):
        """A black rocker in a brass frame. On = the far end up and its lamp lit, the near end pressed in."""
        w, h = G.ROCKER_SIZE
        slab("Rocker frame", px - w / 2 - 6, py - h / 2 - 6, px + w / 2 + 6, py + h / 2 + 6, Z + 0.016, 0.03, collar, 0.01, 3)
        slab("Rocker well", px - w / 2 - 2, py - h / 2 - 2, px + w / 2 + 2, py + h / 2 + 2, Z + 0.02, 0.03, slot, 0)
        t = 0.15
        o = slab("Rocker", px - w / 2, py - h / 2, px + w / 2, py + h / 2, Z + 0.21, t, rocker_m, 0.04, 5)
        a = math.radians(G.ROCKER_TILT if on else -G.ROCKER_TILT)
        o.rotation_euler = (a, 0, 0)
        up = t / 2 + 0.002
        for d, size, mat in ((0.25, (0.27, 0.055, 0.016), lamp), (-0.25, (0.20, 0.022, 0.006), white)):
            k = box("Rocker mark", (o.location.x, o.location.y + d * math.cos(a) - up * math.sin(a), o.location.z + d * math.sin(a) + up * math.cos(a)), size, mat, 0.004, 2)
            k.rotation_euler = (a, 0, 0)

    def window(q):
        x0, y0, x1, y1 = q
        slab("Well", x0 - 2, y0 - 2, x1 + 2, y1 + 2, Z + 0.004, 0.02, slot, 0)
        slab("Glass", x0, y0, x1, y1, Z + 0.012, 0.02, glass, 0)
        w = 4
        for a in ((x0 - w, y0 - w, x1 + w, y0), (x0 - w, y1, x1 + w, y1 + w),
                  (x0 - w, y0 - w, x0, y1 + w), (x1, y0 - w, x1 + w, y1 + w)):
            slab("Rim", *a, Z + 0.045, 0.06, rim, 0.014, 3)

    def big_glass(q):
        x0, y0, x1, y1 = q
        slab("Big well", x0 - 3, y0 - 3, x1 + 3, y1 + 3, Z + 0.005, 0.02, slot, 0)
        slab("Big glass", x0, y0, x1, y1, Z + 0.014, 0.02, lens, 0)
        b = 6
        for a in ((x0 - b, y0 - b, x1 + b, y0), (x0 - b, y1, x1 + b, y1 + b),
                  (x0 - b, y0 - b, x0, y1 + b), (x1, y0 - b, x1 + b, y1 + b)):
            slab("Big bezel", *a, Z + 0.065, 0.09, bezel, 0.020, 4)

    def screw(px, py, r=0.075):
        x, y = wx(px), wy(py, Z)
        lathe(scene, "Screw", x, y, Z, [
            (0, r, 0), (0.02, r, 0), (0.035, 0.8 * r, 0), (0.04, 0.5 * r, 0), (0.04, 0.01, 0),
        ], steel, seg=48)
        box("Screw slot", (x, y, Z + 0.04), (1.5 * r, 0.22 * r, 0.02), slot, 0)

    def area(name, loc, power, color, size, height, aim=(0, 0, 0.3)):
        bpy.ops.object.light_add(type="AREA", location=loc)
        o = bpy.context.object
        o.name = name
        o.rotation_euler = (Vector(aim) - o.location).to_track_quat("-Z", "Y").to_euler()
        o.data.energy, o.data.color = power, color
        o.data.shape = "RECTANGLE"
        o.data.size, o.data.size_y = size, height

    slab("Chassis", -120, -120, G.W + 120, G.H + 160, 0.10, 0.4, base, 0)
    panel_m = grain(
        projected(material("Satin brass", PANEL, 0.0, 0.52, 0.0, 0.30),
                  G.plate(page_name, "print"), 0, 0, G.W, G.H, Z, top_only=PANEL),
        420.0, 0.025,
    )
    slab("Panel", G.CHEEK - 2, -60, G.W - G.CHEEK + 2, G.H + 90, Z, 0.30, panel_m, 0.02, 3)
    lacquer = wood(material("Black wood", srgb((30, 24, 22)), 0.0, 0.34, 0.25, 0.35), (14, .55, 14))
    gilt = material("Silver band", (0.26, 0.265, 0.28), 1.0, 0.55)
    for a, b, inner in ((-80, G.CHEEK, G.CHEEK), (G.W - G.CHEEK, G.W + 80, G.W - G.CHEEK)):
        slab("Cheek", a, -90, b, G.H + 140, Z + 0.34, 0.9, lacquer, 0.06, 8)
        m = inner - 17 if inner == G.CHEEK else inner + 17                    # a wide band and a thin one, let into the wood
        n = -1 if inner == G.CHEEK else 1
        slab("Band", m - 3, -90, m + 3, G.H + 140, Z + 0.345, 0.02, gilt, 0.004, 2)
        slab("Band", m + n * 8 - .9, -90, m + n * 8 + .9, G.H + 140, Z + 0.344, 0.02, gilt, 0.002, 2)
    for i, cell, _ in G.cells(page_name):
        p = G.parts(cell)
        (rocker if i in G.rockers(page_name) else knob)(*p["knob"])
        window(p["window"])
    for q in G.glasses(page_name):
        big_glass(q)
    if page_name == "PLAY":
        x0, y0, x1, y1 = G.PEARL_STRIP
        slab("Pearl strip", x0, y0, x1, y1, Z + 0.030, 0.05, wood(material("Strip wood", srgb((30, 24, 22)), 0.0, 0.36, 0.2, 0.3), (.6, 12, 12)), 0.012, 3)
        shell = pearl_material("Pearl", 0.16, 0.8)
        cup = material("Pearl cup", (0.86, 0.60, 0.24), 1.0, 0.24)
        for px in G.PEARL_X:
            r, low = G.PEARL_R / G.PPU, 0.055 if on else 0.0
            x, y = wx(px), wy(G.PEARL_Y, Z + .03)
            lathe(scene, "Pearl well", x, y, Z + .031, [(0, r * 1.22, 0), (.002, r * 1.22, 0), (.002, .01, 0)], slot, seg=64)
            lathe(scene, "Pearl cup", x, y, Z + .035 - low, [(0, r * .9, 0), (.05, r * 1.08, 0), (.115, r * 1.10, 0), (.135, r * 1.02, 0), (.12, r * .90, 0), (.10, .01, 0)], cup, seg=96)
            lathe(scene, "Pearl", x, y, Z + .035 - low, [(.10, r * .90, 0), (.128, r * .86, 0), (.122, r * .55, 0), (.116, .01, 0)], shell, seg=96)
    x0, y0, x1, y1 = G.PLATE_BOX
    slab("Plate edge", x0 - 2, y0 - 2, x1 + 2, y1 + 2, Z + 0.022, 0.04, collar, 0.012, 3)
    slab("Name board", x0, y0, x1, y1, Z + 0.034, 0.04, projected(
        material("Lacquer", srgb(G.PLATE), 0.0, 0.42, 0.0, 0.22), G.plate(page_name, "print"), 0, 0, G.W, G.H, Z + 0.034, top_only=srgb(G.PLATE)), 0.006, 2)
    screw(58, G.HEADER_Y - 1, 0.062)
    screw(G.W - 58, G.HEADER_Y - 1, 0.062)
    jx, jy = wx(G.JEWEL[0]), wy(G.JEWEL[1], Z + .03)
    lathe(scene, "Jewel ring", jx, jy, Z + .03, [(0, .115, 0), (.03, .115, 0), (.045, .100, 0), (.03, .082, 0)], collar, seg=64)
    lathe(scene, "Jewel", jx, jy, Z + .03, [(0, .086, 0), (.03, .084, 0), (.046, .066, 0), (.052, .035, 0), (.054, .004, 0)], pearl_material("Jewel", 0.14, 0.9), seg=64)

    # Studio 4-point lighting (warm key + soft front + cool cyan-tinted rim right + subtle back strip)
    area("Key softbox", (-8, 6, 15), 760, (1.0, 0.97, 0.92), 9, 6)
    area("Front fill", (2, -12, 9), 300, (1.0, 0.98, 0.96), 14, 4)
    area("Right edge", (12, 2, 7), 230, (0.90, 0.95, 1.0), 4, 8)
    area("Back strip", (0, 10, 7), 220, (1.0, 0.95, 0.88), 13, 1.2)

    bpy.ops.object.camera_add(location=(0, -ST * 40, CT * 40), rotation=(T, 0, 0))
    cam = bpy.context.object
    cam.data.type = "ORTHO"
    cam.data.ortho_scale = G.W / G.PPU
    cam.data.clip_end = 500
    scene.camera = cam

    (OUT / "pointer.json").write_text(json.dumps(dict(
        dy=round(-KH * 1.008 * ST * G.PPU, 2),
        rx=round(R * G.CAP * G.PPU, 2),
        ry=round(R * G.CAP * CT * G.PPU, 2),
    ), indent=1) + "\n")
    scene.render.filepath = str(OUT / G.plate(page_name, ("draft_on" if on else "draft") if DRAFT else "on" if on else "plate"))
    bpy.ops.render.render(write_still=True)


if __name__ == "__main__":                       # render_horn.py borrows the scene, the materials and the solids
    for pname in PAGES_TO_RENDER:
        print("Rendering 3D plate:", pname, flush=True)
        render_page(pname)
        if G.rockers(pname) or pname == "PLAY":
            render_page(pname, True)
