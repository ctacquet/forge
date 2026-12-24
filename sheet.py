"""The picture to look at before anything else: the model from two sides, and next to a player with its collision over it."""
import math

import bpy
from mathutils import Vector

from kit import link

CELL = 640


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


def render(ob, kit, out, samples):
    sc = bpy.context.scene
    sc.render.engine, sc.cycles.device, sc.cycles.samples = "CYCLES", "CPU", samples
    sc.cycles.use_denoising, sc.cycles.max_bounces, sc.cycles.transparent_max_bounces = True, 3, 12
    sc.render.resolution_x = sc.render.resolution_y = CELL
    sc.render.resolution_percentage = 100
    sc.view_settings.view_transform = "AgX"
    pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    lo, hi = (Vector(f(p[i] for p in pts) for i in range(3)) for f in (min, max))
    mid, size = (lo + hi) / 2, (hi - lo).length
    kit_ground = kit.box(400, 400, .01, at=(0, 0, lo.z - .01), name="ground")
    ground = link(kit_ground.me, "ground")
    ground.data.materials.append(flat_material("ground", (.23, .21, .17)))
    sun = bpy.data.lights.new("sun", "SUN")
    sun.energy, sun.angle, sun.color = 4.0, .03, (1, .94, .85)
    link(sun, "sun").rotation_euler = Vector((-.55, .75, -.85)).to_track_quat("-Z", "Y").to_euler()
    w = bpy.data.worlds.new("sky")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value, w.node_tree.nodes["Background"].inputs[1].default_value = (.55, .66, .82, 1), .7
    sc.world = w
    cam = bpy.data.cameras.new("cam")
    cam.lens, cam.clip_start, cam.clip_end = 60, .01, 1000
    eye = link(cam, "cam")
    sc.camera = eye

    def shoot(name, way, centre, reach):
        way = Vector(way).normalized()
        eye.location = centre + way * reach / math.tan(cam.angle / 2) * .54
        eye.rotation_euler = (-way).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(out / name)
        bpy.ops.render.render(write_still=True)
    shoot("0.png", (1, -1.25, .75), mid, size)
    shoot("1.png", (-1.1, 1, .45), mid, size)

    # a player's size beside it, and what stops him: the collision, see-through
    him = flat_material("player", (.12, .12, .13))
    x, y = lo.x - .45, mid.y
    for s in (kit.lathe([(0, 0), (.17, .02), (.16, .8), (.21, 1.1), (.23, 1.42), (.10, 1.52), (.08, 1.56), (.11, 1.66), (.09, 1.76), (0, 1.8)], 20, (x, y, lo.z)),):
        o = link(s.me, "player")
        o.data.materials.append(him)
    over = wall(flat_material("collision", (.95, .25, .08)))
    for s in kit.hulls:
        o = link(s.me.copy(), "collision")
        o.data.materials.append(over)
        o.visible_shadow = False
    top, left = max(hi.z, lo.z + 1.8), x - .3
    shoot("2.png", (.45, -1.3, .35), Vector(((left + hi.x) / 2, mid.y, (lo.z + top) / 2)), Vector((hi.x - left, hi.y - lo.y, top - lo.z)).length * .95)
