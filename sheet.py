"""The picture to look at before anything else: the model from two sides, next to a player with its collision over it, close up, and as bare
grey shape with its edges. And, for each reference picture, the model seen from the same side."""
import math

import bpy
from mathutils import Vector

from kit import link

CELL = 640
DRAFT = 480                     # `look`: an AI pays for a picture by its size, and nothing is lost to the eye
# view: (from where, what is up in the picture); the same names as compare.py
FLAT = {"front": ((1, 0, 0), "Y"), "back": ((-1, 0, 0), "Y"), "right": ((0, -1, 0), "Y"), "left": ((0, 1, 0), "Y"), "top": ((0, 0, 1), "Y")}


def flat_material(name, colour, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value, b.inputs["Roughness"].default_value, b.inputs["Alpha"].default_value = (*colour, 1), .8, alpha
    return m


def wall(m):
    """See-through, with its edges drawn."""
    N, L = m.node_tree.nodes, m.node_tree.links
    w = N.new("ShaderNodeWireframe")
    w.use_pixel_size = True
    w.inputs[0].default_value = 1.6
    r = N.new("ShaderNodeMapRange")
    r.inputs[3].default_value, r.inputs[4].default_value = .16, 1
    L.new(w.outputs[0], r.inputs[0])
    L.new(r.outputs[0], N["Principled BSDF"].inputs["Alpha"])
    return m


def clay():
    """Light grey, its triangles drawn thin."""
    m = flat_material("clay", (.62, .62, .60))
    N, L = m.node_tree.nodes, m.node_tree.links
    w, r = N.new("ShaderNodeWireframe"), N.new("ShaderNodeMix")
    w.use_pixel_size, w.inputs[0].default_value = True, .7
    r.data_type = "RGBA"
    r.inputs[6].default_value, r.inputs[7].default_value = (.62, .62, .60, 1), (.16, .17, .2, 1)
    L.new(w.outputs[0], r.inputs[0])
    L.new(r.outputs[2], N["Principled BSDF"].inputs["Base Color"])
    return m


def sky():
    """Bright above, a line of light at the horizon, dark ground: metal has something to reflect."""
    w = bpy.data.worlds.new("sky")
    w.use_nodes = True
    N, L = w.node_tree.nodes, w.node_tree.links
    at, z, ramp = N.new("ShaderNodeTexCoord"), N.new("ShaderNodeSeparateXYZ"), N.new("ShaderNodeValToRGB")
    half = N.new("ShaderNodeMapRange")
    half.inputs[1].default_value = -1
    L.new(at.outputs["Generated"], z.inputs[0])
    L.new(z.outputs[2], half.inputs[0])
    L.new(half.outputs[0], ramp.inputs[0])
    e = ramp.color_ramp.elements
    e[0].position, e[0].color = .47, (.16, .15, .13, 1)
    e[1].position, e[1].color = 1, (.38, .52, .78, 1)
    for p, c in ((.5, (.80, .82, .84, 1)), (.62, (.62, .72, .88, 1))):
        e.new(p).color = c
    L.new(ramp.outputs[0], N["Background"].inputs[0])
    N["Background"].inputs[1].default_value = .75
    return w


def busiest(ob, way, wide):
    """The visible spot with the most detail, seen from a side: that is where a defect hides."""
    me, count, way = ob.data, {}, Vector(way).normalized()
    for f in me.polygons:
        if f.normal.dot(way) > .2:
            c = ob.matrix_world @ f.center
            count.setdefault(tuple(math.floor(v / wide) for v in c), []).append(c)
    for spots in sorted(count.values(), key=len, reverse=True):
        c = sum(spots, Vector()) / len(spots)
        near = min(spots, key=lambda p: (p - c).length)
        if not ob.ray_cast(near + way * 1e-3, way)[0]:
            return near
    return None


def studio(ob, kit, samples, pts=None):
    """Sky, sun, ground and camera round the model: (camera, its object, a function that turns the sun, the low and high corners, the ground)."""
    sc = bpy.context.scene
    sc.render.engine, sc.cycles.device, sc.cycles.samples = "CYCLES", "CPU", samples
    sc.cycles.use_denoising, sc.cycles.max_bounces, sc.cycles.transparent_max_bounces = True, 3, 12
    sc.render.use_persistent_data = True
    sc.render.resolution_x = sc.render.resolution_y = CELL
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "AgX"
    pts = [Vector(p) for p in pts] if pts is not None else [v.co.copy() for v in ob.data.vertices]      # not bound_box: late after a move
    lo, hi = (Vector(f(p[i] for p in pts) for i in range(3)) for f in (min, max))
    kit_ground = kit.box(400, 400, .01, at=(0, 0, lo.z - .01), name="ground")
    ground = link(kit_ground.me, "ground")
    ground.data.materials.append(flat_material("ground", (.23, .21, .17)))
    lamp = bpy.data.lights.new("sun", "SUN")
    lamp.energy, lamp.angle, lamp.color = 4.0, .03, (1, .94, .85)
    sun = link(lamp, "sun")

    def shine(way):
        sun.rotation_euler = Vector(way).to_track_quat("-Z", "Y").to_euler()
    shine((-.55, .75, -.85))
    sc.world = sky()
    cam = bpy.data.cameras.new("cam")
    cam.lens, cam.clip_start, cam.clip_end = 60, .01, 1000
    eye = link(cam, "cam")
    sc.camera = eye
    return cam, eye, shine, lo, hi, ground


def dressed(kit):
    """Shows the body in the clothes: grey, in the pictures only."""
    me = bpy.data.meshes.new("wearer")
    me.from_pydata(kit.wearer.points.tolist(), [], kit.wearer.faces.tolist())
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    ob = link(me, "wearer")
    ob.data.materials.append(flat_material("skin", (.42, .33, .28)))
    kit.wearer.shown = ob


def even(sc, sun):
    """White from everywhere and no sun: what is seen is the colour of each thing, for tint.py. Returns how to go back."""
    world, view = sc.world, sc.view_settings.view_transform
    white = bpy.data.worlds.new("even")
    white.use_nodes = True
    white.node_tree.nodes["Background"].inputs[0].default_value = (1, 1, 1, 1)
    sc.world, sc.view_settings.view_transform, sun.hide_render = white, "Standard", True

    def undo():
        sc.world, sc.view_settings.view_transform, sun.hide_render = world, view, False
    return undo


def render(ob, kit, out, samples, flats=(), close=None, cell=CELL, colours=False):
    """0 to 5.png, `cell` pixels wide, and flat_<view>.png for each view of `flats`. close: the recipe's own close-ups, (x, y, z, width).
    colours: also even_<view>.png, the same views in an even light."""
    pts = [*(v.co.copy() for v in ob.data.vertices), *kit.leaves["points"].tolist()] if kit.leaves else None
    cam, eye, shine, lo, hi, ground = studio(ob, kit, samples, pts)
    sc = bpy.context.scene
    sc.render.resolution_x = sc.render.resolution_y = cell
    mid, size = (lo + hi) / 2, (hi - lo).length

    def shoot(name, way, centre, reach):
        way = Vector(way).normalized()
        eye.location = centre + way * reach / math.tan(cam.angle / 2) * .54
        eye.rotation_euler = (-way).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(out / name)
        bpy.ops.render.render(write_still=True)
    sides = ((1, -1.25, .75), (-1.1, 1, .45))
    shoot("0.png", sides[0], mid, size)
    shoot("1.png", sides[1], mid, size)

    # close up, the second one at a low angle: relief and gaps show there
    cam.clip_start = .001
    for i, (way, name) in enumerate(((sides[0], "3.png"), ((-1.1, 1, .25), "4.png"))):
        wide = size * .3
        spot = busiest(ob if not kit.leaves else kit.fringe[0], way, wide) or mid
        if close and i < len(close):
            *spot, wide = close[i]
            spot = Vector(spot)
            way = (way[0], math.copysign(way[1], spot.y - mid.y or way[1]), way[2])      # from the side where it is
        shine((-.55, .75, -.85) if i == 0 else (.9, -.35, -.6))       # the second side is in the shade otherwise
        shoot(name, way, spot, wide)
    shine((-.55, .75, -.85))
    cam.clip_start = .01

    if flats:
        ground.hide_render, sc.render.film_transparent = True, True
        sc.render.resolution_x = sc.render.resolution_y = CELL         # these are measured
        cam.type = "ORTHO"
        cam.ortho_scale = max(hi - lo) * 1.02
        for view in flats:
            way, up = FLAT[view]
            way = Vector(way)
            eye.location = mid + way * size * 3
            eye.rotation_euler = (-way).to_track_quat("-Z", up).to_euler() if view != "top" else (0, 0, 0)
            side = Vector((0, 0, 1)).cross(way) if view != "top" else Vector((1, 0, 0))
            shine(-way + side * .6 - Vector((0, 0, .9)))
            sc.render.filepath = str(out / f"flat_{view}.png")
            bpy.ops.render.render(write_still=True)
            if colours:
                undo = even(sc, bpy.data.objects["sun"])
                sc.render.filepath = str(out / f"even_{view}.png")
                bpy.ops.render.render(write_still=True)
                undo()
        cam.type = "PERSP"
        ground.hide_render = sc.render.film_transparent = False
        sc.render.resolution_x = sc.render.resolution_y = cell
        shine((-.55, .75, -.85))

    # a player's size beside it, and what stops him: the collision, see-through
    if kit.wearer:                                           # already somebody in it
        kit.wearer.shown.hide_render = True
    him = flat_material("player", (.12, .12, .13))
    x, y = lo.x - .45, mid.y
    beside = []
    for s in (kit.lathe([(0, 0), (.17, .02), (.16, .8), (.21, 1.1), (.23, 1.42), (.10, 1.52), (.08, 1.56), (.11, 1.66), (.09, 1.76), (0, 1.8)], 20, (x, y, lo.z)),):
        o = link(s.me, "player")
        o.data.materials.append(him)
        beside.append(o)
    over = wall(flat_material("collision", (.95, .25, .08)))
    for s in kit.hulls:
        o = link(s.me.copy(), "collision")
        o.data.materials.append(over)
        o.visible_shadow = False
        beside.append(o)
    top, left = max(hi.z, lo.z + 1.8), x - .3
    shoot("2.png", (.45, -1.3, .35), Vector(((left + hi.x) / 2, mid.y, (lo.z + top) / 2)), Vector((hi.x - left, hi.y - lo.y, top - lo.z)).length * .95)
    for o in beside:
        o.hide_render = True
    grey = clay()
    if kit.leaves:                                       # the cards themselves
        kit.fringe[0].data.materials[0] = grey
    elif kit.fringe:
        kit.fringe[0].hide_render = True
    for i in range(len(ob.data.materials)):
        ob.data.materials[i] = grey
    shoot("5.png", sides[0], mid, size)
