"""Saxz's horn, rendered in Blender 5.x (Cycles): the picture behind PLAY's upper glass.

    blender -b -P tools/render_horn.py -- --all        horn.png frames, mouth frames and the tile picture into build/horn/
    blender -b -P tools/render_horn.py -- --body 0 6 11 | --mouth 0 5 | --tile | [--draft]
    python tools/render_horn.py                        the frames stacked into tools/chassis/horn.png and mouth.png

One pipe along one path. Frame 0 (Pipe 0) is a straight black wood pipe with silver keys; the last (Pipe 100) is flared brass with a
crook, a bow and a bell. Between them the path bends, the bore opens and the wood turns to brass. The mouthpiece never moves, so
the second film (the reed, single to double) sits on the same spot in every frame. Both films have a transparent ground.
All geometry is original.
"""
import math
import sys
from pathlib import Path

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import panel  # noqa: E402
import panel_geom as G  # noqa: E402

DIR = TOOLS.parent / "build/horn"
SCALE = 3
N = 260                                      # rings along the pipe
START = (-1.42, 0.17)                        # where the pipe leaves the mouthpiece, in units (1 unit = 100 screen pixels)
HEAD = -7.0                                  # and which way it goes, in degrees
clamp = lambda v, a=0.0, b=1.0: max(a, min(b, v))
smooth = lambda v: clamp(v) ** 2 * (3 - 2 * clamp(v))
lerp = lambda a, b, t: a + (b - a) * t


def heading(s, p):
    """degrees at s (0..1) along the pipe: straight, or a neck, a body, a bow and a bell"""
    sag = smooth(p / .8)
    a = HEAD + sag * (26 * smooth(s / .07) - 50 * smooth((s - .07) / .14))
    return a + smooth(p) * (160 * smooth((s - .56) / .19) - 22 * smooth((s - .84) / .16))


def path(p):
    length = lerp(3.0, 4.02, clamp(p) ** 2) - .22 * math.sin(math.pi * clamp(p / .75)) ** 2
    x, y = START
    pts = []
    for i in range(N + 1):
        s = i / N
        pts.append((x, y, .95 * p * clamp((s - .58) / .42) ** 1.7, s))
        a = math.radians(heading(s + .5 / N, p))
        x += length / N * math.cos(a)
        y += length / N * math.sin(a)
    return pts


def radius(s, p):
    straight = .082 + .008 * smooth(s / .2) + .115 * clamp((s - .88) / .12) ** 2.2
    flared = .058 + .118 * clamp(s / .60) ** 1.05 + .035 * smooth((s - .60) / .25) + .27 * clamp((s - .80) / .20) ** 2.2
    return lerp(straight, flared, p)


def stack():
    from PIL import Image
    for name, frames, box in (("horn", panel.BENDS, G.HORN_BOX), ("mouth", panel.BLADES, G.MOUTH_BOX)):
        w, h = box[2], box[3]
        out = Image.new("RGBA", (w, h * frames))
        for f in range(frames):
            out.paste(Image.open(DIR / ("%s%02d.png" % (name, f))).convert("RGBa").resize((w, h), Image.LANCZOS).convert("RGBA"), (0, h * f))
        out.save(TOOLS / "chassis" / (name + ".png"), optimize=True)
        print(name, out.size)
    Image.open(DIR / "tile.png").save(TOOLS / "chassis/tile_horn.png", optimize=True)


def render(argv):
    import bmesh
    import bpy
    from mathutils import Vector
    import render_plates as R
    draft = "--draft" in argv

    def studio(w, h, cx, cy, wide, transparent=True):
        scene = R.setup_scene()
        scene.cycles.samples = 40 if draft else 160
        scene.render.resolution_x, scene.render.resolution_y = w, h
        scene.render.film_transparent = transparent
        scene.render.image_settings.color_mode = "RGBA" if transparent else "RGB"
        scene.view_settings.exposure = 0.45
        scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.24, .20, .17, 1)
        def area(loc, power, color, sx, sy, aim=(0, 0, 0)):
            bpy.ops.object.light_add(type="AREA", location=loc)
            o = bpy.context.object
            o.rotation_euler = (Vector(aim) - o.location).to_track_quat("-Z", "Y").to_euler()
            o.data.energy, o.data.color, o.data.shape, o.data.size, o.data.size_y = power, color, "RECTANGLE", sx, sy
        area((-3, 5, 6), 330, (1, .97, .92), 5, 1.6)
        area((0, -5, 5), 110, (1, .90, .78), 7, 1.0)
        area((5, 1.5, 4), 130, (.85, .93, 1), 1.0, 5)
        area((0, .6, 8), 70, (1, 1, 1), 1.2, 3)
        bpy.ops.object.camera_add(location=(cx, cy, 20))
        cam = bpy.context.object
        cam.data.type, cam.data.ortho_scale, cam.data.clip_end = "ORTHO", wide, 60
        scene.camera = cam
        return scene

    def mats(p):
        q = smooth((p - .12) / .62)
        tube = R.material("Pipe", tuple(lerp(a, b, q) for a, b in zip((.010, .009, .009), (.92, .58, .20))), smooth((p - .1) / .3), lerp(.26, .20, q), lerp(.6, .15, q))
        key = R.material("Keys", tuple(lerp(a, b, smooth((p - .45) / .5)) for a, b in zip((.80, .81, .83), (.95, .66, .28))), 1.0, .17)
        pearl = R.material("Pearl", (.86, .84, .80), 0.0, .18, .9)
        inner = R.material("Inside", tuple(lerp(a, b, q) for a, b in zip((.012, .010, .009), (.62, .33, .09))), smooth((p - .1) / .3), .38)
        cork = R.material("Cork", (.50, .30, .15), 0.0, .75)
        return tube, key, pearl, inner, cork

    def sweep(scene, name, rings, mat, seg=72, closed=True):
        """rings: [(centre, across, up, radius)]"""
        bm = bmesh.new()
        loops = [[bm.verts.new(c + (a * math.cos(t) + u * math.sin(t)) * r) for t in (k * math.tau / seg for k in range(seg))] for c, a, u, r in rings]
        for la, lb in zip(loops, loops[1:]):
            for i in range(seg):
                bm.faces.new((la[i], la[(i + 1) % seg], lb[(i + 1) % seg], lb[i]))
        if closed:
            if closed != "far":
                bm.faces.new(loops[0])
            bm.faces.new(loops[-1])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
        for f in me.polygons:
            f.use_smooth = len(f.vertices) == 4
        o = bpy.data.objects.new(name, me); scene.collection.objects.link(o); me.materials.append(mat)
        return o

    def frames(p):
        pts = path(p)
        out = []
        for i, (x, y, z, s) in enumerate(pts):
            a, b = pts[max(0, i - 1)], pts[min(N, i + 1)]
            t = Vector((b[0] - a[0], b[1] - a[1], b[2] - a[2])).normalized()
            across = Vector((-t.y, t.x, 0)).normalized()
            out.append((Vector((x, y, z)), t, across, t.cross(across).normalized() * -1 if t.cross(across).z < 0 else t.cross(across).normalized(), s))
        return out

    def disc(scene, name, c, axis, r, h, mat, dome=0.0):
        side = axis.orthogonal().normalized(); up = axis.cross(side)
        rings = [(c, side, up, r), (c + axis * h * .7, side, up, r), (c + axis * h, side, up, r * .90)]
        rings += [(c + axis * (h + dome * r * k), side, up, r * q) for k, q in ((.5, .6), (.75, .25), (.8, .02))]
        return sweep(scene, name, rings, mat, 40)

    def horn(scene, p):
        tube, key, pearl, inner, cork = mats(p)
        F = frames(p)
        at = lambda s: F[int(clamp(s) * N)]
        cut = int(.045 * N)
        outer = [(c, a, u, radius(s, p)) for c, t, a, u, s in F[cut:]]
        c, t, a, u, s = F[-1]
        r = radius(1, p)
        lip = [(c + t * .012, a, u, r + .012), (c + t * .024, a, u, r), (c + t * .012, a, u, r - .016)]
        back = [(c, a, u, max(.02, radius(s, p) - .022)) for c, t, a, u, s in reversed(F[int(.72 * N):])]
        sweep(scene, "Pipe", outer + lip[:2], tube, closed=False)
        sweep(scene, "Inside", lip[1:] + back, inner, closed="far")
        sweep(scene, "Cork", [(c, a, u, .058) for c, t, a, u, s in F[:cut + 3]], cork)
        for s, w in ((.05, .010), (.165, .014), (.60, .016), (.80, .016), (.985, .010)):           # rings and joints
            i = int(s * N); n = max(2, int(w * N))
            sweep(scene, "Ring", [(F[j][0], F[j][2], F[j][3], radius(F[j][4], p) + (.004 if j in (i, i + n) else .016)) for j in range(i, i + n + 1)], key, closed=False)
        # the key cups: small on the straight pipe, big and further apart toward the bow
        spots = [.215, .265, .315, .365, .425, .475, .53, .585, .665, .735, .80]
        for k, s in enumerate(spots):
            c, t, a, u, _ = at(s)
            r = radius(s, p)
            cup = lerp(.060, .064 + .062 * (s - .2) / .6, p)
            lean = (u * .94 + a * (.34 if k % 2 else -.10)).normalized()
            base = c + lean * (r - .012)
            disc(scene, "Post", base, lean, cup * .55, .05, key)
            disc(scene, "Cup", base + lean * .05, lean, cup, .034, key, .16)
            if k in (0, 1, 2, 4, 5, 6):
                disc(scene, "Touch", base + lean * .086, lean, cup * .60, .012, pearl, .12)
        # two rods along the body, on posts
        for off, a0, a1 in ((.80, .19, .61), (-.72, .24, .56)):
            rod = []
            for i in range(int(a0 * N), int(a1 * N)):
                c, t, a, u, s = F[i]
                d = (a * off + u * .62).normalized()
                rod.append((c + d * (radius(s, p) + .032), a, u, .0135))
            sweep(scene, "Rod", rod, key, 14)
            for q in range(6):
                c, t, a, u, s = at(lerp(a0 + .01, a1 - .012, q / 5))
                d = (a * off + u * .62).normalized()
                disc(scene, "Rod post", c + d * (radius(s, p) - .01), d, .020, .062, key, .4)
        if p > .5:                                                 # the brace between body and bell
            q = smooth((p - .5) / .4)
            c0, c1 = at(.50)[0], at(.895)[0]
            d = (c1 - c0); m = d.normalized()
            p0, p1 = c0 + m * radius(.5, p) * .9, c1 - m * radius(.895, p) * .9
            side = m.orthogonal().normalized()
            if (p1 - p0).length > .05:
                sweep(scene, "Brace", [(p0, side, m.cross(side), .022 * q), (p1, side, m.cross(side), .022 * q)], key, 16)

    def mouth(scene, r):
        """r 0: a black beak with one flat reed and a ligature. r 1: two blades of cane tied to a staple."""
        t = Vector((math.cos(math.radians(HEAD)), math.sin(math.radians(HEAD)), 0))
        a, u = Vector((-t.y, t.x, 0)), Vector((0, 0, 1))
        o = Vector((*START, 0)) + t * .15
        ebony = R.material("Beak", (.012, .011, .012), 0.0, .16, .8)
        cane = R.material("Cane", (.74, .50, .20), 0.0, .48)
        silver = R.material("Ligature", (.86, .80, .66), 1.0, .2)
        thread = R.material("Thread", (.42, .035, .030), 0.0, .7)
        k = 1 - smooth(r / .75)                                    # how much of the beak is left
        body = []
        long = lerp(.36, .62, k)
        for i in range(41):
            s = i / 40.0                                           # 0 at the pipe, 1 at the tip
            thick = lerp(.058, .108, k * smooth(s / .12))
            slope = smooth((s - .42) / .58)
            flat = lerp(1, .10, slope ** .8) if k > .02 else 1
            wide = lerp(1, .82, slope)
            rr = thick * (1 if k > .02 else .8)
            body.append((o - t * s * long * lerp(.45, 1, k) - a * rr * (1 - flat) * .85 * k, a * lerp(1, flat, k), u * wide, rr * lerp(lerp(.8, .55, s), 1, k)))
        sweep(scene, "Beak", body, ebony if k > .35 else silver, 48)
        if k > .3:                                                 # the ligature and its two screws
            for s0 in (.17, .29):
                q = [body[int((s0 + d) * 40)] for d in (0, .028, .056)]
                sweep(scene, "Band", [(c, x, y, rr * (1.05 + .03 * (j == 1)) * (1 if k > .6 else k / .6)) for j, (c, x, y, rr) in enumerate(q)], silver, 48)
                disc(scene, "Screw", body[int((s0 + .028) * 40)][0] - a * .10, -a, .020, .085, silver, .3)
        blades = [(-1, 1)] if r < .15 else [(-1, 1), (1, smooth(r / .6))]
        for side, grown in blades:                                 # the cane: one under the beak, or two of them tied together
            rows = []
            for i in range(25):
                s = i / 24.0
                single = o - t * lerp(.10, long * .995, s) - a * (.106 - .02 * smooth((s - .5) / .5)) * .98
                double = o - t * lerp(.12, .12 + .50 * grown, s) + u * side * lerp(.024, .008, s)
                q = smooth(r / .55)
                c = single.lerp(double, q)
                w = lerp(.066, lerp(.034, .074, smooth(s * 1.15)), q)
                th = lerp(lerp(.020, .004, s), lerp(.026, .006, s), q)
                turn = q * math.pi / 2                          # the beak's reed is seen from its edge, the double one from its flat
                flat_, wide_ = a * math.cos(turn) - u * math.sin(turn), u * math.cos(turn) + a * math.sin(turn)
                rows.append((c, flat_ * th / w, wide_, w))
            sweep(scene, "Blade", rows, cane, 32)
        if r > .25:
            g = smooth((r - .2) / .4)
            sweep(scene, "Thread", [(o - t * d, a, u, rr * g) for d, rr in ((.13, .050), (.15, .062), (.20, .060), (.27, .056), (.30, .044))], thread, 32)
            for i in range(6):
                d = .15 + .02 * i
                sweep(scene, "Turn", [(o - t * (d + e), a, u, (.0635 - .02 * (i / 9) + h) * g) for e, h in ((0, 0), (.008, .004), (.016, 0))], thread, 24)

    DIR.mkdir(parents=True, exist_ok=True)

    def shot(box, name, build, x):
        bx, by, w, h = box
        scene = studio(w * SCALE, h * SCALE, 0, 0, w / 100.0)
        cam = scene.camera
        gx, gy, gw, gh = G.HORN_BOX
        cam.location.x = (bx + w / 2 - gx - gw / 2) / 100.0
        cam.location.y = -(by + h / 2 - gy - gh / 2) / 100.0
        if h > w:
            cam.data.ortho_scale = h / 100.0
        build(scene, x)
        scene.render.filepath = str(DIR / name)
        bpy.ops.render.render(write_still=True)

    def wanted(flag, n):
        if "--all" in argv:
            return range(n)
        if flag not in argv:
            return []
        out = []
        for v in argv[argv.index(flag) + 1:]:
            if v.startswith("--"):
                break
            out.append(int(v))
        return out

    for f in wanted("--body", panel.BENDS):
        shot(G.HORN_BOX, "horn%02d.png" % f, horn, f / (panel.BENDS - 1.0))
    for f in wanted("--mouth", panel.BLADES):
        shot(G.MOUTH_BOX, "mouth%02d.png" % f, mouth, f / (panel.BLADES - 1.0))
    if "--tile" in argv or "--all" in argv:
        scene = studio(1080, 440, .10, -.02, 3.95)
        horn(scene, 1.0); mouth(scene, 0.0)
        scene.render.filepath = str(DIR / "tile.png")
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    if "--" in sys.argv:
        render(sys.argv[sys.argv.index("--") + 1:])
    else:
        stack()
